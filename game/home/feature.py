"""Home: the bed, research chest and kitchen, the home scene, and the roads to the farm and village.

Owns no engine attributes. Declares the home slots other features fill (flowers adds its pot).
Uses engine.can_craft_recipe() (cooking) for the kitchen's recipe count. Resting ("rest") is core
time/sleep.
"""
from engine.core.registry import Feature


class Home(Feature):
    name = "home"

    def register(self, reg):
        reg.slot("home.objects", "Extra tactile objects on the home page (daytime only). Provider returns a list of objects.")
        reg.slot("home.scene_objects", "Home scene hitboxes, inserted after the kitchen and before the roads (daytime only).")
        reg.slot("home.scene", "Drawing on the home scene after the furniture (daytime only). Provider draws, returns None.")
        reg.page("home", objects=self.page_objects, scene=self.draw_scene, icon_grid=True, live=True,
                 detail=lambda: "Home. Bed, Research, Kitchen, and Care.")
        reg.icon("bed", layout_order=0)
        reg.icon("chest", layout_order=1)
        reg.icon("stove", layout_order=2)
        reg.hover_sfx("bed", "hover_bed")
        reg.hover_sfx("chest", "hover_chest")
        reg.hover_sfx("stove", "hover_stove")
        reg.object_tts("home_hitbox", lambda obj: str(obj.get("label") or "Object").strip())

    def page_objects(self):
        e = self.engine
        objects = []
        for obj in e.config.get("home", {}).get("objects", []):
            copied = dict(obj)
            if e.day_ended and copied.get("id") != "home_bed":
                continue
            if e.day_ended and copied.get("id") == "home_bed":
                copied["tts"] = "Bed. Sleep until morning."
            if copied.get("id") == "home_stove" and not e.day_ended:
                craftable = sum(
                    1 for rid in e.config.get("recipes", {})
                    if e.can_craft_recipe(rid)
                )
                copied["tts"] = f"Kitchen. Available recipes: {craftable}."
            objects.append(copied)

        if not e.day_ended:
            objects.extend(e.registry.collect("home.objects"))
        return objects + self.scene_objects()

    # Scene layout: the arrangement from before user test 2 (furniture along the top, doorway arrows in
    # the middle, the flower pot and the pet below), moved up 14 rows so it sits above the divider
    # (rows 0-SCENE_BOTTOM) with the menu icons in the bottom row. Furniture centres (x, y): bed (13, 5),
    # research chest (30, 5), kitchen stove (46, 5), rows 1-9. Doorway arrows x 0-2 / 57-59, rows 11-15
    # (Rendering.DOOR_ARROW_Y), joined by the road (rows 12 and 14, x 5-54). Flower pot at x 9-15 on rows
    # up to 23 (game/flowers); pet around (42, 19), rows 17-22, two lowered rows below the road (game/pets).
    BED_POS, CHEST_POS, STOVE_POS = (13, 5), (30, 5), (46, 5)

    @staticmethod
    def furniture_box(pos, rows, item_id, label, tts, action, hit):
        """Hitbox covering an engraved drawing. filled_by_design: the engraved furniture is a raised
        block with lowered detail lines (owner decision after user test 1)."""
        (cx, cy), width, height = pos, len(rows[0]), len(rows)
        return dict(id=item_id, type='home_hitbox', skip_grid=True, filled_by_design=True,
                    x=cx, y=cy, width=width, height=height, hit_width=hit[0], hit_height=hit[1],
                    label=label, tts=tts, action=action)

    def scene_objects(self):
        e = self.engine
        bed_item = self.furniture_box(self.BED_POS, self.BED, 'home_scene_bed', 'Bed', 'Bed. Sleep until morning.', 'rest', (11, 10))
        if e.day_ended:
            return [bed_item]
        craftable = sum(1 for rid in e.config.get("recipes", {}) if e.can_craft_recipe(rid))
        arrow_y = e.DOOR_ARROW_Y
        return [
            bed_item,
            self.furniture_box(self.CHEST_POS, self.CHEST, 'home_scene_chest', 'Research',
                               'Research. Choose an upgrade.', 'open_research', (12, 9)),
            self.furniture_box(self.STOVE_POS, self.STOVE, 'home_scene_stove', 'Kitchen',
                               f'Kitchen. Available recipes: {craftable}.', 'open_recipes', (12, 9)),
            *e.registry.collect("home.scene_objects"),
            # The doorway arrows (Rendering.draw_room): 3x5 triangles at the side edges.
            dict(id='home_road_farm', type='home_hitbox', skip_grid=True,
                 x=1, y=arrow_y, width=3, height=5, hit_width=7, hit_height=9,
                 label='Farm', tts='Farm. Go west.', action='travel:farm'),
            dict(id='home_road_town', type='home_hitbox', skip_grid=True,
                 x=58, y=arrow_y, width=3, height=5, hit_width=7, hit_height=9,
                 label='Village', tts='Village. Go east.', action='travel:town'),
        ]

    # Engraved furniture (음각, owner decision after user test 1, the patterns of commit 92e0519): a
    # raised block with lowered lines cut into it, so the piece is easy to find and select by touch.
    # Each piece keeps its own outline and cuts: the bed is narrower with a pillow notch, the chest has
    # a rounded lid and a keyhole, the stove a chimney and burners.
    BED = ('111111111',
           '110000011',
           '110111011',
           '111111111',
           '100000001',
           '111111111',
           '110111011',
           '111111111',
           '111111111')
    CHEST = ('..1111111..',
             '11111011111',
             '11001010011',
             '11111111111',
             '10000000001',
             '11111111111',
             '11001110011',
             '11111111111')
    STOVE = ('....11111..',
             '...1110111.',
             '11111111111',
             '10001101011',
             '11111111111',
             '11011100011',
             '11011100011',
             '11111111111')

    # Road between the doorway arrows: the east-west road that carries on into the Farm (west) and the
    # Village (east), two raised lines (rows 12 and 14) with one lowered pin between them, centred on
    # the arrows' row (Rendering.DOOR_ARROW_Y). It ends two lowered pins short of each arrow.
    ROAD_WEST, ROAD_EAST = 5, 54

    def road_gaps(self):
        """Columns where the road's lines stop: two lowered pins either side of any scene drawing that
        reaches within two pins of the road (a tall houseplant; tactile rule: lines break at symbols)."""
        e = self.engine
        top_line, bottom_line = e.DOOR_ARROW_Y - 1, e.DOOR_ARROW_Y + 1
        gaps = set()
        for obj in e.registry.collect("home.scene_objects"):
            width, height = int(obj.get("width", 0)), int(obj.get("height", 0))
            left, top = int(obj["x"]) - width // 2, int(obj["y"]) - height // 2
            if top - 2 <= bottom_line and top + height - 1 + 2 >= top_line:
                gaps.update(range(left - 2, left + width + 2))
        return gaps

    MIN_ROAD_PIECE = 4      # a shorter piece left beside a gap would be felt as a stray mark

    def draw_road(self, gaps=()):
        e = self.engine
        pieces, piece = [], []
        for x in range(self.ROAD_WEST, self.ROAD_EAST + 1):
            if x in gaps:
                pieces.append(piece)
                piece = []
            else:
                piece.append(x)
        pieces.append(piece)
        for piece in pieces:
            if len(piece) < self.MIN_ROAD_PIECE:
                continue
            for x in piece:
                e.dotpad.set_dot(x, e.DOOR_ARROW_Y - 1)
                e.dotpad.set_dot(x, e.DOOR_ARROW_Y + 1)

    def draw_scene(self):
        e = self.engine
        e.draw_room(doors=('left', 'right'))
        e.draw_solid_pattern(*self.BED_POS, self.BED)
        if e.day_ended:
            self.draw_road()
            return
        self.draw_road(self.road_gaps())
        e.draw_solid_pattern(*self.CHEST_POS, self.CHEST)
        e.draw_solid_pattern(*self.STOVE_POS, self.STOVE)
        e.registry.draw_slot("home.scene")
