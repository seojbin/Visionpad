# Shop

The shop counter (sell, buy, calendar), paged buy and sell lists, weekly market prices, and payment.

| Item | Value |
|---|---|
| Code | `feature.py` (`Shop`) |
| Pages | `shop_choice` (counter scene, icon grid, location text, braille "shop" panel), `shop_buy`, `shop_sell` (twelve rows per page, page bar or braille "buy"/"sell" panel) The `shop_choice` scene fills rows 0-22 above the divider (`draw_room`, left doorway arrow) and the menu row; its furniture is engraved (see "Shop scene layout"). The Prize draw icon is a 7 × 5 starburst that leaves one lowered pin inside its frame. Icon objects use the 13 × 11 grid slots (`engine.icon_layout.grid.slot`). |
| Actions (after the night guard) | `open_shop`, `return_shop_choice`, `shop_mode:<buy|sell>`, `shop_page:<±1>`, `buy:<kind>:<item>`, `sell:<kind>:<item>` |
| Object types | `shop_npc`, `shop_choice`, `shop_item` (icons, hover sounds), `shop_hitbox` (scene targets) |
| Owned engine attributes (save format) | `shop_page` (`shop_page_count` is a derived cache set in the engine `__init__`, not saved) |
| Shared attributes written | `resources["coin"]` (via `add_resource`), `current_page` (via `set_page`), `current_location` (opening the shop moves you to town); nothing else |
| Slots declared | `shop.buy_items` (`order.ShopBuyItems`), `shop.sell_items` (`order.ShopSellItems`) |
| Events | `reset` (`Reset.SHOP`); runs `close_dialogue` when opened |
| Engine API provided | `open_shop()`, `buy_shop_item(kind, item)`, `sell_shop_item(kind, item)` (tests, tools) |
| Engine API used | `market_price` (village); `consume_sale` (core effects) |
| Config | `engine/config/game.json` → `seeds.*.seed_price/crop_price`, `fertilizer.*`, `shop.fertilizer_price`, `recipes.*.sell_price`; page names `pages.shop_*` |
| Client (web) | `game/shop/client.js` (counter task text). `client.js` is added to the game page automatically, load position `order.ClientScripts.SHOP`. |
| Tests | `engine/tests/python/audio/test_sound_events.py` (coin sounds, rejections), `engine/tests/python/audio/test_team_audio.py` The scene is audited by `engine/tests/python/display/test_tactile_rules.py` (gaps, outlines, symbols per page). |
| Notes | The calendar button on the counter carries the village's `open_calendar` action. Core layout still positions arrows whose action starts with `shop_page:` and the keypad prefers paging arrows (`shop_page:`, `inventory_page:`). |

## Purchase categories

The counter order is Sell → General goods → Tools → Calendar. `shop_buy` lists general goods, including chicken and sheep feed. `shop_tools` lists pickaxes, fishing rods, chickens, sheep and flower seeds: kinds whose `reg.shop_item(category=)` is `Category.TOOL`, plus kinds registered with `tools_counter=True` (animals, flower seeds). Item rows are drawn in their category's style (`engine/items` `CATEGORY_STYLE`); the prize draw and animals keep their own patterns. Both purchase pages keep the tactile buy panel and item category frames; both return to the shop choice screen. Prices and ownership counts use the same shared shop renderer. The demo speech preparation flow now buys tools from `shop_mode:tools`.

The shop graphic has three separate counter hit regions: Sell, General goods and Tools. Each hover label and click destination matches the corresponding choice in the menu row below. Animal cards use the registered pasture animal icon.

## Shop scene layout

User test 2: no enclosing walls or floor, the menu row at the bottom, furniture engraved (a solid block with lowered details, easier to find and select than an outline), and at least two lowered pins between shapes. Engraved hitboxes carry `filled_by_design=True` so the tactile audit (`engine/display/tactile.py`) exempts them from the outline rules.

| Shape | Hitbox | Centre (x, y) | Box (pins) | Drawing |
|---|---|---|---|---|
| Doorway arrow | `shop_scene_exit` | 1, 11 | 3 × 5 | solid triangle (`draw_room`) |
| Calendar | `shop_scene_calendar` | 16, 7 | 9 × 8 | engraved: rings on top, 4 × 3 lowered day pins |
| Shopkeeper | `shop_scene_keeper` | 32, 7 | 7 × 7 | shared person sign |
| Prize wheel | `shop_scene_roulette` | 48, 6 | 9 × 9 | engraved disc with lowered spokes |
| Sell counter | `shop_scene_sell` | 16, 18 | 13 × 9 | engraved coin |
| General goods counter | `shop_scene_buy` | 32, 18 | 13 × 9 | engraved bag |
| Tools counter | `shop_scene_tools` | 48, 18 | 13 × 9 | engraved tool |

## Rowan and shelter update

Successful purchases consume one yellow-soup use; failed purchases do not. Prices displayed and charged use the same purchase multiplier, after weekly discounts. Fixed-price flower seeds keep their weekday exemption but receive the soup discount.
