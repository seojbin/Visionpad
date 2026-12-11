# Demo save / 데모 세이브

`cheat_save.json` is a shared save for demos and tests, so every tester starts from the same state.
`cheat_save.json`은 데모와 테스트용 공통 세이브로, 모든 테스터가 같은 상태에서 시작한다.

## Use / 사용법

1. Run `use-demo-save-windows.bat` (Windows) or `use-demo-save-mac.command` (macOS) in this folder, or from the repository root:
   이 폴더의 `use-demo-save-windows.bat`(Windows) 또는 `use-demo-save-mac.command`(macOS)를 실행한다. 저장소 루트에서 다음 명령으로 실행해도 된다.
   ```
   python engine/tools/demo_save.py
   ```
2. In the game press F3 (short) and choose **Save 1**. The game can stay running.
   게임에서 F3를 짧게 눌러 **Save 1**을 고른다. 게임을 켜 둔 채로 해도 된다.

The demo save **overwrites Save 1** (the newest file in `saves/`). The file it replaces is first copied to `saves/backup/`, which the load page does not list. With no saves, it creates Save 1.
데모 세이브는 **Save 1**(`saves/`의 가장 최근 파일)을 덮어쓴다. 덮어쓰기 전에 기존 파일을 `saves/backup/`에 복사하며, 이 폴더는 불러오기 목록에 나오지 않는다. 저장 파일이 없으면 Save 1을 새로 만든다.

## Contents / 포함 내용

Day 8, at home. Everything is made through the game's own code paths, so names and looks match a normal game (fixed random seed).
8일째, 집에서 시작한다. 모두 게임의 실제 코드 경로로 만들었으므로 이름과 외형이 일반 플레이와 같다(고정 난수 시드).

| Item / 항목 | State / 상태 |
|---|---|
| Gold / 골드 | 2000 |
| Farm / 밭 | 3 plots (one field expansion) / 3칸(밭 확장 1회) |
| Research materials / 연구 재료 | Enough for every remaining research level: stone 45, copper 9, iron 9, wool 9 (+1 for Rowan) / 남은 모든 연구 단계에 충분: 돌 45, 구리 9, 철 9, 양털 9(+Rowan용 1) |
| Tools / 도구 | Pickaxe, fishing rod; gold pickaxe kit and gold fishing rod kit unused / 곡괭이, 낚싯대. 금 곡괭이·금 낚싯대 키트는 미사용 상태 |
| Pasture / 목장 | Chicken and sheep bought at the shop, with eggs laid and wool grown, ready to collect / 상점에서 산 닭과 양. 알을 낳고 털이 자라 바로 수확 가능 |
| Pets / 반려동물 | One dog and one cat, adopted with a voucher and a name from the naming page; both start sick and need medicine / 입양권과 이름 목록의 이름으로 입양한 개 1마리, 고양이 1마리. 둘 다 반드시 아픈 상태로 시작하며 약이 필요함 |
| Flowers / 화초 | One seed each of morning glory, sunflower and orchid; the pot is empty / 나팔꽃·해바라기·난초 씨앗 각 1개. 화분은 비어 있음 |
| Prize-draw goods / 룰렛 물품 | Special feed and plant nutrient (1 each), pet medicine 2, animal feed 10 / 특별 사료·식물 영양제 각 1개, 반려동물 약 2개, 동물 사료 10개 |
| Rowan / Rowan | All tutorial requests done except the last one (wool). Hand over one wool and the daily requests start. / 마지막(양털)을 뺀 모든 튜토리얼 요청 완료. 양털 하나를 건네면 일일 요청이 시작된다. |

## Changing it / 수정

Do not edit `cheat_save.json` by hand. Change `build_engine()` in `engine/tools/demo_save.py`, then run:
`cheat_save.json`을 직접 고치지 않는다. `engine/tools/demo_save.py`의 `build_engine()`을 고친 뒤 다음을 실행한다.
```
python engine/tools/demo_save.py build
```
`engine/tests/python/saves/test_demo_save.py` checks that the file loads, has these contents, and matches what `build` writes. Rebuild it after a save-format change.
`engine/tests/python/saves/test_demo_save.py`가 파일이 불러와지는지, 위 내용을 갖췄는지, `build` 결과와 같은지 확인한다. 저장 형식이 바뀌면 다시 생성한다.
