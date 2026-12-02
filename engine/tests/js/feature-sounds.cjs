/* Test support: the feature sound map the server puts on the game page as window.DOTDEW_FEATURE_SOUNDS
   (reg.sound in game/<name>/feature.py; engine/server/features.py). Require this before game-audio.js
   in a Node test that checks or plays feature sounds. */
const {spawnSync} = require('node:child_process');
const {existsSync} = require('node:fs');
const {join} = require('node:path');

const root = join(__dirname, '..', '..', '..');
const python = join(root, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const run = spawnSync(existsSync(python) ? python : 'python', ['-m', 'engine.server.features', '--sounds'],
                      {cwd: root, encoding: 'utf8'});
if (run.status !== 0) throw new Error(`Could not read the feature sound map: ${run.stderr || run.error}`);
globalThis.DOTDEW_FEATURE_SOUNDS = JSON.parse(run.stdout);
module.exports = globalThis.DOTDEW_FEATURE_SOUNDS;
