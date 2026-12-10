/* Shared pad viewer for the user tests (usertest3 and later).
 *
 * UTPad.create({canvas, timeCanvas, speak, onKey, onClick, describe}) draws a 60 x 40 frame and its
 * 40 x 4 lower panel, sends each frame to a connected Dot Pad through the game's pad module
 * (/pad/hardware.mjs listens for "dotdew-state" and calls window.DotdewInput), and turns pointer and
 * keys into calls back to the page:
 *   onKey(key)       F1, F2, F3, ARROWLEFT, ARROWRIGHT and digits (F4, Space, Enter click)
 *   onClick(object)  a press on the pad or the canvas; object is the one under the pointer or null
 * Hovering an object speaks its label (Korean labelKo first); holding Shift (or the point gesture)
 * speaks its tts. A block can take the pad over with pad.override({frame, timeDots, onKey, onClick,
 * describe}) and give it back with pad.release(); the page's own frame returns.
 */
(() => {
"use strict";
const W = 60, H = 40, TW = 40, TH = 4;

function grid(rows, w, h) {
    return Array.from({length: h}, (_, y) => Array.from({length: w}, (_, x) => {
        const v = rows?.[y]?.[x];
        return v === "1" || v === 1 || v === true ? 1 : 0;
    }));
}

function create(options) {
    const {canvas, timeCanvas} = options;
    const speak = options.speak || (() => {});
    let frame = {dots: [], objects: []}, timeDots = null, takeover = null;
    let pointerX = 30, pointerY = 20, inside = false, pressed = false, detail = false, lastHover;
    let state = null;
    const held = new Set();

    const current = () => takeover ? takeover.frame : frame;
    function objectAt(x, y) {
        return (current().objects || []).find(o => {
            const hw = (o.hit_width ?? o.width ?? 8) / 2, hh = (o.hit_height ?? o.height ?? 8) / 2;
            return Math.abs(x - o.x) <= hw && Math.abs(y - o.y) <= hh;
        }) || null;
    }
    function label(o) {
        if (!o) return "";
        const own = takeover?.describe?.(o) ?? options.describe?.(o);
        return own || o.labelKo || o.label || o.type || "";
    }
    function paint(ctx, target, dots, w, h) {
        if (!ctx) return;
        const cw = target.width / w, ch = target.height / h;
        ctx.clearRect(0, 0, target.width, target.height);
        for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
            const up = dots[y][x];
            ctx.fillStyle = up ? "#f0efdf" : "#182218";
            ctx.beginPath();
            ctx.arc(x * cw + cw / 2, y * ch + ch / 2, Math.min(cw, ch) * (up ? 0.29 : 0.10), 0, Math.PI * 2);
            ctx.fill();
        }
    }
    function draw() {
        if (!state || !canvas?.getContext) return;
        const ctx = canvas.getContext("2d");
        paint(ctx, canvas, state.dots, W, H);
        paint(timeCanvas?.getContext?.("2d"), timeCanvas, state.time_dots, TW, TH);
        if (!ctx?.strokeRect) return;
        const px = canvas.width / W, py = canvas.height / H, o = inside ? objectAt(pointerX, pointerY) : null;
        if (o) {
            const hw = (o.hit_width ?? o.width) / 2, hh = (o.hit_height ?? o.height) / 2;
            ctx.strokeStyle = detail ? "#f3dc91aa" : "#a6d98377";
            ctx.strokeRect((o.x - hw) * px, (o.y - hh) * py, hw * 2 * px + px, hh * 2 * py + py);
        }
        if (inside) {
            ctx.fillStyle = pressed ? "#f3dc91" : "#c1edaa";
            ctx.beginPath(); ctx.arc((pointerX + .5) * px, (pointerY + .5) * py, Math.min(px, py) * .45, 0, Math.PI * 2); ctx.fill();
        }
    }
    function rebuild() {
        const f = current();
        const lower = takeover?.timeDots ? takeover.timeDots() : (f.time_dots || timeDots);
        state = {width: W, height: H, time_width: TW, time_height: TH, dots: grid(f.dots, W, H),
                 time_dots: grid(lower, TW, TH), page: f.page || "usertest", objects: f.objects || []};
        window.dispatchEvent(new CustomEvent("dotdew-state", {detail: state}));
        lastHover = undefined;
        draw();
        return state;
    }
    function hover() {
        const o = objectAt(pointerX, pointerY), key = o ? `${o.id}@${o.x},${o.y}` : null;
        if (key === lastHover) return;
        lastHover = key;
        if (o) speak(detail ? (o.tts || label(o)) : label(o));
    }
    function move(x, y) {
        pointerX = Math.max(0, Math.min(W - 1, Math.round(x))); pointerY = Math.max(0, Math.min(H - 1, Math.round(y)));
        inside = true; hover(); draw();
    }
    function click() {
        const o = inside ? objectAt(pointerX, pointerY) : null;
        if (takeover?.onClick) takeover.onClick(o); else options.onClick?.(o);
    }
    function keyDown(key) {
        const k = String(key).toUpperCase();
        if (held.has(k)) return;
        held.add(k);
        if (k === "F4") return click();
        if (takeover?.onKey) return takeover.onKey(k);
        options.onKey?.(k);
    }
    function keyUp(key) { held.delete(String(key).toUpperCase()); }
    function setDetailMode(on) {
        detail = !!on; lastHover = undefined;
        if (detail && inside) hover();
        draw();
    }

    const input = {
        state: () => state,
        command: (command, phase) => {
            if (command && typeof command === "object") { phase = command.phase; command = command.key; }
            if (phase === "down") return keyDown(command);
            if (phase === "up" || phase === "cancel") return keyUp(command);
            if (command === "release") return input.release();
            if (command === "click") return click();
        },
        keyDown, keyUp, setDetailMode, move,
        press: () => { if (pressed) return; pressed = true; click(); draw(); },
        release: () => { pressed = false; draw(); },
    };
    window.DotdewInput = input;

    if (canvas?.addEventListener) {
        const logical = e => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) / r.width * W, (e.clientY - r.top) / r.height * H]; };
        canvas.addEventListener("pointermove", e => move(...logical(e)));
        canvas.addEventListener("pointerdown", e => { canvas.focus?.(); move(...logical(e)); input.press(); });
        canvas.addEventListener("pointerup", () => input.release());
        canvas.addEventListener("pointerleave", () => { pressed = false; inside = false; lastHover = undefined; draw(); });
        const typing = t => ["INPUT", "TEXTAREA", "SELECT"].includes(t?.tagName) || t?.isContentEditable;
        window.addEventListener("keydown", e => {
            if (typing(e.target)) return;
            if (e.key === "Shift") { if (!e.repeat) setDetailMode(true); return; }
            if (["F1", "F2", "F3", "F4", "ArrowLeft", "ArrowRight"].includes(e.key)) { e.preventDefault(); if (!e.repeat) keyDown(e.key); return; }
            if (/^[1-9]$/.test(e.key) && !e.ctrlKey && !e.altKey && !e.metaKey) { if (!e.repeat) { keyDown(e.key); keyUp(e.key); } return; }
            if ((e.code === "Space" || e.key === "Enter") && !e.target.closest?.("button, a, summary")) { e.preventDefault(); if (!e.repeat) click(); return; }
            const m = {a: [-1, 0], d: [1, 0], w: [0, -1], s: [0, 1]}[e.key.toLowerCase()];
            if (m && document.activeElement === canvas) { e.preventDefault(); move(pointerX + m[0], pointerY + m[1]); }
        });
        window.addEventListener("keyup", e => {
            if (e.key === "Shift") return setDetailMode(false);
            if (["F1", "F2", "F3", "F4", "ArrowLeft", "ArrowRight"].includes(e.key)) keyUp(e.key);
        });
        window.addEventListener("blur", () => { setDetailMode(false); held.clear(); });
    }

    return {
        show(next, lower = null) { frame = next || {dots: [], objects: []}; timeDots = lower; return rebuild(); },
        override(hook) { takeover = hook; return rebuild(); },
        update() { return rebuild(); },
        release() { takeover = null; return rebuild(); },
        get overridden() { return !!takeover; },
        state: () => state,
        input,
    };
}

window.UTPad = {create, grid, W, H, TW, TH};
})();
