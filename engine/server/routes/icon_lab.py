"""Icon lab for user testing: the pattern catalog and frames composed with the game's own drawing code.

GET /icon-lab serves the page; it never touches the running game's state. Items and inventory pages
are drawn by a separate scratch engine in a temporary save folder (lab_engine()).
"""
import importlib
import inspect
import pkgutil
import re
import sys
import tempfile
from pathlib import Path
from importlib import import_module
from types import SimpleNamespace
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

import game
from engine.config import load_config
from engine.core.engine import GameEngine
from engine.core.render import Rendering
from engine.display import tactile
from engine.display.dotpad import DotPad
from engine.display.icons import FRAMES, IconGrid, IconRenderer
from engine.items import Category, Frame, style_of
from engine.tools import tactile_audit
from engine.paths import WEB_DIR


router = APIRouter()

WIDTH, HEIGHT, TIME_WIDTH, TIME_HEIGHT = 60, 40, 40, 4
ROW = re.compile(r"[01]+")


def is_rows(value):
    return (isinstance(value, (tuple, list)) and 0 < len(value) <= HEIGHT
            and all(isinstance(row, str) and ROW.fullmatch(row) and len(row) <= WIDTH for row in value))


def defines(module, attr):
    """True when the module assigns `attr` at top level itself (not only imports it)."""
    try:
        source = inspect.getsource(module)
    except (OSError, TypeError):
        return False
    return re.search(rf"^{re.escape(attr)}\s*[:=]", source, re.MULTILINE) is not None


def module_tables(module):
    """Module-level pattern tables: dicts named *PATTERNS and single drawings named *_PATTERN."""
    for attr, value in vars(module).items():
        # Aliases of the shared table (village's PATTERNS) are listed once, as shared icons.
        if attr.endswith("PATTERNS") and isinstance(value, dict) and value is not IconRenderer.PATTERNS:
            yield attr, value
        elif attr.endswith("_PATTERN") and is_rows(value):
            yield attr, value


def table_rows(attr, value):
    """(name, rows) for every pattern in a table: name -> rows, or name -> {sub: rows}."""
    if not isinstance(value, dict):
        yield attr.removesuffix("_PATTERN").lower(), list(value)
        return
    for key, rows in value.items():
        if is_rows(rows):
            yield str(key), list(rows)
        elif isinstance(rows, dict):
            for sub, inner in rows.items():
                if is_rows(inner):
                    yield f"{key}/{sub}", list(inner)


def pet_drawings():
    """The large pet drawings as the pet page draws them (shapes.drawing: fur texture applied)."""
    from game.pets import shapes
    for species, poses in shapes.DETAIL.items():
        for pose in poses:
            yield f"{species}/{pose}", list(shapes.drawing(species, pose))


# Tables the game keeps for other uses (hit tests) but no longer draws, and what it draws instead:
# (module, attribute) -> (group, source, drawings()).
DRAWN_INSTEAD = {
    ("game.pets.patterns", "DETAIL_PATTERNS"): ("pets · shapes.drawing", "game/pets/shapes.py", pet_drawings),
}


def feature_tables():
    """(module name, attr, table) once per table object, under the module that defines it."""
    found = {}
    for info in pkgutil.walk_packages(game.__path__, game.__name__ + "."):
        if ".tests" in info.name:
            continue
        module = import_module(info.name)
        for attr, value in module_tables(module):
            owner = found.get(id(value))
            # A table imported into another module (pets.feature imports pets.patterns) is listed
            # once, under the module that assigns it.
            if owner is None or (not defines(owner[0], attr) and defines(module, attr)):
                found[id(value)] = (module, attr, value)
    return [(module.__name__, attr, value) for module, attr, value in found.values()]


def catalog():
    entries = []
    for name, rows in IconRenderer.PATTERNS.items():
        entry = {"group": "shared icons", "source": "engine/display/icons.py", "name": name, "rows": list(rows)}
        if not rows:
            entry["frame_only"] = True      # "material": no symbol, the frame alone
        entries.append(entry)
    for module_name, attr, value in feature_tables():
        feature = module_name.split(".")[1]
        replacement = DRAWN_INSTEAD.get((module_name, attr))
        if replacement:
            group, source, drawings = replacement
            entries.extend({"group": group, "source": source, "name": name, "rows": rows} for name, rows in drawings())
            continue
        for name, rows in table_rows(attr, value):
            entries.append({"group": f"{feature} · {attr}", "source": module_name.replace(".", "/") + ".py",
                            "name": name, "rows": rows})
    config = load_config("game")
    for section, items in config.items():
        if not isinstance(items, dict):
            continue
        for key, item in items.items():
            if isinstance(item, dict) and is_rows(item.get("icon")):
                entries.append({"group": f"game.json · {section}", "source": "engine/config/game.json",
                                "name": key, "rows": list(item["icon"])})
    return entries


_lab = None


def lab_engine():
    """A scratch GameEngine (temporary save folder) holding the registered items, one of each stocked.

    It is separate from the game the server is running, so drawing items and inventory pages here never
    changes the player's game or saves."""
    global _lab
    if _lab is None:
        folder = tempfile.TemporaryDirectory(prefix="icon-lab-")
        engine = GameEngine(load_config("game"), save_dir=folder.name)
        for item in engine.registry.items.all():
            if item.store.get(engine) < 1:
                item.store.add(engine, 1)
        engine.set_page("inventory")
        _lab = (engine, folder)
    return _lab[0]


def reload_game_code():
    """Re-import the game/ package and its feature modules and rebuild the scratch engine, so edited
    patterns, drawings and item definitions show without restarting the server.

    The game the server is running keeps the code it started with; restart the server to play edited
    code. A module that fails to import raises here and the lab answers with the error."""
    global _lab, _game_pages
    if _lab is not None:
        _lab[1].cleanup()
        _lab = None
    _game_pages = None
    _exemptions.clear()
    for name in [name for name in sys.modules if name.startswith(game.__name__ + ".")]:
        module = sys.modules.pop(name)
        # A .pyc is trusted when the source's size and whole-second mtime match, so an edit saved within
        # the same second at the same length would load the old code; drop the cached bytecode.
        cached = getattr(module, "__cached__", None)
        if cached:
            Path(cached).unlink(missing_ok=True)
    importlib.reload(game)              # in place: load_features() (engine/core/engine.py) sees the new ENABLED
    entries = catalog()                 # imports every feature module again
    items = item_catalog()              # a new scratch engine registers the items again
    return {"patterns": len(entries), "items": len(items)}


def item_symbol(item):
    """(frame, rows) the game draws for an item: style_of() picks the frame and the shared symbol."""
    frame, symbol = style_of(item)
    return frame, tuple(IconRenderer.PATTERNS.get(symbol, ())) if symbol else ()


def item_catalog():
    """Every registered item, grouped by Category in inventory order, with the frame and symbol it shows."""
    items = lab_engine().registry.items
    entries = []
    for category in Category:
        for item in items.by_category(category):
            frame, rows = item_symbol(item)
            owner = items.owners.get(item.id) or "?"
            entries.append({"group": f"items · {category}", "name": item.label, "item": item.id,
                            "frame": str(frame), "symbol": style_of(item)[1] or "", "rows": list(rows),
                            "frame_only": not rows, "source": f"game/{owner}/feature.py"})
    return entries


class Item(BaseModel):
    name: str = ""
    rows: list[str] = Field(default_factory=list)
    item: str = ""          # a registered item id: drawn with its own frame and symbol, rows are ignored
    # The catalog entry (group, name) the rows were loaded from, while unedited: the drawing then gets the
    # audit's exemptions for where the game draws it (game_exemption()); free-editor patterns get none.
    entry: tuple[str, str] | None = None

    @field_validator("rows")
    @classmethod
    def check_rows(cls, rows):
        if rows and not is_rows(rows):
            raise ValueError(f"rows must be 1-{HEIGHT} strings of 0/1, at most {WIDTH} long")
        return rows


NO_FRAME = "none"


def frame_choices():
    """The frame selector: "none" plus every Frame style, so a frame added to engine/items shows up here."""
    return [{"value": NO_FRAME, "label": "none"}] + [
        {"value": frame.value, "label": frame.name.lower().replace("_", " ")} for frame in Frame]


class RenderRequest(BaseModel):
    layout: Literal["grid", "single", "inventory"] = "single"
    frame: str = Frame.SINGLE.value     # a Frame value, or "none"; registered items keep their own frame
    items: list[Item] = Field(default_factory=list, max_length=12)
    page: int = Field(default=0, ge=0)      # inventory layout: page index, counted across all tabs
    tab: int | None = None                  # inventory layout: open this tab (game/inventory TABS key)

    @field_validator("tab")
    @classmethod
    def check_tab(cls, tab):
        from game.inventory.feature import TABS
        if tab is not None and tab not in TABS:
            raise ValueError(f"tab must be one of {list(TABS)}")
        return tab

    @field_validator("frame")
    @classmethod
    def check_frame(cls, frame):
        if frame != NO_FRAME and frame not in {f.value for f in Frame}:
            raise ValueError(f"frame must be {NO_FRAME!r} or one of {[f.value for f in Frame]}")
        return frame


class LabHost:
    """The parts of GameEngine that icon drawing and tactile.SymbolTrace use, on a fresh 60 x 40 pad."""
    def __init__(self):
        self.dotpad = DotPad(WIDTH, HEIGHT)
        self.registry = SimpleNamespace(renderers={})
        self.icons = IconRenderer(self)

    def draw_icon_pattern(self, x, y, rows):
        Rendering.draw_icon_pattern(self, x, y, rows)

    # SymbolTrace wraps every symbol-drawing method; the lab only draws icon patterns.
    def draw_solid_pattern(self, *args, **kwargs):
        raise NotImplementedError

    draw_triangle = draw_filled_square = draw_solid_pattern


# Rule-check object types: a framed drawing is checked like the game's framed icons (tactile_audit
# ICON_TYPES), a drawing without a frame like a selectable scene shape (tactile_audit ISOLATED_TYPES).
LAB_ICON = "lab_icon"
LAB_SHAPE = "lab_shape"

_game_pages = None      # tactile_audit.rendered_pages(), rebuilt after a reload
_exemptions = {}        # catalog (group, name) -> list of reasons, or None when the rules apply in full


def game_exemption(entry, rows):
    """Reasons tactile_audit lets this catalog drawing be filled, or None.

    The drawing gets an exemption only when the game draws exactly these dots on at least one audit
    page and the audit exempts it on every page where it appears (filled_by_design object or a
    SOLID_PAGES page). A drawing the audit never sees, or sees without an exemption, gets none."""
    global _game_pages
    if entry not in _exemptions:
        known = {(e["group"], e["name"]): e["rows"] for e in catalog()}.get(entry)
        reasons = None
        if known:
            if _game_pages is None:
                _game_pages = tactile_audit.rendered_pages()
            found = tactile_audit.filled_exemption(known, _game_pages)
            if found and all(reason for _, reason in found):
                reasons = sorted({f"{reason} ({scenario})" for scenario, reason in found})
        _exemptions[entry] = (known, reasons)
    known, reasons = _exemptions[entry]
    return reasons if known is not None and list(known) == list(rows) else None


def inventory_page(page, tab=None):
    """The real F2 inventory (game/inventory page code) with every registered item stocked: the tab row
    on the grid's top row and the current tab's items below, drawn by the game. `page` counts across
    all tabs as the game does; `tab` (a TABS key) opens that tab's first page through the game's own
    tab action. Checked with the same rules engine/tools/tactile_audit.py applies to every game page."""
    engine = lab_engine()
    engine.set_page("inventory")
    engine.inventory_page = page
    inventory = engine.registry.features["inventory"]
    if tab is not None:
        inventory.open_tab(str(tab), {})
    problems = tactile_audit.check(engine)      # renders the page inside a SymbolTrace
    state = inventory.public()
    slots = []
    for o in engine.get_objects():
        if o.get("type") == "resource":
            slots.append({"x": o["x"], "y": o["y"], "name": o.get("label", ""),
                          "item": o["id"].removeprefix("inventory_")})
        elif o.get("type") == "inventory_tab":
            slots.append({"x": o["x"], "y": o["y"], "name": o.get("label", ""), "tab": o["tab"],
                          "selected": o["selected"], "tab_pages": o["pages"]})
    return {
        "dots": engine.dotpad.to_list(), "width": WIDTH, "height": HEIGHT,
        "time_dots": DotPad(TIME_WIDTH, TIME_HEIGHT).to_list(), "time_width": TIME_WIDTH, "time_height": TIME_HEIGHT,
        "slots": slots, "page": engine.inventory_page, "pages": engine.inventory_page_count,
        "tab": state["tab"], "tab_label": state["tab_label"], "tab_page": state["tab_page"],
        "tab_pages": state["tab_pages"],
        "tabs": [{**t, "pages": next(s["tab_pages"] for s in slots if s.get("tab") == t["tab"])}
                 for t in state["tabs"]],
        "problems": problems,
    }


GRID = IconGrid()      # the game's slot grid: positions and slot size come from engine/display/icons.py


def slot_side(base, length):
    """A slot side for a drawing `length` pins long: the grid's own size, grown to an odd side large
    enough that one lowered pin separates the drawing from the frame (an odd box has its outline on
    the box edge, see icons._radii; the drawing is centred as draw_icon_pattern centres it)."""
    return max(base, length // 2 * 2 + 5)


def single_slot(rows):
    """The object box for the one-icon layout: a game slot (IconGrid size) in the middle of the pad,
    grown for larger drawings."""
    return {"x": WIDTH // 2, "y": HEIGHT // 2,
            "width": min(WIDTH, slot_side(GRID.width, max(map(len, rows), default=0))),
            "height": min(HEIGHT, slot_side(GRID.height, len(rows)))}


def compose(req):
    """Draw like IconRenderer: a game slot frame (IconGrid size) plus the pattern centred in it. Registered items use
    their own frame and symbol (style_of, FRAMES); the inventory layout is the game's own page."""
    if req.layout == "inventory":
        return inventory_page(req.page, req.tab)
    host = LabHost()
    pad = host.dotpad
    registry = lab_engine().registry.items if any(item.item for item in req.items) else None
    for item in req.items:
        if item.item:
            found = registry.get(item.item)
            if found is None:
                raise HTTPException(404, f"No registered item {item.item!r}")
            item.name = item.name or found.label
    if req.layout == "grid":
        objects = GRID.place([{"id": str(i)} for i in range(len(req.items))], WIDTH, HEIGHT)
    else:
        objects = [single_slot(item.rows) for item in req.items[:1]]
    symbols = set()
    with tactile.SymbolTrace(host) as trace:
        for obj, item in zip(objects, req.items):
            if item.item:
                frame, rows = item_symbol(registry.get(item.item))
                FRAMES[frame](pad, obj)
            else:
                frame, rows = (None if req.frame == NO_FRAME else Frame(req.frame)), item.rows
                if frame:
                    host.icons.frame(obj, frame)
            # Counted like tactile_audit.icon_symbols: a double frame is its own sign, else the symbol.
            if frame == Frame.DOUBLE:
                symbols.add(("double frame",))
            elif rows and "1" in "".join(rows):
                symbols.add(tuple(rows))
            host.draw_icon_pattern(obj["x"], obj["y"], rows)
    matrix = pad.to_list()
    checked, exempt = [], []
    for i, (obj, item) in enumerate(zip(objects, req.items)):
        name = item.name or f"icon {i + 1}"
        framed = bool(item.item) or req.frame != NO_FRAME
        rows = () if item.item else item.rows
        # Unframed: the drawing's own box, as a scene shape's object box is its drawing.
        box = obj if framed else {"x": obj["x"], "y": obj["y"], "width": max(1, max(map(len, rows), default=1)),
                                  "height": max(1, len(rows))}
        reasons = game_exemption(tuple(item.entry), item.rows) if item.entry and not item.item else None
        if reasons:
            exempt.append(f"{name}: may be filled, as in the game: {'; '.join(reasons)}")
        checked.append({**box, "type": LAB_ICON if framed else LAB_SHAPE, "id": name,
                        "filled_by_design": bool(reasons)})
    return {
        "problems": tactile_audit.page_problems(matrix, checked, icon_types={LAB_ICON}, allow_solid=False,
                                                trace=trace, symbols=symbols, shape_types={LAB_SHAPE}),
        "exemptions": exempt,
        "dots": matrix, "width": WIDTH, "height": HEIGHT,
        "time_dots": DotPad(TIME_WIDTH, TIME_HEIGHT).to_list(), "time_width": TIME_WIDTH, "time_height": TIME_HEIGHT,
        "slots": [{"x": o["x"], "y": o["y"], "width": o["width"], "height": o["height"], "name": item.name}
                  for o, item in zip(objects, req.items)],
    }


@router.get("/icon-lab")
async def icon_lab_page():
    return FileResponse(str(WEB_DIR / "icon-lab.html"))


@router.get("/api/icon-lab/patterns")
async def icon_lab_patterns():
    return catalog()


@router.get("/api/icon-lab/frames")
async def icon_lab_frames():
    return frame_choices()


@router.get("/api/icon-lab/items")
async def icon_lab_items():
    return item_catalog()


@router.post("/api/icon-lab/reload")
async def icon_lab_reload():
    try:
        return reload_game_code()
    except Exception as error:      # a syntax or import error in the edited code: show it in the lab
        raise HTTPException(400, f"{type(error).__name__}: {error}") from error


@router.post("/api/icon-lab/render")
async def icon_lab_render(req: RenderRequest):
    return compose(req)
