# Village

Rowan's sequential tutorials (soup → farming → cooking → mining → chicken → fishing → sheep → daily requests), emergency crop seeds, the town square, and the weekly market that changes prices by weekday.

| Item | Value |
|---|---|
| Code | `feature.py` (`Village`), `quests.py` (`RowanQuests`) |
| Pages | `town` (full-screen scene drawing, no icon grid, first-arrival greeting); `rowan_submit` (choose the requested product); `shop_calendar`, `rowan_dialogue` (unreachable since before the split, kept with their save migrations) |
| Actions (before the night guard) | `talk_rowan`, `repeat_rowan`, `rowan_submit:<seed>`, `open_calendar`, `calendar_day:<n>` |
| Object types | `calendar_day`, `calendar_button` (icons); `town_hitbox` scene targets (the only selectable objects on the town page); `rowan`, `nav_up`, `nav_down` icon types stay registered but the town page no longer shows them |
| Owned engine attributes (save format) | `rowan_stage`, `rowan_greeted`, `rowan_dialogue`, `rowan_submit_open`, `rowan_daily` |
| Shared attributes written | `pasture_goods` (submissions/feed rewards), `active_buff` (shared meal),  `resources` (`foods.rowan_soup`, `seeds`, `crops` via `add_resource`, `coin` via `add_resource`), `current_page` (via `set_page`), `hover_object_id` |
| Shared attributes read | `config`, `day`, `current_location`, `current_page`, `resources` |
| Events | `reset` (`Reset.VILLAGE`), `close_dialogue` (travel and opening the shop clear Rowan's line), `start_of_day` (replace daily requests) |
| State keys | `rowan_submission`, `calendar` |
| Saves | Defaults for quest attributes, including an empty daily request for old saves; migration moves saves made on `rowan_dialogue`/`rowan_submit`/`shop_calendar` to their replacement pages |
| Engine API provided | `market_price(price, kind, mode)` (used by shop, mining, fishing), `talk_rowan()`, `submit_rowan_crop(seed)`, `open_calendar()` |
| Engine API used | from NPC: `recent_reaction`, `npc_voice_profile`, `rowan_advice`, `next_rowan_advice`; core: `sale_price`, `purchase_price`, `start_food_effect`; fishing/mining: price methods; cooking feature: `food_sell_price` |
| Config | `engine/config/game.json` → `rowan.*`, `weekly_market.*`, `town.objects` (only `town_home`, the Left-key binding to home; never drawn), `seeds`; page name `pages.town` |
| Slots | none |
| Client (web) | `game/village/client.js` (town task text). `client.js` is added to the game page automatically, load position `order.ClientScripts.VILLAGE`. |
| Tests | `engine/tests/python/items/test_item_users.py` (catalog pinned, shop Tools counter); `game/village/tests/test_quests.py` (sequence, rewards, daily rollover, grades, soups, saves);  `game/village/tests/test_seed_help.py` (seed help, quest priority, speech channel, repeat prevention and save restore), `game/village/tests/test_connected_roads.py` (roads and exit arrows line up across Pasture, Farm, Home, Village, Mine and Fishing lake), `engine/tests/python/audio/test_team_audio.py`, `engine/tests/python/speech/test_speech.py` (5 of 8 known Rowan failures, follow-up F1) The scene is audited by `engine/tests/python/display/test_tactile_rules.py` (gaps, outlines, symbols per page). |
| Note | The home/town icon sort in `engine/display/icons.py` still names the `town` page. |

## Gameplay

If the player owns no plantable crop seeds, talking to Rowan first gives one carrot seed for free. He says he found it on the path and suggests planting and watering it. This takes priority at every tutorial stage, including after completion, without advancing the quest, consuming a pending activity reaction or spending time or gold. Talk again to continue the existing quest. Rowan's scene target announces that seeds are available; hovering or replaying dialogue never gives items.

Any positive stock of a configured crop seed prevents another gift. Flower seeds do not block help because they cannot restart crop farming. There is no gold requirement or daily limit: if crop seeds run out again, Rowan can help again. If carrot is removed from the crop configuration, the first configured crop is used instead. The gift uses the existing seed inventory, quest speech channel and companion dialogue; no new save fields, voice model or audio files are required.

Rowan stands beside the shop. Talking to him keeps the village page: the first talk gives one Rowan's soup (stew image and harvest effect, sells for 100, cannot be cooked); after you use or sell it he gives one seed of each crop (`rowan.seed_gift_each`); then the farming tutorial; bring any one crop and select it on the submission page (owned crops only) for 100 gold (`rowan.vegetable_reward_gold`). Gifts and rewards are given once; quest progress is saved, and older saves start the quest from the beginning. Either arrow cancels the submission page.

Game day 1 is Monday; the shop counter's Calendar button speaks the week's offers. They repeat every seven days (`weekly_market`, 20 %):

| Day | Offer |
|---|---|
| Monday | Ore purchases 20 % off |
| Tuesday | Cooked food sells for 20 % more |
| Wednesday | Fish sells for 20 % more |
| Thursday | Seeds 20 % off |
| Friday | Ore sells for 20 % more |
| Saturday | Fertilizer, pickaxes and fishing rods 20 % off |
| Sunday | Everything sells for 20 % more |

Prices are rounded down after the day's change; an active sale-boost food applies afterwards and rounds down again. Research costs and quest rewards are unaffected. The companion shows Rowan and his portrait from `game/npc/assets/rowan.png` and never sends game input.

## Town scene layout

Connected roads (user test 3, `map` group): the village map fills the whole pad, with no divider and no menu row; the shop, Rowan and the three exits are selected on the map itself. Roads are two raised lines with one lowered pin between them (three pins wide); every road line stops two lowered pins short of the arrows and the shop. The roads line up with the neighbouring scenes: the east-west road is the one through Pasture, Farm and Home (centre row 13, `Rendering.DOOR_ARROW_Y`), and the north-south road carries on into the Mine (whose exit is on its bottom edge) and the Fishing lake (exit on its top edge), centre column 18. Each exit arrow sits on the pad edge. The shop building is engraved (a solid block with lowered eaves, windows and door), and its hitbox carries `filled_by_design=True` for the tactile audit.

| Shape | Hitbox | Centre (x, y) | Box (pins) | Drawing |
|---|---|---|---|---|
| Shop | `town_scene_shop` | 41, 13 | 21 × 19 | engraved building, x 31-51, rows 4-22 |
| Rowan | `town_scene_rowan` | 10, 6 | 7 × 7 | shared person sign, rows 3-9 (carries `quest_available`) |
| Mine arrow | `town_road_mine` | 18, 1 | 5 × 3 | solid triangle on the top edge, at the road's north end |
| Fishing lake arrow | `town_road_fishing` | 18, 38 | 5 × 3 | solid triangle on the bottom edge, at the road's south end |
| Home arrow | `town_road_home` | 1, 13 | 3 × 5 | solid triangle on the left edge, at the road's west end |
| North-south road | none | x 17 and 19 | rows 5-34 | open at the crossroads (rows 12-14) |
| East-west road | none | y 12 and 14 | x 5-28 | open at the crossroads (x 17-19), ends two pins west of the shop |

## Later quests and daily requests

After the vegetable delivery, the next conversation starts cooking and grants one potato and one carrot. Deliver Vegetable fritters to share the meal and activate its normal time-saving effect. Subsequent requests are one stone (100 gold), one egg (10 animal feed), one low-tier fish—sardine, bass or mackerel (100 gold), and one wool (20 animal feed). A separate conversation starts each request. Items are selected on the existing submission page. Leaving the page never consumes an item. Stage changes prevent duplicate gifts and rewards; the old `done` stage now resumes at cooking.

After wool, one random request is available each game day. An unfinished request is replaced next morning; a completed request cannot be repeated that day. The saved request records its day, item and completion flag. Its payment is the item's base sale value times 1.5, rounded down, without market or food bonuses. No gold bonus consumes sale-effect uses.

Daily item and prize tiers: vegetables, low fish, stone and eggs are low; medium fish, copper, wool and vegetable dishes are medium; iron, high fish, fish dishes and egg dishes are high. Diamonds and Rowan's gift soups are excluded from normal request and item-prize pools. Each request is one item. Each normal prize is one random item from its tier.

Prize outcomes are none / low / medium / high / special soup / diamond. Weights are 50/25/15/7/2/1 for low requests, 30/25/21/17/5/2 for medium, and 20/25/21/20/10/4 for high. No-prize results add no prize dialogue. The soup outcome picks equally between Rowan's red soup (double sale prices for 3 successful sales), yellow soup (half purchase prices for 3 successful purchases), and fish soup (double mining/fishing loot for 10 ticks). Each special soup has a base sale price of 200 gold. These use existing stew/soup art, remain non-craftable, and replace the active food effect like other foods.

Configuration: `rowan.daily_quests.reward_multiplier`, `prize_weights`; `recipes.rowan_special_red`, `rowan_special_yellow`, `rowan_special_fish`. Tier grouping and tutorial dialogue live in `quests.py`. The request catalog is built from the item registry by category (crops, fish, minerals, animal products, food; `QUEST_CATEGORIES`); request tokens keep their saved `<kind>:<key>` form, and counts are read and changed through each item's `Store`. Pasture advice lives in `game/npc/feature.py`. No new voice model is required; Rowan uses the quest speech channel.

The existing `copper_*` and `sardine_*` save-stage names are retained. In-progress tutorials automatically use the stone and low-fish conditions; completed tutorials remain completed. Fish submission lists only owned eligible species and consumes exactly one selected fish. Spoken dialogue lists species rather than disclosing tiers. Daily requests still require their exact requested item.
