# User test 3 (유저테스트 3차): version library and general A/B test page

Open http://localhost:8013/usertest3/ after starting `usertest\server.py` (see the folder above). Any screen can be compared: each one is a **version** in the library, grouped by a label (`display-home`, `icons`, `inventory`, `map`, ...). `config.js` says which groups a session shows and which evaluation blocks apply to each. **Adding a test means building versions and editing `config.js`, not code.**

## Version library

`versions/<group>/<id>/version.json` + `frames.json`. Ids and groups are lower-case letters, digits, `-` and `_`. A version is frozen once it is built: `frames.json` is checked against `frames_sha256`, and only its status can change.

```
{id, group, name, description, kind, source, build_options, created, status, commit, frames_sha256}
```

| kind | source | pins |
|---|---|---|
| `capture` | `{branch, commit, page, prepare?}` | `page` (a `tactile_audit` scenario name, or a list for several pages) rendered by **that commit's own engine**: `git archive` of its `engine/` and `game/` in a temporary folder, run in its own process (as `usertest2/tools/build_inventory.py` does). `prepare` steps run first (`common/build/runner.py` `PREPARE`: `adopt_cat`, `houseplant_flower`). `random` is seeded with 1 before the engine is built and again before the steps, so what the engine places at start-up (the day's mine rocks) is the same in every build. |
| `transform` | `{from: "<group>/<id>", transforms: [...]}` | Another page version with pin transforms applied in order (`common/build/transforms.py`, copied from `usertest2/tools/build_test2.py`): `outline_furniture`, `menu_top`. |
| `iconset` | `{commit, symbols: [{name, label?, rows?}], frame}` | The symbols in the game's 3 × 4 slots (that commit's `IconGrid`), frame `single`, `double_side` or `none`; `rows` replaces a symbol's drawing. Used by the kinds test. |
| `live` | reserved | A pinned, playable engine. In the schema only; the build refuses it. |

`status` is `candidate` (offered by default), `chosen` or `archived`. `commit` is always the full hash the pins came from (a transform inherits its source's) and is written on every CSV row.

### Versions in development: `ut3/<group>/<id>` branches

The game change behind a new version lives on its own branch, `ut3/<group>/<id>` (for example `ut3/display-home/big-bed`), made from `main`. The branch holds only the game change (`game/`, and `engine/` with the owner's approval), never the version files. Captures read the branch's commit through `git archive`, so the branch is never checked out to run the test, and the game on `main` stays as it is. The version files (`usertest3/versions/...`) are committed where usertest3 lives, normally `main` through a pull request. If the version is chosen, its branch is merged into `main` the same way. A branch that was not chosen is kept: its commit is what the version's pins came from.

### Add a version

1. Make the change on its branch and commit it:
   ```powershell
   git switch -c ut3/display-home/big-bed main
   # edit game/..., then run the game's tests
   git commit -am "Bigger bed outline for user test 3"
   git switch -        # back to the branch with usertest3
   ```
2. Build the version. Any rev is stored as the full commit hash, and an existing id is refused (versions are frozen: choose a new id instead of rebuilding):
   ```powershell
   # capture: a tactile_audit scenario (list them with engine\tools\tactile_audit.py); --page repeats for several pages
   .venv\Scripts\python.exe usertest\usertest3\tools\build.py --group display-home --id big-bed --kind capture `
       --commit ut3/display-home/big-bed --branch ut3/display-home/big-bed --page home `
       --prepare adopt_cat --prepare houseplant_flower --name "큰 침대" --description "침대 외곽선 확대"
   # transform of an existing page version
   .venv\Scripts\python.exe usertest\usertest3\tools\build.py --group display-home --id big-bed-top --kind transform `
       --from display-home/big-bed --transform menu_top --name "큰 침대 · 메뉴 상단"
   # icon set (or --symbols-file symbols.json: a list of {name, label, rows})
   .venv\Scripts\python.exe usertest\usertest3\tools\build.py --group icons --id thin --kind iconset `
       --commit main --symbols seed,crop,fish,mineral --frame single
   ```
   `--branch` is checked: the commit must be on that branch (local or `origin/`).
3. Check it: `.venv\Scripts\python.exe usertest\usertest3\tools\list.py --group display-home`, then open the page and look at it with F1.
4. Add its id to the group's `versions` in `config.js` (or leave the group on `"candidates"`). Commit `versions/<group>/<id>/`, the rewritten `versions/index.js` and `config.js` together.

## Run a session

1. Start the server (`usertest\server.py`, see the folder above) and open http://localhost:8013/usertest3/ in Chrome or Edge. Connect the Dot Pad with **USB 패드 연결** or **블루투스 패드 연결**.
2. Enter the participant ID and press **이 참가자로 시작**. Untick any version this participant should not see (default: every candidate).
3. Show each group with F2 and its versions with F1, then go through that group's blocks under **평가** (details below).
4. Press **결과 CSV 저장** after each participant. Answers stay in this browser until **이 브라우저의 응답 모두 지우기**.

## Mark one chosen

When a group's result is decided:

```powershell
.venv\Scripts\python.exe usertest\usertest3\tools\status.py display-home/big-bed chosen
.venv\Scripts\python.exe usertest\usertest3\tools\status.py display-home/bottom-engraved archived     # versions no longer offered
.venv\Scripts\python.exe usertest\usertest3\tools\list.py --group display-home
```

The status is the only thing that changes in a built version (`frames.json` stays frozen). `status.py` rewrites `versions/index.js`; commit both. Archived versions stay in the library and in old CSVs, but a group on `"candidates"` no longer offers them. Then open a pull request that merges the chosen version's branch (`ut3/display-home/big-bed`) into `main`.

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

`tools/usertest2_versions.py` rebuilt user test 2's display versions A–D (village and home: a capture plus three transforms) and its three icon frames (iconsets) at `42e3fa6`. `usertest2/data/test2.js` records `56acdce+` (built with uncommitted changes, committed next as `42e3fa6`). `tests/test_versions.py` checks that these versions match `test2.js` pin for pin, which shows the library can express an earlier test.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s usertest/usertest3/tests -t usertest/usertest3/tests
node --test usertest/usertest3/tests/test_frontend.cjs
```
