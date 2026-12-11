"""One process owns the camera API, bridge, and restart monitor on Windows."""

import argparse
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import webbrowser

import uvicorn
import websockets

from hand_input.app import create_app
from hand_input.cameras import CHOICE_FILE, apply_choice
from hand_input.settings import load_settings
from visionpad_bridge import Bridge

ROOT = Path(__file__).resolve().parent


async def monitor(service):
    """Retry failed capture; respect a user's explicit Stop button."""
    stalled = 0
    while True:
        await asyncio.sleep(3)
        state = service.snapshot()
        if state["camera"] == "error":
            print(f"Camera retry: {state['error']}", flush=True)
            await asyncio.to_thread(service.start)
            stalled = 0
        elif state["camera"] == "running" and state["reason"] == "frame_timeout":
            stalled += 1
            if stalled >= 2:
                await asyncio.to_thread(service.stop)
                # A driver stuck in read must finish before opening another capture.
                if service.snapshot()["camera"] == "stopped":
                    await asyncio.to_thread(service.start)
                else:
                    print(
                        "Camera driver is blocked. Restart this window after reconnecting USB.",
                        flush=True,
                    )
                stalled = 0
        else:
            stalled = 0


def build_app(settings, *, bridge_port=8765, auto_start=True, open_browser=True):
    app = create_app(settings)
    original_lifespan = app.router.lifespan_context
    service = app.state.tracker
    upstream = f"ws://127.0.0.1:{settings.server.port}/ws/input"
    bridge = Bridge(upstream)

    @asynccontextmanager
    async def lifespan(app):
        async with original_lifespan(app):
            # Bind before starting the camera: a duplicate launch fails cleanly.
            async with websockets.serve(bridge.serve_client, "127.0.0.1", bridge_port):
                tasks = [
                    asyncio.create_task(bridge.pump()),
                    asyncio.create_task(monitor(service)),
                ]
                if auto_start:
                    await asyncio.to_thread(service.start)
                if open_browser:

                    async def open_when_ready():
                        await asyncio.sleep(1)
                        await asyncio.to_thread(
                            webbrowser.open, f"http://127.0.0.1:{settings.server.port}"
                        )

                    tasks.append(asyncio.create_task(open_when_ready()))
                try:
                    yield
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)

    app.router.lifespan_context = lifespan
    return app


def choose_camera(settings, args, choice_file=CHOICE_FILE):
    """Camera from the --camera-* arguments, else the saved web-page choice, else the config.

    launcher/start.py has already weighed the saved camera against a connected
    phone, so it passes --ignore-saved-camera.
    """
    if args.camera_index is not None:
        settings.camera.index = args.camera_index
    if args.camera_backend:
        settings.camera.backend = args.camera_backend
    if args.camera_device:
        settings.camera.device = args.camera_device
    explicit = args.camera_index is not None or args.camera_backend or args.camera_device
    if not explicit and not args.ignore_saved_camera:
        apply_choice(settings.camera, choice_file, log=lambda message: print(message, flush=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "config.windows.toml")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-auto-start", action="store_true")
    # Set by launcher/start.py from the connected camera; override the config file.
    parser.add_argument("--camera-index", type=int)
    parser.add_argument("--camera-backend", choices=["auto", "dshow", "msmf", "v4l2"])
    parser.add_argument("--camera-device", help="v4l2 node such as /dev/video10")
    parser.add_argument(
        "--ignore-saved-camera",
        action="store_true",
        help="do not open the camera saved in the web page (camera_choice.json)",
    )
    args = parser.parse_args()
    settings = load_settings(args.config)
    choose_camera(settings, args)
    print(
        f"Camera: http://127.0.0.1:{settings.server.port}; Visionpad input: ws://127.0.0.1:8765",
        flush=True,
    )
    print("Ctrl+C stops this camera server and bridge together.", flush=True)
    uvicorn.run(
        build_app(
            settings,
            auto_start=not args.no_auto_start,
            open_browser=not args.no_browser,
        ),
        host=settings.server.host,
        port=settings.server.port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
