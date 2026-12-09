# Flowers

The houseplant at home: buying morning glory seeds, planting, watering by keeping the hand over the pot, daily growth and wilting, and the harvest bonus while it blooms.

| Item | Value |
|---|---|
| Code | `feature.py` (`Flowers`) |
| Pages | `flower_detail` ("Flower pot") The pot is drawn as a raised outline (the watering hit area is still the whole pot, `pot_dots`); the home blossom is drawn pin by pin as part of its stem. The detail drawing sits in rows 1–26 (`DETAIL_DY`), the action icons in the bottom grid row. In the home scene the pot stands below the bed at x 9–15 (rows 21–23) with few pins: a three-row pot outline and a one-pin plant with small leaves (`HOME_POT`, `HOME_PLANTS`; the flower reaches row 12). The menu icon (`FLOWER_STAGE_PATTERNS`) is the same pot with the plant's top rows, at most 7 × 7 pins in a 13 × 11 frame. |
| Actions | `flower:open`, `flower:plant`, `flower:water`, `flower:empty` (run before the night guard; the handler checks `day_ended`) |
| Object types | `flower_pot` (icon on home, full drawing on the detail page) |
| Owned engine attributes (save format) | `flower_seeds`, `houseplant`, `flower_watering`, `flower_contact_at` |
| Shared attributes written | `resources["coin"]` (via `add_resource`), `current_page` (via `set_page`), `last_pointer` |
| Shared attributes read | `config`, `current_page`, `day_ended`, `paused`, `sleep_until`, `dotpad` |
| Items | `seed_morning_glory` (SEED, `flower_seeds`), `seed_sunflower`, `seed_orchid` (SEED, `flower_seed_stock`); registered with `reg.item` (`engine/items`) |
| Events | `reset` (`Reset.FLOWERS`), `end_of_day` (`EndOfDay.FLOWERS`), `before_navigation` |
| Slots contributed | `home.objects`, `home.scene_objects`, `home.scene`, `shop.buy_items` (fixed price), `harvest.bonus` |
| State key | `flowers` in `/api/state` |
| Saves | `flower_contact_at` and `flower_watering` are reset on save and load; all four attributes default from a fresh engine for older saves |
| Config | `engine/config/game.json` → `flowers.*` (`seed_price`, `watering_seconds`, `contact_gap_seconds`, `sprout_days`, `stem_days`, `bloom_cycle_days`, `bloom_wilt_increment`, `dry_wilt_increment`, `harvest_bonus`) |
| Engine API used | none from other features; core helpers `add_resource`, `resource`, `set_page`, `back_arrow`, `draw_solid_pattern`, `night_only_response`, `icon_layout.grid` (slot centres), `engine.display.icons.SCENE_BOTTOM` |
| Client (web) | `game/flowers/client.js` (100 ms pointer re-send while the mouse rests on the pot during watering); textures `engine/web/spectator/assets/flower-backgrounds.png`, `flower-items.png`, `flower-stages.png`. `client.js` is added to the game page automatically, load position `order.ClientScripts.FLOWERS`. |
| Tests | No dedicated tests yet. Covered by `engine/tests/python/saves/test_save_compat.py` (owned attributes) and `engine/tests/python/core/test_registry.py`. |

## Rowan and shelter update

Flower-seed purchases apply the core purchase-food discount, while remaining exempt from weekly market changes.
