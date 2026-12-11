"""Item registry: one definition per item the player can own.

An item does not hold its count. `Store` points at the engine attribute (and dict keys) where the
count already lives, so the save format is unchanged: the attribute names and keys are save keys
(engine/services/saves.py).

Features register the items they own with `reg.item(ItemDef(...))` in their `register()`; the
registry is `engine.registry.items` (`get(id)`, `by_category(category)`, `all()`).

How an item is drawn comes from its category (`CATEGORY_STYLE`, the one place to change frames,
symbols and inventory pages per category); an item may override the frame or symbol.

What each part does
    Category, Action, Frame   Fixed vocabularies (enums) the other parts use.
    SymbolSet                 Which drawings of the symbols (big, narrow, small); inventory items only.
    FrameStyle                How the inventory's item area is framed (single, double_side, ...).
    Store                     Where an item's count lives; reads and changes it.
    ItemDef                   One item: id, label, category, Store, and what selecting it does.
    Style, CATEGORY_STYLE     Per category: frame, symbol and inventory page group.
    style_of()                ItemDef or Category -> (frame, symbol), item overrides first.
    ItemRegistry              All ItemDefs by id; filled by reg.item(), read by the users below.

How they connect
    game/<feature>/feature.py   register_items(): reg.item(ItemDef(..., store=Store(...)))
        -> engine/core/registry.py  Registry.item() adds it to Registry.items (an ItemRegistry)
    Users of engine.registry.items:
        game/inventory/feature.py   pages: CATEGORY_STYLE page groups, counts from item.store,
                                    speech from label and hint, selection from item.select
        engine/display/icons.py     IconRenderer.style() -> style_of() -> FRAMES[frame] + symbol
                                    (objects reach it through reg.icon(style=...)); the inventory
                                    draws that symbol from SYMBOL_SETS[engine.inventory_symbol_set]
        game/shop/feature.py        rows of a kind declared with reg.shop_item(category=...) are
                                    drawn in that category's style; TOOL kinds go on the Tools counter
        game/village/quests.py      Rowan's request catalog by category; counts through item.store
"""
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum, auto


class Category(StrEnum):
    """Kind of item. Decides its look and inventory page (CATEGORY_STYLE); declaration order is the
    inventory order within a page. Values are lowercase names ("food"), so a Category compares equal
    to its string."""
    GOLD = auto()
    USABLE = auto()
    SUPPLY = auto()
    FOOD = auto()
    SEED = auto()
    CROP = auto()
    FISH = auto()
    MINERAL = auto()
    TOOL = auto()
    PRODUCT = auto()


class Action(StrEnum):
    """What selecting the item in the inventory does: nothing, eat (food) or use (prize goods).
    The actual action string the inventory runs is ItemDef.select."""
    NONE = auto()
    EAT = auto()
    USE = auto()


class Frame(StrEnum):
    """Icon frame styles; engine/display/icons.py FRAMES maps each to its drawing function. The values
    are the frame names icons.py always used, so older callers passing "rectangle" still work."""
    SINGLE = "rectangle"
    DOUBLE = "double_rectangle"


class SymbolSet(StrEnum):
    """Drawings of the symbols; engine/display/icons.py SYMBOL_SETS maps each to its drawings. The set
    picks only which drawing of a symbol is used; CATEGORY_STYLE still picks the symbol. Chosen for
    the inventory's item entries by engine/config/game.json interaction.inventory.symbol_set.
        BIG     the game's drawings (SYMBOLS, at most 9x7); every other page always uses these
        NARROW  user test 2's narrow-frame drawings: the symbols wider than 7 pins redrawn 7 wide
                (crop, mineral, pot, bag 7x7; fish, bed 7x5 from SMALL)
        SMALL   the first drawings, before the frames grew (commit d1cb834, at most 7x5)"""
    BIG = "big"
    NARROW = "narrow"
    SMALL = "small"


class FrameStyle(StrEnum):
    """How an icon grid is framed; engine/display/icons.py FRAME_STYLES maps each to its drawing.
    Chosen by engine/config/game.json interaction.inventory.frame_style for the inventory's item area (the
    tabs keep their boxes) and interaction.icons.frame_style for every other page's icon grid. Double-framed items keep
    their inner box in every style.
        SINGLE           the item frames as they always were (Frame.SINGLE / Frame.DOUBLE)
        DOUBLE_SIDE      the vertical sides drawn twice, growing inward (x0, x0+1, x1-1, x1)
        DOUBLE_SIDE_OUT  the vertical sides doubled outward (x0-1, x1+1), so neighbours join through
                         the gap into one solid bar; where that would leave the screen, the outer edge
                         of the first and last column is doubled inward instead
        NONE             no frames
        LATTICE          no frames; lines in the gaps between cells, no outer border
        CROSS            no frames; a short + (arm 2) where four cells meet
        CROSS_MID        like CROSS with the longest arm that keeps one lowered pin from every symbol,
                         inner box and tab (at most 5)
    In the frameless styles an item without a symbol shows the double frame's inner box alone."""
    SINGLE = "single"
    DOUBLE_SIDE = "double_side"
    DOUBLE_SIDE_OUT = "double_side_out"
    NONE = "none"
    LATTICE = "lattice"
    CROSS = "cross"
    CROSS_MID = "cross_mid"


@dataclass(frozen=True)
class Store:
    """Path into existing engine state: Store("resources", "seeds", "tomato"), Store("flower_seeds").

    The first name is an engine attribute (a save key); further names are dict keys inside it. The
    Store holds no count itself, so saves and old code that write the attribute directly stay valid."""
    path: tuple[str, ...]

    def __init__(self, *path):
        if not path or not all(isinstance(key, str) and key for key in path):
            raise ValueError(f"Store needs an attribute name and optional dict keys, got {path!r}")
        object.__setattr__(self, "path", tuple(path))

    def location(self, engine):
        """(container, key): the engine itself and the attribute name, or the innermost dict and its key."""
        if len(self.path) == 1:
            return engine, self.path[0]
        container = getattr(engine, self.path[0])
        for key in self.path[1:-1]:
            container = container[key]
        return container, self.path[-1]

    def get(self, engine) -> int:
        """The current count; a missing dict key counts as 0."""
        container, key = self.location(engine)
        if container is engine:
            return int(getattr(engine, key))
        return int(container.get(key, 0))

    def add(self, engine, n: int) -> None:
        """Change the count in place (no events, no sounds): the same as writing the attribute directly."""
        container, key = self.location(engine)
        if container is engine:
            setattr(engine, key, getattr(engine, key) + n)
        else:
            container[key] = container.get(key, 0) + n


@dataclass(frozen=True)
class ItemDef:
    """One item the player can own. Created by the feature that owns the item and registered with
    reg.item(); read by the inventory, icons, shop and Rowan's requests (see the module docstring)."""
    id: str                           # unique; also the inventory object id "inventory_<id>" (kept from before)
    label: str                        # spoken name in the inventory
    category: Category                # look and inventory page, through CATEGORY_STYLE
    store: Store                      # where the count lives
    action: Action = Action.NONE      # kind of selection; the string that runs is `select`
    select: str = ""                  # the existing action string run on selection (use_food:<id>, prize:<id>)
    order: int = 0                    # position within its category; ties keep registration order
    frame: "Frame | None" = None      # per-item override of the category frame, rarely used
    symbol: "str | None" = None       # per-item override of the category symbol, rarely used; "" = frame only
    ref: str = ""                     # the config key the item belongs to (recipe, seed or species id)
    hint: "Callable | None" = None    # hint(engine) -> extra hover speech after the count, or None


@dataclass(frozen=True)
class Style:
    """How one category looks and where it goes in the inventory (one row of CATEGORY_STYLE)."""
    frame: Frame
    symbol: "str | None"              # a symbol from engine/display/icons.py SYMBOLS; None = frame only
    page: int                         # inventory page group


# The one place to change a category's frame, symbol or inventory page. Read through style_of() by
# the icons and directly by the inventory for page groups. Categories sharing a page number share a
# group of pages, one inventory tab (game/inventory TABS: food with gold first, seeds and crops,
# minerals and fish, tools and special supplies); each group starts on a new page.
CATEGORY_STYLE = {
    Category.GOLD:    Style(Frame.SINGLE, "coin", 1),
    Category.USABLE:  Style(Frame.DOUBLE, None, 4),
    Category.SUPPLY:  Style(Frame.SINGLE, "tool", 4),
    Category.FOOD:    Style(Frame.DOUBLE, None, 1),
    Category.SEED:    Style(Frame.SINGLE, "seed", 2),
    Category.CROP:    Style(Frame.SINGLE, "crop", 2),
    Category.FISH:    Style(Frame.SINGLE, "fish", 3),
    Category.MINERAL: Style(Frame.SINGLE, "mineral", 3),
    Category.TOOL:    Style(Frame.SINGLE, "tool", 4),
    Category.PRODUCT: Style(Frame.SINGLE, None, 4),
}


def style_of(item_or_category):
    """(frame, symbol) for an ItemDef (its overrides first) or a Category."""
    if isinstance(item_or_category, ItemDef):
        base = CATEGORY_STYLE[item_or_category.category]
        frame = item_or_category.frame or base.frame
        # A frame override without a symbol override keeps the category symbol.
        symbol = item_or_category.symbol if item_or_category.symbol is not None else base.symbol
        return frame, symbol or None
    base = CATEGORY_STYLE[Category(item_or_category)]
    return base.frame, base.symbol


class ItemRegistry:
    """All registered items by id. One instance per engine, at engine.registry.items; filled while
    features register and read-only afterwards."""
    def __init__(self):
        self._items = {}
        self.owners = {}              # item id -> name of the feature that registered it

    def add(self, item, owner=None):
        """Register an ItemDef (called by Registry.item). A second item with the same id raises."""
        if not isinstance(item, ItemDef):
            raise TypeError(f"Expected an ItemDef, got {type(item).__name__}")
        if item.id in self._items:
            raise ValueError(f"Item {item.id!r} is already registered by {self.owners.get(item.id)}")
        self._items[item.id] = item
        self.owners[item.id] = owner

    def get(self, item_id, default=None):
        """The ItemDef with this id, or default."""
        return self._items.get(item_id, default)

    def all(self):
        """Every item, in registration order."""
        return list(self._items.values())

    def by_category(self, category):
        """Items of one category, by `order` then registration order."""
        category = Category(category)
        return sorted((item for item in self._items.values() if item.category == category),
                      key=lambda item: item.order)

    def __contains__(self, item_id):
        return item_id in self._items

    def __len__(self):
        return len(self._items)
