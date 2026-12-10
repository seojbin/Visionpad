"""Feature registry: the single place where features plug into the engine.

State rule
    A feature keeps no state of its own. Every game value stays an attribute on
    the engine with its historical name, because `snapshot()` saves `vars(engine)`
    and `restore_snapshot()` rejects any change in that attribute set. Features
    read and write those attributes through `self.engine` (shared values through
    the helpers in `engine.core.state`).

Registering
    Each feature subclasses `Feature` and declares its hooks in `register(reg)`.
    `game.ENABLED` lists the features; adding one is one line there.

Ordering
    Lifecycle events and slot contributions run by `(order, registration index)`.
    Orders are named constants from `engine.core.order`, one table per event
    or slot; the default is `order.DEFAULT`.

Ownership
    `reg.owns(*names)` declares the engine attributes a feature owns. Two
    features owning one attribute is an error, and every owned attribute must
    exist after `engine.reset()`.

Hotspots (the places every feature had to edit in the old single-file engine) and the call that replaces each one:
    1 page table, 2 page names, 5 pointer handlers, 8 guidance, 3 page scene  -> page()
    3 object renderers                                                        -> renderer()
    4 action chain                                                            -> action()
    6 hover speech / hover sound                                              -> object_tts(), hover_sfx()
    7 get_state keys, 15 spectator keys                                       -> state(), spectator()
    9 reset, 10 day change, 11 navigation cleanup                             -> on()
    12 save format                                                            -> save_fields()
    13 icon policy                                                            -> icon(), item(), icon_alias()
    14 shop catalogue                                                         -> shop_item() + contribute("shop.buy_items")
    item definitions (id, label, category, where the count is stored)         -> item()
    browser sound files (was a hard-coded table in engine/web/core/game-audio.js) -> sound()
    shared page contents (home, inventory, harvest yield)                     -> slot(), contribute()
    attribute ownership                                                       -> owns()
    engine methods that tests and tools still call (engine.open_inventory())  -> expose()
"""
import posixpath
import sys
from pathlib import Path

from engine.core import order as run_order
from engine.items import ItemRegistry
from engine.paths import GAME_DIR

EVENTS = {
    "reset": "End of engine.reset(), after core state. Set the feature's engine attributes.",
    "end_of_day": "Start of the morning transition, before the day number changes. A handler may return a sentence for the morning speech.",
    "start_of_day": "After the day number changes, before the morning page is rendered.",
    "before_navigation": "First step of travel, return-to-scene and F1/F2/F3 menu changes.",
    "close_dialogue": "A scene change closes open conversations: travel (after its checks) and opening the shop.",
    "leave_activity": "Clear minigame and selection state when leaving a scene, at night and in the morning.",
    "release_drag": "Drop any held drag (menus, save, pause, release command); handlers clear their dragging flags.",
    "before_state": "Start of get_state(), before the page is re-rendered for live pages.",
    "activity": "A real result happened. Handlers get (kind, item='', count=1), e.g. ('harvest', 'Tomato', 3).",
}

# Slots exposed by pages that are still part of the core engine. A feature that
# owns a page declares that page's slots with reg.slot() instead.
CORE_SLOTS = {}

POINTER_KINDS = ("move", "down", "drag", "up")


class Feature:
    """Base class. One instance per engine; `self.engine` is the only state holder."""
    name = ""

    def __init__(self, engine):
        self.engine = engine

    def register(self, reg):
        raise NotImplementedError


class Page:
    def __init__(self, feature, name=None, objects=None, scene=None, guidance=None,
                 press=None, single_press=False, icon_grid=False,
                 menu_text=None, on_menu_open=None, navigate=None, arrival=None, detail=None, panel=None,
                 live=False, icon_only=None, layout=None, overlay=None, **pointer):
        unknown = set(pointer) - {"pointer_" + kind for kind in POINTER_KINDS}
        if unknown:
            raise TypeError(f"Unknown page hook(s): {', '.join(sorted(unknown))}")
        self.feature, self.name, self.objects, self.scene, self.guidance = feature, name, objects, scene, guidance
        self.press, self.single_press, self.icon_grid = press, single_press, icon_grid
        self.menu_text, self.on_menu_open, self.navigate = menu_text, on_menu_open, navigate
        self.arrival, self.detail, self.panel, self.live = arrival, detail, panel, live
        self.icon_only, self.layout, self.overlay = icon_only, layout, overlay
        self.pointer = {kind: pointer.get("pointer_" + kind) for kind in POINTER_KINDS}


class Registry:
    def __init__(self):
        self.features = {}
        self.pages = {}
        self.actions = {}
        self.renderers = {}
        self.hit_tests = {}
        self.tts = {}
        self.hover_sounds = {}
        self.state_providers = {}
        self.spectator_providers = {}
        self.events = {name: [] for name in EVENTS}
        self.slot_docs = dict(CORE_SLOTS)
        self.slot_owners = dict.fromkeys(CORE_SLOTS, "core")
        self.slots = {}
        self.owners = {}
        self.api = {}
        self.api_owners = {}
        self.shop_buyers = {}
        self.shop_sellers = {}
        self.shop_owned_texts = {}
        self.fixed_price_kinds = set()
        self.shop_categories = {}
        self.shop_tool_counter = set()
        self.icon_patterns = {}
        self.icon_symbols = {}
        self.icon_styles = {}
        self.icon_skips = {}
        self.icon_frames = {}          # object type -> frame(obj): a frame drawing in place of the shared one
        self.icon_layout_order = {}
        self.icon_aliases = {}
        self.items = ItemRegistry()
        self.save_transient = {}
        self.save_defaults = []
        self.save_migrations = []
        self.save_clock = []
        self.save_clock_maps = []
        self.visual_completions = {}
        self.drag_tools = {}
        self.sounds = {}
        self.sound_owners = {}
        self._current = None
        self._sequence = 0

    @classmethod
    def build(cls, engine, feature_classes):
        registry = cls()
        for feature_class in feature_classes:
            feature = feature_class(engine)
            if not feature.name or feature.name in registry.features:
                raise ValueError(f"Feature needs a unique name: {feature_class.__name__}")
            registry.features[feature.name] = feature
            registry._current = feature.name
            feature.register(registry)
        registry._current = None
        clashes = sorted(name for name in registry.api if hasattr(type(engine), name))
        if clashes:
            raise ValueError(f"Exposed name(s) already defined on the engine: {', '.join(clashes)}")
        undeclared = sorted(set(registry.slots) - set(registry.slot_docs))
        if undeclared:
            raise ValueError(f"Unknown slot(s) {', '.join(undeclared)}; known: {', '.join(registry.slot_docs)}")
        return registry

    def check_owned(self, engine):
        """Every owned attribute must exist on the engine once reset() has run."""
        missing = sorted(name for name in self.owners if not hasattr(engine, name))
        if missing:
            raise ValueError(f"Owned attribute(s) missing after reset: {', '.join(missing)}")

    # ---- registration (called from Feature.register) ----

    def _claim(self, table, key, value, what):
        if key in table:
            raise ValueError(f"{what} {key!r} is already registered")
        table[key] = value

    def page(self, page_id, *, name=None, objects=None, scene=None, guidance=None,
             press=None, single_press=False, icon_grid=False,
             menu_text=None, on_menu_open=None, navigate=None, arrival=None, detail=None, panel=None,
             live=False, icon_only=None, layout=None, overlay=None, **pointer):
        """Own a page.
        objects() -> list of tactile objects; name -> spoken page name; scene() draws after the objects;
        guidance() -> (kind, targets, completed, total) for audio_guidance.
        pointer_move/down/drag/up(x, y) run first in the engine's pointer method with raw input (no sleep,
        pause or busy checks) and return a response, or None to continue with the core handler.
        press(x, y) runs inside pointer_down after the core checks and bookkeeping, in place of object
        selection. single_press ignores a new press while the pointer is still held.
        icon_grid places the page's icon objects on the shared twelve-slot grid.
        For pages opened as F-key menus: on_menu_open() runs as the menu opens and menu_text() -> the
        spoken text. navigate(direction) handles Left/Right on the page (return None for the default).
        For travel locations: arrival() -> text spoken on arrival, or None for the location name.
        detail() -> the location description (get_location_detail).
        panel() -> (page, pages, braille_label) for the lower time panel: a page bar when pages > 1,
        else the braille label when given, else the activity time.
        live re-renders the page on every state read (minigames whose drawing fades with time).
        icon_only: with icon_grid, only these object types go on the grid. layout(objects) adjusts the
        objects after the icon grid placed them. overlay() draws after the objects like scene() but, unlike
        a scene, leaves the icon grid where it is (a scene moves the icons to the bottom rows)."""
        page = Page(self._current, name, objects, scene, guidance, press, single_press, icon_grid,
                    menu_text, on_menu_open, navigate, arrival, detail, panel, live, icon_only, layout, overlay,
                    **pointer)
        self._claim(self.pages, page_id, page, "Page")

    def action(self, key, handler, *, before_night_guard=False):
        """Own an action. A key ending in ':' is a prefix: handler(arg, obj) gets the text after it.
        An exact key calls handler(None, obj). Only actions that already ignore the night guard set
        before_night_guard=True (the handler then checks day_ended itself)."""
        self._claim(self.actions, key, (handler, before_night_guard), "Action")

    def renderer(self, object_type, draw):
        """draw(obj) puts the object on the dot pad when the icon renderer did not draw it."""
        self._claim(self.renderers, object_type, draw, "Renderer")

    def hit_test(self, object_type, contains):
        """contains(obj, x, y) -> bool replaces the default hit-box test for this object type."""
        self._claim(self.hit_tests, object_type, contains, "Hit test")

    def object_tts(self, object_type, describe):
        """describe(obj) -> short hover text (detail=False)."""
        self._claim(self.tts, object_type, describe, "Object speech")

    def hover_sfx(self, object_type, sound):
        self._claim(self.hover_sounds, object_type, sound, "Hover sound")

    def state(self, key, provider):
        """provider() -> value for get_state()[key]."""
        self._claim(self.state_providers, key, provider, "State key")

    def spectator(self, key, provider):
        """provider(objects) -> value for the companion snapshot."""
        self._claim(self.spectator_providers, key, provider, "Spectator key")

    def on(self, event, handler, order=run_order.DEFAULT):
        if event not in EVENTS:
            raise ValueError(f"Unknown event {event!r}; known: {', '.join(EVENTS)}")
        self.events[event].append((order, self._next(), handler))

    def slot(self, name, description):
        """Declare a slot on a page this feature owns; other features contribute() to it."""
        if name in self.slot_docs:
            raise ValueError(f"Slot {name!r} is already declared by {self.slot_owners[name]}")
        self.slot_docs[name], self.slot_owners[name] = description, self._current

    def contribute(self, slot, provider, order=run_order.DEFAULT):
        """Add to a slot. The slot may be declared by a feature registered later; build() checks it."""
        self.slots.setdefault(slot, []).append((order, self._next(), provider))

    def expose(self, name, function):
        """Make `engine.<name>(...)` call this feature. Use it for tests and tools, or between paired
        features; prefer events and slots for everything else."""
        self._claim(self.api, name, function, "Engine method")
        self.api_owners[name] = self._current

    def owns(self, *names):
        for name in names:
            if name in self.owners:
                raise ValueError(f"Attribute {name!r} is owned by both {self.owners[name]} and {self._current}")
            self.owners[name] = self._current

    def shop_item(self, kind, buy=None, *, sell=None, market_price=True, owned_text=None, category=None,
                  tools_counter=False):
        """Handle one kind of shop item. category (engine.items.Category) draws its rows with that
        category's frame and symbol; kinds that are not items leave it out. Buy rows of TOOL kinds are on
        the Tools counter; tools_counter=True puts another kind there too.
        buy(item_id) -> response, or None when this feature does not sell that item.
        sell(item_id) -> (base_price, label) after removing one item, a response to refuse, or None when
        the item is unknown; the shop applies the market price, pays and responds.
        owned_text(count) -> buy-row speech that replaces the price text (e.g. "Pickaxe owned."), or None."""
        if buy:
            self._claim(self.shop_buyers, kind, buy, "Shop kind (buy)")
        if sell:
            self._claim(self.shop_sellers, kind, sell, "Shop kind (sell)")
        if owned_text:
            self._claim(self.shop_owned_texts, kind, owned_text, "Shop owned text")
        if not market_price:
            self.fixed_price_kinds.add(kind)
        if category is not None:
            self._claim(self.shop_categories, kind, category, "Shop kind (category)")
        if tools_counter:
            self.shop_tool_counter.add(kind)

    def icon(self, object_type, *, pattern=None, symbol=None, style=None, skip=None, layout_order=None,
             frame=None):
        """Draw object_type with the shared icon frame. style(obj) -> an item (ItemDef or item id) or a
        Category whose frame and symbol to use (engine/items CATEGORY_STYLE), or None to fall back to
        symbol(obj) -> a symbol name from IconRenderer.PATTERNS in a single frame (default: the type);
        pattern(obj) -> explicit rows; skip(obj) -> True leaves the object to its renderer();
        layout_order places it on home/town icon grids; frame(obj) -> None for the shared frame, or
        draw(dotpad, obj, frame, rows) that draws the object's frame in its place (the inventory's
        frame styles, engine/display/icons.py FRAME_STYLES)."""
        self._claim(self.icon_patterns, object_type, pattern, "Icon")
        if frame:
            self.icon_frames[object_type] = frame
        if symbol:
            self.icon_symbols[object_type] = symbol
        if style:
            self.icon_styles[object_type] = style
        if skip:
            self.icon_skips[object_type] = skip
        if layout_order is not None:
            self.icon_layout_order[object_type] = layout_order

    def visual_completion(self, kind, finish):
        """finish() runs from visual_tick once a deferred completion of this kind is due (the last
        traced dots have faded)."""
        self._claim(self.visual_completions, kind, finish, "Visual completion")

    def sound(self, name, file, *, version=None):
        """A sound the browser plays by name (game-audio.js), stored in this feature's folder.
        file is relative to the feature folder, e.g. "audio/splash.mp3"; it must exist under game/ in an
        audio/ folder (the only sound files the server publishes). version is appended as "?v=<version>"
        to make browsers fetch a replaced file. Duplicate names are an error."""
        url = self._sound_url(file, version)
        self._claim(self.sounds, name, url, "Sound")
        self.sound_owners[name] = self._current

    def _sound_url(self, file, version):
        feature = self.features[self._current]
        folder = Path(sys.modules[type(feature).__module__].__file__).resolve().parent
        path = (folder / file).resolve()
        try:
            relative = path.relative_to(GAME_DIR.resolve()).as_posix()
        except ValueError:
            raise ValueError(f"Sound {file!r} of {self._current} is outside game/") from None
        if not path.is_file():
            raise FileNotFoundError(f"Sound file not found for {self._current}: {path}")
        if posixpath.dirname(relative).split("/")[1:2] != ["audio"]:
            raise ValueError(f"Sound {file!r} of {self._current} must be in a feature's audio/ folder")
        return f"/static/features/{relative}" + (f"?v={version}" if version is not None else "")

    def drag_tool(self, name, drop):
        """A tool picked up with a drag_tool:<name> action; drop(x, y) runs for each drag position."""
        self._claim(self.drag_tools, name, drop, "Drag tool")

    def item(self, item):
        """Define an item this feature owns (engine.items.ItemDef). Its count stays where it always was;
        item.store points there. Duplicate ids are an error."""
        self.items.add(item, owner=self._current)

    def icon_alias(self, kind, symbol):
        """Symbol for a non-item kind (items take theirs from their category)."""
        self._claim(self.icon_aliases, kind, symbol, "Icon alias")

    def save_fields(self, *, transient=None, defaults=(), migrate=None, clock=(), clock_maps=()):
        """transient: attribute -> value written into every save and after every load.
        defaults: attributes that older saves may lack; filled from a fresh engine on load.
        migrate(state, fresh): rewrites an older save's state dict in place before defaults are filled;
        fresh is a newly built engine with default values.
        clock: attributes holding a time.monotonic() deadline or None; clock_maps: dicts of such
        deadlines. Both are saved relative to the save time."""
        for key, value in (transient or {}).items():
            self._claim(self.save_transient, key, value, "Transient save field")
        self.save_defaults.extend(defaults)
        self.save_clock.extend(clock)
        self.save_clock_maps.extend(clock_maps)
        if migrate:
            self.save_migrations.append(migrate)

    def _next(self):
        self._sequence += 1
        return self._sequence

    # ---- dispatch (called from core) ----

    def run(self, event, *args, until=None, since=None):
        """Run handlers in order with args; until/since restrict to orders below / at or above a boundary.
        Returns the handlers' results that are not None (end_of_day: notes for the morning speech)."""
        results = []
        for order, _, handler in sorted(self.events[event], key=lambda entry: entry[:2]):
            if (until is None or order < until) and (since is None or order >= since):
                result = handler(*args)
                if result is not None:
                    results.append(result)
        return results

    def _providers(self, slot):
        if slot not in self.slot_docs:
            raise ValueError(f"Unknown slot {slot!r}")
        return [provider for _, _, provider in sorted(self.slots.get(slot, []), key=lambda entry: entry[:2])]

    def collect(self, slot):
        items = []
        for provider in self._providers(slot):
            items.extend(provider())
        return items

    def total(self, slot):
        return sum(provider() for provider in self._providers(slot))

    def draw_slot(self, slot):
        for provider in self._providers(slot):
            provider()

    def page_hook(self, page_id, hook):
        page = self.pages.get(page_id)
        return getattr(page, hook) if page else None

    def icon_grid_pages(self):
        return {page_id for page_id, page in self.pages.items() if page.icon_grid}

    def page_name(self, page_id):
        return self.page_hook(page_id, "name")

    def pointer(self, page_id, kind):
        page = self.pages.get(page_id)
        return page.pointer[kind] if page else None

    def action_for(self, action, before_night_guard):
        """(handler, arg) for an owned action in this phase of the chain, else None."""
        entry, arg = self.actions.get(action), None
        if entry is None and ":" in action:
            prefix, arg = action.split(":", 1)
            entry = self.actions.get(prefix + ":")
        if entry is None or entry[1] != before_night_guard:
            return None
        return entry[0], arg
