"""F2 inventory: owned items on pages of twelve, built from the item registry (engine/items).

Pages follow CATEGORY_STYLE: its page number groups categories (gold, usable items and supplies;
food; seeds and crops; fish; minerals, tools and products), categories keep their declaration order
inside a group, then each item's `order`. A group that does not fit continues on the next page;
the next group starts a new page. Empty items are hidden; gold is always shown.

Engine attributes (save format): inventory_page, inventory_page_count.
"""
from engine.core import order
from engine.core.registry import Feature
from engine.items import CATEGORY_STYLE, Category, Frame, ItemDef, Store, style_of

POSITIONS = [
    (9, 5), (23, 5), (37, 5), (51, 5),
    (9, 15), (23, 15), (37, 15), (51, 15),
    (9, 25), (23, 25), (37, 25), (51, 25)
]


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
        reg.icon("resource", style=self.icon_style)
        reg.hover_sfx("resource", "hover_resource")
        reg.state("inventory", lambda: {"page": self.engine.inventory_page + 1, "pages": self.engine.inventory_page_count})
        reg.on("reset", self.reset, order=order.Reset.INVENTORY)
        reg.expose("open_inventory", self.open)
        reg.expose("get_inventory_objects", self.page_objects)

    def icon_style(self, obj):
        """The item behind an inventory entry; other resource icons (flower seed choice) name a category."""
        item = self.engine.registry.items.get(obj['id'].removeprefix('inventory_'))
        return item or obj.get('resource_kind')

    def reset(self):
        e = self.engine
        e.inventory_page = 0
        e.inventory_page_count = 1

    def first_page(self):
        self.engine.inventory_page = 0

    # ---- page ----

    def entries(self):
        """(item, count) for every item to show, in page order."""
        e = self.engine
        items = e.registry.items
        groups = sorted({style.page for style in CATEGORY_STYLE.values()})
        result = []
        for group in groups:
            for category in Category:
                if CATEGORY_STYLE[category].page != group:
                    continue
                for item in items.by_category(category):
                    count = item.store.get(e)
                    if count > 0 or category == Category.GOLD:
                        result.append((item, count))
        return result

    def pages(self):
        """Lists of (item, count), one per page; each CATEGORY_STYLE page group starts a new page."""
        page_size = min(len(POSITIONS), max(2, self.engine.inventory_items_per_page))
        pages, group = [], None
        for item, count in self.entries():
            page = CATEGORY_STYLE[item.category].page
            if page != group or len(pages[-1]) >= page_size:
                pages.append([])
                group = page
            pages[-1].append((item, count))
        return pages or [[]]

    def page_objects(self):
        e = self.engine
        pages = self.pages()
        e.inventory_page_count = len(pages)
        e.inventory_page = max(0, min(e.inventory_page, e.inventory_page_count - 1))
        objects = []
        for (item, count), (x, y) in zip(pages[e.inventory_page], POSITIONS):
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
                "x": x, "y": y, "width": 10, "height": 8 if frame == Frame.DOUBLE else 6,
                "hit_width": 13, "hit_height": 9, "label": item.label, "tts": tts, "action": item.select,
            })
        for delta, x, label, direction in [(-1, 9, "Previous page", "left"), (1, 51, "Next page", "right")]:
            if 0 <= e.inventory_page + delta < e.inventory_page_count:
                objects.append({"id": f"inventory_page_{direction}", "type": "arrow",
                                "x": x, "y": 35, "direction": direction, "size": 2,
                                "hit_width": 11, "hit_height": 7,
                                "label": label, "tts": label,
                                "action": f"inventory_page:{delta}"})
        return objects

    def turn_page(self, arg, obj):
        e = self.engine
        if e.current_page != "inventory":
            return e.response()
        delta = int(arg)
        self.page_objects()
        e.inventory_page = max(0, min(e.inventory_page + delta, e.inventory_page_count - 1))
        e.clear_hover()
        e.render()
        return e.response(tts="Next page" if delta > 0 else "Previous page", sfx="open_page")

    def navigate(self, direction):
        """Turn pages when available; either outer edge returns to the region."""
        e = self.engine
        if e.paused: return e.response(tts='Resume first.')
        self.page_objects()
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
