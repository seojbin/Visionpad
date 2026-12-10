/* Evaluation blocks for the user tests: the registry and shared helpers. Load before the blocks.
 *
 * A block is window.UTBlocks.define(type, {title, render(ctx, root), rows(ctx, store)}):
 *   render  fills `root` (a DOM element) with the block's controls for one group
 *   rows    CSV rows for one participant's answers (`store`), as objects keyed by CSV column; the
 *           page adds participant, group, version id, kind and commit (from the row's `version`)
 * ctx (from the test page): {group: {key, title, versions}, cfg (the block's config), store() (this
 * participant's answers for this block and group, persisted), persist(), participant(), pad, speak,
 * showVersion(id), letter(id), name(id)}. rows() never touches the DOM, so it is testable in Node.
 */
(() => {
"use strict";
const blocks = {};
const AGREE = ["전혀 아니다", "아니다", "보통", "그렇다", "매우 그렇다"];

function esc(s) { return String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }
function shuffle(list, random = Math.random) {
    const a = list.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
}
function randInt(lo, hi, random = Math.random) { return lo + Math.floor(random() * (hi - lo + 1)); }

window.UTBlocks = {
    define(type, block) { blocks[type] = {type, ...block}; return blocks[type]; },
    get(type) { return blocks[type]; },
    types() { return Object.keys(blocks); },
    util: {esc, shuffle, randInt, AGREE},
};
})();
