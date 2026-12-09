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

## 4. 인벤토리 배치 비교

기존 미니게임 리커트 아래에 인벤토리 비교를 추가했습니다. 기존 실행 파일로 서버를 열고
`http://localhost:8013/usertest2/`를 새로고침하면 됩니다. 변경 파일은 모두 `usertest2/` 안에 있습니다.

| 안 | 기준 | 출력 |
|---|---|---|
| A | `user-testing/icon-lab` · `934b739` | **탭 인벤토리**: 해당 브랜치의 기호(7×5 이하)와 단일 프레임(11×9)을 브랜치가 향하는 탭 배치로 |
| B | 현재 게임 (생성 시점 커밋) | 13×11 슬롯, 확대된 프레임과 기호(9×7 이하) |
| C | 프레임 확대 직전 `d1cb834` | **신 아이콘 + 작은 프레임**. BANA 이전 버전이 아님 |
| D | icon-lab · `934b739` | A와 같은 탭 배치, **프레임 없음** (icon lab의 none): 기호만 |
| E | 현재 게임 (B와 같은 커밋) | B에서 **프레임만 없앤** 것: 같은 13×11 칸 위치와 큰 기호 |

**표기 아이콘은 모든 안에서 같은 12종**입니다: 씨앗·작물·물고기·광물 / 동전·침대·냄비·문서 / 사람·가방·위·아래(아이콘
종류 인식 테스트와 같은 세트·순서). 모든 페이지의 12칸에 이 12종을 그 버전 엔진의 기호와 프레임으로 그리므로, 안끼리는
배치와 프레임만 다릅니다. 객체는 type `icon`(`symbol`, 한국어 `labelKo`)이며 아이템이 아닌 예시입니다.
A–C의 글자는 처음 비교 때와 같은 뜻입니다(응답은 안의 키로 저장). D는 icon lab의 프레임 선택(single/none)을 나눈 추가 안, E는 B의 프레임 없는 사본입니다.
12종을 모두 같은 단일 프레임으로 그리므로 분류별 프레임과 단일 프레임 안은 같은 그림이 되어 하나(A)로 합쳤습니다.
icon lab의 이중 프레임 안은 없습니다: 안쪽 선이 7×5 칸만 남겨 기호와 맞닿기 때문입니다.

**탭 인벤토리 (A·D).** 맨 위 줄(1–9행)은 디자인대로 탭 **4개**이며 아이템 네 열 위에 놓입니다(열 4–14, 18–28,
32–42, 46–56): 일반·도구·재료(기호 T: 금화·사용 아이템·소모품 + 광물·도구·생산품), 음식(냄비), 씨앗·작물(씨앗), 물고기.
게임 `CATEGORY_STYLE`의 인벤토리 페이지 묶음은 다섯이라, 일반과 광물·도구·생산품 두 묶음을 T 탭 하나에 순서대로 둡니다
(`TABS`). 선택된 탭은 위·양옆 선이 9행의 기준선과 이어지고 아래가 열린 틀이고(폴더 탭), 나머지 탭은 기준선 위의
기호만입니다. 아이템은 11–19, 21–29, 31–39행에 4×3칸. 탭마다 페이지가 따로 있고(일반·도구·재료 2쪽, 음식 2쪽,
나머지 1쪽), 아래 40×4 패널은 탭 안의 페이지를 보여 줍니다. 탭을 누르면 그 탭의 첫 페이지로 갑니다.

- **화살표는 화면에 그리지 않습니다.** 페이지는 패드 아래의 ◀ ▶ 버튼과 패드의 좌우 키로만 넘깁니다(모든 안 공통).
  탭의 마지막 페이지 다음은 다음 탭의 첫 페이지라, 버튼만으로 인벤토리 전체를 돌 수 있습니다. 양 끝에서는 멈춥니다.
  **F1**은 같은 페이지의 다음 안, **F2**는 다음 묶음입니다.
- 기본 **아이콘 12종 비교**: 페이지 구성은 실제 등록 아이템 55종을 모두 20개씩 가진 인벤토리 그대로 탭별 6페이지
  (일반·도구·재료 2, 음식 2, 씨앗·작물, 물고기)이고, 모든 페이지에 위의 아이콘 12종이 놓입니다. 모든 안이 같습니다.
- **원본 분류·페이지**: 실제 보유 아이템과 그 아이템의 프레임·기호(10/12/7/9/8/9개). B·C는 각 버전의 게임 페이지 그대로
  (화살표만 제외), A는 탭 배치입니다. D·E는 기호 없는 아이템(음식·생산품 등)이 프레임 없이는 핀이 없어 원본 보기가 없습니다.
- 호버는 탭 이름 또는 아이템 이름·수량, 상세 설명 제스처(Shift)는 원래 아이템 안내를 읽습니다.
  아이템 클릭은 기존 테스트의 “이것은 클릭입니다.”를 유지하고 선택 아이템을 자막으로
  보여줍니다. 수량과 게임 상태는 고정된 비교 샘플이며 음식을 실제로 소비하지 않습니다.
  게임 저장 파일은 읽거나 쓰지 않습니다. 생성 시에만 임시 저장 폴더를 사용합니다.
- 리커트 4문항(아이템 경계 구분, 행·열 배치 파악, 페이지 탐색, 전반적 만족도)을
  각 안에 대해 1–5점으로 답하고, 최종 선호 안과 이유를 기록합니다. 기본 아이콘 12종 비교
  화면을 기준으로 평가하세요. 원본 보기는 보조 확인용입니다.
- 기존 참가자별 저장에 `inventory`만 추가합니다. 예전 응답도 유지하며 CSV에
  `inventory_likert`, `inventory_preference` 행과 각 안의 전체 원본 커밋을 기록합니다.
  인벤토리의 **CSV 포함**을 끄면 기존 응답을 보존하고 내보내기만 제외합니다.

인벤토리 프레임 재생성 (현재 작업 폴더 + 고정한 icon-lab/C 커밋을 별도 프로세스로 렌더링, 탭 배치는 `--tabs --frames single|none`):

```powershell
.venv\Scripts\python.exe tactile-compare\usertest2\tools\build_inventory.py
node --test tactile-compare/usertest2/tests/inventory.cjs tactile-compare/tests/test_frontend.cjs
```

`--lab <commit>` / `--old <commit>`으로 기준을 지정할 수 있습니다. 실행에는 Git 이력이나
추가 패키지가 필요하지 않습니다. 생성된 `data/inventory.js`를 기존 테스트 서버가 제공합니다.
