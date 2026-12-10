# Tactile user tests (촉각 유저테스트)

Standalone pages for testing the Dot Pad graphics with participants. They do not start or change the game. They reuse the game's own Dot Pad modules unchanged: `engine/web/core/pad/hardware.mjs`, `bluetooth-pad.mjs` and DotPadSDK 3.0.3.

| Folder | Test |
|---|---|
| [`usertest1/`](usertest1/README.md) | 유저테스트 1차: before/after the BANA-based redesign (Village, Home, icons), Likert, and the icon kind-count test. Kept as it was run. |
| [`usertest3/`](usertest3/README.md) | 유저테스트 3차: a library of frozen screen versions (captured from any commit's engine, transformed, or icon sets) compared in groups set up in `config.js`, with Likert, preference, icon kinds and find-it tasks. Shared code in `common/`. |
| [`usertest2/`](usertest2/README.md) | 유저테스트 2차: display preference (4 versions), the icon kind test in 3 frame styles, and the minigames, played on the live game engine with per-minigame cards. |

## Start

Double-click `start-compare.bat`, or run:

```
.venv\Scripts\python.exe usertest\server.py
```

Open http://localhost:8013/ in Chrome or Edge and pick a test. Web Serial and Web Bluetooth only work on localhost.

Each test keeps its answers in the browser under its own key until its **결과 CSV 저장** button downloads them.

Each evaluation section has a **CSV 포함** checkbox, with additional checkboxes for individual
scenes and minigames. All are included by default. Unchecking only filters the export; it never
deletes answers. Exports include recorded answers for all participants and skip unanswered items.
Survey answers are stored per participant, and changing participants during a timed test is blocked.
CSV files use UTF-8 with a BOM for Excel, quote commas/quotes/newlines, and retain numeric milliseconds.

User test 2 ends at the minigame boundary: a clear is shown and spoken, and the result screen stays visible with input disabled. Press **시작** or **처음부터** to
play again. Back/cancel and interrupted attempts are failures, not clears. Loading time is excluded
from the timer; a failure to load does not create a timed attempt. The main game remains unchanged.

The shared sheep graphics use a stable 2 × 2 mosaic. The shearing surface raises about half the
previous pins; small woolly sheep icons use single-pin holes; large sheep keep the 2 × 2 texture. Outlines and legs remain intact.
The logical sweep area, completion threshold and saved shearing progress remain unchanged.

User tests 1 and 2 are finished: tag `usertest-v1-v2-final` marks them as run, and `tests/test_reference.cjs` fails if their data or their CSV export for fixed sample answers changes by one byte ([tests/reference/](tests/reference/README.md)). New comparisons go into usertest3.

Regression checks (no physical pad required):

```
python -m unittest discover -s usertest/tests
node --test usertest/tests/test_frontend.cjs usertest/tests/test_reference.cjs
.venv\Scripts\python.exe -m unittest discover -s usertest/usertest3/tests -t usertest/usertest3/tests
node --test usertest/usertest3/tests/test_frontend.cjs
python -m unittest discover -s game/pasture/tests
```
