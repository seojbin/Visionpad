/* Standalone tactile comparison test: 6 pages in old/new pairs (Village, Home, icons).
 * Frames come from data/frames.js (rendered by each commit's own engine; see tools/build_data.py).
 * The Dot Pad modules (/pad/hardware.mjs + DotPadSDK) are the game's files, loaded unchanged; they talk
 * to this page only through window.DotdewInput and the "dotdew-state" event, as in the game.
 * Sample inputs kept from the game: the point gesture (detail state) and the click button, both answered
 * with a fixed spoken sentence instead of game actions. */
(() => {
"use strict";
const D = window.COMPARE_DATA;
const W = 60, H = 40, TW = 40, TH = 4;
const DETAIL_TEXT = "이것은 상세 설명입니다.";
const CLICK_TEXT = "이것은 클릭입니다.";
// Old/new pairs sit next to each other, so the pad's left/right keys compare them directly.
const PAGES = [
    {side:"old", kind:"scene", scene:"town", title:"구버전 마을", short:"마을 그래픽"},
    {side:"new", kind:"scene", scene:"town", title:"신버전 마을", short:"마을 그래픽"},
    {side:"old", kind:"scene", scene:"home", title:"구버전 집", short:"집 그래픽"},
    {side:"new", kind:"scene", scene:"home", title:"신버전 집", short:"집 그래픽"},
    {side:"old", kind:"icons", title:"구버전 아이콘", short:"아이콘 12칸"},
    {side:"new", kind:"icons", title:"신버전 아이콘", short:"아이콘 12칸"},
];
const SIDE = {old:"구버전", new:"신버전"};
const LABELS_KO = {
    "Shop":"상점", "Rowan":"로완", "Mine":"광산", "Fishing lake":"낚시터", "Home":"집", "Bed":"침대",
    "Research":"연구", "Kitchen":"부엌", "Flower pot":"화분", "Farm":"농장", "Village":"마을",
};
const NOTES = {
    scene: {
        old: ["큰 물체(침대·연구·부엌, 상점·집)를 핀으로 꽉 채움",
              "물체와 길·벽이 맞닿아 한 덩어리로 느껴지는 곳이 있음",
              "상단 버튼 아이콘 줄은 두 버전 모두 지웠음"],
        new: ["큰 물체는 속이 빈 외곽선, 작은 부분만 채움 (BANA: outline big, fill small)",
              "물체 주변에 내려간 핀 1칸 이상 (BANA §3.4.3.11, §2.11: 기호 앞에서 선을 끊음)",
              "같은 장면·같은 위치의 선택 대상 (아래 목록은 마우스를 올리면 표시)"],
    },
    icons: {
        old: ["인벤토리와 같은 12칸 격자(3줄 × 4칸), 줄마다 한 종류",
              "대부분 속이 찬 덩어리 모양이라 서로 비슷하게 느껴짐",
              "구버전 23개 이름 중 12개를 골라 신버전과 같은 칸에 짝지음"],
        new: ["같은 칸 = 같은 뜻 (예: 로완 → 사람, 화덕 → 냄비, 상자 → 문서)",
              "기호 구조가 다름: 채움(씨앗·화살표) · 열린 선(작물·침대·가방) · 닫힌 외곽(광물·문서·냄비)",
              "23개 이름 → 14개 기호, 한 화면에 최대 5종 (BANA §3.2.2, §2.18; Gill & James 1973)"],
    },
};

let page = 0;
let pointerX = 30, pointerY = 20, pointerInside = false, pointerPressed = false;
let detailMode = false, lastDetailId, lastSpoken = "", muted = false;
let state = null;
// While the icon test (evaluation.js) runs it owns the pad: {frame, timeDots(), describe(o), onClick(o), onKey(k), panel}.
// onKey gets ArrowLeft/ArrowRight, F1-F3 and digits; F4, Space and pointer presses go to onClick.
let testHook = null;

const $ = id => document.getElementById(id);
const canvas = $("dotpad"), ctx = canvas.getContext("2d");
const timeCanvas = $("timepad"), tctx = timeCanvas.getContext("2d");

function frame() {
    if (testHook) return testHook.frame;
    const p = PAGES[page];
    return p.kind === "scene" ? D[p.side].scenes[p.scene] : D[p.side].icons;
}
function sceneTitle(p = PAGES[page]) { return D.scenes.find(s => s.key === p.scene)?.title || p.scene; }
function grid(rows) { return rows.map(r => Array.from(r, c => c === "1" ? 1 : 0)); }
function timeDots() {
    // Lower 40 x 4 pins: one 5-pin segment per page (pairs grouped), the current page raised in full,
    // the others as a base line.
    if (testHook) return testHook.timeDots();
    const rows = Array.from({length:TH}, () => Array(TW).fill(0));
    for (let i = 0; i < PAGES.length; i++) {
        const left = 2 + i * 6 + (i >> 1);
        for (let x = left; x < left + 5; x++) {
            if (i === page) for (let y = 0; y < TH; y++) rows[y][x] = 1;
            else rows[TH - 1][x] = 1;
        }
    }
    return rows;
}
function rebuild() {
    const f = frame();
    state = {width:W, height:H, time_width:TW, time_height:TH, dots:grid(f.dots), time_dots:timeDots(),
             page:testHook ? "icon_test" : `${PAGES[page].side}_${PAGES[page].scene || "icons"}`, objects:f.objects};
    window.dispatchEvent(new CustomEvent("dotdew-state", {detail:state}));
    renderPanel();
    draw();
}

/* ---------- drawing (same dot style as engine/web/core/game.js) ---------- */
function paintDots(c, target, dots, w, h) {
    const cw = target.width / w, ch = target.height / h;
    c.clearRect(0, 0, target.width, target.height);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const up = dots[y]?.[x];
        c.fillStyle = up ? "#f0efdf" : "#182218";
        c.beginPath();
        c.arc(x * cw + cw / 2, y * ch + ch / 2, Math.min(cw, ch) * (up ? 0.29 : 0.10), 0, Math.PI * 2);
        c.fill();
    }
}
function objectAt(x, y) {
    return (state?.objects || []).find(o => {
        const hw = (o.hit_width ?? o.width ?? 8) / 2, hh = (o.hit_height ?? o.height ?? 8) / 2;
        return Math.abs(x - o.x) <= hw && Math.abs(y - o.y) <= hh;
    }) || null;
}
function draw() {
    if (!state) return;
    paintDots(ctx, canvas, state.dots, W, H);
    paintDots(tctx, timeCanvas, state.time_dots, TW, TH);
    const px = canvas.width / W, py = canvas.height / H;
    const hovered = pointerInside ? objectAt(pointerX, pointerY) : null;
    if (hovered) {
        const hw = (hovered.hit_width ?? hovered.width) / 2, hh = (hovered.hit_height ?? hovered.height) / 2;
        ctx.strokeStyle = detailMode ? "#f3dc9188" : "#a6d98355";
        ctx.lineWidth = 1;
        ctx.strokeRect((hovered.x - hw) * px, (hovered.y - hh) * py, hw * 2 * px + px, hh * 2 * py + py);
    }
    if (pointerInside || document.activeElement === canvas) {
        ctx.strokeStyle = pointerPressed ? "#ffffff" : detailMode ? "#f3dc91" : "#a6d983";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.ellipse((pointerX + .5) * px, (pointerY + .5) * py, px * .85, py * .85, 0, 0, Math.PI * 2);
        ctx.stroke();
    }
    const mode = pointerPressed ? "PRESS" : detailMode ? "DETAIL" : "POINTER";
    $("pointer-info").textContent = mode;
    $("mode-text").textContent = mode === "DETAIL" ? "상세 설명 상태" : mode === "PRESS" ? "누름" : "포인터";
    $("pointer-led").classList.toggle("active", pointerPressed || detailMode);
    $("hover-text").textContent = hovered ? describe(hovered) : "—";
}
function describe(o) {
    if (testHook) return testHook.describe(o);
    const p = PAGES[page];
    if (p.kind === "icons") {
        const slot = D.iconRows.flatMap(r => r.slots)[Number(String(o.id).replace("slot_", ""))];
        return `${o.group} · ${o.label} · ${SIDE[p.side]} 기호 "${slot ? slot[p.side] : o.type}"`;
    }
    const name = LABELS_KO[o.label] || (String(o.label || "").startsWith("Dog") || String(o.label || "").startsWith("Cat") ? "애완동물 (" + o.label + ")" : o.label || o.id);
    return `${sceneTitle(p)} · ${name}`;
}

/* ---------- side panel ---------- */
function renderPanel() {
    $("pin-text").textContent = state.dots.flat().filter(Boolean).length;
    document.querySelectorAll("#page-tabs button").forEach(b => b.disabled = !!testHook);
    if (testHook) {
        // The panel must not name the icons while a participant is being tested.
        const t = testHook.panel;
        $("page-no").textContent = "테스트";
        $("side-text").textContent = SIDE[t.side];
        $("kind-text").textContent = "아이콘 구분 테스트";
        $("page-title").innerHTML = `아이콘 구분 테스트<span class="side-badge ${t.side}">${t.side.toUpperCase()} · ${D.commits[t.side]}</span>`;
        $("page-sub").textContent = t.sub;
        $("scene-tabs").innerHTML = "";
        $("notes").innerHTML = "<li>놓인 아이콘이 몇 종류인지 셉니다 (같은 아이콘이 여러 번 나올 수 있음).</li><li>← → 로 종류 수를 고르고 F4·Space·클릭으로 답합니다. 숫자 키 1–9도 됩니다.</li><li>F3 은 문제 다시 듣기. 상세 설명 제스처는 위치만 알려 주고 이름은 말하지 않습니다.</li>";
        $("icon-groups").hidden = true;
        return;
    }
    const p = PAGES[page];
    $("page-no").textContent = `${page + 1} / ${PAGES.length}`;
    $("side-text").textContent = SIDE[p.side];
    $("kind-text").textContent = p.kind === "scene" ? `그래픽 · ${sceneTitle(p)}` : "아이콘 12칸";
    $("page-title").innerHTML = `${p.title}<span class="side-badge ${p.side}">${p.side.toUpperCase()} · ${D.commits[p.side]}</span>`;
    $("page-sub").textContent = p.kind === "scene"
        ? `상단 버튼 아이콘 줄을 지운 ${sceneTitle(p)} 그래픽. F1 또는 아래 버튼으로 신·구 전환.`
        : "인벤토리 12칸 격자에 종류별로 배치. 같은 칸은 신·구 페이지에서 같은 뜻. F1로 신·구 전환.";
    // The same content in the other version: this page's old/new partner.
    const tabs = $("scene-tabs");
    tabs.innerHTML = "";
    for (const side of ["old", "new"]) {
        const b = document.createElement("button");
        b.type = "button"; b.textContent = `${SIDE[side]} ${p.kind === "scene" ? sceneTitle(p) : "아이콘"}`;
        b.setAttribute("aria-pressed", String(side === p.side));
        b.addEventListener("click", () => setPage(PAGES.findIndex(q => q.kind === p.kind && q.scene === p.scene && q.side === side)));
        tabs.append(b);
    }
    document.querySelectorAll("#page-tabs button").forEach((b, i) => b.setAttribute("aria-current", String(i === page)));
    const notes = $("notes");
    notes.innerHTML = "";
    for (const text of NOTES[p.kind][p.side]) { const li = document.createElement("li"); li.textContent = text; notes.append(li); }
    if (p.kind === "scene") {
        const count = side => D[side].scenes[p.scene].dots.join("").split("1").length - 1;
        const li = document.createElement("li");
        li.textContent = `올라간 핀: 구버전 ${count("old")}개 → 신버전 ${count("new")}개 (${sceneTitle(p)})`;
        notes.append(li);
    }
    const groups = $("icon-groups");
    groups.hidden = p.kind !== "icons";
    groups.innerHTML = "";
    if (p.kind === "icons") for (const row of D.iconRows) {
        const div = document.createElement("div");
        div.innerHTML = `<b>${row.title}</b><br>` + row.slots.map(s => `${s.label} <small>(${s[p.side]})</small>`).join(" · ");
        groups.append(div);
    }
}
function buildPageTabs() {
    const nav = $("page-tabs");
    PAGES.forEach((p, i) => {
        const b = document.createElement("button");
        b.type = "button";
        b.innerHTML = `${i + 1}. ${p.title}<small>${SIDE[p.side]} · ${p.short}</small>`;
        b.addEventListener("click", () => setPage(i, true));
        nav.append(b);
    });
    $("old-commit").textContent = D.commits.old;
    $("new-commit").textContent = D.commits.new;
}

/* ---------- speech (browser TTS, Korean) ---------- */
let koVoice = null;
function pickVoice() {
    const voices = speechSynthesis.getVoices();
    koVoice = voices.find(v => /^ko(-|_|$)/i.test(v.lang)) || null;
    $("voice-info").textContent = koVoice ? `한국어 음성: ${koVoice.name}` : (voices.length ? "한국어 음성이 없어 기본 음성으로 읽습니다." : "음성 목록을 불러오는 중…");
}
function speak(text, show = text) {
    $("caption").textContent = show;
    lastSpoken = text;
    if (muted || !("speechSynthesis" in window)) return;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "ko-KR";
    if (koVoice) u.voice = koVoice;
    u.rate = 1.05;
    speechSynthesis.speak(u);
}
function announcePage() {
    const p = PAGES[page];
    const what = p.kind === "scene" ? "그래픽" : "아이콘 12칸. 첫째 줄 아이템, 둘째 줄 사물과 재화, 셋째 줄 사람과 이동";
    speak(`${page + 1}페이지. ${p.title}. ${what}.`);
}

/* ---------- actions ---------- */
function setPage(i, announce = true) {
    if (testHook) return;
    page = (i + PAGES.length) % PAGES.length;
    lastDetailId = undefined;
    rebuild();
    if (announce) announcePage();
}
// F1: the other version of the same content. F2: the next pair (마을 → 집 → 아이콘), same version.
function flipVersion() { setPage(page ^ 1); }
function nextPair() { setPage(page + 2); }
function click() {
    const o = objectAt(pointerX, pointerY);
    if (testHook) return testHook.onClick(o);
    speak(CLICK_TEXT, o ? `${CLICK_TEXT} (${describe(o)})` : CLICK_TEXT);
}
function inspect(force = false) {
    if (!detailMode) return;
    const o = objectAt(pointerX, pointerY);
    const id = o ? o.id : null;
    if (!force && id === lastDetailId) return;
    lastDetailId = id;
    if (force || o) speak(DETAIL_TEXT, o ? `${DETAIL_TEXT} (${describe(o)})` : DETAIL_TEXT);
}
function setDetailMode(enabled) {
    const next = !!enabled;
    if (detailMode === next) return;
    detailMode = next;
    lastDetailId = undefined;
    if (detailMode) inspect(true);
    draw();
}
function movePointer(x, y) {
    if (!Number.isFinite(x) || !Number.isFinite(y) || x < 0 || y < 0 || x >= W || y >= H) return;
    pointerX = Math.floor(x); pointerY = Math.floor(y); pointerInside = true;
    inspect();
    draw();
}

/* Keys from the pad adapters (F1-F4, ArrowLeft/ArrowRight) and the keyboard share this table. */
const held = new Set();
function keyDown(key) {
    key = String(key);
    const k = key.toUpperCase();
    if (held.has(k)) return;
    held.add(k);
    if (testHook && k !== "F4") testHook.onKey(k);
    else if (k === "ARROWLEFT") setPage(page - 1);
    else if (k === "ARROWRIGHT") setPage(page + 1);
    else if (k === "F1") flipVersion();
    else if (k === "F2") nextPair();
    else if (k === "F3") speak(lastSpoken || "다시 들을 안내가 없습니다.");
    else if (k === "F4") click();
    document.querySelector(`.controls button[data-key="${k}"]`)?.classList.add("active");
}
function keyUp(key) {
    const k = String(key).toUpperCase();
    held.delete(k);
    document.querySelector(`.controls button[data-key="${k}"]`)?.classList.remove("active");
}

window.DotdewInput = {
    state: () => state,
    command: (command, phase) => {
        if (command && typeof command === "object") { phase = command.phase; command = command.key; }
        if (phase === "down") return keyDown(command);
        if (phase === "up" || phase === "cancel") return keyUp(command);
        if (command === "release") return window.DotdewInput.release();
        if (command === "click") return click();
    },
    keyDown, keyUp,
    // Point gesture: true while the hand points, false on release. It never clicks.
    setDetailMode,
    move: movePointer,
    press: () => { pointerPressed = true; click(); draw(); },
    release: () => { pointerPressed = false; draw(); },
};

/* ---------- browser input ---------- */
function toLogical(event) {
    const r = canvas.getBoundingClientRect();
    return [(event.clientX - r.left) / r.width * W, (event.clientY - r.top) / r.height * H];
}
canvas.addEventListener("pointermove", e => movePointer(...toLogical(e)));
canvas.addEventListener("pointerdown", e => { canvas.focus(); movePointer(...toLogical(e)); window.DotdewInput.press(); });
canvas.addEventListener("pointerup", () => window.DotdewInput.release());
canvas.addEventListener("pointerleave", () => { pointerInside = false; pointerPressed = false; lastDetailId = undefined; draw(); });
canvas.addEventListener("focus", draw);
canvas.addEventListener("blur", draw);

function typing(target) { return ["INPUT", "TEXTAREA", "SELECT"].includes(target?.tagName) || target?.isContentEditable; }
window.addEventListener("keydown", e => {
    if (typing(e.target)) return;
    if (e.key === "Shift") { if (!e.repeat) setDetailMode(true); return; }
    if (["F1", "F2", "F3", "F4"].includes(e.key)) { e.preventDefault(); if (!e.repeat) keyDown(e.key); return; }
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); if (!e.repeat) keyDown(e.key); return; }
    if (/^[1-9]$/.test(e.key) && !e.ctrlKey && !e.altKey && !e.metaKey) {
        // During the icon test digits choose the answer; otherwise 1-6 jump to a page.
        if (testHook) testHook.onKey(e.key); else if (Number(e.key) <= PAGES.length) setPage(Number(e.key) - 1);
        return;
    }
    if ((e.code === "Space" || e.key === "Enter") && !e.target.closest?.("button, a, summary")) {
        e.preventDefault(); if (!e.repeat) click(); return;
    }
    const moves = {a:[-1,0], d:[1,0], w:[0,-1], s:[0,1]};
    const m = moves[e.key.toLowerCase()];
    if (m && document.activeElement === canvas) {
        e.preventDefault();
        movePointer(Math.max(0, Math.min(W - 1, pointerX + m[0])), Math.max(0, Math.min(H - 1, pointerY + m[1])));
    }
});
window.addEventListener("keyup", e => {
    if (e.key === "Shift") { setDetailMode(false); return; }
    if (["F1", "F2", "F3", "F4", "ArrowLeft", "ArrowRight"].includes(e.key)) keyUp(e.key);
});
window.addEventListener("blur", () => { setDetailMode(false); for (const k of [...held]) keyUp(k); });

document.querySelectorAll(".controls button[data-key]").forEach(b => {
    b.addEventListener("pointerdown", () => keyDown(b.dataset.key));
    b.addEventListener("pointerup", () => keyUp(b.dataset.key));
    b.addEventListener("pointerleave", () => keyUp(b.dataset.key));
    b.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); keyDown(b.dataset.key); keyUp(b.dataset.key); } });
});
// The on-screen arrows act like the pad's panning keys (so → also skips during the icon test).
for (const [id, key] of [["nav-prev", "ArrowLeft"], ["nav-next", "ArrowRight"]]) $(id).addEventListener("click", () => { keyDown(key); keyUp(key); });
$("repeat-button").addEventListener("click", () => speak(lastSpoken || "다시 들을 안내가 없습니다."));
$("mute-button").addEventListener("click", e => {
    muted = !muted;
    if (muted) speechSynthesis.cancel();
    e.currentTarget.textContent = muted ? "음성 꺼짐" : "음성 켜짐";
    e.currentTarget.setAttribute("aria-pressed", String(muted));
});
$("detail-test").addEventListener("click", () => speak(DETAIL_TEXT));
$("click-test").addEventListener("click", () => speak(CLICK_TEXT));

if ("speechSynthesis" in window) { pickVoice(); speechSynthesis.addEventListener("voiceschanged", pickVoice); }
else $("voice-info").textContent = "이 브라우저는 음성 합성을 지원하지 않습니다.";
// Used by evaluation.js (the Likert questions and the icon discrimination test).
window.CompareApp = {
    data: D, pages: PAGES, speak,
    showPage: i => { setPage(i); canvas.scrollIntoView({block:"center", behavior:"smooth"}); },
    startTest: hook => { testHook = hook; lastDetailId = undefined; rebuild(); canvas.scrollIntoView({block:"center", behavior:"smooth"}); canvas.focus({preventScroll:true}); },
    updateTest: () => { lastDetailId = undefined; rebuild(); },
    endTest: () => { testHook = null; lastDetailId = undefined; rebuild(); },
};

buildPageTabs();
setPage(0, false);
$("caption").textContent = "← → 로 페이지를 넘기고, Shift를 누른 채 움직이면 상세 설명, Space·F4는 클릭입니다.";
})();
