# User test 3 (유저테스트 3차): version library and general A/B test page

Open http://localhost:8013/usertest3/ after starting `usertest\server.py` (see the folder above). Any screen can be compared: each one is a **version** in the library, grouped by a label (`map`, `inventory`, ...). `config.js` says which groups a session shows and which evaluation blocks apply to each. **Adding a test means building versions and editing `config.js`, not code.**

## Version library

`versions/<group>/<id>/version.json` + `frames.json`. Ids and groups are lower-case letters, digits, `-` and `_`. A version is frozen once it is built: `frames.json` is checked against `frames_sha256`, and only its status can change.

```
{id, group, name, description, kind, source, build_options, created, status, commit, frames_sha256}
```

| kind | source | pins |
|---|---|---|
| `capture` | `{branch, commit, page, prepare?, settings?}` | `page` (a `tactile_audit` scenario name, or a list for several pages) rendered by **that commit's own engine**: `git archive` of its `engine/` and `game/` in a temporary folder, run in its own process (as `usertest2/tools/build_inventory.py` does). `prepare` steps run first (`common/build/runner.py` `PREPARE`: `adopt_cat`, `houseplant_flower`). `settings` (`--setting PATH=VALUE`, repeatable) replace values in that commit's `engine/config/game.json` before its engine starts, for what the game chooses by setting rather than by branch: `{"interaction.inventory.frame_style": "lattice"}`. The value is read as JSON when it parses, otherwise kept as text; a path that is not in that commit's `game.json` stops the build. A capture without settings loads the config as it is. `random` is seeded with 1 before the engine is built and again before the steps, so what the engine places at start-up (the day's mine rocks) is the same in every build. |
| `transform` | `{from: "<group>/<id>", transforms: [...]}` | Another page version with pin transforms applied in order (`common/build/transforms.py`, copied from `usertest2/tools/build_test2.py`): `outline_furniture`, `menu_top`. |
| `iconset` | `{commit, symbols: [{name, label?, rows?}], frame}` | The symbols in the game's 3 × 4 slots (that commit's `IconGrid`), frame `single`, `double_side` or `none`; `rows` replaces a symbol's drawing. Used by the kinds test. |
| `live` | reserved | A pinned, playable engine. In the schema only; the build refuses it. |

`status` is `candidate` (offered by default), `chosen` or `archived`. `commit` is always the full hash the pins came from (a transform inherits its source's) and is written on every CSV row.

### Versions in development: `ut3/<group>/<id>` branches

The game change behind a new version lives on its own branch, `ut3/<group>/<id>` (for example `ut3/map/connected-roads`), made from `main`. The branch holds only the game change (`game/`, and `engine/` with the owner's approval), never the version files. Captures read the branch's commit through `git archive`, so the branch is never checked out to run the test, and the game on `main` stays as it is. The version files (`usertest3/versions/...`) are committed where usertest3 lives, normally `main` through a pull request. If the version is chosen, its branch is merged into `main` the same way. A branch that was not chosen is kept: its commit is what the version's pins came from.

### Add a version

1. Make the change on its branch and commit it:
   ```powershell
   git switch -c ut3/map/big-arrows main
   # edit game/..., then run the game's tests
   git commit -am "Bigger exit arrows for user test 3"
   git switch -        # back to the branch with usertest3
   ```
2. Build the version. Any rev is stored as the full commit hash, and an existing id is refused (versions are frozen: choose a new id instead of rebuilding):
   ```powershell
   # capture: a tactile_audit scenario (list them with engine\tools\tactile_audit.py); --page repeats for several pages
   .venv\Scripts\python.exe usertest\usertest3\tools\build.py --group map --id big-arrows --kind capture `
       --commit ut3/map/big-arrows --branch ut3/map/big-arrows `
       --page pasture --page farm --page home --page village --page mine --page "fishing lake" `
       --prepare adopt_cat --name "큰 화살표" --description "출구 화살표 확대"
   # capture with a game setting instead of a branch (repeat --setting for several)
   .venv\Scripts\python.exe usertest\usertest3\tools\build.py --group frames --id lattice --kind capture `
       --commit main --branch main --setting interaction.inventory.frame_style=lattice `
       --page "inventory, every item owned: Food page 1" --name "격자"
   # transform of an existing page version
   .venv\Scripts\python.exe usertest\usertest3\tools\build.py --group map --id big-arrows-top --kind transform `
       --from map/big-arrows --transform menu_top --name "큰 화살표 · 메뉴 상단"
   # icon set, in a group of its own (the kinds block needs every version of its group to be an icon set
   # with the same symbols); or --symbols-file symbols.json: a list of {name, label, rows}
   .venv\Scripts\python.exe usertest\usertest3\tools\build.py --group inventory-symbols --id thin --kind iconset `
       --commit main --symbols seed,crop,fish,mineral --frame single
   ```
   `--branch` is checked: the commit must be on that branch (local or `origin/`).
3. Check it: `.venv\Scripts\python.exe usertest\usertest3\tools\list.py --group map`, then open the page and look at it with F1.
4. Add its id to the group's `versions` in `config.js` (or leave the group on `"candidates"`). Commit `versions/<group>/<id>/`, the rewritten `versions/index.js` and `config.js` together.

## Run a session

1. Start the server (`usertest\server.py`, see the folder above) and open http://localhost:8013/usertest3/ in Chrome or Edge. Connect the Dot Pad with **USB 패드 연결** or **블루투스 패드 연결**.
2. Enter the participant ID and press **이 참가자로 시작**. Untick any version this participant should not see (default: every candidate).
3. Show each group with F2 and its versions with F1, then go through that group's blocks under **평가** (details below).
4. Press **결과 CSV 저장** after each participant. Answers stay in this browser until **이 브라우저의 응답 모두 지우기**.

## Mark one chosen

When a group's result is decided:

```powershell
.venv\Scripts\python.exe usertest\usertest3\tools\status.py map/connected-roads chosen
.venv\Scripts\python.exe usertest\usertest3\tools\status.py map/current archived     # versions no longer offered
.venv\Scripts\python.exe usertest\usertest3\tools\list.py --group map
```

The status is the only thing that changes in a built version (`frames.json` stays frozen). `status.py` rewrites `versions/index.js`; commit both. Archived versions stay in the library and in old CSVs, but a group on `"candidates"` no longer offers them. Then open a pull request that merges the chosen version's branch (`ut3/map/connected-roads`) into `main`.

## Test page in detail

1. **세션 준비**: enter the participant ID and press **이 참가자로 시작**. Untick versions a participant should not see (default: every candidate). Picks and answers are stored per participant in this browser.
2. **패드**: F1 next version in the group, F2 next group, ← → pages within a version, F4 / Space / click to press, Shift for the detail text, F3 to repeat. Lower panel: rows 0–1 one block per version of the group (the current one raised), rows 2–3 one pin per page. A capture with its own lower panel (the game's) shows that instead. Connect a Dot Pad over USB or Bluetooth as in the other tests.
3. **평가**: per group, the blocks from `config.js` (`usertest/common/blocks/`):

| Block | Config | What is recorded |
|---|---|---|
| `likert` | `items: [{key, text}]` | 1–5 per item per version |
| `preference` | `question?`, `allowTie?` | The favourite version and a reason |
| `kinds` | `questions`, `icons: [min, max]`, `kinds: [min, max]`, `order`, `feedback` | As in user tests 1 and 2: how many kinds of icon (iconset versions with the same symbol list) |
| `task` | `items: [{key, prompt, page?, target: {type?, id?, label?}}]` | Find X on a version: time, success, wrong presses. With `page` (a page name of the frames, e.g. `home`) the task starts on that page and the target counts only there |

**결과 CSV 저장** writes all saved participants. Columns: user test 2's (`section, participant, session, item, choice_or_answer, detail, trial, question, icons_shown, kinds_actual, correct, error, ms, symbols, time, engine, notes, recognized, attempts, cleared`), then `group, version, kind, commit`. Every row has the group, the version id, its kind and its commit (`engine` repeats the commit). A preference of "차이 없음" has no single version: `version` is empty and `commit` lists `id:commit` for every version of the group. **CSV 포함** beside each group filters the export only; it never deletes answers.

## The versions in this folder

`map` (first group): the six location pages (`pasture`, `farm`, `home`, `village`, `mine`, `fishing lake`, the order of the F1 map, `--prepare adopt_cat`). `current` is `main`; `connected-roads` is `ut3/map/connected-roads`: roads that carry on from one scene to the next, with exit arrows on the pad edge (see that branch's `game/*/README.md`). The tasks start on the page they name (`home`, `village`).

`frames` (second group): the inventory frame styles of PR #13 (`interaction.inventory.frame_style`) on the same commit (`main` at `251e522`), the same grid (`2x4`) and the same symbols (`big`), so the frame is the only difference: `single` (the game's current frame), `double-side-out`, `none`, `lattice`, `cross`, `cross-mid`, each a capture with `--setting interaction.inventory.frame_style=<style>` of the nine inventory pages with every item owned (as below). `double_side` is left out: the game refuses it with big symbols in the 2x4 grid (the doubled sides leave too little room for the 9-pin crop and fish). Every style passed `engine/tools/tactile_audit.py --frame-style <style>` with 0 problems before it was built. The tasks start on the page that holds their target (Salmon: Fish and minerals page 1; Pickaxe: Tools page 2), so their time is the search within one page, not the paging, which is the same in every version.

`inventory` (last group): every inventory page with every item owned (`owned_inventory_pages` in `engine/tools/tactile_audit.py`, in tab order). `grid-2x4` is `main`; `grid-2x3` is `ut3/inventory/grid-2x3`.

The library holds only user test 3's own versions. The transform and icon set kinds are tested on the small library in `tests/fixtures/versions/` (a `home` capture, a transform of it, and three icon sets), which is not shown in a session.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s usertest/usertest3/tests -t usertest/usertest3/tests
node --test usertest/usertest3/tests/test_frontend.cjs
```
