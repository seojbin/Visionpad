// Run with: node --test usertest/usertest3/tests/test_frontend.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const UT3 = path.resolve(__dirname, '..');
// Values from the vm context have that realm's prototypes: compare them as plain JSON.
const same = (actual, expected, message) => assert.deepEqual(JSON.parse(JSON.stringify(actual)), JSON.parse(JSON.stringify(expected)), message);
const COMMON = path.resolve(UT3, '..', 'common');
// A small library with one version of each kind (tests/fixtures/versions) and a session over it, for the
// blocks and kinds the committed library does not use (transform, iconset, kinds).
const FIXTURES = path.join(__dirname, 'fixtures', 'versions');
const FIXTURE_CONFIG = {title: 'fixture', store: 'fixture', groups: [
    {key: 'fixture-display', title: '집', versions: ['base', 'outline-top'], blocks: [
        {type: 'task', items: [{key: 'bed', prompt: '침대를 찾아 누르세요.', target: {label: 'Bed'}}]},
        {type: 'likert', items: [{key: 'find', text: '찾기 쉬웠다.'}, {key: 'satisfaction', text: '만족스러웠다.'}]},
        {type: 'preference', question: '어느 쪽?', allowTie: true},
    ]},
    {key: 'fixture-icons', title: '아이콘', versions: ['single', 'double-side', 'none'], blocks: [
        {type: 'kinds', questions: 3, icons: [4, 8], kinds: [2, 4], order: 'random', feedback: false},
    ]},
]};
const USERTEST2_COLUMNS = ['section', 'participant', 'session', 'item', 'choice_or_answer', 'detail', 'trial', 'question',
    'icons_shown', 'kinds_actual', 'correct', 'error', 'ms', 'symbols', 'time', 'engine', 'notes', 'recognized', 'attempts', 'cleared'];

function stubElement() {
    const el = {value: '', checked: false, dataset: {}, disabled: false, hidden: false, textContent: '', innerHTML: '', className: '',
        handlers: {}, addEventListener(type, fn) { (this.handlers[type] ||= []).push(fn); },
        querySelector() { return stubElement(); }, querySelectorAll() { return []; }, closest() { return null; },
        append() {}, click() {}, remove() {}, focus() {}, scrollIntoView() {}, getContext() { return null; },
        getBoundingClientRect() { return {left: 0, top: 0, width: 900, height: 600}; }, width: 900, height: 600};
    return el;
}
function environment({fixtures = false} = {}) {
    const elements = new Map(), listeners = new Map(), events = [];
    const document = {getElementById(id) { if (!elements.has(id)) elements.set(id, stubElement()); return elements.get(id); },
        querySelector() { return stubElement(); }, querySelectorAll() { return []; }, createElement: stubElement,
        body: {append() {}}, addEventListener() {}, activeElement: null};
    const window = {addEventListener(type, fn) { (listeners.get(type) || listeners.set(type, []).get(type)).push(fn); },
        dispatchEvent(e) { events.push(e); for (const fn of listeners.get(e.type) || []) fn(e); }};
    const storage = new Map();
    const ctx = vm.createContext({window, document, console, structuredClone, Blob, performance: {now: () => 1000},
        localStorage: {getItem: k => storage.get(k) ?? null, setItem: (k, v) => storage.set(k, v)},
        setTimeout() { return 1; }, clearTimeout() {}, confirm: () => true,
        CustomEvent: class { constructor(type, o) { this.type = type; this.detail = o.detail; } },
        URL: {createObjectURL(blob) { ctx.download = blob; return 'blob:test'; }, revokeObjectURL() {}}});
    const load = file => vm.runInContext(fs.readFileSync(file, 'utf8'), ctx, {filename: file});
    load(path.join(fixtures ? FIXTURES : path.join(UT3, 'versions'), 'index.js'));
    if (fixtures) window.UT3_CONFIG = FIXTURE_CONFIG;
    else load(path.join(UT3, 'config.js'));
    load(path.join(UT3, '..', 'export-options.js'));
    for (const f of ['pad.js', 'session.js', 'blocks/base.js', 'blocks/likert.js', 'blocks/preference.js', 'blocks/kinds.js', 'blocks/task.js'])
        load(path.join(COMMON, f));
    return {ctx, window, document, elements, events, storage, load};
}
function parseCsv(text) {
    const rows = [], row = []; let cell = '', quoted = false;
    text = text.replace(/^﻿/, '');
    for (let i = 0; i < text.length; i++) {
        const c = text[i];
        if (c === '"') { if (quoted && text[i + 1] === '"') { cell += '"'; i++; } else quoted = !quoted; }
        else if (!quoted && (c === ',' || c === '\n')) { row.push(cell.replace(/\r$/, '')); cell = ''; if (c === '\n') rows.push(row.splice(0)); }
        else cell += c;
    }
    row.push(cell); rows.push(row);
    return rows;
}

test('config names only library versions and known blocks; letters follow the config order', () => {
    const {window} = environment();
    const {groups, problems} = window.UTSession.groups(window.UT3_CONFIG, window.UT3_VERSIONS);
    const task = window.UTBlocks.get('task');
    same(problems, []);
    same(groups.map(g => g.key), ['map', 'frames', 'inventory']);
    for (const g of groups) {
        assert(g.versions.length > 1, g.key);
        for (const b of g.blocks) assert(window.UTBlocks.get(b.type), `${g.key}: block ${b.type}`);
    }
    const inventory = groups[2];
    same(inventory.versions.map(v => [inventory.letters[v.id], v.id]), [['A', 'grid-2x4'], ['B', 'grid-2x3']]);
    const defaults = window.UTSession.defaultPicks(groups);
    same(defaults.inventory, ['grid-2x4', 'grid-2x3']);
    same(defaults.map, ['current', 'connected-roads']);
    same(defaults.frames, ['single', 'double-side-out', 'none', 'lattice', 'cross', 'cross-mid']);
    // The inventory tasks' targets are on a page of both versions.
    for (const v of inventory.versions) {
        const labels = new Set(v.frames.pages.flatMap(page => page.objects.map(o => o.label)));
        for (const label of ['Salmon', 'Pickaxe']) assert(labels.has(label), `${v.id}: ${label}`);
    }
    // The frames: one commit and the same nine inventory pages with the same objects in every version
    // (only the pins differ); each task's target is on its start page.
    const frames = groups[1];
    same(frames.versions.map(v => frames.letters[v.id]), ['A', 'B', 'C', 'D', 'E', 'F']);
    const first = frames.versions[0], objects = v => v.frames.pages.map(p => p.objects.map(o => [o.label, o.x, o.y]));
    for (const v of frames.versions) {
        assert.equal(v.commit, first.commit, v.id);
        same(v.frames.pages.map(p => p.name), inventory.versions[0].frames.pages.map(p => p.name), v.id);
        same(objects(v), objects(first), v.id);
        if (v !== first) assert.notDeepEqual(v.frames.pages[0].dots, first.frames.pages[0].dots, v.id);
        for (const item of frames.blocks.find(b => b.type === 'task').items) {
            const start = v.frames.pages[task.startPage(item, v.frames.pages)];
            assert.equal(start.name, item.page, `${v.id}: ${item.key}`);
            assert(start.objects.some(o => task.hit(item, start, o)), `${v.id}: ${item.key}`);
        }
    }
    same(frames.versions.map(v => v.source.settings['interaction.inventory.frame_style']),
        ['single', 'double_side_out', 'none', 'lattice', 'cross', 'cross_mid']);
    // The map: the six locations in the order of the F1 map, and each task's target is on its start
    // page in both versions (and only counts there).
    const map = groups[0];
    same(map.versions.map(v => [map.letters[v.id], v.id]), [['A', 'current'], ['B', 'connected-roads']]);
    for (const v of map.versions) {
        const pages = v.frames.pages;
        same(pages.map(p => p.name), ['pasture', 'farm', 'home', 'village', 'mine', 'fishing lake'], v.id);
        for (const item of map.blocks.find(b => b.type === 'task').items) {
            const start = pages[task.startPage(item, pages)];
            assert.equal(start.name, item.page, `${v.id}: ${item.key}`);
            assert(start.objects.some(o => task.hit(item, start, o)), `${v.id}: ${item.key}`);
        }
    }
});

test('"candidates" (or no list) offers every candidate of the group, oldest first', () => {
    const {window} = environment();
    const library = [
        {group: 'map', id: 'b', status: 'candidate', created: '2026-12-02'},
        {group: 'map', id: 'a', status: 'archived', created: '2026-12-01'},
        {group: 'map', id: 'c', status: 'candidate', created: '2026-12-03'},
    ];
    const {groups} = window.UTSession.groups({groups: [{key: 'map', blocks: []}]}, library);
    same(groups[0].versions.map(v => v.id), ['b', 'c']);
    const missing = window.UTSession.groups({groups: [{key: 'map', versions: ['zz'], blocks: []}]}, library);
    same(missing.problems, ['map/zz: not in the version library']);
});

test('CSV: usertest2 columns, then group, version, kind and commit on every row', () => {
    const {window} = environment({fixtures: true});
    const S = window.UTSession, {groups} = S.groups(window.UT3_CONFIG, window.UT3_VERSIONS);
    same(S.COLUMNS.slice(0, 20), USERTEST2_COLUMNS);
    same(S.COLUMNS.slice(20), ['group', 'version', 'kind', 'commit']);
    same(S.groups(window.UT3_CONFIG, window.UT3_VERSIONS).problems, []);
    const village = groups[0], icons = groups[1];
    const key = (g, type) => S.blockKey(g, g.blocks.findIndex(b => b.type === type), {type});
    const participants = {
        P01: {blocks: {
            [key(village, 'likert')]: {ratings: {'outline-top': {find: 4, satisfaction: 5}}},
            [key(village, 'preference')]: {choice: 'outline-top', reason: '한글, "따옴표"\n둘째 줄'},
            [key(village, 'task')]: {attempts: [{version: 'base', item: 'bed', success: true, ms: 2100, wrong: 1, time: 't', session: 's'}]},
            [key(icons, 'kinds')]: {trials: [{session: 's', version: 'single', order: 1, trial: 1, question: 2, icons: 6, kinds: 3, answer: 3,
                                              correct: true, error: 0, ms: 1500, symbols: 'seed crop seed', time: 't'}]},
        }},
        P02: {blocks: {[key(village, 'preference')]: {choice: 'tie'}}},
    };
    const rows = S.csvRows(groups, participants);
    const header = rows.shift();
    assert(rows.every(r => r.length === header.length));
    const col = name => header.indexOf(name);
    const sections = rows.map(r => r[col('section')]);
    same(sections.sort(), ['icon_kinds', 'likert', 'likert', 'preference', 'preference', 'task'].sort());
    for (const r of rows) {
        assert(r[col('group')], 'group');
        assert.equal(r[col('engine')], r[col('commit')]);
        if (r[col('participant')] === 'P02') { assert.equal(r[col('version')], ''); assert.match(r[col('commit')], /^base:[0-9a-f]{40};outline-top:[0-9a-f]{40}$/); continue; }
        assert(r[col('version')], 'version');
        assert.match(r[col('kind')], /^(capture|transform|iconset)$/);
        assert.match(r[col('commit')], /^[0-9a-f]{40}$/);
    }
    const kinds = rows.find(r => r[col('section')] === 'icon_kinds');
    same([kinds[col('kind')], kinds[col('version')], kinds[col('kinds_actual')], kinds[col('correct')]], ['iconset', 'single', 3, 1]);
    const pref = rows.find(r => r[col('section')] === 'preference' && r[col('participant')] === 'P01');
    same([pref[col('choice_or_answer')], pref[col('kind')]], ['B', 'transform']);
    const text = window.TestExport.csv([header, ...rows]);
    const parsed = parseCsv(text);
    assert.equal(parsed.find(r => r[0] === 'preference' && r[1] === 'P01')[col('notes')], '한글, "따옴표"\n둘째 줄');
    const only = S.csvRows(groups, participants, {include: k => k === 'fixture-icons'});
    assert.equal(only.length, 2);
});

test('kinds: a question placing every symbol in its own slot equals the icon set page, pin for pin', () => {
    const {window} = environment({fixtures: true});
    const kinds = window.UTBlocks.get('kinds');
    for (const v of window.UT3_VERSIONS.filter(v => v.kind === 'iconset')) {
        const n = v.frames.symbols.length;
        const frame = kinds.questionFrame(v.frames, {placed: Array.from({length: n}, (_, i) => ({item: i, slot: i}))});
        same(frame.dots, v.frames.pages[0].dots, v.id);
    }
    const versions = window.UT3_VERSIONS.filter(v => v.group === 'fixture-icons');
    assert.equal(versions.length, 3);
    assert(kinds.sameSymbols(versions));
    assert(!kinds.sameSymbols(window.UT3_VERSIONS.filter(v => v.group === 'fixture-display')));
    let seed = 7; const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 200; i++) {
        const q = kinds.makeQuestion(12, [4, 8], [2, 4], 12, random);
        assert(q.count >= 4 && q.count <= 8 && q.kinds >= 2 && q.kinds <= 4);
        assert.equal(new Set(q.placed.map(p => p.item)).size, q.kinds);
        same(q.placed.map(p => p.slot), [...Array(q.count).keys()]);
    }
});

test('task: a target matches on every given field', () => {
    const {window} = environment();
    const {matches} = window.UTBlocks.get('task');
    assert(matches({label: 'Shop'}, {label: 'Shop', type: 'shop_npc'}));
    assert(!matches({label: 'Shop', type: 'rowan'}, {label: 'Shop', type: 'shop_npc'}));
    assert(!matches({}, {label: 'Shop'}));
    assert(!matches({label: 'Shop'}, null));
});

test('task: an item with a page starts there and its target counts only on that page', () => {
    const {window} = environment();
    const {startPage, hit} = window.UTBlocks.get('task');
    const pages = [{name: 'home', objects: []}, {name: 'village', objects: []}, {name: 'mine', objects: []}];
    const item = {key: 'to_mine', page: 'village', target: {label: 'Mine'}};
    assert.equal(startPage(item, pages), 1);
    assert.equal(startPage({key: 'x', target: {label: 'Mine'}}, pages), 0);           // no page: the first
    assert.equal(startPage({key: 'x', page: 'lake', target: {label: 'Mine'}}, pages), 0);
    assert(hit(item, pages[1], {label: 'Mine'}));
    assert(!hit(item, pages[2], {label: 'Mine'}));                                     // same label elsewhere
    assert(hit({key: 'x', target: {label: 'Mine'}}, pages[2], {label: 'Mine'}));      // no page: anywhere
});

test('page: F1 next version, F2 next group, arrows page within a version; the pad gets each frame', () => {
    const env = environment(), {window, elements, events} = env;
    env.load(path.join(UT3, 'app.js'));
    const {onKey, nav, groups} = window.UT3;
    const sent = () => events.filter(e => e.type === 'dotdew-state').at(-1).detail;
    const rows = d => d.map(r => r.join(''));
    const version = (g, v) => groups[g].versions[v];
    // Group 0 (the map) has six pages: the arrows turn them.
    same(rows(sent().dots), version(0, 0).frames.pages[0].dots);
    onKey('ARROWRIGHT');
    same([nav.g, nav.v, nav.p], [0, 0, 1]);
    same(rows(sent().dots), version(0, 0).frames.pages[1].dots);
    onKey('F2');                             // the frames: nine inventory pages per version
    same([nav.g, nav.v, nav.p], [1, 0, 0]);
    same(rows(sent().dots), version(1, 0).frames.pages[0].dots);
    for (let v = 0; v < groups[1].versions.length; v++) {     // every version pages through all its pages
        const pages = version(1, v).frames.pages;
        for (let p = 0; p < pages.length; p++) {
            same([nav.g, nav.v, nav.p], [1, v, p]);
            same(rows(sent().dots), pages[p].dots, `${version(1, v).id} page ${p}`);
            onKey('ARROWRIGHT');
        }
        assert.equal(elements.get('hover').textContent, '마지막 페이지입니다.');
        onKey('F1');                         // the next version starts on its first page
    }
    same([nav.g, nav.v, nav.p], [1, 0, 0]);  // F1 past the last version: back to the first
    onKey('F2');                             // the inventory: several pages too
    same([nav.g, nav.v, nav.p], [2, 0, 0]);
    same(rows(sent().dots), version(2, 0).frames.pages[0].dots);
    onKey('ARROWRIGHT');
    same(rows(sent().dots), version(2, 0).frames.pages[1].dots);
    onKey('F1');
    same([nav.g, nav.v, nav.p], [2, 1, 0]);
    same(rows(sent().dots), version(2, 1).frames.pages[0].dots);
    onKey('F2');                             // past the last group: back to the first
    same([nav.g, nav.v, nav.p], [0, 0, 0]);
    onKey('ARROWLEFT');                      // the first page: stays, says so
    assert.equal(nav.p, 0);
    assert.equal(elements.get('hover').textContent, '첫 페이지입니다.');
    const last = version(0, 0).frames.pages.length - 1;
    for (let i = 0; i < last; i++) onKey('ARROWRIGHT');
    assert.equal(nav.p, last);
    onKey('ARROWRIGHT');                     // the last page: stays, says so
    assert.equal(nav.p, last);
    assert.equal(elements.get('hover').textContent, '마지막 페이지입니다.');
    same(rows(sent().dots), version(0, 0).frames.pages[last].dots);
    assert.equal(sent().time_dots.length, 4);
    assert.equal(sent().time_dots[0].length, 40);
    // The map captures' own lower panel is empty, so the session's version / page indicator is shown.
    same(sent().time_dots[0].slice(0, 3), [0, 1, 1]);                            // version A of the group
    same(sent().time_dots[2].slice(0, last + 3), [0, ...Array(last).fill(0), 1, 0]); // the current (last) page
    same(sent().time_dots[3].slice(0, last + 3), [0, ...Array(last + 1).fill(1), 0]); // one pin per page
    // Through the pad module's input object as a connected pad would send it.
    window.DotdewInput.command({key: 'F1', phase: 'down'}); window.DotdewInput.command({key: 'F1', phase: 'up'});
    assert.equal(nav.v, 1);
});

test('pad: an override replaces the frame until it is released', () => {
    const {window, events} = environment();
    const pad = window.UTPad.create({});
    pad.show({dots: ['1'.repeat(60)], objects: []});
    pad.override({frame: {dots: [], objects: [{id: 'a', x: 5, y: 5, width: 4, height: 4}]}, onClick: o => { pad.clicked = o; }});
    assert.equal(events.at(-1).detail.dots[0][0], 0);
    window.DotdewInput.move(5, 5); window.DotdewInput.press();
    assert.equal(pad.clicked.id, 'a');
    pad.release();
    assert.equal(events.at(-1).detail.dots[0][0], 1);
});
