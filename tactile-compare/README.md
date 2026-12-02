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

## Pages (← / →, the pad's panning keys, or 1–6)

Each old page sits right before its new partner, so one press of → compares them.

| Page | Content |
|---|---|
| 1 Old Village / 2 New Village | The Village scene, with the top row of button icons removed. |
| 3 Old Home / 4 New Home | The Home scene, the same way. It shows the pet and the flower pot. |
| 5 Old icons | The inventory's 12-slot grid (3 rows × 4), one kind per row: items, objects and money, people and movement. |
| 6 New icons | The same 12 slots. Slot N means the same thing on pages 5 and 6: Rowan → person, stove → pot, chest → page, shop owner → bag, nav arrows → arrows. |

F1 switches to the other version of the same content (old ↔ new). F2 jumps to the next pair (Village → Home → icons).

The lower 20 cells (40 × 4 pins) show which of the 6 pages is open.

## Sample inputs kept from the game

| Input | Result |
|---|---|
| Point gesture (detail state): hold Shift, or the hand tracker's `DotdewInput.setDetailMode(true/false)` | Says "이것은 상세 설명입니다." It speaks again when the pointer moves onto another object. It never clicks. |
| Click: F4 (on the pad or keyboard), Space or Enter, mouse click, or the tracking "Press" button | Says "이것은 클릭입니다." |
| F3 | Repeats the last announcement. |
| W/A/S/D (canvas focused), mouse, or hand tracking | Moves the pointer. |

Speech uses the browser's TTS with a Korean voice when one is installed.

## Evaluation (bottom of the page)

Enter a participant ID first. Answers are kept in this browser until **결과 CSV 저장** downloads them; **기록 지우기** clears them.

| Part | How it works |
|---|---|
| 1. Graphic recognition (5-point Likert) | For Village, Home and the icons: "old was easy to recognize" (1–5), "new was easy to recognize" (1–5), and "which had the higher recognition rate?" (1 = old much higher … 5 = new much higher). Buttons put each version on the pad. |
| 2. Icon discrimination test | The 12 icons of one version are placed at random in the 12 slots (reshuffled for every question by default). Speech names a target ("씨앗을 찾아 누르세요"); the participant finds it and clicks (F4, Space, mouse or the tracking Press). → or "모르겠음" counts as wrong, F3 repeats the question. Detail mode gives only the slot position, never the name. The table shows the success count (e.g. 9 / 12), rate, mean time and the confusions (target → chosen) per version. |

The test can run old then new, new only, old only, or both in random order. The target name follows what each version's icon shows ("로완 → 사람": the old test asks for 로완, the new test for 사람).

The CSV has one row per Likert question and one row per test question (version, commit, target, chosen, correct, milliseconds).

## Regenerate the frames

`data/frames.js` is generated. Each commit is exported with `git archive` and rendered by its own engine:

```
.venv\Scripts\python.exe tactile-compare\tools\build_data.py [--old 92e0519] [--new 7a0ddf5]
```

To change which icons are paired, or which scenes are shown, edit `ICON_ROWS` or `SCENES` in `tools/build_data.py`.
