# Tactile comparison test (점자 그래픽 업데이트 전 / 후)

A small standalone page that compares the Dot Pad graphics and icons **before and after the BANA-based tactile redesign**.
- **Old:** `92e0519`, the last commit before the redesign.
- **New:** `7a0ddf5` ("논문기반 아이콘수정").

It does not start or change the game. It reuses the game's own Dot Pad modules unchanged: `engine/web/core/pad/hardware.mjs`, `bluetooth-pad.mjs` and DotPadSDK 3.0.3.

## Start

Double-click `start-compare.bat`, or run:

```
.venv\Scripts\python.exe tactile-compare\server.py
```

Open http://localhost:8013/ in Chrome or Edge. Web Serial and Web Bluetooth only work on localhost.

## Pages (← / →, the pad's panning keys, or 1–4)

| Page | Content |
|---|---|
| 1 Old graphics | Village and Home scene, with the top row of button icons removed. Home shows the pet and the flower pot. F1/F2 switches the scene. |
| 2 New graphics | The same scenes rendered by the new engine. |
| 3 Old icons | The inventory's 12-slot grid (3 rows × 4), one kind per row: items, objects and money, people and movement. |
| 4 New icons | The same 12 slots. Slot N means the same thing on pages 3 and 4: Rowan → person, stove → pot, chest → page, shop owner → bag, nav arrows → arrows. |

The lower 20 cells (40 × 4 pins) show which of the 4 pages is open.

## Sample inputs kept from the game

| Input | Result |
|---|---|
| Point gesture (detail state): hold Shift, or the hand tracker's `DotdewInput.setDetailMode(true/false)` | Says "이것은 상세 설명입니다." It speaks again when the pointer moves onto another object. It never clicks. |
| Click: F4 (on the pad or keyboard), Space or Enter, mouse click, or the tracking "Press" button | Says "이것은 클릭입니다." |
| F3 | Repeats the last announcement. |
| W/A/S/D (canvas focused), mouse, or hand tracking | Moves the pointer. |

Speech uses the browser's TTS with a Korean voice when one is installed.

## Regenerate the frames

`data/frames.js` is generated. Each commit is exported with `git archive` and rendered by its own engine:

```
.venv\Scripts\python.exe tactile-compare\tools\build_data.py [--old 92e0519] [--new 7a0ddf5]
```

To change which icons are paired, or which scenes are shown, edit `ICON_ROWS` or `SCENES` in `tools/build_data.py`.
