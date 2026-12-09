# Inventory

The F2 item pages, built from the item registry (`engine/items`): four tabs on the grid's top row, eight items per page below them (tabs follow the `CATEGORY_STYLE` page groups). Food and usable items can be used from here.

| Item | Value |
|---|---|
| Code | `feature.py` (`Inventory`) |
| Pages | `inventory` (F2 menu, spoken "Inventory. N gold."; icons on the shared grid; Left/Right turn pages) |
| Actions | `inventory_page:-1`, `inventory_page:1`, `inventory_tab:<1-4>` (after the night guard). Food entries carry `use_food:<recipe>` (cooking) |
| Owned engine attributes (save format) | `inventory_page`, `inventory_page_count` |
| Shared attributes written | `current_page` (via `set_page` in `open`), `seed_select_plot_id` (in `open`) |
| Shared attributes read | every item's store through `engine.registry.items` (`resources`, `flower_seeds`, `flower_seed_stock`, `pasture_goods`, `roulette_goods`), `paused`, `day_ended`, `inventory_items_per_page` |
| Read by other code | `lower_panel_state` (page bar), `perform_action` (step sound on page change) |
| Slots | none (the `inventory.items` slot is retired; features register items with `reg.item`) |
| Items | `coin` (GOLD, `resources["coin"]`), `wood` (PRODUCT, `resources["wood"]`); registered with `reg.item` (`engine/items`) |
| Events | `reset` (`Reset.INVENTORY`) |
| State key | `inventory` in `/api/state` |
| Engine methods kept for callers | `engine.open_inventory()` (tests, `engine/tools/prepare_demo.py`), `engine.get_inventory_objects()` |
| Config | `engine/config/game.json` → `interaction.inventory.items_per_page` (`hide_zero_items` is no longer read: empty items are always hidden, as they were); page name `pages.inventory` |
| Engine API used | none from other features (entries come from `engine.registry.items`); core `_perform_action` (Left/Right paging), `leave_activities`, `set_page` |
| Client (web) | `game/inventory/client.js` (tab and page task text); the visual display (`engine/web/spectator/viewer.js`) shows the tabs as a top row of tab cards, the selected one open, and the tab and page in its subtitle. `client.js` is added to the game page automatically, load position `order.ClientScripts.INVENTORY`. |
| Tests | `game/inventory/tests/test_navigation.py` covers paging and returning at both edges; `game/inventory/tests/test_tabs.py` the tabs (selection, empty tabs, drawing, paging across tabs). `engine/tests/python/audio/test_team_audio.py` uses `open_inventory`. `engine/tests/python/items/test_item_map.py` (page order, hidden items, the 55 items), `engine/tests/python/items/test_item_icons.py` (item icons). |

## Gameplay

Tabs, left to right (user test 2; the icon lab's tab design): (1) food, gold always first; (2) seeds and crops; (3) fish and minerals; (4) tools: usable items (vouchers, gold tool kits), special supplies (fertilizer, animal feed, special feed, plant nutrient, pet medicine), tools and products (wood, egg, wool). The tabs take the grid's top row (13x11 boxes with the tab symbol: pot, seed, mineral, tool); the selected tab's bottom line is open onto the items, the others are closed boxes, two lowered pins apart. The two rows below hold up to eight items; a tab with more continues on its next page; nothing is dropped. Pages are numbered across all tabs (the page bar under the pad shows the page out of all pages). Selecting a tab opens its first page and says "<tab>. Page 1 of N." (or just the tab name); a page turn into another tab names that tab. Empty items are hidden and a tab with nothing to show has no page: its tab says "empty" and selecting it says "<tab>. No items." Left and right turn pages when a page exists in that direction. Left at the first page and Right at the last page return to the current region; with one page, both arrows return. F2 also closes the inventory and F1 switches to the map.
