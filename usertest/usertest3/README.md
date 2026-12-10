# User test 3 (유저테스트 3차): version library and general A/B test page

Open http://localhost:8013/usertest3/ after starting `usertest\server.py` (see the folder above). Any screen can be compared: each one is a **version** in the library, grouped by a label (`display-home`, `icons`, `inventory`, `map`, ...). `config.js` says which groups a session shows and which evaluation blocks apply to each. **Adding a test means building versions and editing `config.js`, not code.**

## Version library

`versions/<group>/<id>/version.json` + `frames.json`. Ids and groups are lower-case letters, digits, `-` and `_`. A version is frozen once it is built: `frames.json` is checked against `frames_sha256`, and only its status can change.

```
{id, group, name, description, kind, source, build_options, created, status, commit, frames_sha256}
```

| kind | source | pins |
|---|---|---|
| `capture` | `{branch, commit, page, prepare?}` | `page` (a `tactile_audit` scenario name, or a list for several pages) rendered by **that commit's own engine**: `git archive` of its `engine/` and `game/` in a temporary folder, run in its own process (as `usertest2/tools/build_inventory.py` does). `prepare` steps run first (`common/build/runner.py` `PREPARE`: `adopt_cat`, `houseplant_flower`). |
| `transform` | `{from: "<group>/<id>", transforms: [...]}` | Another page version with pin transforms applied in order (`common/build/transforms.py`, copied from `usertest2/tools/build_test2.py`): `outline_furniture`, `menu_top`. |
| `iconset` | `{commit, symbols: [{name, label?, rows?}], frame}` | The symbols in the game's 3 × 4 slots (that commit's `IconGrid`), frame `single`, `double_side` or `none`; `rows` replaces a symbol's drawing. Used by the kinds test. |
| `live` | reserved | A pinned, playable engine. In the schema only; the build refuses it. |

`status` is `candidate` (offered by default), `chosen` or `archived`. `commit` is always the full hash the pins came from (a transform inherits its source's) and is written on every CSV row.

### Tools

```powershell
# capture: any rev is stored as the full hash; --page repeats for several pages
.venv\Scripts\python.exe usertest\usertest3\tools\build.py --group display-home --id my-home --kind capture `
    --commit ut3/display-home/my-home --branch ut3/display-home/my-home --page home --name "새 집 화면"
# transform of an existing version
.venv\Scripts\python.exe usertest\usertest3\tools\build.py --group display-home --id my-home-top --kind transform `
    --from display-home/my-home --transform menu_top
# icon set (or --symbols-file symbols.json with {name, label, rows})
.venv\Scripts\python.exe usertest\usertest3\tools\build.py --group icons --id thin --kind iconset `
    --commit main --symbols seed,crop,fish,mineral --frame single
.venv\Scripts\python.exe usertest\usertest3\tools\list.py [--group G] [--status S]
.venv\Scripts\python.exe usertest\usertest3\tools\status.py display-home/my-home chosen
```

`build.py` refuses an id that exists. `build.py` and `status.py` rewrite `versions/index.js`, which the page loads; commit `versions/` with it.

**Branches.** A version in development lives on a branch `ut3/<group>/<id>`: change the game there, commit, and capture that commit with `--branch ut3/<group>/<id>` (the build checks that the commit is on the branch). The page never runs the branch; the pins come from its commit. When a version is `chosen`, its branch can be merged into `main` through a pull request.

## Test page

1. **세션 준비**: enter the participant ID and press **이 참가자로 시작**. Untick versions a participant should not see (default: every candidate). Picks and answers are stored per participant in this browser.
2. **패드**: F1 next version in the group, F2 next group, ← → pages within a version, F4 / Space / click to press, Shift for the detail text, F3 to repeat. Lower panel: rows 0–1 one block per version of the group (the current one raised), rows 2–3 one pin per page. A capture with its own lower panel (the game's) shows that instead. Connect a Dot Pad over USB or Bluetooth as in the other tests.
3. **평가**: per group, the blocks from `config.js` (`usertest/common/blocks/`):

| Block | Config | What is recorded |
|---|---|---|
| `likert` | `items: [{key, text}]` | 1–5 per item per version |
| `preference` | `question?`, `allowTie?` | The favourite version and a reason |
| `kinds` | `questions`, `icons: [min, max]`, `kinds: [min, max]`, `order`, `feedback` | As in user tests 1 and 2: how many kinds of icon (iconset versions with the same symbol list) |
| `task` | `items: [{key, prompt, target: {type?, id?, label?}}]` | Find X on a version: time, success, wrong presses |

**결과 CSV 저장** writes all saved participants. Columns: user test 2's (`section, participant, session, item, choice_or_answer, detail, trial, question, icons_shown, kinds_actual, correct, error, ms, symbols, time, engine, notes, recognized, attempts, cleared`), then `group, version, kind, commit`. Every row has the group, the version id, its kind and its commit (`engine` repeats the commit). A preference of "차이 없음" has no single version: `version` is empty and `commit` lists `id:commit` for every version of the group. **CSV 포함** beside each group filters the export only; it never deletes answers.

## The versions in this folder

`tools/usertest2_versions.py` rebuilt user test 2's display versions A–D (village and home: a capture plus three transforms) and its three icon frames (iconsets) at `42e3fa6`. `usertest2/data/test2.js` records `56acdce+` (built with uncommitted changes, committed next as `42e3fa6`). `tests/test_versions.py` checks that these versions match `test2.js` pin for pin, which shows the library can express an earlier test.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s usertest/usertest3/tests -t usertest/usertest3/tests
node --test usertest/usertest3/tests/test_frontend.cjs
```
