# Home

The home page: bed, research chest and kitchen icons, the drawn home scene with its hitboxes, and the roads to the farm and the village.

| Item | Value |
|---|---|
| Code | `feature.py` (`Home`) |
| Pages | `home` (icon grid, scene drawing, location text) |
| Actions | none of its own; objects carry `rest` (core time/sleep), `open_research` (research), `open_recipes` (cooking), `flower:open` (flowers), `travel:*` (core) |
| Object types | `bed`, `chest`, `stove` (icons, hover sounds, home/town grid order 0–2), `home_hitbox` (scene targets; hover speech is the label) |
| Owned engine attributes | none |
| Shared attributes read | `config` (`home.objects`, `recipes`), `day_ended`, `dotpad` |
| Slots declared | `home.objects`, `home.scene_objects`, `home.scene` (order tables `order.HomeObjects`, `HomeSceneObjects`, `HomeScene`); flowers contributes |
| Engine API used | `can_craft_recipe` (cooking) for "Kitchen. Available recipes: N."; `draw_icon_pattern`, `draw_solid_pattern`, `draw_room` (core: the divider and the doorway arrows), `DOOR_ARROW_Y` (13), `engine.display.icons.SCENE_BOTTOM` |
| Config | `engine/config/game.json` → `home.objects`; page name `pages.home` |
| Events | none |
| Client (web) | `game/home/client.js` (home task text). `client.js` is added to the game page automatically, load position `order.ClientScripts.HOME`. |
| Scene layout | The scene fills rows 0–23 above the divider; the menu icons (bed, research, kitchen, care) are in the bottom row. The arrangement is the one from before the menu moved to the bottom, moved up 14 rows: furniture along the top (rows 1–9; bed x 9–17, research chest 25–35, kitchen stove 41–51), the doorway arrows below it (x 0–2 / 57–59, rows 11–15) joined by the road (two raised lines on rows 12 and 14, x 5–54: the east-west road that carries on into the Farm and the Village), and the flower pot (x 9–15, rows up to 23, flowers) and the pet (x 38–46, rows 17–22, two lowered rows below the road, pets) at the bottom. A grown houseplant reaches the road's rows: the road's lines then stop two lowered pins either side of it (`road_gaps`, any `home.scene_objects` drawing within two pins of the road), and a piece shorter than four pins is left out. The furniture is engraved (음각, owner decision after user test 1): a raised block with lowered lines cut in, hitboxes marked `filled_by_design`. At night only the bed is shown. |
| Tests | No dedicated tests. Covered through `engine/tests/python/audio/test_audio_flow.py` and `engine/tests/python/saves/test_save_compat.py`. The scene is audited by `engine/tests/python/display/test_tactile_rules.py` (gaps, outlines, symbols per page). |
