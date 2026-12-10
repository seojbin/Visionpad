"""Shared tactile slots and frame/symbol composition (3 rows by 4 columns)."""
from dataclasses import dataclass
import math

from engine.items import Category, Frame, ItemDef, SymbolSet, style_of


@dataclass(frozen=True)
class IconGrid:
    """Twelve 13x11 slots: frames two pins apart across, three pins apart down.

    The bottom row ends on the last pin row; spare vertical space stays above the first row.
    The four columns leave one pin at each side.
    Slot boxes: x 1-13, 16-28, 31-43, 46-58; y 1-11, 15-25, 29-39.
    """
    rows: int = 3
    columns: int = 4
    width: int = 13
    height: int = 11
    gap_x: int = 2

    def slot(self, row, column, screen_width=60, screen_height=40):
        """Centre (x, y) of one slot."""
        margin = (screen_width - self.columns * self.width - (self.columns - 1) * self.gap_x) // 2
        left = margin + column * (self.width + self.gap_x)
        pitch = (screen_height - self.height) // (self.rows - 1) if self.rows > 1 else 0
        top = screen_height - self.height - (self.rows - 1 - row) * pitch if self.rows > 1 else 0
        return left + self.width // 2, top + self.height // 2

    def place(self, objects, screen_width=60, screen_height=40, used_columns=None, bottom=False):
        """Return copies; a restricted grid uses the left columns, never resizes cells.

        bottom=True fills the lowest rows instead (the menu row under a scene)."""
        columns = self.columns if used_columns is None else used_columns
        if not 1 <= columns <= self.columns:
            raise ValueError('Invalid active column count')
        if len(objects) > self.rows * columns:
            raise ValueError('Icon page exceeds grid capacity; paginate its items first')
        if screen_width < self.columns * (self.width + self.gap_x) - self.gap_x or screen_height < self.rows * (self.height + 3) - 3:
            raise ValueError('Display is too small for separated icon frames')
        first_row = self.rows - -(-len(objects) // columns) if bottom and objects else 0
        result = []
        for index, original in enumerate(objects):
            row, col = divmod(index, columns)
            row += first_row
            x, y = self.slot(row, col, screen_width, screen_height)
            obj = dict(original)
            obj.update(x=x, y=y,
                       width=self.width, height=self.height,
                       hit_width=self.width-2, hit_height=self.height-2,
                       grid_row=row, grid_column=col, grid_slot=row*self.columns+col)
            result.append(obj)
        return result


# Pages with a scene above a menu row: the scene keeps to rows 0-SCENE_BOTTOM, a double line at
# DIVIDER_ROWS separates it from the bottom icon row (y 29-39): two touching lines, felt as one thick
# bar (user test 2), two lowered rows below the scene and one above the icon frames.
DIVIDER_ROWS = (26, 27)
SCENE_BOTTOM = 23


class SymbolTable(dict):
    """Canonical symbols; a retired name resolves to the symbol that replaced it.

    Iterating lists only the canonical vocabulary (the icon lab catalogs it); indexing or .get()
    with an old name ("rowan", "chest", "nav_up", ...) returns the replacing symbol's rows.
    """
    def __init__(self, symbols, aliases):
        super().__init__(symbols)
        self.aliases = dict(aliases)
        unknown = set(self.aliases.values()) - set(symbols)
        if unknown:
            raise ValueError(f"Aliases point at unknown symbols: {sorted(unknown)}")

    def canonical(self, name):
        return name if dict.__contains__(self, name) else self.aliases.get(name, name)

    def __missing__(self, name):
        if name in self.aliases:
            return dict.__getitem__(self, self.aliases[name])
        raise KeyError(name)

    def __contains__(self, name):
        return dict.__contains__(self, name) or name in self.aliases

    def get(self, name, default=None):
        return self[name] if name in self else default


SYMBOLS = {
    # At most 9x7 pins: a 13x11 frame leaves an 11x9 interior, one lowered pin around the symbol.
    # Items
    'seed':    ('0011100',
                '0011100',
                '1111111',
                '1111111',
                '1111111',
                '0011100',
                '0011100'),
    'crop':    ('100010001',
                '010010010',
                '001010100',
                '000111000',
                '000010000',
                '000010000',
                '001111100'),
    'fish':    ('001110001',
                '010001011',
                '100000110',
                '100000100',
                '100000110',
                '010001011',
                '001110001'),
    'mineral': ('000010000',
                '000101000',
                '001000100',
                '010000010',
                '001000100',
                '000101000',
                '000010000'),
    'tool':    ('1111111',
                '1111111',
                '0001000',
                '0001000',
                '0001000',
                '0001000',
                '0001000'),
    'water':   ('0001000',
                '0010100',
                '0100010',
                '1000001',
                '1000001',
                '1000001',
                '0111110'),
    'coin':    ('0011100',
                '0100010',
                '1001001',
                '1011101',
                '1001001',
                '0100010',
                '0011100'),
    # Open basket ("U"): the shop row shows gold, bag, tool and page together, and closed outlines
    # of different form are the pairs readers confuse most (Gill & James 1973).
    'bag':     ('100000001',
                '100000001',
                '100000001',
                '100000001',
                '010000010',
                '001000100',
                '000111000'),
    # Places and people
    # Head, neck and shoulders joined into one shape: with a gap under the head it was felt as two objects.
    'person':  ('0011100',
                '0011100',
                '0011100',
                '0001000',
                '0111110',
                '1000001',
                '1111111'),   # bottom closed (user test 2): the body is one closed shape
    'bed':     ('100000000',
                '100000000',
                '111100000',
                '111111111',
                '100000001',
                '100000001'),
    'pot':     ('000111000',
                '111111111',
                '010000010',
                '010000010',
                '010000010',
                '010000010',
                '011111110'),
    'page':    ('1111100',
                '1000110',
                '1000011',
                '1000001',
                '1000001',
                '1000001',
                '1111111'),
    # Direction and state (small solid signs)
    'arrow_up':    ('0001000',
                    '0011100',
                    '0111110',
                    '1111111'),
    'arrow_down':  ('1111111',
                    '0111110',
                    '0011100',
                    '0001000'),
    'arrow_left':  ('0001',
                    '0011',
                    '0111',
                    '1111',
                    '0111',
                    '0011',
                    '0001'),
    'arrow_right': ('1000',
                    '1100',
                    '1110',
                    '1111',
                    '1110',
                    '1100',
                    '1000'),
    'check':   ('00000001',
                '00000011',
                '00000110',
                '10001100',
                '11011000',
                '01110000'),
    # No symbol: the frame alone (ordinary items, unknown kinds).
    'material': (),
}

# Retired symbol names -> the symbol that replaced them (23 names became 14 symbols plus "material").
SYMBOL_ALIASES = {
    'rowan': 'person', 'npc': 'person', 'shop_npc': 'bag',
    'chest': 'page', 'calendar': 'page', 'save': 'page', 'research': 'page',
    'stove': 'pot', 'tools': 'tool',
    'harvest': 'crop', 'plant': 'seed',
    'sell': 'coin', 'buy': 'bag',
    'nav_up': 'arrow_up', 'nav_down': 'arrow_down', 'nav_left': 'arrow_left', 'start': 'arrow_right',
}

# SymbolSet.SMALL: the first drawings, at most 7x5 (SYMBOLS at commit d1cb834, before the frames grew
# to 13x11). arrow_left did not exist yet and 'material' was the same, so both come from SYMBOLS.
SMALL_SYMBOLS = {
    'seed':    ('010',
                '111',
                '010'),
    'crop':    ('10001',
                '01010',
                '00100',
                '00100',
                '01110'),
    'fish':    ('0111001',
                '1000110',
                '1000100',
                '1000110',
                '0111001'),
    'mineral': ('00100',
                '01010',
                '10001',
                '01010',
                '00100'),
    'tool':    ('11111',
                '00100',
                '00100',
                '00100'),
    'water':   ('00100',
                '01010',
                '10001',
                '10001',
                '01110'),
    'coin':    ('01110',
                '10001',
                '10101',
                '10001',
                '01110'),
    'bag':     ('1000001',
                '1000001',
                '1000001',
                '0100010',
                '0011100'),
    'person':  ('01110',
                '01110',
                '00100',
                '11111',
                '10001'),
    'bed':     ('1000000',
                '1110000',
                '1111111',
                '1000001'),
    'pot':     ('0011100',
                '1111111',
                '0100010',
                '0100010',
                '0111110'),
    'page':    ('11110',
                '10011',
                '10001',
                '10001',
                '11111'),
    'arrow_up':    ('00100',
                    '01110',
                    '11111'),
    'arrow_down':  ('11111',
                    '01110',
                    '00100'),
    'arrow_right': ('100',
                    '110',
                    '111',
                    '110',
                    '100'),
    'check':   ('000001',
                '000011',
                '100110',
                '111100',
                '011000'),
}

# SymbolSet.NARROW: user test 2's narrow frame (usertest/usertest2/tools/build_test2.py, its rule
# symbol(name, "narrow")): a symbol at most 7 pins wide keeps its SYMBOLS drawing; a wider one gets a
# 7-wide, 7-tall drawing (that file's TALL: crop, mineral, pot, bag) or, for the wide flat shapes that
# gain nothing from more rows, its SMALL drawing (fish, bed). That rule had no drawing for 'check'
# (8 wide, not one of user test 2's 12 symbols); here it falls back to SYMBOLS like any missing one.
NARROW_SYMBOLS = {
    'crop':    ('1001001',
                '0101010',
                '0011100',
                '0001000',
                '0001000',
                '0001000',
                '0011100'),
    'mineral': ('0001000',
                '0010100',
                '0100010',
                '1000001',
                '0100010',
                '0010100',
                '0001000'),
    'pot':     ('0011100',
                '1111111',
                '0100010',
                '0100010',
                '0100010',
                '0100010',
                '0111110'),
    'bag':     ('1000001',
                '1000001',
                '1000001',
                '1000001',
                '0100010',
                '0100010',
                '0011100'),
    'fish':    SMALL_SYMBOLS['fish'],
    'bed':     SMALL_SYMBOLS['bed'],
}

# Symbol set -> its drawings (engine/items SymbolSet). BIG is SYMBOLS itself; another set holds only
# the drawings it changes and symbol_rows() takes the rest from SYMBOLS. The set picks only which
# drawing of a symbol is used: CATEGORY_STYLE still picks the symbol. Only the inventory's item
# entries use a set other than BIG (engine/config/game.json interaction.inventory.symbol_set).
SYMBOL_SETS = {
    SymbolSet.BIG: SYMBOLS,
    SymbolSet.NARROW: NARROW_SYMBOLS,
    SymbolSet.SMALL: SMALL_SYMBOLS,
}


def symbol_rows(name, symbol_set=SymbolSet.BIG):
    """Rows of one symbol in a set: the set's own drawing, else the BIG one. Retired names resolve
    first (SYMBOL_ALIASES); an unknown symbol gives () (the frame alone), like IconRenderer.PATTERNS.get.
    An unknown set name raises ValueError."""
    drawings = SYMBOL_SETS[SymbolSet(symbol_set)]
    name = name if name in SYMBOLS else SYMBOL_ALIASES.get(name, name)
    return drawings.get(name, SYMBOLS.get(name, ()))


def _radii(obj):
    """Half extents of the outline: on the edge of an odd box (13x11 grid slot), one pin inside an even one."""
    rx = max(2, (int(obj.get('width', 13)) - 1) // 2)
    ry = max(2, (int(obj.get('height', 11)) - 1) // 2)
    return rx, ry


def draw_single(dotpad, obj):
    """One outline around the object box (13x11 pins on the icon grid)."""
    rx, ry = _radii(obj)
    dotpad.draw_box(round(obj['x']), round(obj['y']), 2 * rx, 2 * ry)


def draw_double(dotpad, obj):
    """The single outline plus a second one two pins inside it."""
    draw_single(dotpad, obj)
    rx, ry = _radii(obj)
    dotpad.draw_box(round(obj['x']), round(obj['y']), max(2, 2 * (rx - 2)), max(2, 2 * (ry - 2)))


# Frame style -> drawing; engine/items CATEGORY_STYLE picks the style per item category. Which drawing
# of the symbol goes inside is a separate choice: SYMBOL_SETS (one frame style serves every set).
FRAMES = {Frame.SINGLE: draw_single, Frame.DOUBLE: draw_double}


@dataclass(frozen=True)
class IconSpec:
    frame: Frame = Frame.SINGLE
    symbol: str = 'material'
    pattern: tuple = ()


class IconRenderer:
    """One thin frame plus one filled semantic symbol; optional selection/progress overlays."""
    TYPES = frozenset(('save_slot',))

    # Shared symbol vocabulary (tactile design rules in README.md, sources there).
    # Symbols shown together differ in structure class, not only in outline shape (Gill & James 1973):
    #   solid: seed, arrows | open lines: crop, tool, bed, check, bag | closed: mineral, water, page, pot
    #   closed + feature: fish (tail), coin (centre pin), person (solid head on a closed body)
    # 14 symbols, at most 9x7 pins so a lowered pin always separates them from the 13x11 frame.
    # Small signs (arrows, the person's head, the tool head) may be solid; anything wider is an
    # outline with a lowered interior. Old names (bed's "chest", "rowan", "nav_up" ...) are aliases.
    PATTERNS = SymbolTable(SYMBOLS, SYMBOL_ALIASES)

    def __init__(self, engine):
        self.engine = engine
        self.dotpad = engine.dotpad

    @property
    def types(self):
        """Object types drawn as icons: the built-in set plus feature-registered icons."""
        return self.TYPES | self.engine.registry.icon_patterns.keys()

    def category(self, kind):
        """Symbol name for a non-item kind: a feature's reg.icon_alias, else the kind itself."""
        aliased = self.engine.registry.icon_aliases.get(kind)
        return aliased if aliased else kind or 'material'

    def style(self, ref):
        """(frame, symbol) for an ItemDef, a Category, an item id or category value; else a symbol name
        in a single frame. Items come from engine.registry.items, styles from CATEGORY_STYLE."""
        if isinstance(ref, (ItemDef, Category)):
            return style_of(ref)
        item = self.engine.registry.items.get(ref)
        if item is not None:
            return style_of(item)
        # Not `ref in Category`: a plain string there raises TypeError on Python 3.11 (3.12+ only).
        try:
            return style_of(Category(ref))
        except ValueError:
            return Frame.SINGLE, self.category(ref)

    def spec(self, obj):
        kind = obj.get('type')
        symbol = kind
        frame = Frame.SINGLE
        pattern = ()
        registry = self.engine.registry
        if kind in registry.icon_patterns:
            styled = registry.icon_styles[kind](obj) if kind in registry.icon_styles else None
            if styled is not None:
                frame, symbol = self.style(styled)
                symbol = symbol or 'material'
            elif kind in registry.icon_symbols:
                symbol = registry.icon_symbols[kind](obj)
            if registry.icon_patterns[kind]:
                pattern = registry.icon_patterns[kind](obj)
        elif kind == 'save_slot': symbol = 'save'
        return IconSpec(frame, symbol, pattern)

    def frame(self, obj, shape=Frame.SINGLE):
        """Draw one of the FRAMES styles around the object."""
        FRAMES[Frame(shape)](self.dotpad, obj)

    def pattern(self, x, y, rows):
        self.engine.draw_icon_pattern(x, y, rows)

    def catalog(self, obj, kind):
        frame, symbol = self.style(kind)
        self.frame(obj, frame)
        if symbol:
            self.pattern(obj['x'], obj['y'], self.PATTERNS.get(symbol, ()))

    def draw(self, obj):
        if obj.get('type') not in self.types: return False
        skip = self.engine.registry.icon_skips.get(obj.get('type'))
        if skip and skip(obj):
            return False
        spec = self.spec(obj)
        self.frame(obj, spec.frame)
        rows = spec.pattern or self.PATTERNS.get(spec.symbol, ())
        self.pattern(obj['x'], obj['y'], rows)
        return True


class IconLayout:
    """Page policy over the same twelve virtual slots."""
    PAGES = frozenset(('load_game',))

    def __init__(self, grid=None):
        self.grid = grid or IconGrid()

    def arrange(self, page, objects, width, height, types=IconRenderer.TYPES, layout_order=None, grid_pages=(),
                only=None, bottom=False):
        objects = [dict(o) for o in objects]
        if page not in self.PAGES and page not in grid_pages: return objects
        chosen = [o for o in objects if o.get('type') in types
                  and not o.get('skip_grid')
                  and (only is None or o.get('type') in only)]
        if page in ('home', 'town'):
            order = {
                **(layout_order or {})
            }
            chosen.sort(key=lambda o: order.get(o['type'], 9))
        placed = self.grid.place(chosen, width, height, bottom=bottom)
        by_id = {o['id']: o for o in placed}
        return [by_id.get(o.get('id'), o) for o in objects]
