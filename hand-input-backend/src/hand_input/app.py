import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import __version__
from . import cameras as camera_choice
from .cameras import list_cameras, selected_id
from .protocol import TrackingFrame
from .settings import Settings
from .service import TrackingService


class RegionRequest(BaseModel):
    token: str
    points: list[tuple[float, float]] = Field(min_length=4, max_length=4)


class SwipeToggleRequest(BaseModel):
    enabled: bool


class TrackedHandRequest(BaseModel):
    hand: Literal["left", "right"]


class CameraSelectRequest(BaseModel):
    id: str = Field(min_length=1, max_length=200)


class ZoomRequest(BaseModel):
    zoom: float = Field(ge=1, le=4, allow_inf_nan=False)
    center_x: float = Field(default=0.5, ge=0, le=1)
    center_y: float = Field(default=0.5, ge=0, le=1)


def create_app(settings: Settings | None = None, choice_file=None) -> FastAPI:
    settings = settings or Settings()
    service = TrackingService(settings)

    @asynccontextmanager
    async def lifespan(app):
        yield
        await asyncio.to_thread(service.stop)

    app = FastAPI(title="Hand Input Backend", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.tracker = service

    def status() -> dict:
        return {
            **service.snapshot(),
            "capabilities": {
                "tracking": True,
                "gestures": True,
                "swipe": True,
                "fist_open": True,
            },
        }

    @app.post("/gestures/fist")
    async def toggle_fist(request: SwipeToggleRequest):
        service.set_fist_enabled(request.enabled)
        return service.snapshot()

    @app.post("/gestures/swipe")
    async def toggle_swipe(request: SwipeToggleRequest):
        service.set_swipe_enabled(request.enabled)
        return service.snapshot()

    @app.post("/tracking/hand")
    async def tracked_hand(request: TrackedHandRequest):
        service.set_tracked_hand(request.hand)
        return service.snapshot()

    @app.get("/")
    async def index():
        return FileResponse(Path(__file__).parent / "web" / "index.html")

    @app.get("/tracking", response_model=TrackingFrame)
    async def tracking():
        return service.snapshot()

    @app.post("/camera/start")
    async def start():
        await asyncio.to_thread(service.start)
        return service.snapshot()

    @app.post("/camera/stop")
    async def stop():
        await asyncio.to_thread(service.stop)
        return service.snapshot()

    # Where the page's camera choice is saved for launcher/start.py (tests pass their own).
    choice_file = Path(choice_file) if choice_file else camera_choice.CHOICE_FILE

    def camera_list(cameras):
        state = service.snapshot()
        return {
            "devices": cameras,
            "selected": selected_id(settings.camera),
            "configured": {
                "index": settings.camera.index,
                "backend": settings.camera.backend,
                "device": settings.camera.device,
            },
            # Opened by the launcher at the next start, when connected; None: automatic.
            "saved": camera_choice.load_choice(choice_file),
            "camera": state["camera"],
            "error": state["error"],
        }

    @app.get("/camera/devices")
    async def devices():
        # Listed fresh on every request; listing never opens a camera.
        return camera_list(await asyncio.to_thread(list_cameras))

    @app.post("/camera/select")
    async def select(request: CameraSelectRequest):
        cameras = await asyncio.to_thread(list_cameras)
        chosen = next((c for c in cameras if c["id"] == request.id), None)
        if chosen is None:
            raise HTTPException(
                status_code=404,
                detail="That camera is no longer connected. Refresh the list.",
            )
        await asyncio.to_thread(
            service.select_camera, chosen["index"], chosen["backend"], chosen["device"]
        )
        # Remembered by name for the next start; a camera without a name is not saved.
        camera_choice.save_choice(chosen, choice_file)
        return camera_list(cameras)

    @app.post("/camera/reset")
    async def reset_choice():
        # The launcher picks the camera automatically again at the next start;
        # the camera in use now stays until then.
        camera_choice.clear_choice(choice_file)
        return camera_list(await asyncio.to_thread(list_cameras))

    @app.get("/camera/zoom")
    async def get_zoom():
        return service.zoom_state()

    @app.post("/camera/zoom")
    async def set_zoom(request: ZoomRequest):
        return service.set_zoom(request.zoom, request.center_x, request.center_y)

    @app.post("/calibration/reset")
    async def reset():
        service.recalibrate()
        return service.snapshot()

    @app.get("/preview.jpg")
    async def preview():
        frame = service.preview()
        if frame is None:
            return Response(status_code=204, headers={"Cache-Control": "no-store"})
        return Response(
            frame, media_type="image/jpeg", headers={"Cache-Control": "no-store"}
        )

    @app.post("/calibration/capture")
    async def capture():
        try:
            return service.capture_calibration()
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.post("/calibration/region")
    async def region(request: RegionRequest):
        try:
            return service.save_region(request.token, request.points)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.get("/health")
    async def health():
        return {"ok": True, "version": __version__}

    @app.get("/status")
    async def get_status():
        return status()

    @app.get("/protocol/schema")
    async def protocol_schema():
        return TrackingFrame.model_json_schema()

    @app.websocket("/ws/input")
    async def input_socket(socket: WebSocket):
        await socket.accept()
        await socket.send_json(status())
        replies = asyncio.Queue(maxsize=32)

        async def send_frames():
            previous = None
            while True:
                while not replies.empty():
                    await socket.send_json(replies.get_nowait())
                data = service.snapshot()
                if data != previous:
                    await socket.send_json(data)
                    previous = data
                await asyncio.sleep(0.033)

        async def receive_messages():
            while True:
                message = await socket.receive_json()
                if isinstance(message, dict) and message.get("type") == "ping":
                    await replies.put({"type": "pong", "protocol_version": 1})
                else:
                    await replies.put({"type": "error", "code": "unsupported_message"})

        sender = asyncio.create_task(send_frames())
        receiver = asyncio.create_task(receive_messages())
        try:
            done, _ = await asyncio.wait(
                [sender, receiver], return_when=asyncio.FIRST_COMPLETED
            )
            for task in done:
                task.result()
        except (WebSocketDisconnect, ValueError, RuntimeError):
            pass
        finally:
            sender.cancel()
            receiver.cancel()
            await asyncio.gather(sender, receiver, return_exceptions=True)

    return app


app = create_app()
