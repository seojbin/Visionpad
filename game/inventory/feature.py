"""F2 inventory: four tabs over owned items, built from the item registry (engine/items).

The top row of the twelve-slot grid holds the four tabs (TABS); below them the current tab's items
sit in their own 2 x 3 layout (POSITIONS, user test 3 version "grid-2x3"): six per page in 19 x 13
frames, one lowered pin between frames and under the tabs. A tab is one CATEGORY_STYLE page group
(food with gold first; seeds and crops; fish and minerals; tools, usable items, supplies and
products); categories keep their declaration order inside a tab, then each item's `order`. A tab
with more than six items
continues on its next page. Empty items are hidden; gold is always shown, so the food tab always
has a page. A tab with nothing to show has no page: its tab stays and says so.

Pages are numbered across all tabs (inventory_page), so Left/Right and the page buttons under the
pad still run through every page in order; selecting a tab jumps to its first page.

Item entries draw their category's symbol from the symbol set chosen by engine/config/game.json
interaction.inventory.symbol_set (big, narrow or small; engine/display/icons.py SYMBOL_SETS), and so do
the tab symbols. The flower seed choice and every other page keep the big drawings.

Engine attributes (save format): inventory_page, inventory_page_count.
"""
from engine.core import order
from engine.core.registry import Feature
from engine.display.icons import symbol_rows
from engine.items import CATEGORY_STYLE, Category, Frame, ItemDef, Store, SymbolSet, style_of

# Item frame centres, 2 rows x 3 columns under the tabs (tabs: rows 1-11). Frames are ITEM_WIDTH x
# ITEM_HEIGHT: columns x 0-18, 20-38, 40-58; rows y 13-25, 27-39. Off the shared 13 x 11 grid
# (skip_grid), so the frame size is the item's own; symbols stay centred.
ITEM_WIDTH, ITEM_HEIGHT = 19, 13
POSITIONS = [
    (9, 19), (29, 19), (49, 19),
    (9, 33), (29, 33), (49, 33),
]
ITEM_COLUMNS = 3
# CATEGORY_STYLE page group -> (tab label, symbol drawn in the tab), left to right.
TABS = {
    1: ("Food", "pot"),
    2: ("Seeds and crops", "seed"),
    3: ("Fish and minerals", "mineral"),
    4: ("Tools", "tool"),
}


class Inventory(Feature):
    name = "inventory"

    def register_items(self, reg):
        """Shared resources no other feature owns."""
        reg.item(ItemDef("coin", "Gold", Category.GOLD, Store("resources", "coin")))
        reg.item(ItemDef("wood", "Wood", Category.PRODUCT, Store("resources", "wood"), order=10))

    def register(self, reg):
        self.register_items(reg)
        reg.owns("inventory_page", "inventory_page_count")
        reg.page("inventory", objects=self.page_objects, icon_grid=True,
                 menu_text=lambda: f'Inventory.',
                 on_menu_open=self.first_page, navigate=self.navigate,
                 panel=lambda: (self.engine.inventory_page, self.engine.inventory_page_count, None),
                 detail=lambda: "Inventory. Select an item to use.")
        reg.action("inventory_page:", self.turn_page)
        reg.action("inventory_tab:", self.open_tab)
        reg.icon("resource", style=self.icon_style, pattern=self.icon_rows)
        # Tabs sit on the grid's top row but draw themselves (draw_tab): the selected one is open below.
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
        """An inventory entry's symbol in the chosen symbol set; () keeps the shared (big) drawing,
        which every other resource icon (flower seed choice) and the big set use."""
        e = self.engine
        symbol_set = e.inventory_symbol_set
        if symbol_set == SymbolSet.BIG or e.current_page != "inventory" or not obj['id'].startswith('inventory_'):
            return ()
        item = e.registry.items.get(obj['id'].removeprefix('inventory_'))
        symbol = style_of(item)[1] if item is not None else None
        return symbol_rows(symbol, symbol_set) if symbol else ()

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
        page_size = min(len(POSITIONS), max(2, self.engine.inventory_items_per_page))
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

    def tab_objects(self, pages, selected):
        objects = []
        for tab, (label, symbol) in TABS.items():
            count = sum(1 for t, _ in pages if t == tab)
            if tab == selected:
                state = "selected"
            elif count:
                state = f"{count} page" + ("" if count == 1 else "s")
            else:
                state = "empty"
            objects.append({
                "id": f"inventory_tab_{tab}", "type": "inventory_tab", "tab": tab, "symbol": symbol,
                "selected": tab == selected, "pages": count,
                "label": label, "tts": f"{label} tab, {state}.", "action": f"inventory_tab:{tab}",
            })
        return objects

    def page_objects(self):
        e = self.engine
        pages, tab, _, _ = self.current()
        objects = self.tab_objects(pages, tab)       # first on the grid: the top row
        for slot, ((item, count), (x, y)) in enumerate(zip(pages[e.inventory_page][1], POSITIONS)):
            frame, _ = style_of(item)
            tts = f"{item.label} {count}."
            hint = item.hint(e) if item.hint else ""
            if hint:
                tts += f". {hint}"
            objects.append({
                "id": f"inventory_{item.id}", "type": "resource", "count": count,
                # The companion window (viewer.js) draws its food frame for resource_kind "food";
                # every double-framed item gets it, as before.
                "resource_kind": "food" if frame == Frame.DOUBLE else str(item.category),
                "recipe_id": item.ref if item.category == Category.FOOD else None,
                "seed_id": item.ref if item.category in (Category.SEED, Category.CROP) else None,
                "x": x, "y": y, "width": ITEM_WIDTH, "height": ITEM_HEIGHT,
                "hit_width": ITEM_WIDTH - 2, "hit_height": ITEM_HEIGHT - 2, "skip_grid": True,
                # Row and column for the companion window's card grid (below the tab row).
                "grid_row": 1 + slot // ITEM_COLUMNS, "grid_column": slot % ITEM_COLUMNS,
                "grid_slot": 4 + slot,
                "label": item.label, "tts": tts, "action": item.select,
            })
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
                "tabs": [{"tab": t, "label": label} for t, (label, _) in TABS.items()]}

    def draw_tab(self, obj):
        """A box with the tab symbol; the selected tab's bottom line is open onto the items below
        (the icon lab's tabs). Tabs keep the grid's two lowered pins between them, so the bottom
        lines do not join across the gaps (tactile separation rule). The symbol is drawn in the
        inventory's symbol set, like the items below it."""
        e = self.engine
        pad = e.dotpad
        left, right = obj["x"] - obj["width"] // 2, obj["x"] + obj["width"] // 2
        top, bottom = obj["y"] - obj["height"] // 2, obj["y"] + obj["height"] // 2
        for x in range(left, right + 1):
            pad.set_dot(x, top)
        for y in range(top, bottom + 1):
            pad.set_dot(left, y)
            pad.set_dot(right, y)
        for x in range(left, right + 1):
            if not (obj["selected"] and left < x < right):
                pad.set_dot(x, bottom)
        e.draw_icon_pattern(obj["x"], obj["y"], symbol_rows(obj["symbol"], e.inventory_symbol_set))

    def announce(self):
        _, tab, page, count = self.current()
        label = TABS[tab][0]
        return f"{label}. Page {page + 1} of {count}." if count > 1 else f"{label}."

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
        tts = self.announce() if after != before else ("Next page" if delta > 0 else "Previous page")
        return e.response(tts=tts, sfx="open_page")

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
        return e.response(tts=self.announce(), sfx="open_page")

    def navigate(self, direction):
        """Turn pages when available; either outer edge returns to the region."""
        e = self.engine
        if e.paused: return e.response(tts='Resume first.')
        self.current()
        delta = -1 if direction=='left' else 1
        if not 0 <= e.inventory_page+delta < e.inventory_page_count:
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
