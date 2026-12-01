# Shop

The shop counter (sell, buy, calendar), paged buy and sell lists, weekly market prices, and payment.

| Item | Value |
|---|---|
| Code | `feature.py` (`Shop`) |
| Pages | `shop_choice` (counter scene, icon grid, location text, braille "shop" panel), `shop_buy`, `shop_sell` (twelve rows per page, page bar or braille "buy"/"sell" panel) The scene's three counters are 12 pins wide (one lowered pin around each symbol, including the 7-pin bag); the Prize draw icon is a 7 × 5 starburst that leaves one lowered pin inside its frame. |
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

The lower shop graphic has three separate counter hit regions: Sell, General goods and Tools. Each hover label and click destination matches the corresponding upper choice. Animal cards use the registered pasture animal icon.

## Rowan and shelter update

Successful purchases consume one yellow-soup use; failed purchases do not. Prices displayed and charged use the same purchase multiplier, after weekly discounts. Fixed-price flower seeds keep their weekday exemption but receive the soup discount.
