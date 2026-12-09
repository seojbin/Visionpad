# User test 1 (유저테스트 1차): tactile comparison (점자 그래픽 업데이트 전 / 후)

A small standalone page that compares the Dot Pad graphics and icons **before and after the BANA-based tactile redesign**.
- **Old:** `92e0519`, the last commit before the redesign.
- **New:** `7a0ddf5` ("논문기반 아이콘수정").

It does not start or change the game. It reuses the game's own Dot Pad modules unchanged: `engine/web/core/pad/hardware.mjs`, `bluetooth-pad.mjs` and DotPadSDK 3.0.3.

## Start

Double-click `start-compare.bat`, or run:

```
.venv\Scripts\python.exe tactile-compare\server.py
```

Open http://localhost:8013/usertest1/ in Chrome or Edge. Web Serial and Web Bluetooth only work on localhost.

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
| 2. Icon discrimination test (how many kinds?) | A few icons of one version (4–8 by default, some repeated) are drawn in random order and fill the 12 slots in order from the top left (row 1 left to right, then row 2). The participant explores them and answers **how many different kinds** there are. It tests whether the icons can be told apart, not whether a named icon can be found. On the pad: ← → choose the number (shown as raised blocks in the lower cells), F4 answers, F3 repeats the question. The experimenter can also use digit keys or the on-screen number buttons. Detail mode gives only the slot position. |

Old and new get the same questions (same icon count, kinds and arrangement; item N means the same thing in both), each in its own random order, so the scores compare directly. The icon-count range (default 4–8), the range of kinds per question (default 2–4; never more than the largest icon count, and a question always has at least as many icons as kinds), the number of questions per version and the version order can be set before starting.

The results table shows per version: correct answers (e.g. 7 / 10), rate, mean absolute error, how often the answer was too low (different icons felt the same) or too high (the same icon felt different), and mean time.

The CSV has one row per Likert question and one row per test question (version, commit, icons shown, actual kinds, answer, correct, error, milliseconds, the symbols shown).

Use **CSV 포함** beside each section and Likert group to choose exported results. Unchecking keeps
the stored answers. Only answered items are exported, including all saved participants. Likert
answers are stored separately for each participant ID; finish a running test before changing IDs.

## Regenerate the frames

`data/frames.js` is generated. Each commit is exported with `git archive` and rendered by its own engine:

```
.venv\Scripts\python.exe tactile-compare\usertest1\tools\build_data.py [--old 92e0519] [--new 7a0ddf5]
```

To change which icons are paired, or which scenes are shown, edit `ICON_ROWS` or `SCENES` in `tools/build_data.py`.
