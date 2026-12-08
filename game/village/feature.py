"""Village: Rowan's sequential tutorial quest, the town square and the weekly trading calendar.

Engine attributes (save format): rowan_stage, rowan_greeted, rowan_dialogue, rowan_submit_open.
Shared state written: resources (rowan_soup, seeds, crops, coin), current_page, hover_object_id.
Uses the NPC feature's engine API: recent_reaction, npc_voice_profile, rowan_advice, next_rowan_advice.
Provides engine.market_price() for every priced item and engine.talk_rowan()/submit_rowan_crop().
"""
from .quests import RowanQuests
from engine.core import order
from engine.core.registry import Feature
from engine.display.icons import IconRenderer

PATTERNS = IconRenderer.PATTERNS


def grid_slot(engine, index, row=None):
    """Position and size of icon-grid slot `index` (13x11 frames); `row` pins the grid row.

    The icon grid re-places these objects anyway; matching coordinates keep tools and the spectator
    consistent with what is drawn."""
    grid = engine.icon_layout.grid
    r, c = divmod(index, grid.columns)
    x, y = grid.slot(r if row is None else row, c)
    return dict(x=x, y=y, width=grid.width, height=grid.height,
                hit_width=grid.width - 2, hit_height=grid.height - 2)


class Village(Feature):
    name = "village"

    def register(self, reg):
        reg.owns("rowan_daily", "rowan_stage", "rowan_greeted", "rowan_dialogue", "rowan_submit_open")
        reg.page("town", objects=self.town_objects, scene=self.draw_town_scene, icon_grid=True, arrival=self.arrival,
                 detail=lambda: "Village. Shop and Rowan.")
        reg.page("shop_calendar", objects=self.calendar_objects, icon_grid=True)
        reg.page("rowan_dialogue", objects=self.rowan_objects, icon_grid=True)
        reg.page("rowan_submit", objects=self.rowan_objects, icon_grid=True)
        reg.action("talk_rowan", lambda arg, obj: self.talk(), before_night_guard=True)
        reg.action("repeat_rowan", self.repeat, before_night_guard=True)
        reg.action("rowan_submit:", lambda arg, obj: self.submit_crop(arg), before_night_guard=True)
        reg.action("open_calendar", lambda arg, obj: self.open_calendar(), before_night_guard=True)
        reg.action("calendar_day:", self.calendar_day, before_night_guard=True)
        reg.icon("rowan", pattern=lambda obj: PATTERNS['rowan'], layout_order=1)
        reg.icon("nav_up", pattern=lambda obj: PATTERNS['nav_up'], layout_order=2)
        reg.icon("nav_down", pattern=lambda obj: PATTERNS['nav_down'], layout_order=3)
        reg.icon("calendar_day", pattern=lambda obj: PATTERNS['calendar'])
        reg.icon("calendar_button", pattern=lambda obj: PATTERNS['calendar'])
        reg.state("rowan_submission", lambda: self.engine.current_page=="rowan_submit" and self.engine.rowan_submit_open)
        reg.state("calendar", lambda: {"weekday":self.calendar_days()[self.weekday_index()]['name'], "offer":self.calendar_text()})
        reg.on("reset", self.reset, order=order.Reset.VILLAGE)
        reg.on("close_dialogue", self.close_dialogue)
        reg.on("start_of_day", lambda: RowanQuests(self).refresh_daily())
        reg.save_fields(defaults=("rowan_daily", "rowan_stage", "rowan_greeted", "rowan_dialogue", "rowan_submit_open"),
                        migrate=self.migrate)
        reg.expose("talk_rowan", self.talk)
        reg.expose("submit_rowan_crop", self.submit_crop)
        reg.expose("market_price", self.market_price)
        reg.expose("open_calendar", self.open_calendar)

    def close_dialogue(self):
        e = self.engine
        e.rowan_dialogue = ""
        e.rowan_submit_open = False

    @staticmethod
    def migrate(state, fresh):
        """Saves made on retired Rowan pages reopen on the page that replaced them."""
        if state.get('current_page') == 'rowan_dialogue':
            state['rowan_submit_open'] = False
            state['current_page'] = state['current_location'] = 'town'
        if state.get('current_page')=='rowan_submit': state['rowan_submit_open']=True
        if state.get('current_page')=='shop_calendar': state['current_page']='shop_choice'

    def arrival(self):
        e = self.engine
        if not e.rowan_greeted:
            e.rowan_greeted=True
            return 'Village. Rowan would like to meet you.'
        return None

    def repeat(self, arg, obj):
        e = self.engine
        result = e.response(tts='Rowan. '+e.rowan_dialogue, speech_profile='shopkeeper', priority='dialogue')
        result['speech_channel'] = 'quest'
        return result

    def calendar_day(self, arg, obj):
        return self.engine.response(tts=self.calendar_text(int(arg.split(':')[0])))

    def town_objects(self):
        e = self.engine
        base = [dict(obj) for obj in e.config.get("town", {}).get("objects", [])]
        return base + [self.rowan_object()] + self.town_nav_objects() + self.town_spatial_objects()

    def reset(self):
        e = self.engine
        e.rowan_daily = {}
        e.rowan_stage = 'new'
        e.rowan_greeted = False
        e.rowan_dialogue = ''
        e.rowan_submit_open = False

    def weekday_index(self):
        e = self.engine
        return (e.day - 1) % 7

    def calendar_days(self):
        e = self.engine
        return e.config['weekly_market']['days']

    def market_price(self, price, kind, mode):
        e = self.engine
        day = self.calendar_days()[self.weekday_index()]
        categories = day.get(mode, [])
        if 'all' in categories or kind in categories:
            percentage = e.config['weekly_market']['bonus_percent' if mode == 'sell' else 'discount_percent']
            price = int(price) * (100 + percentage if mode == 'sell' else 100 - percentage) // 100
        return e.sale_price(price) if mode == 'sell' else e.purchase_price(price)

    def calendar_text(self, index=None):
        e = self.engine
        index = self.weekday_index() if index is None else index
        day = self.calendar_days()[index]
        percent=e.config['weekly_market']['bonus_percent' if day.get('sell') else 'discount_percent']
        return f"{day['name']}. {day['description'].format(percent=percent)}"

    def open_calendar(self):
        e = self.engine
        offers = ['Monday: ore discount!', 'Tuesday: better food prices!',
                  'Wednesday: better fish prices!', 'Thursday: seed discount!',
                  'Friday: better ore prices!', 'Saturday: tool discount!',
                  'Sunday: better prices for everything!']
        return e.response(tts='Today is '+self.calendar_days()[self.weekday_index()]['name']+'. '+offers[self.weekday_index()])

    def calendar_objects(self):
        e = self.engine
        result = []
        for i, day in enumerate(self.calendar_days()):
            result.append(dict(id=f'calendar_{i}', type='calendar_day', **grid_slot(e, i), label=day['name'],
                selected=i==self.weekday_index(), tts=self.calendar_text(i), action=f'calendar_day:{i}'))
        result.append(e.back_arrow('calendar_back','Back to shop','return_shop_choice'))
        return result

    def rowan_object(self):
        e = self.engine
        seed_help = self.seed_help_seed() is not None
        return dict(id='town_rowan',type='rowan',**grid_slot(e, 1, row=2),
                    label='Rowan',tts=self.rowan_hover_text(),
                    quest_available=seed_help or RowanQuests(self).available(),action='talk_rowan')

    def seed_help_seed(self):
        """Offer one plantable crop seed whenever the crop-seed bag is empty."""
        e = self.engine
        crops = e.config.get('seeds', {})
        owned = e.resources.get('seeds', {})
        if not crops or any(owned.get(seed, 0) > 0 for seed in crops):
            return None
        return 'carrot' if 'carrot' in crops else next(iter(crops))

    def rowan_hover_text(self):
        if self.seed_help_seed() is not None:
            return 'Rowan. Seeds available. Talk to me.'
        return 'Rowan. Quest available.' if RowanQuests(self).available() else 'Rowan.'

    def town_nav_objects(self):
        e = self.engine
        return [
            dict(id='town_nav_mine', type='nav_up', **grid_slot(e, 2, row=2), label='Mine', tts='Mine. Go north.',
                 action='travel:mine'),
            dict(id='town_nav_fishing', type='nav_down', **grid_slot(e, 3, row=2), label='Fishing lake',
                 tts='Fishing lake. Go south.', action='travel:fishing'),
        ]

    # Town map, rows 0-22 above the divider (rows 25/27) and the menu row. Every shape keeps at least
    # two lowered pins from every other shape, and the south arrow two lowered rows from the divider.
    ROAD_X = 18                 # north-south road: lines at x 17 and 19, one lowered pin between
    ROAD_Y = 11                 # east-west road: lines at y 10 and 12 (the home page's doorway row)
    ROAD_TOP, ROAD_BOTTOM = 5, 17
    ROAD_WEST, ROAD_EAST = 5, 28
    MINE_ARROW = (18, 1)        # rows 0-2, two lowered rows above the road's north end
    FISHING_ARROW = (18, 21)    # rows 20-22, two lowered rows below the road's south end
    HOME_ARROW = (1, 11)        # x 0-2, two lowered pins west of the road's west end
    ROWAN = (10, 4)             # person sign, x 7-13, rows 1-7
    SHOP_CENTRE = (41, 11)      # engraved building, x 31-51, rows 2-20

    def town_spatial_objects(self):
        e = self.engine
        shop_x, shop_y = self.SHOP_CENTRE
        rowan_x, rowan_y = self.ROWAN
        return [
            # Engraved (solid with lowered details), so the tactile audit exempts it from the outline rules.
            dict(id='town_scene_shop', type='town_hitbox', skip_grid=True, filled_by_design=True,
                 x=shop_x, y=shop_y, width=len(self.SHOP[0]), height=len(self.SHOP),
                 hit_width=len(self.SHOP[0]), hit_height=len(self.SHOP),
                 label='Shop', tts='Shop. Buy or sell.', action='open_shop'),
            dict(id='town_scene_rowan', type='town_hitbox', skip_grid=True,
                 x=rowan_x, y=rowan_y, width=7, height=7, hit_width=9, hit_height=9,
                 label='Rowan', tts=self.rowan_hover_text(),
                 action='talk_rowan'),
            dict(id='town_road_mine', type='town_hitbox', skip_grid=True,
                 x=self.MINE_ARROW[0], y=self.MINE_ARROW[1], width=5, height=3, hit_width=7, hit_height=5,
                 label='Mine', tts='Mine. Go north.', action='travel:mine'),
            dict(id='town_road_fishing', type='town_hitbox', skip_grid=True,
                 x=self.FISHING_ARROW[0], y=self.FISHING_ARROW[1], width=5, height=3, hit_width=7, hit_height=5,
                 label='Fishing lake', tts='Fishing lake. Go south.', action='travel:fishing'),
            dict(id='town_road_home', type='town_hitbox', skip_grid=True,
                 x=self.HOME_ARROW[0], y=self.HOME_ARROW[1], width=3, height=5, hit_width=5, hit_height=9,
                 label='Home', tts='Home. Go west.', action='travel:home'),
        ]

    # Shop building, engraved (user test 2: a solid block with lowered details is easier to find and
    # select than an outline): a solid roof, a lowered eaves line, two lowered windows and a lowered door.
    SHOP = ('000000111111111000000',
            '000001111111111100000',
            '000011111111111110000',
            '000111111111111111000',
            '001111111111111111100',
            '011111111111111111110',
            '111111111111111111111',
            '010000000000000000010',
            '011111111111111111110',
            '011111111111111111110',
            '011000111111111000110',
            '011000111111111000110',
            '011000111000111000110',
            '011111111000111111110',
            '011111111000111111110',
            '011111111000111111110',
            '011111111000111111110',
            '011111111000111111110',
            '011111111000111111110')

    def draw_town_scene(self):
        """Village map, drawn to the tactile design rules (README.md, "Tactile design rules").

        Roads are two raised lines with one lowered pin between them (three pins wide): a north-south
        road and an east-west road from the home arrow, across the crossroads, to the shop. The lines
        stop two lowered pins short of the road-end arrows and of the shop.
        """
        e = self.engine
        pad = e.dotpad
        e.draw_divider()
        rx, ry = self.ROAD_X, self.ROAD_Y
        # North-south road, open where the east-west road crosses it.
        for y in range(self.ROAD_TOP, self.ROAD_BOTTOM + 1):
            if y != ry:
                pad.set_dot(rx - 1, y)
                pad.set_dot(rx + 1, y)
        # East-west road, open where the north-south road crosses it.
        for x in range(self.ROAD_WEST, self.ROAD_EAST + 1):
            if x != rx:
                pad.set_dot(x, ry - 1)
                pad.set_dot(x, ry + 1)
        # Rowan beside the crossroads: the shared person sign.
        e.draw_icon_pattern(*self.ROWAN, PATTERNS['person'])
        # Road-end arrows: small solid triangles.
        e.draw_icon_pattern(*self.MINE_ARROW, ('00100', '01110', '11111'))
        e.draw_icon_pattern(*self.FISHING_ARROW, ('11111', '01110', '00100'))
        e.draw_icon_pattern(*self.HOME_ARROW, ('001', '011', '111', '011', '001'))
        e.draw_solid_pattern(*self.SHOP_CENTRE, self.SHOP)

    def show_rowan(self, text, page='rowan_dialogue', events=None, include_reaction=True):
        """Rowan speaks a quest line: the NPC feature adds a one-time reaction and Rowan's voice."""
        e = self.engine
        reaction = e.recent_reaction("shopkeeper") if include_reaction else None
        if reaction:
            text += " " + reaction
        e.rowan_dialogue=text
        e.set_page('rowan_submit' if page=='rowan_submit' else 'town')
        e.rowan_submit_open = page=='rowan_submit'
        e.clear_hover()
        if e.current_page == 'town':
            e.hover_object_id = 'town_rowan'
        e.render()
        result = e.response(tts=f'Rowan. {text}',sound_events=events)
        result['speech_channel'] = 'quest'
        result["speech_profile"] = e.npc_voice_profile("shopkeeper")
        result["priority"] = "dialogue"
        return result

    def talk(self):
        e = self.engine
        if e.current_location != 'town': return e.response(tts='Rowan is in the village.')
        seed = self.seed_help_seed()
        if seed is not None:
            # No new quest/save state: owning the gift prevents repeat grants.
            e.resources.setdefault('seeds', {}).setdefault(seed, 0)
            e.add_resource('seeds', 1, item=seed)
            label = e.get_seed_label(seed).lower()
            return self.show_rowan(
                f"Out of seeds? I found a {label} seed on the path. Here, take it. "
                "Plant it on your farm and water it. Come talk to me again when you're ready.",
                include_reaction=False)
        cfg=e.config['rowan']
        if e.rowan_stage=='new':
            e.resources['foods']['rowan_soup']=e.resources['foods'].get('rowan_soup',0)+1
            e.rowan_stage='soup_given'
            return self.show_rowan("Welcome! I'm Rowan. Here's my soup. Press the second button, F2, to open your inventory. Select Rowan's soup to eat it. Press F2 again to return to the village, then talk to me.")
        if e.rowan_stage=='soup_given':
            if e.resources['foods'].get('rowan_soup',0)>0:
                return self.show_rowan("Try my soup. Press the second button, F2, and select Rowan's soup. Press F2 again to return here.")
            for seed in e.config['seeds']:
                e.resources['seeds'][seed]=e.resources['seeds'].get(seed,0)+cfg['seed_gift_each']
            e.rowan_stage='seeds_given'
            return self.show_rowan("Glad you enjoyed the soup! Here are tomato, carrot, and potato seeds. Talk to me again when you're ready.")
        if e.rowan_stage=='seeds_given':
            e.rowan_stage='vegetable_requested'
            return self.show_rowan("I'm short of vegetables. Could you bring me one? Go to the farm, select a plot, and plant a seed. Water it, then sleep at home. Water it each day as it grows. When it's ready, harvest it and bring me any one vegetable. " + e.rowan_advice("farming"))
        if e.rowan_stage=='vegetable_requested':
            text = 'Choose one vegetable to give me. You can leave and come back anytime.' if any(e.resources['crops'].values()) else 'You have no vegetables yet. Plant a seed, water it each day, and sleep until it grows. Come back after harvesting.'
            return self.show_rowan(text, 'rowan_submit')
        return RowanQuests(self).talk() or self.show_rowan(e.next_rowan_advice())

    def rowan_objects(self):
        e = self.engine
        result=[]
        if e.current_page!='rowan_submit': return result
        if e.rowan_stage != 'vegetable_requested':
            return RowanQuests(self).objects() + [e.back_arrow('rowan_back','Back to village','return_scene')]
        for key in e.config['seeds']:
            count=e.resources['crops'].get(key,0)
            if count:
                result.append(dict(id='rowan_crop_'+key,type='ingredient',ingredient_id=key,seed_id=key,
                    item_kind='crop',**grid_slot(e, len(result)),
                    label=e.get_seed_label(key),count=count,required_count=1,selected=False,
                    tts=f"{e.get_seed_label(key)}. Stock {count}. Give one to Rowan.",action='rowan_submit:'+key))
        result.append(e.back_arrow('rowan_back','Back to village','return_scene'))
        return result

    def submit_crop(self, seed):
        e = self.engine
        if e.current_page!='rowan_submit' or not e.rowan_submit_open :return e.response()
        if e.rowan_stage != 'vegetable_requested': return RowanQuests(self).submit(seed)
        if seed not in e.config['seeds'] or e.resources['crops'].get(seed,0)<1:
            return e.response(tts='No vegetable to give.')
        e.add_resource('crops', -1, item=seed)
        e.add_resource('coin', e.config['rowan']['vegetable_reward_gold'])
        e.rowan_stage='done'
        return self.show_rowan(f"Thank you! This is just what I needed. Here's {e.config['rowan']['vegetable_reward_gold']} gold.",events=[{'kind':'one_shot','sound':'coin'}])
