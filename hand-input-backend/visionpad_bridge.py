"""Relay hand-input-backend tracking to Visionpad's hand-tracking WebSocket format.

Connects to hand-input-backend (ws://127.0.0.1:8766/ws/input) and serves
Visionpad's expected address (ws://127.0.0.1:8765), rewriting each frame:
``position.x/y`` -> ``pad.x/y``, ``calibrated`` -> ``pad_detected``,
``tracking`` -> ``tracking_quality``. Pose and gestures are passed along under
``hand_input``; Visionpad uses ``hand_input.hand_pose == "pointing"`` as the
detail-description mode (the same as holding Shift).
``camera`` is passed through so Visionpad can connect once the camera runs.

    .venv/bin/python tools/visionpad_bridge.py
"""

import argparse
import asyncio
import json

import websockets


def convert(data):
    position = data.get("position")
    valid = data.get("tracking") == "valid" and position is not None
    return {
        "type": "tracking",
        "camera": data.get("camera"),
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


class Bridge:
    def __init__(self, upstream):
        self.upstream = upstream
        self.clients = set()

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
                        websockets.broadcast(self.clients, json.dumps(convert(data)))
            except (OSError, websockets.ConnectionClosed) as error:
                print(f"Upstream unavailable ({error}); retrying in 1s", flush=True)
            await asyncio.sleep(1)

    async def serve_client(self, socket):
        self.clients.add(socket)
        print(f"Visionpad connected ({len(self.clients)})", flush=True)
        try:
            async for message in socket:
                try:
                    if json.loads(message).get("type") == "ping":
                        await socket.send(json.dumps({"type": "pong"}))
                except (json.JSONDecodeError, AttributeError):
                    pass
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
