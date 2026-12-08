// Run with: node --test tactile-compare/tests/test_frontend.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');

function environment(version) {
    const elements = new Map(), listeners = new Map(), timeouts = new Map();
    const element = () => ({value: 'P01', checked: false, dataset: {}, disabled: false,
        textContent: '', innerHTML: '', handlers: {}, addEventListener(type, fn) { this.handlers[type] = fn; },
        querySelector() { return element(); }, querySelectorAll() { return []; },
        append() {}, click() {}, remove() {}, focus() {}, scrollIntoView() {}, getContext() { return {}; }});
    const document = {getElementById(id) {
        if (!elements.has(id)) elements.set(id, element());
        return elements.get(id);
    }, querySelector() { return element(); }, querySelectorAll() { return []; },
    createElement: element, body: {append() {}}, addEventListener() {}};
    const window = {addEventListener(type, fn) {
        if (!listeners.has(type)) listeners.set(type, []);
        listeners.get(type).push(fn);
    }, dispatchEvent(e) { for (const fn of listeners.get(e.type) || []) fn(e); }};
    const ctx = vm.createContext({window, document, Blob, structuredClone, console,
        performance: {now: () => 1000}, localStorage: {getItem() { return null; }, setItem() {}},
        setTimeout(fn) { const id = timeouts.size + 1; timeouts.set(id, fn); return id; },
        clearTimeout(id) { timeouts.delete(id); }, setInterval() { return 1; }, clearInterval() {},
        CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } },
        URL: {createObjectURL(blob) { ctx.download = blob; return 'blob:test'; }, revokeObjectURL() {}},
        fetch: async () => ({ok: true, json: async () => ({stopped: true})}),
    });
    const load = file => vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), ctx);
    load(`usertest${version}/data/${version === 1 ? 'frames' : 'test2'}.js`);
    return {ctx, window, document, timeouts, load};
}

function evaluation(version) {
    const env = environment(version), {ctx, window, load} = env;
    window.CompareApp = {data: window.TEST2_DATA || window.COMPARE_DATA,
        pages: [], versions: [{key: 'bottom_engraved', letter: 'A', text: '메뉴 하단 · 가구 음각'}],
        speak() {}, pageIndex() { return -1; }, finishMinigame() {}, stopMinigame() {}};
    load('export-options.js');
    let source = fs.readFileSync(path.join(root, `usertest${version}/evaluation.js`), 'utf8');
    source = source.slice(0, source.lastIndexOf('\n$("participant").value = result.participant;'));
    source += '\nwindow.testAPI = {result, exportCsv, persist, saveSurvey};\n})();';
    vm.runInContext(source, ctx);
    window.testAPI.result.participant = 'P01';
    return env;
}

function parseCsv(text) {
    const rows = [], row = []; let cell = '', quoted = false;
    text = text.replace(/^\uFEFF/, '');
    for (let i = 0; i < text.length; i++) {
        const c = text[i];
        if (c === '"') {
            if (quoted && text[i + 1] === '"') { cell += '"'; i++; }
            else quoted = !quoted;
        } else if (!quoted && (c === ',' || c === '\n')) {
            row.push(cell.replace(/\r$/, '')); cell = '';
            if (c === '\n') { rows.push(row.splice(0)); }
        } else cell += c;
    }
    row.push(cell); rows.push(row);
    return rows;
}

test('test 2 CSV: selection, Korean multiline notes, numeric summaries and participant isolation', async () => {
    const {ctx, window} = evaluation(2), api = window.testAPI, r = api.result;
    const scene = window.TEST2_DATA.scenes[0].key;
    r.display[scene] = 'bottom_engraved';
    r.notes[scene] = '한글, "따옴표"\n두 번째 줄';
    r.likert.shearing = 4;
    r.attempts.push({participant: 'P01', minigame: 'shearing', outcome: 'clear', recognized: true, ms: 1234, time: '2026-12-08T00:00:00Z'},
        {participant: 'P02', minigame: 'shearing', outcome: 'fail', recognized: false, ms: 2345, time: '2026-12-08T00:01:00Z'});
    r.surveys.P02 = {display: {}, notes: {}, likert: {shearing: 2}};
    r.exportOptions.icons = false;
    api.exportCsv();
    let rows = parseCsv(await ctx.download.text()), header = rows.shift();
    assert(rows.every(row => row.length === header.length));
    const objects = rows.map(row => Object.fromEntries(header.map((key, i) => [key, row[i]])));
    const preference = objects.find(row => row.section === 'display_preference');
    assert.equal(preference.notes, r.notes[scene]);
    assert.equal(preference.time, '');
    const summaries = objects.filter(row => row.section === 'minigame_summary');
    assert.equal(summaries.length, 2);
    assert.equal(summaries.find(row => row.participant === 'P01').cleared, '1');
    assert.equal(summaries.find(row => row.participant === 'P02').cleared, '0');
    assert.equal(objects.find(row => row.section === 'minigame_likert' && row.participant === 'P02').choice_or_answer, '2');
    r.exportOptions['game:shearing'] = false;
    api.exportCsv();
    rows = parseCsv(await ctx.download.text());
    assert.equal(rows.length, 2);
    assert.equal(rows[1][0], 'display_preference');
    r.exportOptions.display = false;
    ctx.download = null; api.exportCsv();
    assert.equal(ctx.download, null, 'no empty file when all recorded sections are excluded');
    assert.equal(r.attempts.length, 2, 'selection never removes saved attempts');
});

test('test 1 CSV: group selection and previous participants are preserved', async () => {
    const {ctx, window} = evaluation(1), api = window.testAPI, r = api.result;
    r.likert.icons_old = 3;
    r.surveys.P02 = {icons_old: 5};
    r.exportOptions.icons = false;
    api.exportCsv();
    let rows = parseCsv(await ctx.download.text());
    assert.equal(rows.length, 3);
    assert.deepEqual(rows.slice(1).map(row => row[9]).sort(), ['3', '5']);
    r.exportOptions['likert:icons'] = false;
    ctx.download = null; api.exportCsv();
    assert.equal(ctx.download, null);
});

test('minigame keeps its clear screen and an explicit restart accepts input again', async () => {
    const {ctx, window, timeouts} = environment(2);
    let source = fs.readFileSync(path.join(root, 'usertest2/app.js'), 'utf8');
    source = source.slice(0, source.lastIndexOf('\nbuildPageTabs();'));
    source += `
    rebuild = () => {}; speak = () => {};
    window.testAPI = {applyPlay, finishPlay, playPointer, stopPlay, startPlay, texturedWoolDots,
        settled: () => playQueue,
        setup(value) { play = value; playToken = 7; }, current: () => play};
    })();`;
    vm.runInContext(source, ctx);
    const api = window.testAPI;
    const initial = {page: 'shearing', dots: [[1]], time_dots: [[0]], inspect_objects: []};
    api.setup({key: 'shearing', state: structuredClone(initial), initialState: initial, done: false});
    let events = 0;
    window.addEventListener('minigame-done', e => { events++; assert.equal(e.detail.outcome, 'clear'); });
    api.applyPlay({done: true, outcome: 'clear', state: {page: 'animal_detail'}}, 7);
    assert.equal(api.current().state.page, 'minigame_result');
    assert.equal(api.playPointer('down', 30, 20), true);
    api.applyPlay({done: true, outcome: 'clear'}, 7);
    assert.equal(events, 1);
    for (const callback of timeouts.values()) callback();
    assert.equal(api.current().state.page, 'minigame_result');
    assert.equal(api.playPointer('move', 30, 20), true);
    const requests = [];
    ctx.fetch = async (url) => {
        requests.push(url);
        return {ok: true, json: async () => url.endsWith('/stop') ? {stopped: true} :
            {done: false, state: structuredClone(initial)}};
    };
    // Restart before the old stop request has drained: the stop must precede the new start.
    api.startPlay('shearing');
    await api.settled();
    assert.equal(api.current().done, false);
    assert.equal(api.current().state.page, 'shearing');
    assert.deepEqual(requests, ['/api/mg/stop', '/api/mg/start']);
    api.playPointer('move', 20, 20);
    await api.settled();
    assert.equal(requests.at(-1), '/api/mg/pointer');

    // An older still-running server may send solid wool: its raised pins must pass the mask.
    const solid = Array.from({length: 40}, () => Array(60).fill(1));
    const textured = api.texturedWoolDots(solid);
    const expected = window.TEST2_DATA.minigames.find(m => m.key === 'shearing').dots;
    for (let y = 1; y < 36; y++) for (let x = 2; x < 57; x++)
        assert.equal(textured[y][x], Number(expected[y][x]));
    solid[20][20] = 0;
    assert.equal(api.texturedWoolDots(solid)[20][20], 0, 'erased wool never rises again');
    api.stopPlay(false);
    assert.equal(api.current(), null);
    await new Promise(resolve => setImmediate(resolve));
});
