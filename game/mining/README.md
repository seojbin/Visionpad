# Mining

Daily rocks at the mine, pickaxe wear and breakage, mineral loot (with mineral-discovery research and food effects), and mineral prices.

| Item | Value |
|---|---|
| Code | `feature.py` (`Mining`) |
| Pages | `mine` (single press per hold; target-sound guidance; arrival and location texts; scene hook draws the exit arrow and its road) |
| Actions | `mine_hit:<rock_id>` (after the night guard) |
| Object types | `mine_rock` (renderer, exact rectangle hit test); `mine_hitbox` (`mine_exit`, invisible hitbox over the exit arrow, `travel:town`); keyboard arrows `mine_exit_left`/`mine_exit_right` (`arrow`, `travel:town`) |
| Owned engine attributes (save format) | `mine_rocks`, `_pickaxe_hits` |
| Shared attributes written | `resources` minerals (via `add_resource`), `resources["pickaxe"]` (set to 0/1), `resources["coin"]` (via `add_resource`), `hover_object_id`; spends time with `consume_time("mine")` |
| Shared attributes read | `config`, `day`, `current_page`, `paused`, `day_ended`, `research_levels["mineral_luck"]`, `MINERAL_LABELS` |
| Items | `stone`, `copper`, `iron`, `diamond` (MINERAL), `pickaxe` (TOOL), all in `resources`; registered with `reg.item` (`engine/items`) |
| Saves | No own defaults. A migration drops a saved rock that overlaps the road's lane (`EXIT_ZONE`), so an older save never shows a rock over the road or the arrow; the next morning places rocks clear of it. |
| Events | `reset` (`Reset.MINING`, before fishing's random draws), `start_of_day` (`StartOfDay.MINING`, after fishing); emits `activity` ("mining", "tool_broken") |
| Slots contributed | none |
| Shop | `pickaxe` (buy; "Pickaxe owned. Limit one." when owned) and `mineral` (buy and sell), market priced. Rows in `shop.buy_items` (`ShopBuyItems.MINING`) and `shop.sell_items` (`ShopSellItems.MINING`). |
| Spectator key | `rocks` |
| Engine API provided | `get_mineral_price(mineral, buying=False)` (fishing fish prices), `hit_mine_rock(rock_id)` (tests) |
| Engine API used | `market_price` (village), `boost_rare_weights`, `loot_amount` (seafood), `get_fertilizer_price` (farming, for the pickaxe price), `buff_multiplier_for` (cooking, core), `item_destroyed_event` (core) |
| Config | `engine/config/game.json` → `mine.*`, `research.mineral_luck.*`, `time.action_costs.mine` |
| Client (web) | `game/mining/client.js` (mine task text); sounds `game/mining/audio/pickaxe.mp3`, `break.mp3` (`shine`, `destroy` are shared in `engine/web/audio/`). Sounds registered with `reg.sound` in `feature.py`: `pickaxe`, `break`; the server puts them on the game page (`engine/server/features.py`). `client.js` is added to the game page automatically, load position `order.ClientScripts.MINING`. |
| Tests | `engine/tests/python/audio/test_gameplay_audio.py` (rock guidance, tool break); `game/mining/tests/test_exit.py` (exit arrow, its action, rocks clear of the road's lane over 500 seeds, save migration). The scene is audited by `engine/tests/python/display/test_tactile_rules.py` (gaps, outlines, symbols per page). The mine is exempt from the fill rule: rocks keep their filled shape with damage patterns (owner decision). |
| Note | `draw_item` was unused before the split (follow-up F14); kept for parity. |

## Rowan and shelter update

`loot_amount(..., activity="mining")` scopes Rowan's fish-soup double yield to mining and fishing.

## Exit arrow

Connected roads (user test 3, `map` group): the mine's exit is on the bottom edge, at the end of the road that comes up from the village (the village's north-south road, centre column 18). A solid down arrow (`('11111','01110','00100')` at (18, 38): x 16-20, rows 37-39), and above it the road, two raised lines at x 17 and 19 on rows 27-34, two lowered rows above the arrow. The `mine_exit` hitbox (centre (18, 38), hit area 7x5: x 15-21, rows 36-39) says "Village" on hover (navigation hover sound; long text "Village. Go south.") and travels to the village (`travel:town`, the same action as the keyboard Left/Right exits). Rocks never cover `EXIT_ZONE` = x 14-22, rows 24-39 (the road and the arrow plus at least two lowered pins): grid cells that overlap it are dropped after the shuffle, so the random draws are unchanged and the day still has 7 rocks.
