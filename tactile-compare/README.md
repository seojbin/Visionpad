# Tactile user tests (촉각 유저테스트)

Standalone pages for testing the Dot Pad graphics with participants. They do not start or change the game. They reuse the game's own Dot Pad modules unchanged: `engine/web/core/pad/hardware.mjs`, `bluetooth-pad.mjs` and DotPadSDK 3.0.3.

| Folder | Test |
|---|---|
| [`usertest1/`](usertest1/README.md) | 유저테스트 1차: before/after the BANA-based redesign (Village, Home, icons), Likert, and the icon kind-count test. Kept as it was run. |
| [`usertest2/`](usertest2/README.md) | 유저테스트 2차: display preference (4 versions), the icon kind test in 3 frame styles, and the minigames, played on the live game engine with per-minigame cards. |

## Start

Double-click `start-compare.bat`, or run:

```
.venv\Scripts\python.exe tactile-compare\server.py
```

Open http://localhost:8013/ in Chrome or Edge and pick a test. Web Serial and Web Bluetooth only work on localhost.

Each test keeps its answers in the browser under its own key until its **결과 CSV 저장** button downloads them.
