const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const code = fs.readFileSync(path.join(__dirname, '../../web/core/game.js'), 'utf8');

test('pointing announces search once per entry and preserves read-only inspection', () => {
    const spoken = [], inspected = [];
    const ctx = {Boolean, detailMode: false, lastDetailAnnouncement: null,
        currentState: {page: 'shearing'}, pointerInside: true,
        document: {activeElement: null}, canvas: {}, ctx: {},
        updateStatus() {}, drawDotMatrix() {}, paintPointerCursor() {}, publishCompanionState() {},
        announce: (text, priority) => spoken.push([text, priority]),
        inspectPointer: () => inspected.push(true)};
    vm.createContext(ctx);
    vm.runInContext(code.slice(code.indexOf('function setDetailMode('), code.indexOf('function drawState(')), ctx);
    ctx.setDetailMode(true);
    for (let i = 0; i < 20; i++) ctx.setDetailMode(true);
    assert.deepEqual(spoken, [['pointing - search mode', 'action']]);
    assert.equal(inspected.length, 1);
    ctx.setDetailMode(false);
    assert.equal(spoken.length, 1);
    ctx.setDetailMode(true);
    assert.equal(spoken.length, 2);
    assert.equal(inspected.length, 2);

    const requests = [];
    Object.assign(ctx, {mouseContact: false, logicalWidth: 60, logicalHeight: 40,
        pointerPressed: false, queuePointer: (...args) => requests.push(args)});
    const move = code.match(/move:(\(x,y\)=>\{[^\n]+\}),\r?\n    press:/)[1];
    vm.runInContext(`var movePointer = ${move}`, ctx);
    ctx.movePointer(12, 15);
    assert.equal(requests.length, 0, 'pointing must not sweep wool or touch the minigame');
    ctx.setDetailMode(false);
    ctx.movePointer(13, 15);
    assert.deepEqual(requests, [['/api/pointer/move', 13, 15]]);
});
