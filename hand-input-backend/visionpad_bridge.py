"""Relay hand-input-backend tracking to Visionpad's hand-tracking WebSocket format.

Connects to hand-input-backend (ws://127.0.0.1:8766/ws/input) and serves
Visionpad's expected address (ws://127.0.0.1:8765), rewriting each frame:
``position.x/y`` -> ``pad.x/y``, ``calibrated`` -> ``pad_detected``,
``tracking`` -> ``tracking_quality``. Pose and gestures are passed along under
``hand_input``; Visionpad uses ``hand_input.hand_pose == "pointing"`` as the
detail-description mode (the same as holding Shift).
``camera`` (and ``camera_error``) are passed through so Visionpad can connect once
the camera runs and show whether it is on.

Visionpad also controls the camera through this socket. It sends
``{"type": "camera", "action": "list" | "start" | "stop" | "select" | "reset", "id": ...}``
and gets back ``{"type": "camera", "action": ..., "ok": ..., "devices": [...],
"selected": ..., "saved": ..., "camera": ..., "error": ...}``; the bridge forwards
each command to the backend's HTTP API (/camera/devices, /camera/start,
/camera/stop, /camera/select, /camera/reset) on the upstream's host and port.

    .venv/bin/python tools/visionpad_bridge.py
"""

import argparse
import asyncio
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import websockets

CAMERA_ACTIONS = ("list", "start", "stop", "select", "reset")


def convert(data):
    position = data.get("position")
    valid = data.get("tracking") == "valid" and position is not None
    return {
        "type": "tracking",
        "camera": data.get("camera"),
        "camera_error": data.get("error"),
        "hand_detected": bool(data.get("hand_detected")),
        "pad_detected": bool(data.get("calibrated")),
        "tracking_quality": "good" if valid else "lost",
        "pad": (
            {
                "x": position["x"],
                "y": position["y"],
                "dot_x": position["dot_x"],
                "dot_y": position["dot_y"],
            }
            if valid
            else None
        ),
        "reason": data.get("reason"),
        "hand_input": {
            "sequence": data.get("sequence"),
            "hand_pose": data.get("hand_pose"),
            "gesture_event": data.get("gesture_event"),
            "last_gesture": data.get("last_gesture"),
        },
    }


def http_base(upstream):
    """http://host:port of the backend whose WebSocket is upstream."""
    parts = urlsplit(upstream)
    scheme = "https" if parts.scheme == "wss" else "http"
    return f"{scheme}://{parts.netloc}"


def backend_call(base, method, path, body=None, timeout=10):
    """One JSON request to the backend; returns (ok, data or error text)."""
    data = None if body is None else json.dumps(body).encode()
    request = Request(base + path, data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urlopen(request, timeout=timeout) as response:
            return True, json.loads(response.read() or b"null")
    except HTTPError as error:
        try:
            detail = json.loads(error.read()).get("detail")
        except (ValueError, AttributeError):
            detail = None
        return False, detail if isinstance(detail, str) else f"HTTP {error.code}"
    except (URLError, OSError, ValueError) as error:
        return False, f"Camera server unavailable: {error}"


def camera_command(base, message):
    """Run one camera command from Visionpad and report the camera list and state."""
    action = message.get("action")
    reply = {"type": "camera", "action": action, "ok": False, "error": None}
    if action not in CAMERA_ACTIONS:
        reply["error"] = "unsupported_camera_action"
        return reply
    if action == "select":
        ok, result = backend_call(base, "POST", "/camera/select", {"id": str(message.get("id", ""))})
    elif action in ("start", "stop", "reset"):
        ok, result = backend_call(base, "POST", f"/camera/{action}")
    else:
        ok, result = True, None
    listed, devices = backend_call(base, "GET", "/camera/devices")
    if listed:
        # devices["error"] is the camera's own error (a failed open, for example).
        reply.update(devices)
    # A failed command reports its own error first.
    reply["ok"] = ok and listed
    if not ok:
        reply["error"] = result
    elif not listed:
        reply["error"] = devices
    return reply


class Bridge:
    def __init__(self, upstream):
        self.upstream = upstream
        self.base = http_base(upstream)
        self.clients = set()
        # The last frame, for clients that connect while nothing changes (camera off).
        self.latest = None

    async def pump(self):
        # Keep one upstream connection and reconnect if the backend restarts.
        while True:
            try:
                async with websockets.connect(self.upstream) as source:
                    print(f"Connected to {self.upstream}", flush=True)
                    async for message in source:
                        data = json.loads(message)
                        if data.get("type") != "tracking":
                            continue
                        self.latest = json.dumps(convert(data))
                        websockets.broadcast(self.clients, self.latest)
            except (OSError, websockets.ConnectionClosed) as error:
                print(f"Upstream unavailable ({error}); retrying in 1s", flush=True)
            await asyncio.sleep(1)

    async def serve_client(self, socket):
        self.clients.add(socket)
        print(f"Visionpad connected ({len(self.clients)})", flush=True)
        try:
            if self.latest is not None:
                await socket.send(self.latest)
            async for message in socket:
                try:
                    data = json.loads(message)
                    kind = data.get("type")
                except (json.JSONDecodeError, AttributeError):
                    continue
                if kind == "ping":
                    await socket.send(json.dumps({"type": "pong"}))
                elif kind == "camera":
                    reply = await asyncio.to_thread(camera_command, self.base, data)
                    if "request_id" in data:
                        reply["request_id"] = data["request_id"]
                    await socket.send(json.dumps(reply))
        except websockets.ConnectionClosed:
            pass
        finally:
            self.clients.discard(socket)
            print(f"Visionpad disconnected ({len(self.clients)})", flush=True)


async def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--upstream", default="ws://127.0.0.1:8766/ws/input")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    bridge = Bridge(args.upstream)
    async with websockets.serve(bridge.serve_client, args.host, args.port):
        print(f"Visionpad bridge on ws://{args.host}:{args.port}", flush=True)
        await bridge.pump()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
