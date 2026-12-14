"""Shared tactile slots and frame/symbol composition (3 rows by 4 columns)."""
from dataclasses import dataclass
import math

from engine.items import Category, Frame, FrameStyle, ItemDef, SymbolSet, style_of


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

        bottom=True fills from the bottom row up: the first icons take the bottom row, left to right,
        and the next ones the row above it. A hand resting on the pad's lower edge reaches the icons
        first (user test 2: lists that started at the top row were hard to select)."""
        columns = self.columns if used_columns is None else used_columns
        if not 1 <= columns <= self.columns:
            raise ValueError('Invalid active column count')
        if len(objects) > self.rows * columns:
            raise ValueError('Icon page exceeds grid capacity; paginate its items first')
        if screen_width < self.columns * (self.width + self.gap_x) - self.gap_x or screen_height < self.rows * (self.height + 3) - 3:
            raise ValueError('Display is too small for separated icon frames')
        result = []
        for index, original in enumerate(objects):
            row, col = divmod(index, columns)
            if bottom:
                row = self.rows - 1 - row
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


# ---- Inventory frame styles (engine/items FrameStyle) ----

def _box(obj):
    """(x, y, x0, y0, x1, y1): centre and inclusive frame edges, as draw_single draws them."""
    rx, ry = _radii(obj)
    x, y = round(obj['x']), round(obj['y'])
    return x, y, x - rx, y - ry, x + rx, y + ry


@dataclass(frozen=True)
class ItemArea:
    """The cells of an item grid (the inventory's item area), for the frame styles that draw between
    or around cells. cells: every cell's frame box (left, top, right, bottom), inclusive, page full or
    not; keep_clear: boxes nothing may come within one pin of (the tabs); width: the screen width.
    Gaps, line positions and cross points come from the cells, so every grid gets its own."""
    cells: tuple
    keep_clear: tuple = ()
    width: int = 60

    @staticmethod
    def _gaps(spans):
        """(first, last) pin of every gap between consecutive spans (first, last)."""
        spans = sorted(set(spans))
        return tuple((a[1] + 1, b[0] - 1) for a, b in zip(spans, spans[1:]) if b[0] - 1 >= a[1] + 1)

    @property
    def gap_columns(self):
        return self._gaps((c[0], c[2]) for c in self.cells)

    @property
    def gap_rows(self):
        return self._gaps((c[1], c[3]) for c in self.cells)

    @property
    def line_columns(self):
        """One line per gap column: its middle pin (the left one of an even gap)."""
        return tuple(a + (b - a) // 2 for a, b in self.gap_columns)

    @property
    def line_rows(self):
        return tuple(a + (b - a) // 2 for a, b in self.gap_rows)

    @property
    def bounds(self):
        """(left, top, right, bottom) of all cells."""
        return (min(c[0] for c in self.cells), min(c[1] for c in self.cells),
                max(c[2] for c in self.cells), max(c[3] for c in self.cells))

    @property
    def outward_fits(self):
        """Outward doubled sides of the first and last column stay on the screen."""
        left, _, right, _ = self.bounds
        return left - 1 >= 0 and right + 1 < self.width

    @property
    def cross_points(self):
        """Where four cells meet: every gap line column crossing every gap line row."""
        return tuple((x, y) for y in self.line_rows for x in self.line_columns)

    def content(self):
        """Pins a cell may raise in a frameless style: the largest symbol of any set (centred as
        draw_icon_pattern centres it) and the inner box, per cell."""
        drawings = [rows for table in SYMBOL_SETS.values() for rows in table.values() if rows]
        sw = max(max(map(len, rows)) for rows in drawings)
        sh = max(len(rows) for rows in drawings)
        boxes = []
        for left, top, right, bottom in self.cells:
            x, y = (left + right) // 2, (top + bottom) // 2
            boxes.append((x - sw // 2, y - sh // 2, x - sw // 2 + sw - 1, y - sh // 2 + sh - 1))
            boxes.append(inner_box(left, top, right, bottom))
        return boxes

    def cross_arm(self, longest=5):
        """The longest arm, at most `longest`, whose crosses keep at least one lowered pin from every
        symbol, inner box and tab (and from each other), and stay inside the item area."""
        left, top, right, bottom = self.bounds
        blocked = self.content() + list(self.keep_clear)
        for arm in range(longest, 0, -1):
            crosses = [cross_pins(x, y, arm) for x, y in self.cross_points]
            pins = set().union(*crosses) if crosses else set()
            if any(not (left <= x <= right and top <= y <= bottom) for x, y in pins):
                continue
            if any(l - 1 <= x <= r + 1 and t - 1 <= y <= b + 1 for x, y in pins for l, t, r, b in blocked):
                continue
            if any(abs(x - u) <= 1 and abs(y - v) <= 1 for i, a in enumerate(crosses) for b in crosses[i + 1:]
                   for x, y in a for u, v in b):
                continue
            return arm
        return 0


def inner_box(left, top, right, bottom, inset_x=2):
    """The double frame's inner box for a frame box: two pins inside it (inset_x across)."""
    rx, ry = (right - left) // 2, (bottom - top) // 2
    x, y = left + rx, top + ry
    ix, iy = max(1, rx - inset_x), max(1, ry - 2)
    return x - ix, y - iy, x + ix, y + iy


def _draw_inner(dotpad, obj, inset_x=2):
    """The inner box of a double frame (draw_double's second outline), inset_x pins in across."""
    _, _, x0, y0, x1, y1 = _box(obj)
    l, t, r, b = inner_box(x0, y0, x1, y1, inset_x)
    dotpad.draw_box((l + r) / 2, (t + b) / 2, r - l, b - t)


def _sides(dotpad, x0, x1, xs, y0, y1):
    """Top and bottom line from x0 to x1, vertical lines at every x in xs from y0 to y1."""
    dotpad.draw_line(x0, y0, x1, y0)
    dotpad.draw_line(x0, y1, x1, y1)
    for x in xs:
        dotpad.draw_line(x, y0, x, y1)


def item_single(dotpad, obj, frame, rows, area):
    """The item frames as they always were (FRAMES)."""
    FRAMES[Frame(frame)](dotpad, obj)


def double_side_lines(x0, x1, area):
    """FrameStyle.DOUBLE_SIDE's vertical lines for a frame from x0 to x1: both sides doubled inward."""
    return x0, x0 + 1, x1 - 1, x1


def double_side_out_lines(x0, x1, area):
    """FrameStyle.DOUBLE_SIDE_OUT's vertical lines: both sides doubled outward (x0-1, x1+1), except the
    outer edge of the first and last column, doubled inward (x0+1 / x1-1) when the area's outward lines
    would leave the screen (ItemArea.outward_fits)."""
    left, _, right, _ = area.bounds
    outward = area.outward_fits
    return (x0, x0 - 1 if outward or x0 != left else x0 + 1,
            x1, x1 + 1 if outward or x1 != right else x1 - 1)


def item_double_side(dotpad, obj, frame, rows, area):
    """Both vertical sides drawn twice, growing inward (x0, x0+1, x1-1, x1); top and bottom one line.
    The inner box moves one pin further in across, so a lowered pin stays between it and the sides."""
    _, _, x0, y0, x1, y1 = _box(obj)
    _sides(dotpad, x0, x1, double_side_lines(x0, x1, area), y0, y1)
    if Frame(frame) == Frame.DOUBLE:
        _draw_inner(dotpad, obj, inset_x=3)


def item_double_side_out(dotpad, obj, frame, rows, area):
    """Both vertical sides doubled outward (x0-1, x1+1): neighbours join through the gap into one solid
    bar. When the area's first or last column cannot go outward (area.outward_fits), the outer edge of
    the first and last column is doubled inward (x0+1 / x1-1) and every inner box moves one pin further
    in across, so inner boxes look alike on the page."""
    _, _, x0, y0, x1, y1 = _box(obj)
    _sides(dotpad, x0, x1, double_side_out_lines(x0, x1, area), y0, y1)
    if Frame(frame) == Frame.DOUBLE:
        _draw_inner(dotpad, obj, inset_x=2 if area.outward_fits else 3)


def item_frameless(dotpad, obj, frame, rows, area):
    """No frame. A double-framed item keeps its inner box, and an item without a symbol shows that
    same box, so every slot has something to feel."""
    if Frame(frame) == Frame.DOUBLE or not rows:
        _draw_inner(dotpad, obj)


def area_lattice(dotpad, area):
    """Lines in the gaps between cells across the whole item area, a # grid with no outer border."""
    left, top, right, bottom = area.bounds
    for x in area.line_columns:
        dotpad.draw_line(x, top, x, bottom)
    for y in area.line_rows:
        dotpad.draw_line(left, y, right, y)


def cross_pins(x, y, arm):
    return {(x + d, y) for d in range(-arm, arm + 1)} | {(x, y + d) for d in range(-arm, arm + 1)}


def _crosses(dotpad, area, arm):
    for x, y in area.cross_points:
        for px, py in sorted(cross_pins(x, y, arm)):
            dotpad.set_dot(px, py)


def area_cross(dotpad, area):
    """A short + (arm 2) where four cells meet."""
    _crosses(dotpad, area, 2)


def area_cross_mid(dotpad, area):
    """A + where four cells meet with the longest arm that keeps one lowered pin from every symbol,
    inner box and tab (ItemArea.cross_arm, at most 5)."""
    _crosses(dotpad, area, area.cross_arm())


@dataclass(frozen=True)
class FrameStyleDrawing:
    """One frame style: item(dotpad, obj, frame, rows, area) draws an item's frame in place of FRAMES
    (frame: its Frame; rows: its symbol, () for none); area(dotpad, area) draws between the cells,
    once per page, or is None; side_lines(x0, x1, area) -> the x of every vertical frame line of a cell
    from x0 to x1, or None for the styles whose sides are the plain frame's (or none)."""
    item: object
    area: object = None
    side_lines: object = None


def symbols_too_wide(style, area, drawings):
    """{symbol name: its raised width} for the drawings ({name: rows}) that would not keep one lowered
    pin from a vertical frame line of `style` in some cell of `area` (centred as draw_icon_pattern
    centres them). Empty when every drawing fits; the inventory refuses a style that leaves it not empty."""
    lines = FRAME_STYLES[FrameStyle(style)].side_lines
    if lines is None:
        return {}
    result = {}
    for name, rows in drawings.items():
        columns = [i for i in range(max(map(len, rows), default=0)) if any(r[i:i + 1] == "1" for r in rows)]
        if not columns:
            continue
        shift = max(map(len, rows)) // 2
        for left, _, right, _ in area.cells:
            x = (left + right) // 2
            first, last = x - shift + columns[0], x - shift + columns[-1]
            xs = lines(left, right, area)
            inner_left = max(v for v in xs if v < x)
            inner_right = min(v for v in xs if v > x)
            if first <= inner_left + 1 or last >= inner_right - 1:
                result[name] = columns[-1] - columns[0] + 1
                break
    return result


# Frame style -> drawing (engine/items FrameStyle). The inventory's item area follows
# engine/config/game.json interaction.inventory.frame_style; every other page's icon grid follows
# interaction.icons.frame_style (IconRenderer.page_area). The symbols inside come from SYMBOL_SETS as before.
FRAME_STYLES = {
    FrameStyle.SINGLE: FrameStyleDrawing(item_single),
    FrameStyle.DOUBLE_SIDE: FrameStyleDrawing(item_double_side, side_lines=double_side_lines),
    FrameStyle.DOUBLE_SIDE_OUT: FrameStyleDrawing(item_double_side_out, side_lines=double_side_out_lines),
    FrameStyle.NONE: FrameStyleDrawing(item_frameless),
    FrameStyle.LATTICE: FrameStyleDrawing(item_frameless, area_lattice),
    FrameStyle.CROSS: FrameStyleDrawing(item_frameless, area_cross),
    FrameStyle.CROSS_MID: FrameStyleDrawing(item_frameless, area_cross_mid),
}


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
        self.check_frame_fit(getattr(engine, 'icon_frame_style', FrameStyle.SINGLE))

    @staticmethod
    def check_frame_fit(style):
        """Refuse (at load) an interaction.icons.frame_style whose doubled sides leave too little room in
        the 13 x 11 grid slots for the shared symbols (one lowered pin each side): double_side."""
        grid = IconGrid()
        rx, ry = (grid.width - 1) // 2, (grid.height - 1) // 2
        cells = tuple((x - rx, y - ry, x + rx, y + ry)
                      for x, y in (grid.slot(r, c) for r in range(grid.rows) for c in range(grid.columns)))
        too_wide = symbols_too_wide(style, ItemArea(cells), dict(SYMBOLS))
        if too_wide:
            names = ", ".join(f"{name} ({width} pins)" for name, width in sorted(too_wide.items()))
            raise ValueError(f"engine/config/game.json interaction.icons.frame_style: {str(style)!r} leaves too "
                             f"little room in the 13 x 11 icon frames for {names}; choose another style")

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

    def _shown(self, obj):
        """The object is drawn as an icon (its type is one, and its feature does not skip it)."""
        if obj.get('type') not in self.types:
            return False
        skip = self.engine.registry.icon_skips.get(obj.get('type'))
        return not (skip and skip(obj))

    def _own_frame(self, obj):
        """The feature's frame drawing for this object (the inventory's item entries), or None."""
        framer = self.engine.registry.icon_frames.get(obj.get('type'))
        return framer(obj) if framer else None

    def page_area(self, objects):
        """The icon grid area of a page for interaction.icons.frame_style: a PageArea over the shared
        grid's rows that hold an icon, across all of its columns (so empty slots in those rows are
        framed as empty cells, as the inventory frames every cell), or None when the style is SINGLE or
        no icon sits on a grid slot. Icons that draw their own frame (the inventory's entries) and
        icons off the grid (the map's guide button) are left out and keep their frames. On a page with
        a scene the divider band above the menu row is kept clear."""
        style = getattr(self.engine, 'icon_frame_style', FrameStyle.SINGLE)
        if FrameStyle(style) == FrameStyle.SINGLE:
            return None
        grid = IconGrid()
        width, height = self.dotpad.width, self.dotpad.height
        slots = {grid.slot(r, c, width, height): (r, c) for r in range(grid.rows) for c in range(grid.columns)}
        members, rows = set(), set()
        for obj in objects:
            if obj.get('x') is None or not self._shown(obj) or self._own_frame(obj):
                continue
            slot = slots.get((obj['x'], obj['y']))
            if slot is None or (obj.get('width'), obj.get('height')) != (grid.width, grid.height):
                continue
            members.add(obj['id'])
            rows.add(slot[0])
        if not members:
            return None
        rx, ry = (grid.width - 1) // 2, (grid.height - 1) // 2
        cells = tuple((x - rx, y - ry, x + rx, y + ry)
                      for (x, y), (r, _) in sorted(slots.items(), key=lambda s: s[1]) if r in rows)
        keep_clear = ()
        if self.engine.registry.page_hook(self.engine.current_page, 'scene') is not None:
            keep_clear = ((0, 0, width - 1, DIVIDER_ROWS[-1]),)
        return PageArea(FrameStyle(style), ItemArea(cells, keep_clear=keep_clear, width=width), frozenset(members))

    def draw_area(self, page_area):
        """The style's lines between the cells (lattice, crosses), once per page; nothing for the rest."""
        if page_area is not None and FRAME_STYLES[page_area.style].area:
            FRAME_STYLES[page_area.style].area(self.dotpad, page_area.area)

    def draw(self, obj, page_area=None):
        """Draw one icon: the feature's own frame if it has one, the page's frame style if the icon is in
        page_area (IconRenderer.page_area), else the shared frame (FRAMES); then its symbol."""
        if not self._shown(obj):
            return False
        spec = self.spec(obj)
        rows = spec.pattern or self.PATTERNS.get(spec.symbol, ())
        draw_frame = self._own_frame(obj)
        if draw_frame:
            draw_frame(self.dotpad, obj, spec.frame, rows)
        elif page_area is not None and obj.get('id') in page_area.members:
            FRAME_STYLES[page_area.style].item(self.dotpad, obj, spec.frame, rows, page_area.area)
        else:
            self.frame(obj, spec.frame)
        self.pattern(obj['x'], obj['y'], rows)
        return True


@dataclass(frozen=True)
class PageArea:
    """One page's icon grid under a frame style (IconRenderer.page_area): the style, its ItemArea and
    the ids of the icons drawn in that style."""
    style: FrameStyle
    area: ItemArea
    members: frozenset


class IconLayout:
    """Page policy over the same twelve virtual slots."""
    PAGES = frozenset(('load_game',))

    def __init__(self, grid=None):
        self.grid = grid or IconGrid()

    def arrange(self, page, objects, width, height, types=IconRenderer.TYPES, layout_order=None, grid_pages=(),
                only=None, bottom=True):
        """Place a grid page's icons, filling from the bottom row up (IconGrid.place). Every grid page
        does: the menu row under a scene and lists such as seeds, shop goods or Rowan's crops."""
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
