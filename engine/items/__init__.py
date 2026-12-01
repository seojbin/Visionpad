"""Item registry: one definition per item the player can own.

An item does not hold its count. `Store` points at the engine attribute (and dict keys) where the
count already lives, so the save format is unchanged: the attribute names and keys are save keys
(engine/services/saves.py).

Features register the items they own with `reg.item(ItemDef(...))` in their `register()`; the
registry is `engine.registry.items` (`get(id)`, `by_category(category)`, `all()`).

How an item is drawn comes from its category (`CATEGORY_STYLE`, the one place to change frames,
symbols and inventory pages per category); an item may override the frame or symbol.
"""
from dataclasses import dataclass
from enum import StrEnum, auto


class Category(StrEnum):
    """Declaration order is the inventory order within a page."""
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
    """What selecting the item in the inventory does."""
    NONE = auto()
    EAT = auto()
    USE = auto()


class Frame(StrEnum):
    """Icon frame styles. The values are the frame names engine/display/icons.py always used."""
    SINGLE = "rectangle"
    DOUBLE = "double_rectangle"


@dataclass(frozen=True)
class Store:
    """Path into existing engine state: Store("resources", "seeds", "tomato"), Store("flower_seeds")."""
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
    id: str
    label: str
    category: Category
    store: Store
    action: Action = Action.NONE
    select: str = ""                  # the existing action string run on selection (use_food:<id>, prize:<id>)
    order: int = 0                    # position within its category; ties keep registration order
    frame: "Frame | None" = None      # per-item override of the category frame, rarely used
    symbol: "str | None" = None       # per-item override of the category symbol, rarely used; "" = frame only
    ref: str = ""                     # the config key the item belongs to (recipe, seed or species id)
    hint: "object | None" = None      # hint(engine) -> extra hover speech after the count, or None


@dataclass(frozen=True)
class Style:
    frame: Frame
    symbol: "str | None"              # a symbol from engine/display/icons.py SYMBOLS; None = frame only
    page: int                         # inventory page group


CATEGORY_STYLE = {
    Category.GOLD:    Style(Frame.SINGLE, "coin", 1),
    Category.USABLE:  Style(Frame.DOUBLE, None, 1),
    Category.SUPPLY:  Style(Frame.SINGLE, "tool", 1),
    Category.FOOD:    Style(Frame.DOUBLE, None, 2),
    Category.SEED:    Style(Frame.SINGLE, "seed", 3),
    Category.CROP:    Style(Frame.SINGLE, "crop", 3),
    Category.FISH:    Style(Frame.SINGLE, "fish", 4),
    Category.MINERAL: Style(Frame.SINGLE, "mineral", 5),
    Category.TOOL:    Style(Frame.SINGLE, "tool", 5),
    Category.PRODUCT: Style(Frame.SINGLE, None, 5),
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
    def __init__(self):
        self._items = {}
        self.owners = {}

    def add(self, item, owner=None):
        if not isinstance(item, ItemDef):
            raise TypeError(f"Expected an ItemDef, got {type(item).__name__}")
        if item.id in self._items:
            raise ValueError(f"Item {item.id!r} is already registered by {self.owners.get(item.id)}")
        self._items[item.id] = item
        self.owners[item.id] = owner

    def get(self, item_id, default=None):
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
