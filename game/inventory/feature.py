"""F2 inventory: four tabs over owned items, built from the item registry (engine/items).

A browser-style tab strip across the top of the pad (rows 0-8) holds the four tabs (TABS): their
symbols on rows 0-6, one line across the pad on row 8, open under the selected tab, whose two sides
run down to it. Below the strip the current tab's items sit in the grid layout chosen by
engine/config/game.json interaction.inventory.grid (GRIDS): "2x4" (default) puts eight per page in
their own 13 x 13 frames; "2x3" (user test 3 version "grid-2x3") puts six per page in their own
19 x 13 frames, one lowered pin between frames. A tab is one CATEGORY_STYLE page group (food with gold first; seeds and crops; fish and
minerals; tools, usable items, supplies and products); categories keep their declaration order inside
a tab, then each item's `order`. A tab with more items than a page holds continues on its next page. Empty items are hidden; gold is always shown, so the food tab always
has a page. A tab with nothing to show has no page: its tab stays and says so.

Saved pages and Left/Right navigation run across all tabs (inventory_page).
The lower page bar counts only pages in the selected tab.

Item entries draw their category's symbol from the symbol set chosen by engine/config/game.json
interaction.inventory.symbol_set (big, narrow or small; engine/display/icons.py SYMBOL_SETS), and so do
the tab symbols. The flower seed choice and every other page keep the big drawings.

The item area is framed in the style chosen by engine/config/game.json interaction.inventory.frame_style
(single, double_side, double_side_out, none, lattice, cross, cross_mid; engine/display/icons.py
FRAME_STYLES): the item entries' frames, and for lattice and the crosses the lines between the cells
(drawn by the page's scene). The tab strip (the selected tab's sides and the line) is the same in every
style.

Engine attributes (save format): inventory_page, inventory_page_count. The grid, the symbol set and the
frame style are read from the config (inventory_grid, inventory_symbol_set, inventory_frame_style) and
not saved.
"""
from dataclasses import dataclass

from engine.core import order
from engine.core.registry import Feature
from functools import partial

from engine.display.icons import FRAME_STYLES, IconGrid, ItemArea, symbol_rows, symbols_too_wide
from engine.items import CATEGORY_STYLE, Category, Frame, FrameStyle, ItemDef, Store, SymbolSet, style_of


@dataclass(frozen=True)
class Grid:
    """Where a page's items go. positions: frame centres, one per item (so len(positions) items per
    page); width x height: the frame (double_height for double-framed items); hit_width x hit_height:
    the hit box; columns: items per row. own_frames: the items leave the shared 13 x 11 grid
    (skip_grid) and keep their own frame size, and carry their row and column for the companion
    window's card grid; without it the shared grid places them."""
    positions: tuple
    width: int
    height: int
    double_height: int
    hit_width: int
    hit_height: int
    columns: int
    own_frames: bool = False

    @property
    def per_page(self):
        return len(self.positions)

    def cells(self):
        """Every item cell's frame box (left, top, right, bottom), inclusive, in slot order: the shared
        grid's slots below the tab row, or the layout's own frames."""
        if self.own_frames:
            rx, ry = (self.width - 1) // 2, (self.height - 1) // 2
            return tuple((x - rx, y - ry, x + rx, y + ry) for x, y in self.positions)
        shared = IconGrid()
        rx, ry = (shared.width - 1) // 2, (shared.height - 1) // 2
        centres = (shared.slot(1 + slot // self.columns, slot % self.columns) for slot in range(self.per_page))
        return tuple((x - rx, y - ry, x + rx, y + ry) for x, y in centres)

    def area(self):
        """The item area for the frame styles (engine/display/icons.py ItemArea): the cells, kept one
        pin clear of the tab strip (rows 0-8 across the pad)."""
        return ItemArea(self.cells(), keep_clear=(TAB_STRIP,))


# The browser-style tab strip (draw_tab): tab symbols centred at TAB_X, TAB_Y (rows 0-6); one line
# across the pad on TAB_LINE_ROW, open under the selected tab, whose sides (x = centre +- 6) run from
# row 0 down to the line.
TAB_X = (7, 22, 37, 52)
TAB_Y = 3
TAB_WIDTH, TAB_HEIGHT = 13, 7
TAB_HIT_WIDTH, TAB_HIT_HEIGHT = 13, 9
TAB_LINE_ROW = 8
TAB_STRIP = (0, 0, 59, TAB_LINE_ROW)

# interaction.inventory.grid -> layout. The tabs are the same in every layout.
GRIDS = {
    # Two rows of four in their own 13 x 13 frames under the tab strip: columns x 1-13, 16-28, 31-43,
    # 46-58 and rows y 11-23, 26-38 (two lowered rows under the tab line); symbols centred.
    "2x4": Grid(positions=((7, 17), (22, 17), (37, 17), (52, 17),
                           (7, 32), (22, 32), (37, 32), (52, 32)),
                width=13, height=13, double_height=13, hit_width=13, hit_height=13, columns=4,
                own_frames=True),
    # User test 3 version "grid-2x3" (commit 402d430): 2 rows x 3 columns under the tab strip, frames
    # 19 x 13 at columns x 0-18, 20-38, 40-58 and rows y 13-25, 27-39; symbols centred.
    "2x3": Grid(positions=((9, 19), (29, 19), (49, 19),
                           (9, 33), (29, 33), (49, 33)),
                width=19, height=13, double_height=13, hit_width=17, hit_height=11, columns=3,
                own_frames=True),
}
DEFAULT_GRID = "2x4"


def grid_setting(name):
    """interaction.inventory.grid as a Grid; an unknown name stops the game at load."""
    try:
        return GRIDS[name]
    except (KeyError, TypeError):
        choices = ", ".join(repr(g) for g in GRIDS)
        raise ValueError(f"engine/config/game.json interaction.inventory.grid: unknown grid "
                         f"{name!r}; use one of {choices}") from None

def item_drawings(symbol_set):
    """{symbol: rows} for every symbol an inventory item can show (CATEGORY_STYLE), in a symbol set."""
    names = sorted({style.symbol for style in CATEGORY_STYLE.values() if style.symbol})
    return {name: symbol_rows(name, symbol_set) for name in names}


def check_frame_fit(grid_name, frame_style, symbol_set):
    """Refuse (at load) a frame style whose doubled sides leave too little room in this grid's frames for
    the symbol set's item symbols (one lowered pin each side): double_side in 2x4 with big symbols."""
    too_wide = symbols_too_wide(frame_style, GRIDS[grid_name].area(), item_drawings(symbol_set))
    if not too_wide:
        return
    names = ", ".join(f"{name} ({width} pins)" for name, width in sorted(too_wide.items()))
    sets = [repr(str(s)) for s in SymbolSet
            if not symbols_too_wide(frame_style, GRIDS[grid_name].area(), item_drawings(s))]
    grids = [repr(g) for g in GRIDS
             if not symbols_too_wide(frame_style, GRIDS[g].area(), item_drawings(symbol_set))]
    ways = [f"symbol_set {' or '.join(sets)}"] if sets else []
    ways += [f"grid {' or '.join(grids)}"] if grids else []
    raise ValueError(f"engine/config/game.json interaction.inventory.frame_style: {str(frame_style)!r} leaves "
                     f"too little room inside the {grid_name} frames for the {str(symbol_set)!r} symbols "
                     f"{names}: a symbol keeps one lowered pin from the doubled sides; use "
                     f"{' or '.join(ways) or 'another frame style'}")


# CATEGORY_STYLE page group -> (tab label, symbol drawn in the tab), left to right.
TABS = {
    1: ("Food", "pot"),
    2: ("Seeds and crops", "seed"),
    3: ("Fish and minerals", "mineral"),
    4: ("Tools", "tool"),
}

# Compact check: fits even inside the narrowest double-frame inner box,
# with at least one lowered pin separating the mark from that inner box.
USABLE_SYMBOL = ("001", "101", "010")
TAB_ANNOUNCEMENTS = {1: "Food", 2: "Seeds", 3: "Materials", 4: "Tools"}


class Inventory(Feature):
    name = "inventory"

    def register_items(self, reg):
        """Shared resources no other feature owns."""
        reg.item(ItemDef("coin", "Gold", Category.GOLD, Store("resources", "coin")))
        reg.item(ItemDef("wood", "Wood", Category.PRODUCT, Store("resources", "wood"), order=10))

    def register(self, reg):
        self.grid = grid_setting(self.engine.inventory_grid)
        check_frame_fit(self.engine.inventory_grid, self.engine.inventory_frame_style,
                        self.engine.inventory_symbol_set)
        self.frame_style = FRAME_STYLES[FrameStyle(self.engine.inventory_frame_style)]
        self.area = self.grid.area()
        self.register_items(reg)
        reg.owns("inventory_page", "inventory_page_count")
        reg.page("inventory", objects=self.page_objects, icon_grid=True,
                 menu_text=lambda: f'Inventory.',
                 on_menu_open=self.first_page, navigate=self.navigate,
                 panel=self.panel,
                 detail=lambda: "Inventory. Select an item to use.", overlay=self.draw_area)
        reg.action("inventory_page:", self.turn_page)
        reg.action("inventory_tab:", self.open_tab)
        reg.icon("resource", style=self.icon_style, pattern=self.icon_rows, frame=self.icon_frame)
        # Tabs sit in the tab strip above the items and draw themselves (draw_tab).
        reg.icon("inventory_tab", skip=lambda o: True)
        reg.renderer("inventory_tab", self.draw_tab)
        reg.hover_sfx("inventory_tab", "hover_navigation")
        reg.hover_sfx("resource", "hover_resource")
        reg.state("inventory", self.public)
        reg.on("reset", self.reset, order=order.Reset.INVENTORY)
        reg.expose("open_inventory", self.open)
        reg.expose("get_inventory_objects", self.page_objects)

    def icon_style(self, obj):
        """The item behind an inventory entry; other resource icons (flower seed choice) name a category."""
        item = self.engine.registry.items.get(obj['id'].removeprefix('inventory_'))
        return item or obj.get('resource_kind')

    def icon_rows(self, obj):
        """Selectable items share a compact check mark; other items use the chosen symbol set.
        Other resource screens keep their existing drawings."""
        e = self.engine
        symbol_set = e.inventory_symbol_set
        if e.current_page != "inventory" or not obj['id'].startswith('inventory_'):
            return ()
        item = e.registry.items.get(obj['id'].removeprefix('inventory_'))
        # Use the same compact check mark for every selectable item (food, kits,
        # vouchers, medicine, etc.). It also fits inside the double frame.
        if item is not None and item.select:
            return USABLE_SYMBOL
        if symbol_set == SymbolSet.BIG:
            return ()
        symbol = style_of(item)[1] if item is not None else None
        return symbol_rows(symbol, symbol_set) if symbol else ()

    def icon_frame(self, obj):
        """An inventory entry's frame in the chosen frame style; None keeps the shared frame, which every
        other resource icon (flower seed choice) and the single style use."""
        e = self.engine
        if (e.inventory_frame_style == FrameStyle.SINGLE or e.current_page != "inventory"
                or not obj['id'].startswith('inventory_')):
            return None
        return partial(self.frame_style.item, area=self.area)

    def draw_area(self):
        """The frame style's lines between the item cells (lattice, crosses), over every cell of the
        grid whether a page fills it or not; nothing for the other styles."""
        if self.frame_style.area:
            self.frame_style.area(self.engine.dotpad, self.area)

    def reset(self):
        e = self.engine
        e.inventory_page = 0
        e.inventory_page_count = 1

    def first_page(self):
        self.engine.inventory_page = 0

    # ---- page ----

    def entries(self, group):
        """(item, count) for every item to show in one tab (CATEGORY_STYLE page group), in order."""
        e = self.engine
        result = []
        for category in Category:
            if CATEGORY_STYLE[category].page != group:
                continue
            for item in e.registry.items.by_category(category):
                count = item.store.get(e)
                if count > 0 or category == Category.GOLD:
                    result.append((item, count))
        return result

    def pages(self):
        """(tab, [(item, count)]) per page, tabs in TABS order; a tab with nothing to show has none."""
        page_size = min(self.grid.per_page, max(2, self.engine.inventory_items_per_page))
        pages = []
        for tab in TABS:
            entries = self.entries(tab)
            pages += [(tab, entries[i:i + page_size]) for i in range(0, len(entries), page_size)]
        return pages or [(1, [])]

    def locate(self):
        """(pages, current page index, its tab, its page within the tab, the tab's page count);
        reads only, so state reports leave the saved page fields alone."""
        pages = self.pages()
        index = max(0, min(self.engine.inventory_page, len(pages) - 1))
        tab = pages[index][0]
        own = [i for i, (t, _) in enumerate(pages) if t == tab]
        return pages, index, tab, own.index(index), len(own)

    def current(self):
        """locate() for the page being shown: stores the page count and the clamped page."""
        e = self.engine
        pages, index, tab, page, count = self.locate()
        e.inventory_page_count, e.inventory_page = len(pages), index
        return pages, tab, page, count

    def panel(self):
        _, _, _, page, count = self.locate()
        return page, count, None

    def tab_objects(self, pages, selected):
        objects = []
        for column, ((tab, (label, symbol)), x) in enumerate(zip(TABS.items(), TAB_X)):
            count = sum(1 for t, _ in pages if t == tab)
            if tab == selected:
                state = f"selected, {count} page" + ("" if count == 1 else "s")
            elif count:
                state = f"{count} page" + ("" if count == 1 else "s")
            else:
                state = "empty"
            objects.append({
                "id": f"inventory_tab_{tab}", "type": "inventory_tab", "tab": tab, "symbol": symbol,
                "selected": tab == selected, "pages": count,
                "x": x, "y": TAB_Y, "width": TAB_WIDTH, "height": TAB_HEIGHT,
                "hit_width": TAB_HIT_WIDTH, "hit_height": TAB_HIT_HEIGHT,
                # Off the shared grid; the companion window's card grid keeps them on its top row.
                "skip_grid": True, "grid_row": 0, "grid_column": column, "grid_slot": column,
                "label": label, "tts": f"{label} tab, {state}.", "action": f"inventory_tab:{tab}",
            })
        return objects

    def page_objects(self):
        e = self.engine
        pages, tab, _, _ = self.current()
        objects = self.tab_objects(pages, tab)       # the tab strip, first
        grid = self.grid
        for slot, ((item, count), (x, y)) in enumerate(zip(pages[e.inventory_page][1], grid.positions)):
            frame, _ = style_of(item)
            tts = f"{item.label} {count}."
            hint = item.hint(e) if item.hint else ""
            if hint:
                tts += f". {hint}"
            if item.select:
                tts += " Usable item. Select to use."
            entry = {
                "id": f"inventory_{item.id}", "type": "resource", "count": count,
                # The companion window (viewer.js) draws its food frame for resource_kind "food";
                # every double-framed item gets it, as before.
                "resource_kind": "food" if frame == Frame.DOUBLE else str(item.category),
                "recipe_id": item.ref if item.category == Category.FOOD else None,
                "seed_id": item.ref if item.category in (Category.SEED, Category.CROP) else None,
                "x": x, "y": y, "width": grid.width,
                "height": grid.double_height if frame == Frame.DOUBLE else grid.height,
                "hit_width": grid.hit_width, "hit_height": grid.hit_height,
                "label": item.label, "tts": tts, "action": item.select,
            }
            if grid.own_frames:
                # Off the shared grid; row and column for the companion window's card grid (below the tab row).
                entry.update(skip_grid=True, grid_row=1 + slot // grid.columns,
                             grid_column=slot % grid.columns, grid_slot=4 + slot)
            objects.append(entry)
        for delta, x, label, direction in [(-1, 9, "Previous page", "left"), (1, 51, "Next page", "right")]:
            if 0 <= e.inventory_page + delta < e.inventory_page_count:
                objects.append({"id": f"inventory_page_{direction}", "type": "arrow",
                                "x": x, "y": 35, "direction": direction, "size": 2,
                                "hit_width": 11, "hit_height": 7,
                                "label": label, "tts": label,
                                "action": f"inventory_page:{delta}"})
        return objects

    def public(self):
        pages, index, tab, page, count = self.locate()
        return {"page": index + 1, "pages": len(pages),
                "tab": tab, "tab_label": TABS[tab][0], "tab_page": page + 1, "tab_pages": count,
                "tabs": [{"tab": t, "label": label, "pages": sum(1 for group, _ in pages if group == t)}
                         for t, (label, _) in TABS.items()]}

    def draw_tab(self, obj):
        """Browser-style tabs. Every tab draws its symbol in the inventory's symbol set, like the items
        below. The selected tab also draws its two sides (x = centre +- 6, from row 0 down to the tab
        line, no top line) and the tab line across the whole pad (TAB_LINE_ROW), open between its
        sides onto the items below. The other tabs are their symbols alone, above the line."""
        e = self.engine
        pad = e.dotpad
        if obj["selected"]:
            left, right = obj["x"] - obj["width"] // 2, obj["x"] + obj["width"] // 2
            for y in range(0, TAB_LINE_ROW + 1):
                pad.set_dot(left, y)
                pad.set_dot(right, y)
            for x in range(pad.width):
                if not left < x < right:
                    pad.set_dot(x, TAB_LINE_ROW)
        e.draw_icon_pattern(obj["x"], obj["y"], symbol_rows(obj["symbol"], e.inventory_symbol_set))

    def announce(self):
        _, tab, page, count = self.current()
        label = TABS[tab][0]
        return f"{label}. Page {page + 1} of {count}."

    def turn_page(self, arg, obj):
        e = self.engine
        if e.current_page != "inventory":
            return e.response()
        delta = int(arg)
        _, before, _, _ = self.current()
        e.inventory_page = max(0, min(e.inventory_page + delta, e.inventory_page_count - 1))
        _, after, _, _ = self.current()
        e.clear_hover()
        e.render()
        text = TAB_ANNOUNCEMENTS[after] if after != before else ("Next page" if delta > 0 else "Previous page")
        return e.response(tts=text, sfx="open_page")

    def open_tab(self, arg, obj):
        """Select a tab: its first page. A tab with nothing to show says so and stays."""
        e = self.engine
        if e.current_page != "inventory":
            return e.response()
        tab = int(arg)
        pages, current, _, _ = self.current()
        first = next((i for i, (t, _) in enumerate(pages) if t == tab), None)
        if first is None:
            return e.response(tts=f"{TABS[tab][0]}. No items.")
        if tab == current:
            return e.response(tts=self.announce())
        e.inventory_page = first
        e.clear_hover()
        e.render()
        return e.response(tts=TAB_ANNOUNCEMENTS[tab], sfx="open_page")

    def navigate(self, direction):
        """Turn across tabs; outer inventory edges return to the region as before."""
        e = self.engine
        if e.paused: return e.response(tts='Resume first.')
        self.current()
        delta = -1 if direction=='left' else 1
        if not 0 <= e.inventory_page + delta < e.inventory_page_count:
            return e._perform_action('return_scene', {})
        return e._perform_action(f'inventory_page:{delta}', {})

    def open(self):
        """Open the inventory directly (tools and tests; players use F2)."""
        e = self.engine
        if e.day_ended:
            return e.night_only_response()
        e.inventory_page = 0
        e.set_page("inventory")
        e.seed_select_plot_id = None
        e.leave_activities()
        e.clear_hover()
        e.render()
        return e.response(tts="Inventory.", sfx="open_page")
