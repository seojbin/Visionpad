# User test 2 (유저테스트 2차)

Open http://localhost:8013/usertest2/ after starting `tactile-compare\server.py` (see the folder above). All pins come from the game engine in this checkout: the display and icon pages are rendered by `tools/build_test2.py`; the minigames run live on the engine (`minigames.py`).

## Pad pages (← / → page, F1 next version in the group, F2 next group)

| Group | Pages |
|---|---|
| 디스플레이 | Village and Home, four versions each: **A** menu bottom · furniture engraved (the game), **B** menu bottom · outlined, **C** menu top · engraved, **D** menu top · outlined. |
| 아이콘 프레임 | The 12 meanings of user test 1 in three frame styles on the game's 13 × 11 grid (below). |
| 미니게임 | Playable minigames: watering, fertilizer, harvest, cooking, mine, fishing, egg collecting, shearing. The server runs a fresh game engine for the minigame on screen (`minigames.py`, set up like the `tactile_audit` scenario of that page, with a pickaxe and a fishing rod); the page sends the pointer to it (move, drag while pressed, press, release; F4/Space/Enter is a press and release) and ticks it every 100 ms, so pins disappear and fade exactly as in the game, with the game's sounds (`/static/core/game-audio.js`) and its English speech. The attempt ends when the game leaves the minigame page or a resource goes up (crop, fertilizer, dish, stone, fish, egg, wool). "처음부터" restarts it. Without the server's engine the page falls back to the static first frame from `data/test2.js`. The shop roulette has no screen of its own, so it only has a card. |

The lower 20 cells show the page position (one pin per page, a gap between groups).

### How the versions are made

- **Menu top** moves the game's bottom icon row (rows 29–39) to rows 0–10, the double line to rows 12 and 14, and the scene (rows 0–23) to rows 16–39. Nothing else changes.
- **Outlined** turns each engraved piece of furniture (objects the game marks `filled_by_design`) inside out: the edge of its silhouette stays raised, its raised inside is lowered, and its engraved (lowered) detail lines become raised lines.

### Icon frame styles

| Style | Frame | Symbols |
|---|---|---|
| A 세로 이중선 | 13 × 11, the two vertical sides drawn as two lines each (the extra width goes to the frame, not the inside), so the interior stays 9 wide. | 7 wide. A symbol that gains from the two extra rows has its own 7 × 7 drawing (crop, mineral, pot, bag, and the game's own 7-wide symbols); the flat ones keep the drawing from before the frames grew (fish, bed). |
| B 큰 프레임 | The game's frame: one outline on the 13 × 11 slot edge. | The game's symbols, up to 9 × 7. |
| C 프레임 없음 | None. | The game's symbols, up to 9 × 7. |

## Evaluation (bottom of the page)

Enter a participant ID first.

| Part | How it works |
|---|---|
| 1. Display preference | For Village and Home: show A–D on the pad, then record the favourite (one of four) and an optional reason. |
| 2. Icon kind test | Each question places some icons (4–8 by default, some repeated, 2–4 kinds) in the slots from the top left; the participant answers how many kinds there are (← → and F4 on the pad, or digit keys / buttons for the experimenter). The same questions are given in all three frame styles, 3 per style by default = 9, each style in its own random order; the style order is random or fixed. The table shows correct answers, rate, mean error, too low / too high, and mean time per style. |
| 3. Minigames | One card per minigame. **시작** starts that minigame from the beginning on the pad and starts the timer; when the game finishes the minigame the attempt is recorded as **클리어** automatically. The experimenter can also press **클리어** or **실패·포기**. "패드에서 열기" starts the minigame without a timer (practice). For the roulette (played in the game's shop) the experimenter times it by hand. Ticking "도움 없이 목표를 알아봄" before ending marks the attempt as recognized. The card shows attempts, recognition rate (recognized / all attempts), clears and mean clear time (cleared attempts only). One satisfaction item (1–5) per minigame. |

The CSV has rows `display_preference`, `icon_kinds` (one per question), `minigame_summary`, `minigame_likert` and `minigame_attempt`, each with the engine commit the frames were built from. Use **CSV 포함** beside each section, scene and minigame to choose what to export; the section checkbox controls all its children. Only recorded answers are exported, for all saved participants. Display reasons are in `notes` (not `time`); `recognized`, `attempts` and `cleared` provide numeric values for analysis. Survey answers are kept separately per participant.

On completion, the test freezes input, shows/speaks **클리어**, and keeps the result screen visible indefinitely. It waits for **시작** or **처음부터** before accepting input again. Back/cancel is a failure, and switching away ends an active timed attempt as a failure. The timer starts when the engine's first frame arrives; loading errors do not count as attempts. The server never returns a main-game page after a minigame ends.

## Regenerate the frames

After the game's graphics change:

```
.venv\Scripts\python.exe tactile-compare\usertest2\tools\build_test2.py
```

It prints a warning when a scene has no engraved furniture or has pins between the scene and the menu row. The narrow-frame symbol drawings are in `TALL` and `SMALL` in the builder.

Live shearing frames are masked with the generated wool texture in the test viewer as well, so a server still holding the older solid drawing cannot overwrite the texture. Restart the test server and refresh the page after updating files.
