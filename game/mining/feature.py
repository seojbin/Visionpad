"""Mining: daily rocks at the mine, pickaxe wear, mineral loot and mineral prices.

Engine attributes (save format): mine_rocks, _pickaxe_hits.
Shared state written: resources (minerals, pickaxe, coin), hover_object_id; spends time.
Provides engine.get_mineral_price() (shop, seafood). Uses engine.market_price() (village),
buff_multiplier_for() (cooking, core), boost_rare_weights() and loot_amount() (seafood).
"""
import math
import random

from engine.core import order
from engine.core.registry import Feature
from engine.items import Action, Category, ItemDef, Store


# Tactile exit to the village on the bottom edge: a small solid down arrow (x 16-20, rows 37-39) at
# the end of the road that comes up from the village (the village's north-south road, lines at x 17
# and 19). The road runs rows ROAD_TOP-ROAD_BOTTOM, two lowered rows above the arrow.
EXIT_ARROW = ('11111', '01110', '00100')
EXIT_ARROW_X, EXIT_ARROW_Y = 18, 38
ROAD_X, ROAD_TOP, ROAD_BOTTOM = 18, 27, 34
EXIT_HITBOX = dict(id="mine_exit", type="mine_hitbox", skip_grid=True, x=18, y=38, width=5, height=3,
                   hit_width=7, hit_height=5, label="Village", tts="Village. Go south.",
                   hover_sfx="hover_navigation", action="travel:town")
# Pins kept free of rocks (left, top, right, bottom, inclusive): the lane of the road and the exit
# arrow, with at least two lowered pins from the road's lines (x 17 and 19) and three above its end.
EXIT_ZONE = (14, 24, 22, 39)


def overlaps_exit_zone(left, top, width, height):
    zl, zt, zr, zb = EXIT_ZONE
    return left <= zr and left + width - 1 >= zl and top <= zb and top + height - 1 >= zt


class Mining(Feature):
    name = "mining"

    def register_items(self, reg):
        """Items this feature owns (engine/items). The inventory, icons, shop and Rowan read them
        from engine.registry.items; counts stay in the attributes their Store points at."""
        for item_id, label in (("stone", "Stone"), ("copper", "Copper"), ("iron", "Iron"), ("diamond", "Diamond")):
            reg.item(ItemDef(item_id, label, Category.MINERAL, Store("resources", item_id)))
        reg.item(ItemDef("pickaxe", "Pickaxe", Category.TOOL, Store("resources", "pickaxe"), order=10))

    def register(self, reg):
        self.register_items(reg)
        reg.sound("pickaxe", "audio/pickaxe.mp3")
        reg.sound("break", "audio/break.mp3")
        reg.owns("mine_rocks", "_pickaxe_hits")
        reg.page("mine", objects=self.page_objects, scene=self.draw_exit, single_press=True, guidance=self.guidance,
                 arrival=self.arrival, detail=self.detail)
        reg.action("mine_hit:", lambda arg, obj: self.hit_rock(arg))
        reg.renderer("mine_rock", self.draw_rock)
        reg.hit_test("mine_rock", self.rock_contains)
        reg.spectator("rocks", lambda objects: [{k: r[k] for k in ('id', 'left', 'top', 'width', 'height', 'hits')}
                                                for r in self.engine.mine_rocks])
        reg.shop_item("pickaxe", lambda item_id: self.buy_item("pickaxe", item_id),
                      owned_text=lambda count: "Pickaxe owned. Limit one." if count else None, category=Category.TOOL)
        reg.shop_item("mineral", lambda item_id: self.buy_item("mineral", item_id), sell=self.sell_mineral,
                      category=Category.MINERAL)
        reg.contribute("shop.buy_items", self.shop_buy_rows, order=order.ShopBuyItems.MINING)
        reg.contribute("shop.sell_items", self.shop_sell_rows, order=order.ShopSellItems.MINING)
        reg.on("reset", self.reset, order=order.Reset.MINING)
        reg.on("start_of_day", self.regenerate, order=order.StartOfDay.MINING)
        reg.save_fields(migrate=self.migrate)
        reg.expose("get_mineral_price", self.mineral_price)
        reg.expose("hit_mine_rock", self.hit_rock)

    def reset(self):
        self.engine._pickaxe_hits = 0
        self.regenerate()

    @staticmethod
    def migrate(state, fresh):
        # A save from before the exit moved may hold a rock in the road's lane; it is left out for
        # the rest of that day (the next morning places rocks clear of the lane).
        rocks = state.get("mine_rocks")
        if isinstance(rocks, list):
            state["mine_rocks"] = [r for r in rocks if not (isinstance(r, dict) and overlaps_exit_zone(
                r.get("left", 0), r.get("top", 0), r.get("width", 0), r.get("height", 0)))]

    def arrival(self):
        return "Mine." if self.engine.resources["pickaxe"] else "Mine. Buy a pickaxe"

    def detail(self):
        """Location description: the place only (instructions are in the arrival text and the guide)."""
        return "Mine."

    def guidance(self):
        targets = [{"id": obj["id"], "x": obj["x"], "y": obj["y"]}
                   for obj in self.page_objects() if obj["type"] == "mine_rock"]
        return "mine", targets, 0, len(targets)

    def pickaxe_price(self):
        e = self.engine
        return int(math.ceil(e.get_fertilizer_price() * float(e.config.get("mine", {}).get("pickaxe_price_multiplier", 5))))

    def shop_buy_rows(self):
        e = self.engine
        entries = [("pickaxe", "pickaxe", "Pickaxe", e.resources["pickaxe"], self.pickaxe_price())]
        entries += [("mineral", key, e.MINERAL_LABELS[key], e.resources[key], self.mineral_price(key, buying=True))
                    for key in ("stone", "copper", "iron")]
        return entries

    def shop_sell_rows(self):
        e = self.engine
        return [("mineral", key, label, e.resources[key], self.mineral_price(key))
                for key, label in e.MINERAL_LABELS.items() if e.resources[key] > 0]

    def sell_mineral(self, item_id):
        e = self.engine
        if item_id not in e.MINERAL_LABELS:
            return None
        if e.resources[item_id] < 1:
            return e.response(tts="No mineral to sell.", sfx="error")
        price, label = self.mineral_price(item_id), e.MINERAL_LABELS[item_id]
        e.add_resource(item_id, -1)
        return price, label

    @staticmethod
    def rock_contains(obj, x, y):
        left, top = obj["x"] - obj["width"] // 2, obj["y"] - obj["height"] // 2
        return left <= x < left + obj["width"] and top <= y < top + obj["height"]

    def page_objects(self):
        e = self.engine
        objects = []
        for rock in e.mine_rocks:
            objects.append({"id": rock["id"], "type": "mine_rock",
                            "x": rock["left"] + rock["width"] // 2,
                            "y": rock["top"] + rock["height"] // 2,
                            "width": rock["width"], "height": rock["height"],
                            "hits": rock.get("hits", 0),
                            "label": "Rock", "tts": "Rock. Tap to break." if e.resources["pickaxe"] else "Pickaxe required.",
                            "action": f"mine_hit:{rock['id']}"})
        exit_left = e.back_arrow("mine_exit_left", "Village", "travel:town")
        exit_left.update(x=3, y=e.dotpad.height-5, direction="left", size=3, hit_width=7, hit_height=9)
        exit_right = e.back_arrow("mine_exit_right", "Village", "travel:town")
        exit_right.update(x=e.dotpad.width-4, y=5, direction="right", size=3, hit_width=7, hit_height=9)
        objects.extend([exit_left, exit_right, dict(EXIT_HITBOX)])
        return objects

    def draw_exit(self):
        e = self.engine
        e.draw_icon_pattern(EXIT_ARROW_X, EXIT_ARROW_Y, EXIT_ARROW)
        for y in range(ROAD_TOP, ROAD_BOTTOM + 1):
            e.dotpad.set_dot(ROAD_X - 1, y)
            e.dotpad.set_dot(ROAD_X + 1, y)

    def mineral_price(self, mineral, buying=False):
        e = self.engine
        prices = sorted(float(s.get("crop_price", 1)) for s in e.config.get("seeds", {}).values()) or [1]
        mid = len(prices) // 2
        base = prices[mid] if len(prices) % 2 else (prices[mid - 1] + prices[mid]) / 2
        cfg = e.config.get("mine", {})
        price = int(math.ceil(base * float(cfg.get("mineral_sell_multipliers", {}).get(mineral, 1))))
        price += int(cfg.get("mineral_sell_price_bonus", 3))
        return int(math.ceil(price * float(cfg.get("mineral_buy_multiplier", 2)))) if buying else price

    def regenerate(self):
        e = self.engine
        cfg = e.config.get("mine", {})
        width, height = e.dotpad.width, e.dotpad.height
        rw, rh = int(cfg.get("rock_width", 10)), int(cfg.get("rock_height", 10))
        gap = max(5, int(cfg.get("rock_gap", 5)))
        if rw < 1 or rh < 1 or rw > width or rh > height:
            raise ValueError("Rock size must fit the pad.")
        columns, rows = (width + gap) // (rw + gap), (height + gap) // (rh + gap)
        slack_x = width - (columns * rw + (columns - 1) * gap)
        slack_y = height - (rows * rh + (rows - 1) * gap)
        origin_y = random.randint(0, slack_y)
        candidates = []
        for row in range(rows):
            origin_x = random.randint(0, slack_x)
            top = origin_y + row * (rh + gap)
            for col in range(columns):
                left = origin_x + col * (rw + gap)
                candidates.append((left, top))
        random.shuffle(candidates)
        # The road's lane stays free; filtered after the shuffle so the random draws are unchanged.
        candidates = [(x, y) for x, y in candidates if not overlaps_exit_zone(x, y, rw, rh)]
        limit = max(0, min(7, int(cfg.get("daily_rock_limit", 7))))
        e.mine_rocks = [
            {"id": f"mine_rock_{e.day}_{i}", "left": x, "top": y,
             "width": rw, "height": rh, "hits": 0}
            for i, (x, y) in enumerate(candidates[:limit])
        ]

    def draw_rock(self, obj):
        e = self.engine
        width, height = int(obj["width"]), int(obj["height"])
        left, top = obj["x"] - width // 2, obj["y"] - height // 2
        hits = max(0, int(obj.get("hits", 0)))
        hits_to_break = max(1, int(e.config.get("mine", {}).get("hits_to_break", 3)))
        stage = min(2, (2 * hits) // max(1, hits_to_break - 1))
        for row in range(height):
            for col in range(width):
                border = col < 2 or col >= width - 2 or row < 2 or row >= height - 2
                grid_x, grid_y = (col - 2) % 3 == 0, (row - 2) % 3 == 0
                filled = stage == 0 or (stage == 1 and (grid_x or grid_y)) or (grid_x and grid_y)
                if border or filled:
                    e.dotpad.set_dot(left + col, top + row)

    def hit_rock(self, rock_id):
        e = self.engine
        if e.current_page != "mine" or e.paused or e.day_ended:
            return e.response()
        rock = next((r for r in e.mine_rocks if r["id"] == rock_id), None)
        if rock is None:
            return e.response()
        e.hover_object_id = rock_id
        if e.resources.get("pickaxe", 0) < 1:
            return e.response(tts="Pickaxe required. Buy at the shop.", sfx="error")
        cfg = e.config.get("mine", {})
        rock["hits"] += 1
        e._pickaxe_hits += 1
        destroyed = rock["hits"] >= int(cfg.get("hits_to_break", 3))
        text = ""
        events = []
        if destroyed:
            level = e.research_levels.get("mineral_luck", 0)
            research = e.config.get("research", {}).get("mineral_luck", {})
            weights = dict(cfg.get("loot_weights", {"diamond": 1, "iron": 15, "copper": 34, "stone": 50}))
            bonus = float(research.get("diamond_weight_per_level", 1)) * level
            weights["diamond"] += bonus
            weights["stone"] = max(0, weights["stone"] - bonus)
            weights = e.boost_rare_weights(weights, ("iron", "diamond"))
            mineral = random.choices(list(weights), weights=list(weights.values()), k=1)[0]
            doubled = random.random() < min(1, level * float(research.get("double_drop_chance_per_level", .15)))
            amount = e.loot_amount(2 if doubled else 1, activity="mining")
            doubled = amount > 1
            e.add_resource(mineral, amount)
            e.registry.run("activity", "mining", e.MINERAL_LABELS[mineral], amount)
            e.mine_rocks.remove(rock)
            text = f"{e.MINERAL_LABELS[mineral]} {amount} collected." + (". Bonus." if doubled else "")
        else:
            events.append({"kind": "one_shot", "sound": "pickaxe",
                           "progress": rock["hits"] / max(1, int(cfg.get("hits_to_break", 3)))})
        safe_hits = int(cfg.get("pickaxe_safe_hits", 9))
        break_chance = min(1, max(0, e._pickaxe_hits / (e.config['roulette']['gold_durability_multiplier'] if e.gold_tools.get('pickaxe') else 1) - safe_hits) * float(cfg.get("pickaxe_break_increment", .05)))
        break_chance *= e.buff_multiplier_for("pickaxe_protection")
        item_destroyed = break_chance > 0 and random.random() < break_chance
        if item_destroyed:
            e.resources["pickaxe"] = 0
            e.gold_tools["pickaxe"] = False
            e._pickaxe_hits = 0
            text += (". " if text else "") + "Pickaxe broken. Buy another at the shop."
        if destroyed:
            fatigue = e.consume_time("mine")
            if fatigue["night"]:
                text += ". Night. Home now. Select the bed."
        e.render()
        if item_destroyed:
            reward_sound = ("shine" if mineral == "diamond" else "correct") if destroyed else None
            events = [e.item_destroyed_event("pickaxe", reward_sound, text if destroyed else None)]
        elif destroyed:
            events.append({"kind": "mining_loot", "sound": "shine" if mineral == "diamond" else "correct", "tts": text})
        return e.response(tts=None if destroyed else (text or None), sound_events=events)

    def buy_item(self, kind, item_id):
        e = self.engine
        if kind == "pickaxe":
            if e.resources["pickaxe"] >= 1:
                return e.response(tts="Only one pickaxe allowed.", sfx="error")
            price, label = self.pickaxe_price(), "Pickaxe"
        elif kind == "mineral" and item_id in ("stone", "copper", "iron"):
            price, label = self.mineral_price(item_id, buying=True), e.MINERAL_LABELS[item_id]
        else:
            return e.response(tts="Item unavailable.", sfx="error")
        price = e.market_price(price, kind, "buy")
        if e.resources["coin"] < price:
            return e.response(tts=f"Not enough gold. Need {price} gold for {label}.", sfx="error")
        e.add_resource("coin", -price)
        if kind == "pickaxe":
            e.resources["pickaxe"] = 1
            e._pickaxe_hits = 0
        else:
            e.add_resource(item_id, 1)
        e.clear_hover()
        e.render()
        return e.response(tts=f"{label} bought. Gold left: {e.resources['coin']} gold", sound_events=[{"kind": "one_shot", "sound": "coin"}])

    def draw_item(self, x, y, kind):
        """Unused before the split as well (follow-up F14); kept for parity."""
        e = self.engine
        x, y = int(x), int(y)
        if kind == "pickaxe":
            e.dotpad.draw_line(x - 3, y - 2, x + 3, y - 2)
            e.dotpad.draw_line(x, y - 2, x, y + 2)
        elif kind == "diamond":
            for a, b in [((-3, 0), (0, -2)), ((0, -2), (3, 0)), ((3, 0), (0, 2)), ((0, 2), (-3, 0))]:
                e.dotpad.draw_line(x+a[0], y+a[1], x+b[0], y+b[1])
        else:
            for row in range({"stone": 1, "copper": 2, "iron": 3}.get(kind, 1)):
                e.dotpad.draw_line(x-2, y-1+row, x+2, y-1+row)
