"""Houseplant growth, contact watering and tactile silhouettes.

Engine attributes (save format): flower_seeds, houseplant, flower_watering,
flower_contact_at. Shared state written: resources["coin"], current_page,
last_pointer.
"""
import random
import time

from engine.core import order
from engine.core.registry import Feature
from engine.display.icons import SCENE_BOTTOM
from engine.items import Action, Category, ItemDef, Store


# Menu icon of the pot (13x11 frame, at most 7 rows here): the home-scene drawing with fewer pins, a
# three-row pot outline and the plant's top rows.
_POT = ('1111111', '0100010', '0011100')
FLOWER_STAGE_PATTERNS = {
    'empty': _POT,
    'sprout': ('0010100', '0001000', '0001000') + _POT,
    'stem': ('0001010', '0001100', '0101000', '0011000') + _POT,
    'flower': ('0011100', '0100010', '0011100', '0001000') + _POT,
    'withered': ('0011000', '0100100', '0000100', '0001000') + _POT,
}


class Flowers(Feature):
    name = "flowers"

    def register_items(self, reg):
        """Morning glory seeds are counted in flower_seeds, the other species in flower_seed_stock."""
        for index, (key, cfg) in enumerate(self.config()["species"].items()):
            store = Store("flower_seeds") if key == "morning_glory" else Store("flower_seed_stock", key)
            reg.item(ItemDef(f"seed_{key}", cfg["label"] + " seeds", Category.SEED, store, order=20 + index, ref=key))

    def register(self, reg):
        self.register_items(reg)
        reg.owns("flower_seed_stock", "flower_seeds", "houseplant", "flower_watering", "flower_contact_at")
        reg.page("flower_detail", name="Flower pot", objects=self.page_objects,
                 pointer_move=self.pointer, pointer_drag=self.pointer)
        reg.action("flower:", self.action, before_night_guard=True)
        reg.renderer("flower_pot", self.draw_pot)
        reg.icon("flower_pot", pattern=self.icon_pattern, skip=lambda obj: obj.get('width', 13) > 13, layout_order=3)
        reg.state("flowers", self.public_state)
        reg.on("reset", self.reset, order=order.Reset.FLOWERS)
        reg.on("end_of_day", self.advance, order=order.EndOfDay.FLOWERS)
        reg.on("before_navigation", self.stop_contact, order=order.BeforeNavigation.FLOWERS)
        reg.save_fields(transient={"flower_contact_at": None, "flower_watering": False},
                        defaults=("flower_seed_stock", "flower_seeds", "houseplant", "flower_watering", "flower_contact_at"))
        reg.page("flower_seeds", name="Choose flower seeds", objects=self.seed_objects, icon_grid=True)
        reg.contribute("home.scene_objects", self.home_scene_objects, order=order.HomeSceneObjects.FLOWERS)
        reg.contribute("home.scene", self.draw_home_pot, order=order.HomeScene.FLOWERS)
        reg.contribute("shop.buy_items", self.shop_buy_items, order=order.ShopBuyItems.FLOWERS)
        reg.shop_item("flower_seed", self.buy_seed, market_price=False, category=Category.SEED, tools_counter=True)
        reg.contribute("harvest.bonus", self.harvest_bonus, order=order.HarvestBonus.FLOWERS)

    def config(self):
        return self.engine.config.get('flowers', {})

    def reset(self):
        e = self.engine
        e.flower_seed_stock = {"sunflower":0,"orchid":0}
        e.flower_seeds = 0
        e.houseplant = self.empty_houseplant()
        e.flower_watering = False
        e.flower_contact_at = None

    @staticmethod
    def empty_houseplant():
        return dict(species=None, stage='empty', growth=0, watered=False,
                    water_seconds=0.0, dry_days=0, bloom_days=0, bloom_cycles=0)

    def stop_contact(self):
        e = self.engine
        e.flower_contact_at = None
        e.flower_watering = False

    def public_state(self):
        e = self.engine
        p = e.houseplant
        contact = (e.current_page == 'flower_detail' and e.flower_watering
                   and not e.paused and not e.day_ended and e.sleep_until is None
                   and e.flower_contact_at is not None
                   and time.monotonic()-e.flower_contact_at < self.config().get('contact_gap_seconds', .5))
        return dict(stage=p['stage'], species=p['species'], watered=p['watered'],
                    water_progress=min(1, p['water_seconds']/self.config().get('watering_seconds', 3)),
                    watering=e.flower_watering, contact=bool(contact))

    def description(self):
        p = self.engine.houseplant
        if p['stage'] == 'empty': return 'Flower pot. Empty. Select to plant.'
        if p['stage'] == 'withered': return 'Flower pot. Withered. Empty the pot.'
        return 'Flower pot. '+p['stage'].capitalize()+'. '+('Watered.' if p['watered'] else 'Needs water.')

    def pot_object(self, detail=False):
        if not detail:
            return dict(
                id='houseplant', type='flower_pot',
                x=52, y=5, width=13, height=11,
                hit_width=11, hit_height=9,
                label='Flower pot',
                tts=self.description(),
                action='flower:open'
            )
        return dict(
            id='houseplant', type='flower_pot',
            x=30, y=25 + self.DETAIL_DY, width=36, height=26,
            hit_width=36, hit_height=26,
            label='Flower pot',
            tts=self.description(),
            action=''
        )

    def page_objects(self):
        p = self.engine.houseplant
        buttons = [('empty', 'Empty pot', 'tool')]
        if p['stage'] == 'empty': buttons = [('choose','Plant seeds','plant')]
        elif p['stage'] != 'withered': buttons.insert(0, ('water','Water','water'))
        grid = self.engine.icon_layout.grid
        result = []
        for i, (action, label, kind) in enumerate(buttons):
            # Icons in the bottom row, the plant above them (like the scene pages).
            x, y = grid.slot(grid.rows - 1, i)
            result.append(dict(id='flower_'+action, type='care_button', care_kind=kind,
                               x=x, y=y, width=grid.width, height=grid.height,
                               hit_width=grid.width-2, hit_height=grid.height-2,
                               label=label, tts=label+'.', action='flower:'+action))
        return result+[self.pot_object(True), self.engine.back_arrow('flower_back','Care','pet:care')]

    def action(self, action, obj):
        e = self.engine
        events = []
        if e.day_ended: return e.night_only_response()
        if action == 'open':
            self.stop_contact()
            e.set_page('flower_detail')
        elif action == 'choose' and e.current_page == 'flower_detail':
            e.set_page('flower_seeds');e.render();return e.response(tts='Choose flower seeds.')
        elif action.startswith('plant:') and e.current_page == 'flower_seeds':
            species=action.split(':',1)[1]
            if e.houseplant['stage']!='empty' or self.seed_count(species)<=0:return e.response(tts='Seeds unavailable.')
            self.add_seed(species,-1);e.houseplant=self.empty_houseplant();e.houseplant.update(species=species,stage='sprout');e.set_page('flower_detail')
            events = [{'kind':'one_shot','sound':'soil'}]
        elif e.current_page != 'flower_detail': return e.response()
        elif action == 'plant':
            if e.houseplant['stage'] != 'empty': return e.response()
            if e.flower_seeds <= 0: return e.response(tts='Get flower seeds from the prize draw.')
            e.flower_seeds -= 1
            e.houseplant = self.empty_houseplant()
            e.houseplant.update(species='morning_glory',stage='sprout')
            events = [{'kind':'one_shot','sound':'soil'}]
        elif action == 'empty':
            if e.houseplant['stage'] != 'empty': events = [{'kind':'one_shot','sound':'soil'}]
            self.stop_contact()
            e.houseplant = self.empty_houseplant()
        elif action == 'water':
            if e.houseplant['stage'] in ('empty','withered'): return e.response()
            if e.houseplant['watered']: return e.response(tts='Already watered.')
            e.flower_watering = True
            e.flower_contact_at = None
            return e.response(tts='Keep your hand over the pot to water.')
        e.clear_hover()
        e.render()
        return e.response(tts=self.description(), sound_events=events)

    def pointer(self, x, y):
        """Pointer move/drag on the flower page while watering; otherwise the core handler runs."""
        if self.engine.flower_watering:
            return self.water_at(x, y)
        return None

    def water_at(self, x, y):
        e = self.engine
        e.last_pointer = (x,y)
        now = time.monotonic()
        eligible = (e.flower_watering and not e.paused and not e.day_ended
                    and e.sleep_until is None and e.houseplant['stage'] not in ('empty','withered'))
        # This target is the same bottom silhouette used by draw_pot.
        inside = (int(round(x)), int(round(y))) in self.pot_dots(True)
        previous = e.flower_contact_at
        e.flower_contact_at = now if eligible and inside else None
        if eligible and inside and previous is not None:
            delta = now-previous
            if 0 <= delta <= self.config().get('contact_gap_seconds', .5):
                e.houseplant['water_seconds'] += delta
            if e.houseplant['water_seconds'] >= self.config().get('watering_seconds', 3):
                e.houseplant.update(watered=True,dry_days=0)
                self.stop_contact()
                e.render()
                return e.response(tts='Flower pot watered.', sound_events=[{'kind':'correct','activity':'flower','count':1}])
        return e.response()

    def advance(self):
        self.stop_contact()
        p, cfg = self.engine.houseplant, self.config()
        if p['stage'] in ('empty','withered'): return
        p['dry_days'] = 0 if p['watered'] else p['dry_days']+1
        if p['stage'] == 'flower':
            p['bloom_days'] += 1
            if p['bloom_days'] >= cfg.get('bloom_cycle_days', 3):
                p['bloom_days'] = 0
                p['bloom_cycles'] += 1
        elif p['watered']:
            p['growth'] += 1
            if p['growth'] >= cfg.get(p['stage']+'_days', 2):
                p['growth'] = 0
                p['stage'] = 'stem' if p['stage'] == 'sprout' else 'flower'
                if p['stage'] == 'flower': p['bloom_cycles'] = 1
        protected=p.get('nutrient_days',0)>0
        p['nutrient_days']=max(0,p.get('nutrient_days',0)-1)
        chance = 0 if protected else min(1.0, p['dry_days']*cfg.get('dry_wilt_increment', .3)
                     +p['bloom_cycles']*cfg.get('bloom_wilt_increment', .1))
        if chance > 0 and random.random() < chance: p['stage'] = 'withered'
        p.update(watered=False,water_seconds=0.0)

    def harvest_bonus(self):
        return self.config().get('harvest_bonus',1) if self.engine.houseplant['stage']=='flower' else 0

    def seed_count(self, species):
        return self.engine.flower_seeds if species=='morning_glory' else self.engine.flower_seed_stock.get(species,0)

    def add_seed(self,species,amount):
        if species=='morning_glory':self.engine.flower_seeds+=amount
        else:self.engine.flower_seed_stock[species]=self.seed_count(species)+amount

    def seed_objects(self):
        result=[]
        for i,(species,cfg) in enumerate(self.config()['species'].items()):
            x,y=self.engine.icon_layout.grid.slot(i//4,i%4)
            result.append(dict(id='flower_seed_'+species,type='resource',resource_kind='seed',seed_id=species,x=x,y=y,width=13,height=11,hit_width=11,hit_height=9,label=cfg['label']+' seeds',tts=cfg['label']+f' seeds. {self.seed_count(species)}.',count=self.seed_count(species),action='flower:plant:'+species))
        return result+[self.engine.back_arrow('seed_back','Flower pot','flower:open')]

    def buy_seed(self,item_id):
        return self.engine.response(tts='Flower seeds are available from the prize draw.')

    def shop_buy_items(self):return []

    def icon_pattern(self, obj):
        stage = self.engine.houseplant.get('stage', 'empty')
        return FLOWER_STAGE_PATTERNS.get(stage, FLOWER_STAGE_PATTERNS['empty'])

    # ---- home scene ----

    # The pot in the home scene stands below the bed, where it was before the menu moved to the bottom
    # (game/home): x 9-15, bottom row SCENE_BOTTOM. Few pins (owner feedback after user test 1): a three-row
    # pot outline and a one-pin plant line with small leaves; every stage is one connected shape.
    HOME_X = 12
    HOME_POT = ('1111111',
                '.1...1.',
                '..111..')
    # Plant above the pot rim, bottom row directly on the rim; '.' leaves a pin lowered.
    HOME_PLANTS = {
        'empty': (),
        'sprout': ('.1.1.',
                   '..1..',
                   '..1..'),
        'stem': ('..1..',
                 '..1.1',
                 '..11.',
                 '1.1..',
                 '.11..',
                 '..1..'),
        'flower': ('.111.',
                   '1...1',
                   '.111.',
                   '..1..',
                   '..1.1',
                   '..11.',
                   '1.1..',
                   '.11..',
                   '..1..'),
        'withered': ('.11..',
                     '1..1.',
                     '...1.',
                     '..1..'),
    }

    def home_rows(self):
        """The whole home drawing (plant over pot), 7 pins wide, bottom row on the floor."""
        stage = self.engine.houseplant.get('stage', 'empty')
        plant = self.HOME_PLANTS.get(stage, ())
        return tuple('.' + row + '.' for row in plant) + self.HOME_POT

    def home_top(self, rows):
        return SCENE_BOTTOM - len(rows) + 1

    def scene_bounds(self):
        """(x, y, width, height, hit width, hit height) of the home drawing."""
        rows = self.home_rows()
        height = len(rows)
        return (self.HOME_X, self.home_top(rows) + height // 2, 7, height, 9, height + 1)

    def home_scene_objects(self):
        fx, fy, fw, fh, fhw, fhh = self.scene_bounds()
        return [dict(id='home_scene_flower', type='home_hitbox', skip_grid=True,
                     x=fx, y=fy, width=fw, height=fh, hit_width=fhw, hit_height=fhh,
                     label='Flower pot', tts=self.description(), action='flower:open')]

    def draw_home_pot(self):
        rows = self.home_rows()
        top = self.home_top(rows)
        pad = self.engine.dotpad
        for dy, row in enumerate(rows):
            for dx, ch in enumerate(row):
                if ch == '1':
                    pad.set_dot(self.HOME_X - 3 + dx, top + dy, 1)

    # ---- detail page drawing ----

    # The detail drawing below is laid out for rows 12-37; it is drawn DETAIL_DY rows higher (rows 1-26)
    # so the icon row fits underneath it (y 29-39) with two lowered rows between.
    DETAIL_DY = -11

    class _Shifted:
        """The dot pad, moved up by DETAIL_DY rows."""
        def __init__(self, pad, dy):
            self.pad, self.dy = pad, dy

        def set_dot(self, x, y, value=1):
            self.pad.set_dot(x, y + self.dy, value)

    @classmethod
    def pot_dots(cls, detail=False):
        """The visible pot and watering hit area share exactly the same pixels."""
        cx = 30 if detail else 15
        half = 10 if detail else 8
        shift = cls.DETAIL_DY if detail else 0
        dots = set()
        for y in range(32 + shift, 38 + shift):
            extent = half if y - shift < 34 else half-2-(y-shift-34)//2
            for x in range(cx-extent, cx+extent+1):
                dots.add((x,y))
        return dots

    def draw_pot(self, obj):
        detail = obj['width'] > 26
        cx = int(obj['x'])
        stage = self.engine.houseplant['stage']
        pad = self.engine.dotpad

        # 화분 본체: raised outline with a lowered interior (tactile design rules, README.md). The
        # watering hit area is still the whole pot (pot_dots), so the finger may rest anywhere inside.
        dots = self.pot_dots(detail)
        for x, y in dots:
            if not all((x + dx, y + dy) in dots for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                pad.set_dot(x, y)
        if detail:
            pad = self._Shifted(pad, self.DETAIL_DY)

        def stamp(x, y, rows, clear_zero=False):
            for dy, row in enumerate(rows):
                for dx, v in enumerate(row):
                    if v == '1':
                        pad.set_dot(x + dx, y + dy, 1)
                    elif v == '0' and clear_zero:
                        pad.set_dot(x + dx, y + dy, 0)

        def plot(pts):
            for dx, dy in pts:
                pad.set_dot(cx + dx, dy)

        if stage == 'empty':
            return

        # 1. 새싹 (Sprout): 쌍떡잎이 하트 모양으로 활짝 펼쳐진 모습
        if stage == 'sprout':
            plot([(0, 31), (0, 30), (0, 29), (-1, 28), (1, 28)])
            stamp(cx - 6, 25, (
                '01100000110',
                '11110001111',
                '01111011110',
                '00111111100',
            ))
            return

        # 2. 시든 상태 (Withered): 아래로 힘없이 처진 줄기와 말라붙은 꽃잎
        if stage == 'withered':
            plot([
                (0, 31), (0, 30), (-1, 29), (-2, 28), (-2, 27), (-1, 26),
                (0, 25), (1, 24), (2, 23), (3, 24), (4, 25), (5, 26),
                (-2, 26), (-4, 27), (-5, 28), (-6, 29)
            ])
            stamp(cx - 8, 29, ('0110', '1110', '0101', '0010'))
            stamp(cx + 4, 26, ('1100', '1110', '0111', '0010'))
            return

        # 나팔꽃 하트형 잎사귀 패턴 (좌/우)
        leaf_left = (
            '0110110',
            '1111111',
            '0111110',
            '0011100',
            '0001000',
        )
        leaf_right = (
            '0110110',
            '1111111',
            '0111110',
            '0011100',
            '0001000',
        )

        # 3. 줄기 성장 단계 (Stem): S자 덩굴 + 하트 잎사귀 + 말린 덩굴손
        if stage == 'stem':
            vine = [
                (0, 31), (0, 30), (-1, 29), (-1, 28), (0, 27),
                (1, 26), (1, 25), (0, 24), (-1, 23), (-1, 22),
                (0, 21), (1, 20), (1, 19), (0, 18), (-1, 17), (0, 16)
            ]
            branches = [(-2, 28), (-3, 27), (2, 25), (3, 24), (-2, 22), (-3, 21)]
            plot(vine + branches)
            stamp(cx - 9, 25, leaf_left)
            stamp(cx + 3, 22, leaf_right)
            stamp(cx - 8, 18, ('01100', '11110', '01111', '00110'))
            return

        if self.engine.houseplant.get('species') in ('sunflower','orchid'):
            plot([(0,y) for y in range(22,32)])
            stamp(cx-8,26,leaf_left);stamp(cx+2,24,leaf_right)
            head=('001111100','011111110','111000111','111000111','111000111','011111110','001111100') if self.engine.houseplant['species']=='sunflower' else ('1100011','1110111','0111110','0011100','0111110','1101011','1100011')
            stamp(cx-len(head[0])//2,16,head,clear_zero=True)
            return

        # 4. 개화 단계 (Flower): 상세 화면 vs 홈 화면 맞춤형 나팔꽃 연출
        if detail:
            # 부드러운 S자 메인 덩굴과 끝부분의 말린 덩굴손/꽃봉오리
            vine = [
                (0, 31), (0, 30), (1, 29), (1, 28), (0, 27), (-1, 26),
                (-1, 25), (0, 24), (1, 23), (2, 22), (1, 21), (0, 20),
                (-1, 19), (-1, 18), (0, 17), (1, 16), (2, 15), (3, 14), (2, 13)
            ]
            # 꽃자루(나팔 대롱으로 이어지는 가지)와 잎자루
            stems = [
                # 왼쪽 상단 큰 나팔꽃으로 이어지는 꽃받침/대롱
                (-2, 20), (-3, 20), (-4, 19),
                # 오른쪽 하단 나팔꽃으로 이어지는 꽃받침/대롱
                (2, 24), (3, 24), (4, 24),
                # 왼쪽 하단 하트 잎사귀 가지
                (-2, 27), (-3, 27), (-4, 28),
                # 오른쪽 상단 작은 꽃봉오리
                (3, 15), (4, 14), (5, 13), (4, 12), (5, 12)
            ]
            plot(vine + stems)

            # 왼쪽 아래 하트 모양 잎사귀
            stamp(cx - 10, 26, leaf_left)

            # 왼쪽 상단 메인 나팔꽃 (좌상향을 바라보는 나팔 실루엣 + 별 모양 중심부)
            # '.'은 배경 투명 유지, '0'은 줄기를 지워 꽃 안쪽(Throat) 여백 확보
            left_trumpet = (
                '...111111....',
                '.1111111111..',
                '111100011111.',
                '111001001111.',
                '1110100011111',
                '1110000111111',
                '.11111111111.',
                '..111111110..',
                '....11111....',
            )
            stamp(cx - 16, 13, left_trumpet, clear_zero=True)

            # 오른쪽 중하단 나팔꽃 (우측으로 활짝 핀 나팔 옆모습)
            right_trumpet = (
                '.....111111..',
                '...111111111.',
                '.111111000111',
                '1111100010111',
                '.111111000111',
                '...111111111.',
                '.....111111..',
            )
            stamp(cx + 3, 20, right_trumpet, clear_zero=True)

        else:
            # 홈 화면 (detail=False, cx=15): 좁은 폭에서도 나팔 형태가 한눈에 보이도록 구성
            vine = [
                (0, 31), (0, 30), (1, 29), (1, 28), (0, 27), (-1, 26),
                (-1, 25), (0, 24), (1, 23), (1, 22), (0, 21), (-1, 20),
                (0, 19), (1, 18), (2, 17), (1, 16)
            ]
            stems = [
                (-2, 21), (-3, 20),
                (2, 24), (3, 24),
                (-2, 27), (-3, 27),
            ]
            plot(vine + stems)

            # 왼쪽 아래 작은 하트 잎
            stamp(cx - 7, 26, (
                '01010',
                '11111',
                '01110',
                '00100',
            ))

            # 홈 화면용 왼쪽 상단 나팔꽃 (깔때기 대롱 + 활짝 핀 나팔 입구)
            home_left_trumpet = (
                '..11111...',
                '.1111111..',
                '111000111.',
                '1100101111',
                '1110001111',
                '.11111111.',
                '...1111...',
            )
            stamp(cx - 11, 15, home_left_trumpet, clear_zero=True)

            # 홈 화면용 오른쪽 나팔꽃 (오른쪽으로 벌어진 나팔 옆모습)
            home_right_trumpet = (
                '...11111.',
                '.11111111',
                '111100111',
                '.11111111',
                '...11111.',
            )
            stamp(cx + 2, 22, home_right_trumpet, clear_zero=True)
