// CSV exports of user tests 1 and 2 with fixed sample answers, run in Node on a checkout's usertest/ folder.
//
//   node usertest/tests/reference/sample_exports.cjs <usertest folder> <output folder>
//
// writes usertest1_sample.csv and usertest2_sample.csv. The reference copies in this folder were made
// from the tag usertest-v1-v2-final (see README.md); usertest/tests/test_reference.cjs exports the same
// answers on the current checkout and compares the bytes.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const FIXED_NOW = Date.parse('2026-12-10T09:00:00.000Z');

function context(root, version) {
    const element = () => ({value: 'P01', checked: false, dataset: {}, disabled: false, textContent: '', innerHTML: '',
        handlers: {}, addEventListener(type, fn) { this.handlers[type] = fn; }, querySelector() { return element(); },
        querySelectorAll() { return []; }, append() {}, click() {}, remove() {}, focus() {}, scrollIntoView() {}, getContext() { return {}; }});
    const elements = new Map();
    const document = {getElementById(id) { if (!elements.has(id)) elements.set(id, element()); return elements.get(id); },
        querySelector() { return element(); }, querySelectorAll() { return []; }, createElement: element, body: {append() {}}, addEventListener() {}};
    const window = {addEventListener() {}, dispatchEvent() {}};
    class FixedDate extends Date { constructor(...a) { super(...(a.length ? a : [FIXED_NOW])); } static now() { return FIXED_NOW; } }
    const ctx = vm.createContext({window, document, Blob, structuredClone, console, Date: FixedDate,
        performance: {now: () => 1000}, localStorage: {getItem() { return null; }, setItem() {}},
        setTimeout() { return 1; }, clearTimeout() {}, setInterval() { return 1; }, clearInterval() {},
        CustomEvent: class { constructor(type, o) { this.type = type; this.detail = o.detail; } },
        URL: {createObjectURL(blob) { ctx.download = blob; return 'blob:x'; }, revokeObjectURL() {}},
        fetch: async () => ({ok: true, json: async () => ({})})});
    const load = file => vm.runInContext(fs.readFileSync(path.join(root, file), 'utf8'), ctx, {filename: file});
    if (version === 1) load('usertest1/data/frames.js');
    else { load('usertest2/data/test2.js'); load('usertest2/data/inventory.js'); }
    window.CompareApp = {data: window.TEST2_DATA || window.COMPARE_DATA, pages: [],
        // usertest2/app.js VERSIONS (display versions), as the page passes them to evaluation.js.
        versions: [{letter: 'A', key: 'bottom_engraved', text: '메뉴 하단 · 가구 음각'}, {letter: 'B', key: 'bottom_outline', text: '메뉴 하단 · 가구 외곽선'},
                   {letter: 'C', key: 'top_engraved', text: '메뉴 상단 · 가구 음각'}, {letter: 'D', key: 'top_outline', text: '메뉴 상단 · 가구 외곽선'}],
        inventories: window.INVENTORY_DATA?.variants || [],
        speak() {}, pageIndex() { return -1; }, finishMinigame() {}, stopMinigame() {}, showPage() {}, showInventory() {}};
    load('export-options.js');
    let source = fs.readFileSync(path.join(root, `usertest${version}/evaluation.js`), 'utf8');
    source = source.slice(0, source.lastIndexOf('\n$("participant").value = result.participant;'));
    source += '\nwindow.testAPI = {result, exportCsv};\n})();';
    vm.runInContext(source, ctx, {filename: `usertest${version}/evaluation.js`});
    return {ctx, api: window.testAPI, data: window.CompareApp.data, inventories: window.CompareApp.inventories};
}

const NOTE = '한글, "따옴표"\n두 번째 줄';

function answers1(r) {
    r.participant = 'P01';
    r.surveys = {P01: {icons_old: 4, icons_new: 5, icons_compare: 2}, P02: {icons_old: 3}};
    r.likert = {...r.surveys.P01};      // the page saves the current participant's answers from here
    r.trials = [
        {participant: 'P01', session: 's1', version: 'old', commit: 'c-old', trial: 1, question: 2, icons: 6, kinds: 3, answer: 3,
         correct: true, error: 0, ms: 1500, symbols: 'seed crop seed fish crop seed', time: '2026-12-01T10:00:00.000Z'},
        {participant: 'P01', session: 's1', version: 'new', commit: 'c-new', trial: 1, question: 1, icons: 5, kinds: 2, answer: 3,
         correct: false, error: 1, ms: 2300, symbols: 'coin bed coin coin bed', time: '2026-12-01T10:00:05.000Z'},
    ];
}

function answers2(r, data, inventories) {
    const [town, home] = data.scenes.map(s => s.key);
    r.participant = 'P01';
    const inventory = {ratings: Object.fromEntries(inventories.slice(0, 2).map((v, i) => [v.key, {separation: 4 - i, layout: 3, navigation: 5, satisfaction: 4}])),
                       preference: inventories[0]?.key || '', notes: '탭이 편함'};
    r.surveys = {
        P01: {display: {[town]: 'top_outline', [home]: 'bottom_engraved'}, notes: {[town]: NOTE}, likert: {shearing: 4, cooking: 5}, inventory},
        P02: {display: {[home]: 'top_engraved'}, notes: {}, likert: {shearing: 2}, inventory: {ratings: {}, preference: 'tie', notes: ''}},
    };
    Object.assign(r, structuredClone(r.surveys.P01));
    r.trials = [{participant: 'P01', session: 's1', variant: data.iconVariants[0].key, order: 1, trial: 1, question: 2, icons: 6, kinds: 3,
                 answer: 3, correct: true, error: 0, ms: 1800, symbols: 'seed crop seed fish crop seed', time: '2026-12-01T10:00:00.000Z'}];
    r.attempts = [
        {participant: 'P01', minigame: 'shearing', outcome: 'clear', recognized: true, ms: 12340, time: '2026-12-01T10:01:00.000Z'},
        {participant: 'P01', minigame: 'cooking', outcome: 'fail', recognized: false, ms: 9000, time: '2026-12-01T10:02:00.000Z'},
        {participant: 'P02', minigame: 'shearing', outcome: 'clear', recognized: false, ms: 20000, time: '2026-12-01T10:03:00.000Z'},
    ];
}

async function csvText(root, version) {
    const {ctx, api, data, inventories} = context(root, version);
    if (version === 1) answers1(api.result); else answers2(api.result, data, inventories);
    api.exportCsv();
    if (!ctx.download) throw new Error(`usertest${version}: nothing exported`);
    return Buffer.from(await ctx.download.arrayBuffer());
}

module.exports = {csvText, FILES: {1: 'usertest1_sample.csv', 2: 'usertest2_sample.csv'}};

if (require.main === module) {
    const [root, out] = process.argv.slice(2);
    if (!root || !out) { console.error('usage: node sample_exports.cjs <usertest folder> <output folder>'); process.exit(2); }
    (async () => {
        for (const version of [1, 2]) {
            const file = path.join(out, module.exports.FILES[version]);
            fs.writeFileSync(file, await csvText(root, version));
            console.log(`wrote ${file}`);
        }
    })();
}
