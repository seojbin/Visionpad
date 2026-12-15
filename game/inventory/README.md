# Inventory

The F2 item pages, built from the item registry (`engine/items`): four browser-style tabs in a strip across the top of the pad, the items below them in the chosen grid layout: eight per page in `2x4` (default) or six in `2x3` (see [Grid layouts](#grid-layouts); tabs follow the `CATEGORY_STYLE` page groups). Food and usable items can be used from here.

| Item | Value |
|---|---|
| Code | `feature.py` (`Inventory`) |
| Pages | `inventory` (F2 menu, spoken "Inventory. N gold."; icons on the shared grid; Left/Right turn pages) |
| Actions | `inventory_page:-1`, `inventory_page:1`, `inventory_tab:<1-4>` (after the night guard). Food entries carry `use_food:<recipe>` (cooking) |
| Owned engine attributes (save format) | `inventory_page`, `inventory_page_count` |
| Shared attributes written | `current_page` (via `set_page` in `open`), `seed_select_plot_id` (in `open`) |
| Shared attributes read | every item's store through `engine.registry.items` (`resources`, `flower_seeds`, `flower_seed_stock`, `pasture_goods`, `roulette_goods`), `paused`, `day_ended`, `inventory_items_per_page`, `inventory_symbol_set`, `inventory_grid`, `inventory_frame_style` (set by the engine from the config; not saved) |
| Read by other code | `lower_panel_state` (page bar), `perform_action` (step sound on page change) |
| Slots | none (the `inventory.items` slot is retired; features register items with `reg.item`) |
| Items | `coin` (GOLD, `resources["coin"]`), `wood` (PRODUCT, `resources["wood"]`); registered with `reg.item` (`engine/items`) |
| Events | `reset` (`Reset.INVENTORY`) |
| State key | `inventory` in `/api/state` |
| Engine methods kept for callers | `engine.open_inventory()` (tests, `engine/tools/prepare_demo.py`), `engine.get_inventory_objects()` |
| Config | `engine/config/game.json` → `interaction.inventory.items_per_page` (`hide_zero_items` is no longer read: empty items are always hidden, as they were), `interaction.inventory.symbol_set` (`big`, `narrow` or `small`, default `big`; see [Symbol sets](#symbol-sets); any other value stops the game at load), `interaction.inventory.grid` (`2x4` or `2x3`, default `2x4`; see [Grid layouts](#grid-layouts); any other value stops the game at load), `interaction.inventory.frame_style` (`single`, `double_side`, `double_side_out`, `none`, `lattice`, `cross` or `cross_mid`, default `lattice`, chosen after user test 3; see [Frame styles](#frame-styles); any other value, and `double_side` with `big` symbols in `2x4`, stops the game at load); page name `pages.inventory` |
| Engine API used | none from other features (entries come from `engine.registry.items`); core `_perform_action` (Left/Right paging), `leave_activities`, `set_page`; `engine/display/icons.py` `symbol_rows` (the entries' drawings, through `reg.icon("resource", pattern=...)`), `FRAME_STYLES` and `ItemArea` (the entries' frames through `reg.icon("resource", frame=...)`, the lines between cells through the page's `overlay`) |
| Client (web) | `game/inventory/client.js` (tab and page task text); the visual display (`engine/web/spectator/viewer.js`) shows the tabs as a top row of tab cards, the selected one open, and the tab and page in its subtitle. `client.js` is added to the game page automatically, load position `order.ClientScripts.INVENTORY`. |
| Tests | `game/inventory/tests/test_navigation.py` covers paging and returning to the region at the outer inventory edges; `game/inventory/tests/test_tabs.py` the tabs (selection, empty tabs, drawing, paging across tabs with tab-local page counts, page size and positions), in both grid layouts; `game/inventory/tests/test_grids.py` the grid setting (default, unknown names refused, not saved, only inventory pins change). `engine/tests/python/audio/test_team_audio.py` uses `open_inventory`. `engine/tests/python/items/test_item_map.py` (page order and page positions in both grids, hidden items, the 55 items), `engine/tests/python/items/test_item_icons.py` (item icons), `engine/tests/python/items/test_symbol_sets.py` (symbol sets: fallback, only inventory pins change, unknown names refused, narrow drawings against user test 3), `game/inventory/tests/test_frame_styles.py` (frame styles: default, unknown names and the refused combination, only item-area pins change, inner boxes, lines and crosses between cells, the `double_side_out` exemption, `double_side` against user test 3), `engine/tests/python/display/test_tactile_rules.py` (every inventory page with every item owned, in every grid, symbol set and frame style). |

## Gameplay

Tabs, left to right (user test 2; the icon lab's tab design): (1) food, gold always first; (2) seeds and crops; (3) fish and minerals; (4) tools: usable items (vouchers, gold tool kits), special supplies (fertilizer, animal feed, special feed, plant nutrient, pet medicine), tools and products (wood, egg, wool). The tabs are browser-style, in a strip across the top of the pad (rows 0–8): the tab symbols (pot, seed, mineral, tool) centred at x 7, 22, 37, 52, y 3 (rows 0–6), and one line across the whole pad on row 8, open under the selected tab. The selected tab draws its two sides (x = centre ± 6, rows 0–8, no top line) and the line; the other tabs are their symbols alone, above the line. Each tab object is 13x7 with a 13x9 hit box, off the shared grid (`skip_grid`), with `grid_row` 0 and its column for the companion window. The rows below hold up to eight items (`2x4`) or six (`2x3`); a tab with more continues on its next page; nothing is dropped. Saved page numbers remain global for compatibility, but Left/Right continues across tabs as before; the lower page bar counts only pages within the selected tab (including a full 1/1 bar for a single-page tab). Moving into another tab, by arrow or click, speaks just one word: Food, Seeds, Materials or Tools. The outer inventory edges still return to the current region. Selecting another tab opens its first page and speaks its short name; hovering a selected or unselected tab also announces its page count. Empty tabs announce "No items" and keep the current selection. F2 also closes the inventory and F1 switches to the map.

## Grid layouts

`interaction.inventory.grid` picks where a page's items go. The layouts are `GRIDS` in `feature.py` (`Grid`: frame centres, frame and hit box size, columns, items per page); the tabs, the page arrows and the symbols are the same in both, and every symbol set works in both. The page size is the smaller of the layout's items per page and `interaction.inventory.items_per_page`. The setting is read at load into `inventory_grid` and not saved, so the save format is unchanged.

| Grid | Items |
|---|---|
| `2x4` (default) | eight per page, two rows of four in their own 13x13 frames (columns x 1–13, 16–28, 31–43, 46–58; rows y 11–23, 26–38; double-framed items the same size), two lowered rows under the tab line; off the shared grid (`skip_grid`), each entry carries `grid_row`/`grid_column`/`grid_slot` for the companion window's card grid |
| `2x3` | six per page, two rows of three in their own 19x13 frames (columns x 0–18, 20–38, 40–58; rows y 13–25, 27–39), one lowered pin between frames and four lowered rows under the tab line; off the shared grid (`skip_grid`), each entry carries `grid_row`/`grid_column`/`grid_slot` for the companion window's card grid. User test 3 version `inventory/grid-2x3` (commit `402d430`, tag `usertest3-inventory-grid-2x3`) |

To check a layout: `python engine/tools/tactile_audit.py --grid 2x3 --only inventory` (combine with `--symbol-set`).

## Symbol sets

`interaction.inventory.symbol_set` picks which drawings of the symbols the item entries use; `CATEGORY_STYLE` still picks which symbol each category gets, and the frames stay as they are. The sets are `SymbolSet` in `engine/items` and `SYMBOL_SETS` in `engine/display/icons.py`; a set holds only the drawings it changes and takes the others from `big`.

| Set | Drawings |
|---|---|
| `big` (default) | the game's symbols (`SYMBOLS`, at most 9x7) |
| `narrow` | user test 2's narrow-frame drawings: crop, mineral, pot and bag redrawn 7x7, fish and bed as in `small`; symbols already at most 7 wide stay as in `big` |
| `small` | the first drawings, from before the frames grew (commit `d1cb834`, at most 7x5) |

Scope: the item entries (objects of type `resource` whose id starts with `inventory_`) while the inventory page is open, and the tab symbols above them (pot, seed, mineral, tool), so a tab and its items show the same drawing. The tab strip's sides and line stay as they are. The flower seed choice (also `resource` objects), the shop and every other page always use `big`; with `big`, every page is pin for pin what it was before the setting existed. To check a set: `python engine/tools/tactile_audit.py --symbol-set small --only inventory` (add `--png DIR` for pictures).

## Frame styles

`interaction.inventory.frame_style` picks how the item area is framed. The styles are `FrameStyle` in `engine/items` and `FRAME_STYLES` in `engine/display/icons.py` (per style: the item's frame drawing, the drawing between cells, and the vertical side lines). Every style works in both grids and with every symbol set, except one combination (below). The gaps, line positions and cross points come from the grid's cells (`Grid.area()`, an `ItemArea`), not from per-grid numbers: `2x4` gaps x 14–15, 29–30, 44–45 and y 26–28; `2x3` gaps x 19, 39 and y 26. A line in a two-pin gap takes its left column.

| Style | Item area |
|---|---|
| `single` (default) | the frames as they were; every page is pin for pin what it was before the setting existed |
| `double_side` | both vertical sides drawn twice, growing inward (x0, x0+1, x1−1, x1); top and bottom stay one line. User test 2's narrow icon frame (`usertest/usertest2/data/test2.js`) |
| `double_side_out` | both vertical sides doubled outward (x0−1, x1+1): neighbouring frames join through the gap into one solid bar (2x4: four pins wide, 2x3: three). In `2x3` the frames start at x 0, so the outer edge of the first and last column is doubled inward (x0+1, x1−1) instead |
| `none` | no frames |
| `lattice` | no frames; one line in every gap between cells, a `#` over the item area with no outer border |
| `cross` | no frames; a + with arm 2 where four cells meet (2x4: three, 2x3: two) |
| `cross_mid` | like `cross`, with the longest arm (at most 5) that keeps one lowered pin from every symbol of any set, every inner box and the tab strip, and from the other crosses (`ItemArea.cross_arm`): 5 in both grids |

Rules for every style:

- Only the item area changes: item entries' frames and the lines between cells. The tab strip (the selected tab's sides and the line) is the same in every style; non-inventory pages and the flower seed choice never use a style.
- Double-framed items (food, usable items) keep their inner box. In `double_side` it moves one pin further in across (inset 3), so a lowered pin stays between it and the doubled side; in `double_side_out` it does the same in `2x3`, where the outer columns double inward, so inner boxes look alike on a page. In the frameless styles (`none`, `lattice`, `cross`, `cross_mid`) the inner box stands alone, where it always was.
- Non-usable items without a symbol (wood, egg, wool) show that same inner box in the frameless styles, so every slot has something to feel.
- Lattice lines and crosses are drawn over every cell of the grid, whether the page fills it or not, so the grid stays the same from page to page. They are drawn by the page's `overlay` hook, which, unlike a scene, leaves the icon grid in place.
- `double_side` with the `big` symbol set in `2x4` stops the game at load: the big crop and fish are 9 pins wide, and a 13-wide frame with inward doubled sides leaves 7 with a lowered pin on each side (user tests 2 and 3 paired this frame with the narrow drawings). The check is computed from the side lines and the item symbols (`check_frame_fit`, `symbols_too_wide`); the error names the symbols and the settings that fit (`narrow`, `small` or `2x3`).

`double_side_out` breaks the tactile rule "framed icons stand alone" on purpose: the joined bar between neighbours is the design being tried. `engine/tools/tactile_audit.py` exempts it by name (`JOINED_FRAME_STYLES`, like `SOLID_PAGES`): only the inventory item entries' frames may touch each other while the inventory is open in that style. Their symbols, inner boxes, the tabs and every other rule are still checked, and the same frames under any other style would fail (tested).

To check a style: `python engine/tools/tactile_audit.py --frame-style lattice --only inventory` (combine with `--grid` and `--symbol-set`; add `--png DIR` for pictures). The rules test checks all 2 x 3 x 7 = 42 combinations: 41 pass and the refused one is refused.

## Usable item marker

Inventory items with a nonempty `ItemDef.select` action (cooked food, gold pickaxe/rod kits, vouchers, medicine and other usable supplies) share the compact 3×3 check-mark symbol (`USABLE_SYMBOL`) in every inventory symbol set. Non-usable items keep their category symbols. Existing frame styles, item actions, and icons outside the inventory are unchanged. Hover speech also says "Usable item. Select to use." The browser task line shows whether the current tab has more pages and explains the marker.

`game/inventory/tests/test_usable_icons.py` checks the marker across all symbol sets, preservation of actions and other screens. `test_tabs.py` verifies cross-tab paging, one-word announcements and tab-local lower panel counts in both grids.
