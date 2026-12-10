// User tests 1 and 2 stay exactly as they were run (tag usertest-v1-v2-final): their data files and their
// CSV exports for fixed sample answers must equal usertest/tests/reference/ byte for byte.
// Run with: node --test usertest/tests/test_reference.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {csvText, FILES} = require('./reference/sample_exports.cjs');

const ROOT = path.resolve(__dirname, '..');          // usertest/
const REFERENCE = path.join(__dirname, 'reference');
const TAG = 'usertest-v1-v2-final';
const DATA = ['usertest1/data', 'usertest2/data'];

function files(folder) { return fs.readdirSync(folder).filter(f => fs.statSync(path.join(folder, f)).isFile()).sort(); }

test('usertest1/data and usertest2/data equal the reference copies byte for byte', () => {
    for (const folder of DATA) {
        const current = path.join(ROOT, folder), saved = path.join(REFERENCE, folder);
        assert.deepEqual(files(current), files(saved), `${folder}: the same files`);
        for (const file of files(saved))
            assert(fs.readFileSync(path.join(current, file)).equals(fs.readFileSync(path.join(saved, file))), `${folder}/${file} differs`);
    }
});

for (const version of [1, 2]) {
    test(`usertest${version} CSV export of the fixed sample answers equals the reference byte for byte`, async () => {
        const now = await csvText(ROOT, version);
        const saved = fs.readFileSync(path.join(REFERENCE, FILES[version]));
        assert(now.equals(saved), `usertest${version}: the CSV export changed\n--- reference\n${saved}\n--- now\n${now}`);
    });
}

test(`the reference data copies are the tagged files (${TAG})`, t => {
    const git = (...args) => execFileSync('git', ['-C', ROOT, ...args], {maxBuffer: 1 << 26});
    try { git('rev-parse', '--verify', '--quiet', `${TAG}^{commit}`); } catch { return t.skip(`tag ${TAG} is not in this clone (git fetch --tags)`); }
    for (const folder of DATA) for (const file of files(path.join(REFERENCE, folder))) {
        const tagged = git('show', `${TAG}:usertest/${folder}/${file}`);
        // The working copy may have CRLF line endings (core.autocrlf); the tagged blob has the repository's.
        const saved = fs.readFileSync(path.join(REFERENCE, folder, file)).toString('utf8').replace(/\r\n/g, '\n');
        assert.equal(saved, tagged.toString('utf8').replace(/\r\n/g, '\n'), `${folder}/${file}`);
    }
});
