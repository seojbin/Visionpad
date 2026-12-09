// node --test tactile-compare/usertest2/tests/inventory.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname, '..');

function environment(stored = {}) {
    const elements = new Map(), events = new Map(), speech = [];
    function element() {
        return {value: '', textContent: '', innerHTML: '', dataset: {}, children: [], handlers: {},
            width: 900, height: 600, classList: {toggle() {}, add() {}, remove() {}},
            addEventListener(k, f) { this.handlers[k] = f; },
            append(e) { this.children.push(e); }, setAttribute() {},
            querySelector() { return element(); }, querySelectorAll() { return []; },
            focus() {}, scrollIntoView() {}, click() {}, remove() {},
            getContext() { return new Proxy({}, {get: () => () => {}}); }};
    }
    const document = {getElementById(id) {
        if (!elements.has(id)) elements.set(id, element()); return elements.get(id);
    }, createElement: element, querySelector: () => element(), querySelectorAll: () => [],
    body: element(), addEventListener() {}};
    const window = {addEventListener(k, f) { if (!events.has(k)) events.set(k, []); events.get(k).push(f); },
        dispatchEvent(e) { for (const f of events.get(e.type) || []) f(e); }};
    const ctx = vm.createContext({window, document, Blob, structuredClone, console,
        speechSynthesis: {cancel() {}, getVoices: () => [], addEventListener() {}, speak(u) { speech.push(u.text); }}, SpeechSynthesisUtterance: class {constructor(t) {this.text=t;}},
        localStorage: {getItem: () => JSON.stringify(stored), setItem(k, v) {ctx.saved = JSON.parse(v);}},
        performance: {now: () => 100}, setInterval() {}, clearInterval() {}, setTimeout() {}, clearTimeout() {},
        confirm: () => true, CustomEvent: class {constructor(type, opts) {this.type=type;this.detail=opts.detail;}},
        URL: {createObjectURL(blob) {ctx.download=blob;return 'blob:test';}, revokeObjectURL() {}},
        fetch: async () => ({ok: true, json: async () => ({stopped: true})})});
    window.speechSynthesis = ctx.speechSynthesis;
    const load = file => vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), ctx);
    load('data/test2.js'); load('data/inventory.js'); load('app.js');
    const input = window.DotdewInput;
    const key = k => { input.keyDown(k); input.keyUp(k); };
    return {ctx, window, document, elements, speech, input, key, load};
}

test('the same twelve icons on every page, tab structure, no drawn arrows and corrected C provenance', () => {
    const {window} = environment(), d = window.INVENTORY_DATA;
    const icons12 = ['seed', 'crop', 'fish', 'mineral', 'coin', 'bed', 'pot', 'page', 'person', 'bag', 'arrow_up', 'arrow_down'];
    assert.equal(d.items.length, 55);
    assert.deepEqual(Array.from(d.variants, v => v.letter), ['A', 'B', 'C', 'D', 'E']);
    assert(d.variants.find(v => v.key === 'old').commit.startsWith('d1cb834'));
    assert.deepEqual(Array.from(d.tabs, t => t.symbol), ['tool', 'pot', 'seed', 'fish']);
    const ids = new Set(d.items.map(i => `inventory_${i.id}`));
    for (const v of d.variants) {
        // The real stock's tab pages: tool tab 2, food 2, seeds and crops 1, fish 1.
        assert.deepEqual(Array.from(v.packed, f => f.group), [1, 1, 2, 2, 3, 4]);
        for (const f of v.packed) {
            assert(f.icons);
            const icons = f.objects.filter(o => o.type !== 'tab');
            assert.deepEqual(Array.from(icons, o => o.symbol), icons12);
            assert(icons.every(o => o.type === 'icon'));
            assert.equal(new Set(icons.map(o => `${o.x},${o.y}`)).size, 12);
        }
        if (v.frames !== 'none') {
            const nativeIds = new Set(v.native.flatMap(f => f.objects.filter(o => o.type === 'resource').map(o => o.id)));
            assert.deepEqual(nativeIds, ids);
        }
        for (const mode of ['packed', 'native']) for (const f of v[mode]) {
            assert.equal(f.dots.length, 40); assert(f.dots.every(r => /^[01]{60}$/.test(r)));
            assert.equal(f.timeDots.length, 4); assert(f.timeDots.every(r => /^[01]{40}$/.test(r)));
            // Pages turn with the buttons under the pad; nothing on screen is an arrow.
            assert(f.objects.every(o => o.type !== 'arrow'));
            const tabs = f.objects.filter(o => o.type === 'tab');
            if (v.tabs) {
                assert.deepEqual(tabs.map(t => t.x), [9, 23, 37, 51]);   // four tabs, over the item columns
                assert.deepEqual(tabs.filter(t => t.selected).map(t => t.group), [f.group]);
            } else assert.equal(tabs.length, 0);
        }
    }
    assert.equal(JSON.stringify(d.identical), '[]');
    // Framed and frameless icon-lab pages differ only by the frames.
    assert.notEqual(JSON.stringify(d.variants[0].packed[0].dots), JSON.stringify(d.variants[3].packed[0].dots));
    // E is B without frames: the same icons at the same places, fewer pins.
    const [b, e] = ['current', 'current_none'].map(k => d.variants.find(v => v.key === k));
    assert.equal(e.commit, b.commit);
    for (let i = 0; i < 6; i++) {
        assert.deepEqual(e.packed[i].objects.map(o => [o.symbol, o.x, o.y]), b.packed[i].objects.map(o => [o.symbol, o.x, o.y]));
        const pins = f => f.dots.join('').split('1').length;
        assert(pins(e.packed[i]) < pins(b.packed[i]));
        assert(e.packed[i].dots.every((row, y) => [...row].every((c, x) => c === '0' || b.packed[i].dots[y][x] === '1')));
    }
});

test('pad paging across categories, tabs, same-page variant switch, boundaries and original pages', () => {
    const e = environment(), {window, key, input, document} = e, app = window.CompareApp;
    const sub = () => document.getElementById('page-sub').textContent;
    app.showInventory('lab');
    key('ArrowRight');
    assert.match(sub(), /일반·도구·재료 2 \/ 2 · 전체 2 \/ 6/);
    key('F1');
    assert.match(document.getElementById('page-title').textContent, /B안/);
    assert.match(sub(), /전체 2 \/ 6/);
    app.showInventory('lab');
    const fish = input.state().objects.find(o => o.type === 'tab' && o.group === 4);
    input.move(fish.x, fish.y); input.press(); input.release();
    assert.match(sub(), /물고기 1 \/ 1 · 전체 6 \/ 6/);
    for (let i = 0; i < 10; i++) key('ArrowRight');
    assert.match(sub(), /전체 6 \/ 6/);
    const originalButton = document.getElementById('scene-tabs').children.findLast(b => b.textContent === '원본 분류·페이지');
    originalButton.handlers.click();
    assert.match(document.getElementById('page-sub').textContent, /1 \/ 6/);
    for (let i = 0; i < 5; i++) key('ArrowRight');
    assert.match(document.getElementById('page-sub').textContent, /6 \/ 6/);
    key('F2');
    assert.equal(document.getElementById('group-text').textContent, '디스플레이');
});

test('inventory hover/detail/click and test takeover keep separate input behavior', () => {
    const {window, input, key, speech} = environment(), app = window.CompareApp;
    app.showInventory('current');
    const icon = input.state().objects.find(o => o.type === 'icon' && o.symbol === 'bed');
    input.move(icon.x, icon.y);
    assert.equal(speech.at(-1), '침대 아이콘 (예시)');
    input.setDetailMode(true);
    assert.equal(speech.at(-1), '침대 아이콘 (예시)');
    input.setDetailMode(false); key('F4');
    assert.equal(speech.at(-1), '이것은 클릭입니다.');
    let keys = [];
    app.startTest({frame: {dots: Array(40).fill('0'.repeat(60)), objects: []},
        timeDots: () => Array.from({length: 4}, () => Array(40).fill(0)), describe: () => '', onKey: k => keys.push(k),
        panel: {short: '', title: '', sub: ''}});
    app.showInventory('lab'); key('ArrowRight');
    assert.deepEqual(keys, ['ARROWRIGHT']);
    assert.equal(input.state().page, 'icon_test');
    app.endTest();
});

test('survey migration, participant switching, notes, reset and selective CSV export', async () => {
    const e = environment({participant: 'P01', display: {town: 'bottom_engraved'}, likert: {water: 4}});
    e.load('../export-options.js'); e.load('evaluation.js');
    const {document, ctx} = e, p = document.getElementById('participant'), survey = document.getElementById('inventory-evaluation');
    const answer = value => survey.onchange({target: {dataset: {variant: 'current', question: 'layout'}, value: String(value)}});
    answer(5);
    survey.onchange({target: {name: 'inventory_preference', value: 'tie', dataset: {}}});
    document.getElementById('inventory-notes').handlers.input({target: {value: '한글, "간격"\n탐색 편함'}});
    p.value='P02'; p.handlers.input({target: p}); answer(2);
    p.value='P01'; p.handlers.input({target: p});
    assert.equal(ctx.saved.inventory.ratings.current.layout, 5);
    assert.equal(ctx.saved.surveys.P02.inventory.ratings.current.layout, 2);
    assert.equal(ctx.saved.likert.water, 4);
    document.getElementById('export-csv').handlers.click();
    let csv = await ctx.download.text();
    assert(csv.includes('inventory_likert,P01') && csv.includes('inventory_likert,P02'));
    assert(csv.includes('inventory_preference,P01') && csv.includes('"한글, ""간격""\n탐색 편함"'));
    assert(csv.includes('display_preference,P01') && csv.includes('minigame_likert,P01'));
    document.getElementById('evaluation').handlers.change({target: {
        matches: () => true, dataset: {export: 'inventory'}, checked: false}});
    document.getElementById('export-csv').handlers.click();
    csv = await ctx.download.text(); assert(!csv.includes('inventory_likert'));
    assert.equal(ctx.saved.inventory.ratings.current.layout, 5);
    document.getElementById('reset-results').handlers.click();
    assert.equal(Object.keys(ctx.saved.inventory.ratings).length, 0);
});
