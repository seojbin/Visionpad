# Mining

Daily rocks at the mine, pickaxe wear and breakage, mineral loot (with mineral-discovery research and food effects), and mineral prices.

| Item | Value |
|---|---|
| Code | `feature.py` (`Mining`) |
| Pages | `mine` (single press per hold; target-sound guidance; arrival and location texts) |
| Actions | `mine_hit:<rock_id>` (after the night guard) |
| Object types | `mine_rock` (renderer, exact rectangle hit test) |
| Owned engine attributes (save format) | `mine_rocks`, `_pickaxe_hits` |
| Shared attributes written | `resources` minerals (via `add_resource`), `resources["pickaxe"]` (set to 0/1), `resources["coin"]` (via `add_resource`), `hover_object_id`; spends time with `consume_time("mine")` |
| Shared attributes read | `config`, `day`, `current_page`, `paused`, `day_ended`, `research_levels["mineral_luck"]`, `MINERAL_LABELS` |
| Items | `stone`, `copper`, `iron`, `diamond` (MINERAL), `pickaxe` (TOOL), all in `resources`; registered with `reg.item` (`engine/items`) |
| Events | `reset` (`Reset.MINING`, before fishing's random draws), `start_of_day` (`StartOfDay.MINING`, after fishing); emits `activity` ("mining", "tool_broken") |
| Slots contributed | none |
| Shop | `pickaxe` (buy; "Pickaxe owned. Limit one." when owned) and `mineral` (buy and sell), market priced. Rows in `shop.buy_items` (`ShopBuyItems.MINING`) and `shop.sell_items` (`ShopSellItems.MINING`). |
| Spectator key | `rocks` |
| Engine API provided | `get_mineral_price(mineral, buying=False)` (fishing fish prices), `hit_mine_rock(rock_id)` (tests) |
| Engine API used | `market_price` (village), `boost_rare_weights`, `loot_amount` (seafood), `get_fertilizer_price` (farming, for the pickaxe price), `buff_multiplier_for` (cooking, core), `item_destroyed_event` (core) |
| Config | `engine/config/game.json` → `mine.*`, `research.mineral_luck.*`, `time.action_costs.mine` |
| Client (web) | `game/mining/client.js` (mine task text); sounds `game/mining/audio/pickaxe.mp3`, `break.mp3` (`shine`, `destroy` are shared in `engine/web/audio/`). Sounds registered with `reg.sound` in `feature.py`: `pickaxe`, `break`; the server puts them on the game page (`engine/server/features.py`). `client.js` is added to the game page automatically, load position `order.ClientScripts.MINING`. |
| Tests | `engine/tests/python/audio/test_gameplay_audio.py` (rock guidance, tool break) The scene is audited by `engine/tests/python/display/test_tactile_rules.py` (gaps, outlines, symbols per page). The mine is exempt from the fill rule: rocks keep their filled shape with damage patterns (owner decision). |
| Note | `draw_item` was unused before the split (follow-up F14); kept for parity. |

## Rowan and shelter update

`loot_amount(..., activity="mining")` scopes Rowan's fish-soup double yield to mining and fishing.
