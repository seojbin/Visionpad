# Inventory

The F2 item pages, built from the item registry (`engine/items`): four tabs on the grid's top row, the items below them in the chosen grid layout: eight per page in `2x4` (default) or six in `2x3` (see [Grid layouts](#grid-layouts); tabs follow the `CATEGORY_STYLE` page groups). Food and usable items can be used from here.

| Item | Value |
|---|---|
| Code | `feature.py` (`Inventory`) |
| Pages | `inventory` (F2 menu, spoken "Inventory. N gold."; icons on the shared grid; Left/Right turn pages) |
| Actions | `inventory_page:-1`, `inventory_page:1`, `inventory_tab:<1-4>` (after the night guard). Food entries carry `use_food:<recipe>` (cooking) |
| Owned engine attributes (save format) | `inventory_page`, `inventory_page_count` |
| Shared attributes written | `current_page` (via `set_page` in `open`), `seed_select_plot_id` (in `open`) |
| Shared attributes read | every item's store through `engine.registry.items` (`resources`, `flower_seeds`, `flower_seed_stock`, `pasture_goods`, `roulette_goods`), `paused`, `day_ended`, `inventory_items_per_page`, `inventory_symbol_set`, `inventory_grid` (set by the engine from the config; not saved) |
| Read by other code | `lower_panel_state` (page bar), `perform_action` (step sound on page change) |
| Slots | none (the `inventory.items` slot is retired; features register items with `reg.item`) |
| Items | `coin` (GOLD, `resources["coin"]`), `wood` (PRODUCT, `resources["wood"]`); registered with `reg.item` (`engine/items`) |
| Events | `reset` (`Reset.INVENTORY`) |
| State key | `inventory` in `/api/state` |
| Engine methods kept for callers | `engine.open_inventory()` (tests, `engine/tools/prepare_demo.py`), `engine.get_inventory_objects()` |
| Config | `engine/config/game.json` → `interaction.inventory.items_per_page` (`hide_zero_items` is no longer read: empty items are always hidden, as they were), `interaction.inventory.symbol_set` (`big`, `narrow` or `small`, default `big`; see [Symbol sets](#symbol-sets); any other value stops the game at load), `interaction.inventory.grid` (`2x4` or `2x3`, default `2x4`; see [Grid layouts](#grid-layouts); any other value stops the game at load); page name `pages.inventory` |
| Engine API used | none from other features (entries come from `engine.registry.items`); core `_perform_action` (Left/Right paging), `leave_activities`, `set_page`; `engine/display/icons.py` `symbol_rows` (the entries' drawings, through `reg.icon("resource", pattern=...)`) |
| Client (web) | `game/inventory/client.js` (tab and page task text); the visual display (`engine/web/spectator/viewer.js`) shows the tabs as a top row of tab cards, the selected one open, and the tab and page in its subtitle. `client.js` is added to the game page automatically, load position `order.ClientScripts.INVENTORY`. |
| Tests | `game/inventory/tests/test_navigation.py` covers paging and returning at both edges; `game/inventory/tests/test_tabs.py` the tabs (selection, empty tabs, drawing, paging across tabs, page size and positions), in both grid layouts; `game/inventory/tests/test_grids.py` the grid setting (default, unknown names refused, not saved, only inventory pins change). `engine/tests/python/audio/test_team_audio.py` uses `open_inventory`. `engine/tests/python/items/test_item_map.py` (page order and page positions in both grids, hidden items, the 55 items), `engine/tests/python/items/test_item_icons.py` (item icons), `engine/tests/python/items/test_symbol_sets.py` (symbol sets: fallback, only inventory pins change, unknown names refused, narrow drawings against user test 3), `engine/tests/python/display/test_tactile_rules.py` (every inventory page with every item owned, in every grid and symbol set). |

## Gameplay

Tabs, left to right (user test 2; the icon lab's tab design): (1) food, gold always first; (2) seeds and crops; (3) fish and minerals; (4) tools: usable items (vouchers, gold tool kits), special supplies (fertilizer, animal feed, special feed, plant nutrient, pet medicine), tools and products (wood, egg, wool). The tabs take the grid's top row (13x11 boxes with the tab symbol: pot, seed, mineral, tool); the selected tab's bottom line is open onto the items, the others are closed boxes, two lowered pins apart. The rows below hold up to eight items (`2x4`) or six (`2x3`); a tab with more continues on its next page; nothing is dropped. Pages are numbered across all tabs (the page bar under the pad shows the page out of all pages). Selecting a tab opens its first page and says "<tab>. Page 1 of N." (or just the tab name); a page turn into another tab names that tab. Empty items are hidden and a tab with nothing to show has no page: its tab says "empty" and selecting it says "<tab>. No items." Left and right turn pages when a page exists in that direction. Left at the first page and Right at the last page return to the current region; with one page, both arrows return. F2 also closes the inventory and F1 switches to the map.

## Grid layouts

`interaction.inventory.grid` picks where a page's items go. The layouts are `GRIDS` in `feature.py` (`Grid`: frame centres, frame and hit box size, columns, items per page); the tabs, the page arrows and the symbols are the same in both, and every symbol set works in both. The page size is the smaller of the layout's items per page and `interaction.inventory.items_per_page`. The setting is read at load into `inventory_grid` and not saved, so the save format is unchanged.

| Grid | Items |
|---|---|
| `2x4` (default) | eight per page, two rows of four in the shared 13x11 grid's second and third rows; every page is pin for pin what it was before the setting existed |
| `2x3` | six per page, two rows of three in their own 19x13 frames (columns x 0–18, 20–38, 40–58; rows y 13–25, 27–39), one lowered pin between frames and under the tabs; off the shared grid (`skip_grid`), each entry carries `grid_row`/`grid_column`/`grid_slot` for the companion window's card grid. User test 3 version `inventory/grid-2x3` (commit `402d430`, tag `usertest3-inventory-grid-2x3`) |

To check a layout: `python engine/tools/tactile_audit.py --grid 2x3 --only inventory` (combine with `--symbol-set`).

## Symbol sets

`interaction.inventory.symbol_set` picks which drawings of the symbols the item entries use; `CATEGORY_STYLE` still picks which symbol each category gets, and the frames stay as they are. The sets are `SymbolSet` in `engine/items` and `SYMBOL_SETS` in `engine/display/icons.py`; a set holds only the drawings it changes and takes the others from `big`.

| Set | Drawings |
|---|---|
| `big` (default) | the game's symbols (`SYMBOLS`, at most 9x7) |
| `narrow` | user test 2's narrow-frame drawings: crop, mineral, pot and bag redrawn 7x7, fish and bed as in `small`; symbols already at most 7 wide stay as in `big` |
| `small` | the first drawings, from before the frames grew (commit `d1cb834`, at most 7x5) |

Scope: the item entries (objects of type `resource` whose id starts with `inventory_`) while the inventory page is open, and the tab symbols above them (pot, seed, mineral, tool), so a tab and its items show the same drawing. The tab boxes stay as they are. The flower seed choice (also `resource` objects), the shop and every other page always use `big`; with `big`, every page is pin for pin what it was before the setting existed. To check a set: `python engine/tools/tactile_audit.py --symbol-set small --only inventory` (add `--png DIR` for pictures).
