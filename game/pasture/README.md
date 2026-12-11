# Pasture

The pasture is west of the farm. New games start without animals. Buy one chicken (100 gold) and one sheep (250 gold) from Shop → Tools. Existing saves keep their owned animals. The moving animals in the scene open animal care (the pasture has no menu row). The companion is read-only.

Move back and forth over the animal in its detail view to pet it. Moving contact accumulates for 3 seconds and silently awards affection once per day. Holding still does not count. There is no Pet button, progress percentage or spoken completion announcement. The animal main call plays once when the daily affection award is granted, alongside the brush work sound. Not petting causes no affection loss. **Feed** consumes the shared animal feed bought at the shop for 30 gold. Animals graze without feed, but can escape if neglected. Eggs take 1–2 days (80% / 20%); wool takes 2–4 days with equal weights. Feed shortens a cycle by one day; if tomorrow is already the collection day, it shortens the next cycle instead. Ready products remain until collected. Select **Collect eggs**, then click the raised, diagonally textured egg in the collection view. For wool, select **Shear wool** (or the ready sheep) and move over the fleece without holding a button. The action buttons remain visible when products are not ready. Each completed collection costs 3 activity ticks. Shearing completes at 75% coverage by default.

The three visible states are Indifferent, Recognizes you and Seems happy. The internal thresholds and penalties below are developer settings, not spoken instructions. Eggs yield 1, or 2 with 20% probability; wool yields 2–5 bundles. Each egg production rolls once and adds 1–2 eggs to the nest, capped at 3. A new 1–2 day cycle runs while the nest has room. Wool stays ready without further production until collected. Saved quantities never reroll on load. Collecting eggs empties the nest and starts a fresh cycle. Affection still controls the visible mood and escape grace, but no longer multiplies production.

| Area | Implementation |
|---|---|
| Code | `game/pasture/feature.py` |
| Pages | `pasture`, `animal_detail`, `egg_collect`, `shearing` |
| Actions | `animal:open:<kind>`, `animal:feed`, `animal:gather`, `animal:collect`, `animal:shear`, `animal:cancel` |
| Object types | `animal_icon` (icon pattern; drawn on the shop's animal icons, no longer on the pasture page), `animal_care`, `animal_hitbox`, `egg_target`; `pasture_exit` (the arrow on the east edge, to the farm, at the home page's doorway rows). The woolly sheep's scene and detail objects carry `filled_by_design` (its filled drawing is intentional); the chicken and shorn sheep use `fur_rows` (the chicken after `close_gaps`) |
| Owned engine attributes | `pasture_animals`, `pasture_goods`, `pasture_selected`, `pasture_sheared`, `pasture_move_at`, `pasture_stroke`, `pasture_morning_id` |
| Shared attributes written/read | Page through `set_page`; gold through resource methods; pointer position; day, pause, sleep and night state |
| Items | `animal_feed` (SUPPLY), `egg`, `wool` (PRODUCT), all in `pasture_goods`; registered with `reg.item` (`engine/items`) |
| Events | reset, end_of_day, start_of_day, before_state, before_navigation, leave_activity, release_drag |
| Slots | shop.buy_items, shop.sell_items |
| State keys | pasture: public animal status, positions, collection state, audio timing; no numeric affection |
| Saves | Animals, production timers, queued feed bonus, goods, pet/feed dates and partial shearing persist. Pointer strokes and animation clocks reset. Old saves receive animals at their current day. |
| Engine API provided/used | Provided: none. Used: back_arrow, set_page, clear_hover, render, response, resource, add_resource, market_price, point_to_segment_distance, draw_icon_pattern, draw_divider (animal care pages), DOOR_ARROW_Y, icon_layout.grid.slot, last_pointer |
| Config | `engine/config/game.json` → pasture: animals.days/product/price/buy_price/wait_days/wait_weights/double_egg_chance/ready_capacity/yield_range, escape_grace_days, escape_increment, shear_success_ratio, feed_price, breath_seconds, move_seconds, move_interval_seconds, flip_interval_multipliers, shear_radius, pet_seconds, pet_contact_gap_seconds, pet_points, collect_points, feed_grace_days, collection_grace_days, unfed_penalty, uncollected_penalty, audio |
| Client (web) | `engine/web/core/game-audio.js` schedules calls; `engine/web/core/game.js` refreshes moving animals; companion viewer and asset catalog render animals and fleece. Audio files live in `game/pasture/audio/`. Sounds registered with `reg.sound` in `feature.py`: `feed`, `brush` (`?v=2`), `shear` (`audio/cut.mp3`), `chicken_main`, `chicken_routine`, `chicken_morning`, `sheep_main`, `sheep_routine`; the server puts them on the game page (`engine/server/features.py`). |
| Tests | `game/pasture/tests/test_production.py`, `game/pasture/tests/test_interaction_fixes.py`, `game/pasture/tests/test_purchase_escape.py`, `game/pasture/tests/test_pasture.py`, `game/pasture/tests/test_scene_layout.py`, `game/pasture/tests/test_animal_audio.cjs`, `engine/tests/python/saves/test_save_compat.py` The scene is audited by `engine/tests/python/display/test_tactile_rules.py` (gaps, outlines, symbols per page). |

Developer defaults: each stage is 100 points (maximum 299); pet +10 once per day, collection +30. After four days without feed, each subsequent morning subtracts 20. After two days with uncollected products, each subsequent morning subtracts 30. These losses do not destroy an existing product. Shared animal feed costs 30; eggs sell for 70 and wool for 100 before market/food modifiers. Petting and feeding do not spend activity time. Completed egg/wool collection uses time.action_costs.animal_collect (3).

Routine calls use the uploaded 5-second interval and 1.0 gain; detail pages use only the selected animal. Entering care and completing interactions use the main call at 1.3. A chicken morning call is scheduled 2.5 seconds after the new day arrives. Pause/mute cancels pending calls. No new TTS voice model is required.

## Escape and ownership

At each new day, escape probability is `min(1, max(0, days_without_feed - grace) * 0.1)`. Grace is 1/2/3 days for the three affection levels, evaluated before that morning's affection losses. Existing affection decay remains in place. Escape removes the animal and uncollected products, clears pending shearing, and adds a short morning notice without revealing the probability. It can be repurchased, starting a fresh production cycle and affection state. Owned animals alone appear on the map and produce calls. No chicken means no morning call.

The uploaded ICON_PATTERNS, SCENE_PATTERNS and DETAIL_PATTERNS are retained. Decorative tactile grass marks were removed; the existing companion background and sprite sheets remain. Shearing uses `game/pasture/audio/cut.mp3` under a distinct `shear` sound ID, so cooking's cut recording is unchanged.

Petting uses `audio/brush.mp3` as an independent work sound at gain 2.5, including during speech. It stops on idle, leaving the animal, pause or page change. Only completed daily pet awards are saved; unfinished contact time resets when animal care is reopened.

Owned animals move independently at random 3–5 second intervals. Their facing flips every randomly sampled movement interval multiplied by a random 3–5 factor (9–25 seconds). Both the tactile scene and companion mirror the same saved facing flag; detail graphics stay fixed. Pausing or leaving the pasture resets animation deadlines.

The ready egg in animal care can also be collected directly with one click. Legacy chicken/sheep feed counts merge into animal_feed on load. Escaped animals are named in the short pasture arrival message until repurchased. Animal care graphics bob upward by one dot every 1.5 seconds, matching the companion; buttons and the egg stay fixed. Shop animal icons reuse the same padded chicken/sheep patterns as pasture icons.

Shearing erases individual raised dots within a circular swept brush, not 5×5 tiles. Completion counts erased fleece dots only; progress uses the existing pasture_sheared save field with a dots_v1 marker in sheep state. Old tile progress is converted on load. The companion uses the same per-dot mask. Ready counts are hidden from short/detailed speech and companion status; collection announces the actual awarded quantity without appending mood. Successful feeding plays feed.mp3 at one_shot_gain.feed=1.8 alongside the animal main call.

## Rowan and shelter update

Animal shelter research independently rolls an extra unit for every base egg/wool collected. The configuration is `research.animal_shelter.bonus_chances`; stored ready quantities and the three-egg cap are unchanged.

Petting feedback: every two seconds of valid movement over the animal emits its main call and resets the feedback timer. Affection still increases only once per animal per day. Configure `pets.pet_seconds` or `pasture.pet_seconds`; default 2 seconds. Standing still does not count as petting.

Petting release update: two seconds arms a response but does not emit a call while stroking. Leaving the body or remaining motionless for 0.5 seconds completes one session and triggers one main call. Affection increases only on the first qualifying session per animal per day. Idle completion is polled through before_state; transient feedback IDs prevent repeated playback of the same state. Pausing or leaving the page cancels an unfinished session.

## Layout (user test 2)

No fence around the display: the outermost outline was felt as one more object. Connected roads (user test 3, `map` group): the pasture scene fills the whole pad, with no divider and no menu row (the animals are selected in the scene). The road from the Farm exit arrow (x 57–59, rows 11–15) runs west on rows 12 and 14 (x 30–54, the east-west road of the Farm and Home) and ends in the field: the pasture has only this one exit. Each animal walks around its home spot (chicken x 16, sheep x 43, row 27) through six steps, only below the road: with breathing the sheep stays on rows 21–35 and the chicken on rows 23–33, at least two lowered pins from the road and the arrow. Animal care puts Feed and Collect/Shear in the same bottom slots; the figure stays above row 26 (chicken from row 1, sheep from row 4) and the ready egg lies below the chicken at (30, 24), also on the egg collection page. Older saves have their animal positions moved into the new scene on load.

While the pointer (hand) rests on a pasture animal or within two pins of its drawing, the animal is calmer: a due step or turn first waits three more intervals, and the next step under the hand comes four intervals later (`CALM_MARGIN`, `CALM_FACTOR` in `feature.py`), so it does not slip out from under the fingers.

On the care pages (`animal_detail`, `egg_collect`) the large drawing keeps still while the hand rests on it or within two pins of its stroking area (`hand_on_detail`): its one-row breathing bob pauses and resumes when the hand leaves (user test 2: the animal moved too often under the fingers). Pets already keep still under the hand (`game/pets`, `hand_on`).
