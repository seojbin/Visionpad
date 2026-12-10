"""Pin transforms of a captured page, copied from usertest2/tools/build_test2.py (display versions B-D).

Each transform takes and returns (grid, objects): grid is a list of 40 lists of 60 ints, objects the
page's objects. Applied in the order a transform version lists them.

    outline_furniture  every engraved piece of furniture (filled_by_design, not an icon slot) inside out:
                       the silhouette's edge stays raised, its raised interior is lowered and the engraved
                       (lowered) detail lines are raised
    menu_top           the bottom icon row (rows 29-39) to rows 0-10, a double line on rows 12 and 14,
                       the scene (rows 0-23) to rows 16-39

The row numbers are the game's layout when usertest2 was built (engine/display/icons.py SCENE_BOTTOM 23,
bottom icon row 29-39); they are fixed here so a transform gives the same pins whatever the checkout.
"""
W, H = 60, 40
SCENE_BOTTOM = 23
MENU_TOP_ROW = 29


def blank():
    return [[0] * W for _ in range(H)]


def box(o):
    w, h = int(o.get("width") or o.get("hit_width") or 1), int(o.get("height") or o.get("hit_height") or 1)
    left, top = round(o["x"]) - w // 2, round(o["y"]) - h // 2
    return left, top, left + w - 1, top + h - 1


def outline(grid, o):
    """Engraved block -> outline: edge of the silhouette raised, raised interior lowered, engraved lines raised."""
    l, t, r, b = box(o)
    l, t, r, b = max(0, l - 1), max(0, t - 1), min(W - 1, r + 1), min(H - 1, b + 1)
    # Outside = lowered pins reachable from the box edge without crossing a raised pin.
    outside, stack = set(), [(x, y) for x in range(l, r + 1) for y in (t, b)] + [(x, y) for y in range(t, b + 1) for x in (l, r)]
    while stack:
        x, y = stack.pop()
        if (x, y) in outside or not (l <= x <= r and t <= y <= b) or grid[y][x]:
            continue
        outside.add((x, y))
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    inside = {(x, y) for x in range(l, r + 1) for y in range(t, b + 1) if (x, y) not in outside}
    edge = {(x, y) for x, y in inside if any((x + dx, y + dy) not in inside
                                              for dx in (-1, 0, 1) for dy in (-1, 0, 1))}
    for x, y in inside:
        grid[y][x] = 1 if (x, y) in edge else 1 - grid[y][x]


def outline_furniture(grid, objects):
    grid = [row[:] for row in grid]
    engraved = [o for o in objects if o.get("filled_by_design") and o.get("grid_slot") is None]
    if not engraved:
        raise ValueError("outline_furniture: the page has no engraved furniture (filled_by_design objects)")
    for o in engraved:
        outline(grid, o)
    return grid, [dict(o) for o in objects]


def menu_top(grid, objects):
    shift_scene = H - 1 - SCENE_BOTTOM             # 16
    top = blank()
    for y in range(H):
        for x in range(W):
            if not grid[y][x]:
                continue
            if y >= MENU_TOP_ROW:
                top[y - MENU_TOP_ROW][x] = 1
            elif y <= SCENE_BOTTOM:
                top[y + shift_scene][x] = 1
    for y in (12, 14):
        for x in range(W):
            top[y][x] = 1
    moved = []
    for o in objects:
        o = dict(o)
        o["y"] = o["y"] - MENU_TOP_ROW if o["y"] >= MENU_TOP_ROW else o["y"] + shift_scene
        moved.append(o)
    return top, moved


TRANSFORMS = {"outline_furniture": outline_furniture, "menu_top": menu_top}


def apply(names, page):
    """A frames.json page with the named transforms applied in order."""
    unknown = [n for n in names if n not in TRANSFORMS]
    if unknown:
        raise ValueError(f"unknown transforms {unknown}; known: {sorted(TRANSFORMS)}")
    grid = [[1 if c == "1" else 0 for c in row] for row in page["dots"]]
    objects = page.get("objects", [])
    for name in names:
        grid, objects = TRANSFORMS[name](grid, objects)
    return {**page, "dots": ["".join(map(str, row)) for row in grid], "objects": objects}
