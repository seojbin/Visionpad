/* User test 2 (유저테스트 2차): pad viewer.
 * Pages come in four groups: the display versions (Village and Home, each menu bottom/top x furniture
 * engraved/outlined), the icon frame styles (narrow double-sided frame, big frame, no frame), inventories and the first
 * screen of each minigame. Frames come from data/test2.js (rendered by the game engine; see
 * tools/build_test2.py). The Dot Pad modules (/pad/hardware.mjs + DotPadSDK) are the game's files, loaded
 * unchanged; they talk to this page only through window.DotdewInput and the "dotdew-state" event.
 * Sample inputs kept from the game: the point gesture (detail state) and the click button, answered with a
 * fixed sentence. evaluation.js takes the pad over during the icon test (CompareApp.startTest).
 * Minigame pages are played for real: the test server runs the game engine (usertest2/minigames.py), this
 * page forwards pointer input to it and shows what the game drew, with the game's own sound player
 * (/static/core/game-audio.js). When the game finishes the minigame, a "minigame-done" event lets
 * evaluation.js stop that minigame's timer. If the server has no engine, the first frame stays static. */
(() => {
"use strict";
const D = window.TEST2_DATA;
const INVENTORIES = window.INVENTORY_DATA?.variants || [];
const W = 60, H = 40, TW = 40, TH = 4;
const DETAIL_TEXT = "이것은 상세 설명입니다.";
const CLICK_TEXT = "이것은 클릭입니다.";
// Display versions: letter (experimenter's name for it), key in data/test2.js, Korean description.
const VERSIONS = [
    {letter: "A", key: "bottom_engraved", text: "메뉴 하단 · 가구 음각"},
    {letter: "B", key: "bottom_outline", text: "메뉴 하단 · 가구 외곽선"},
    {letter: "C", key: "top_engraved", text: "메뉴 상단 · 가구 음각"},
    {letter: "D", key: "top_outline", text: "메뉴 상단 · 가구 외곽선"},
];
const GROUPS = {display: "디스플레이", icons: "아이콘 프레임", minigame: "미니게임", inventory: "인벤토리 배치"};
const PAGES = [
    ...D.scenes.flatMap(s => VERSIONS.map(v => ({group: "display", scene: s.key, version: v,
        title: `${s.title} ${v.letter}안`, short: v.text, frame: D.display[s.key][v.key]}))),
    ...D.iconVariants.map((v, i) => ({group: "icons", variant: v.key, title: `아이콘 ${String.fromCharCode(65 + i)} · ${v.title}`,
        short: v.title, desc: v.desc, frame: D.icons[v.key]})),
    ...D.minigames.filter(m => m.dots).map(m => ({group: "minigame", minigame: m.key, title: `미니게임 · ${m.title}`,
        short: m.title, frame: {dots: m.dots, objects: m.objects}})),
    ...INVENTORIES.map(v => ({group: "inventory", inventory: v.key, title: `인벤토리 ${v.letter}안`,
        short: v.title, variant: v, frame: v.packed[0]})),
];
const LABELS_KO = {
    "Shop": "상점", "Rowan": "로완", "Mine": "광산", "Fishing lake": "낚시터", "Home": "집", "Bed": "침대",
    "Research": "연구", "Kitchen": "부엌", "Flower pot": "화분", "Farm": "농장", "Village": "마을",
};

let page = 0;
let inventoryPage = 0, inventoryMode = "packed", inventoryHover = null;
function inventoryFrames() { return PAGES[page].variant[inventoryMode]; }
function inInventory() { return !testHook && PAGES[page].group === "inventory"; }
// A repeated sample item shares its original's id on the same page: hover and detail key on the slot.
function slotKey(o) { return o ? `${o.id}@${o.x},${o.y}` : null; }
let pointerX = 30, pointerY = 20, pointerInside = false, pointerPressed = false;
let detailMode = false, lastDetailId, lastSpoken = "", muted = false;
let state = null;
// While the icon test runs it owns the pad: {frame, timeDots(), describe(o), onClick(o), onKey(k), panel}.
let testHook = null;
// The running minigame: {key, state (the engine's), done, error}; null on other pages.
let play = null;
let playQueue = Promise.resolve(), playTimer = null, playToken = 0, tickBusy = false;
const gameAudio = window.GameAudio ? new window.GameAudio({onNarration: text => speak(text, text, "en-US"), onStatus: () => {}}) : null;

const $ = id => document.getElementById(id);
const canvas = $("dotpad"), ctx = canvas.getContext("2d");
const timeCanvas = $("timepad"), tctx = timeCanvas.getContext("2d");

function texturedWoolDots(dots) {
    // The generated first frame is also the mask for live frames. This keeps the test textured
    // even when a server opened before a graphics update still sends the old solid wool.
    const mask = D.minigames.find(m => m.key === "shearing")?.dots;
    return dots.map((row, y) => row.map((value, x) =>
        y >= 1 && y < 36 && x >= 2 && x < 57 && mask?.[y]?.[x] === "0" ? 0 : value));
}
function frame() {
    if (testHook) return testHook.frame;
    if (inInventory()) return inventoryFrames()[inventoryPage];
    if (play?.state) {
        const dots = play.key === "shearing" && !play.done ? texturedWoolDots(play.state.dots) : play.state.dots;
        return {dots: dots.map(r => r.map(v => v ? "1" : "0").join("")), objects: play.state.inspect_objects || []};
    }
    return PAGES[page].frame;
}
function grid(rows) { return rows.map(r => Array.from(r, c => c === "1" ? 1 : 0)); }
function timeDots() {
    // Lower 40 x 4 pins: one 2-pin segment per page with a gap between groups; the current page raised
    // in full, the others as a base line.
    if (testHook) return testHook.timeDots();
    if (inInventory()) return grid(frame().timeDots);
    if (play?.state?.time_dots) return play.state.time_dots.map(r => r.map(v => v ? 1 : 0));   // the game's own lower panel
    const rows = Array.from({length: TH}, () => Array(TW).fill(0));
    // Inventories use their captured lower panel above. Preserve the original
    // 19-page indicator spacing for all existing test sections.
    let x = 0, group = PAGES[0].group;
    PAGES.filter(p => p.group !== "inventory").forEach((p, i) => {
        if (p.group !== group) { x += 1; group = p.group; }
        for (let dx = 0; dx < 1 && x + dx < TW; dx++) {
            if (i === page) for (let y = 0; y < TH; y++) rows[y][x + dx] = 1;
            else rows[TH - 1][x + dx] = 1;
        }
        x += 2;
    });
    return rows;
}
function rebuild() {
    const f = frame();
    state = {width: W, height: H, time_width: TW, time_height: TH, dots: grid(f.dots), time_dots: timeDots(),
             page: testHook ? "icon_test" : play?.state ? play.state.page : `test2_${PAGES[page].group}_${page}`, objects: f.objects || []};
    window.dispatchEvent(new CustomEvent("dotdew-state", {detail: state}));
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
    const objects = state?.objects || [];
    return objects.find(o => {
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
    if (p.group === "inventory") return o.type === "tab"
        ? `${o.labelKo} 탭${o.selected ? " (선택됨)" : ""}`
        : o.type === "icon" ? `${o.labelKo} 아이콘 (예시)`
        : `${o.label} · ${o.count}개${o.sampleRepeat ? " (빈칸 채움용 반복 예시)" : ""}`;
    if (p.group === "icons") return `${o.label} (${o.type}, ${o.size})`;
    if (play?.state) return o.short_description || o.label || o.id;
    const label = String(o.label || "");
    const name = LABELS_KO[label] || (/^(Dog|Cat)/.test(label) ? `애완동물 (${label})` : label || o.id);
    return `${p.short} · ${name}`;
}

/* ---------- side panel ---------- */
function siblings(p = PAGES[page]) {
    return PAGES.map((q, i) => [q, i]).filter(([q]) => q.group === p.group && (p.group !== "display" || q.scene === p.scene));
}
function renderPanel() {
    $("pin-text").textContent = state.dots.flat().filter(Boolean).length;
    document.querySelectorAll("#page-tabs button").forEach(b => b.disabled = !!testHook);
    if (testHook) {
        // The panel must not name the icons while a participant is being tested.
        const t = testHook.panel;
        $("page-no").textContent = "테스트";
        $("group-text").textContent = "아이콘 종류 인식";
        $("side-text").textContent = t.short;
        $("page-title").textContent = `아이콘 종류 인식 테스트 · ${t.title}`;
        $("page-sub").textContent = t.sub;
        $("scene-tabs").innerHTML = "";
        $("notes").innerHTML = "<li>놓인 아이콘이 몇 종류인지 셉니다 (같은 아이콘이 여러 번 나올 수 있음).</li><li>← → 로 종류 수를 고르고 F4·Space·클릭으로 답합니다. 숫자 키 1–9도 됩니다.</li><li>F3 은 문제 다시 듣기. 상세 설명 제스처는 위치만 알려 줍니다.</li>";
        return;
    }
    const p = PAGES[page];
    $("page-no").textContent = `${page + 1} / ${PAGES.length}`;
    $("group-text").textContent = GROUPS[p.group];
    $("side-text").textContent = p.group === "display" ? p.version.letter : p.short;
    $("page-title").textContent = p.title;
    $("page-sub").textContent = p.group === "display" ? p.version.text : p.group === "icons" ? p.desc
        : p.group === "inventory" ? `${inventoryMode === "packed" ? "12칸 채운 비교" : "원본 분류·페이지"} · ${frame().groupLabel} ${frame().groupPage + 1} / ${frame().groupPages} · 전체 ${inventoryPage + 1} / ${inventoryFrames().length}페이지 · ${p.variant.iconsOnly ? "기존 아이콘 12종 (프레임 없음)" : frame().objects.filter(o => o.type === "resource").length + "개 아이템"}`
        : play?.error ? `게임 엔진에 연결하지 못해 첫 화면만 보입니다 (${play.error}). tactile-compare/server.py 로 열었는지 확인하세요.`
        : play?.done ? `${play.outcome === "clear" ? "클리어!" : "종료"} · 결과 화면 유지 중. 다시 하려면 카드의 시작 또는 처음부터를 누르세요.`
        : "실제 게임 엔진으로 진행 중 · 점을 쓸거나 눌러서 진행";
    const tabs = $("scene-tabs");
    tabs.innerHTML = "";
    for (const [q, i] of siblings(p)) {
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = q.group === "display" ? `${q.version.letter} ${q.version.text}` : q.short;
        b.setAttribute("aria-pressed", String(i === page));
        b.addEventListener("click", () => setPage(i));
        tabs.append(b);
    }
    document.querySelectorAll("#page-tabs button").forEach(b => b.setAttribute("aria-current", String(Number(b.dataset.page) === page)));
    const notes = $("notes");
    const items = p.group === "display"
        ? ["메뉴 하단: 장면은 위(0–23행), 이중선 25·27행, 메뉴 아이콘 29–39행",
           "메뉴 상단: 메뉴 0–10행, 이중선 12·14행, 장면 16–39행 (같은 그림을 옮김)",
           "음각: 가구를 꽉 채우고 무늬를 내려서 표시 / 외곽선: 가구의 테두리만 올리고 무늬는 올린 선"]
        : p.group === "icons"
        ? ["12칸 격자(13×11 칸, 가로 2칸·세로 3칸 이상 간격), 위 왼쪽부터 씨앗·작물·물고기·광물 / 동전·침대·냄비·문서 / 사람·가방·위·아래",
           p.desc]
        : p.group === "inventory"
        ? ["패드 아래의 ◀ ▶ 버튼(패드의 좌우 키)으로 인벤토리 페이지를 넘깁니다. 화면 안에는 화살표를 그리지 않습니다. 탭(분류)의 마지막 페이지 다음은 다음 탭입니다. F1: 같은 페이지의 다음 안, F2: 다음 묶음.",
           ...(p.variant.tabs ? ["맨 위 줄은 탭 4개입니다(아이템 열 위): 일반·도구·재료(T), 음식(냄비), 씨앗·작물(씨앗), 물고기. 선택된 탭은 아래 페이지와 이어진 열린 틀, 나머지는 기호만. 탭을 누르면 그 탭의 첫 페이지로 갑니다. 탭마다 페이지가 따로 있고 아래 패널은 탭 안의 페이지를 보여 줍니다."] : []),
           "호버: 아이템 이름·수량 / 상세 설명 제스처: 원래 아이템 안내 / 클릭: 선택 안내 (비교용 수량 고정).",
           ...(p.variant.iconsOnly ? ["이 안은 아이템 대신 프레임 없는 기존 아이콘 12종(씨앗·작물·물고기·광물 / 동전·침대·냄비·문서 / 사람·가방·위·아래)만 모든 페이지에 놓은 예시입니다. 탭과 페이지 이동은 다른 탭 안과 같습니다."] : []),
           `실제 아이템 ${window.INVENTORY_DATA.items.length}종을 탭별로 놓고, 탭의 마지막 페이지 빈칸을 같은 탭의 실제 아이템 반복 예시 ${p.variant.repeated}칸으로 채웠습니다(모든 페이지 12칸). 원본 보기는 반복 없이 실제 보유 아이템만.`,
           `원본 커밋: ${p.variant.commit.slice(0, 7)}`]
        : ["게임과 같은 엔진이 돌아갑니다: 점이 사라지고 흐려지며, 게임의 효과음과 영어 음성 안내가 나옵니다.",
           "게임이 미니게임을 마치면 아래 카드의 타이머가 진행 중일 때 '클리어'로 자동 기록됩니다.",
           "F1은 다음 미니게임, '처음부터'는 같은 미니게임을 새로 시작합니다."];
    notes.innerHTML = "";
    for (const text of items) { const li = document.createElement("li"); li.textContent = text; notes.append(li); }
    if (p.group === "inventory") {
        for (const [mode, label] of [["packed", "12칸 채운 비교"], ["native", "원본 분류·페이지"]]) {
            const b = document.createElement("button");
            b.type = "button"; b.textContent = label;
            b.setAttribute("aria-pressed", String(inventoryMode === mode));
            b.addEventListener("click", () => { inventoryMode = mode; inventoryPage = 0; inventoryHover = null; rebuild(); announceInventory(); });
            tabs.append(b);
        }
    }
    if (p.group === "minigame") {
        const b = document.createElement("button");
        b.type = "button"; b.textContent = "처음부터";
        b.addEventListener("click", () => startPlay(p.minigame));
        tabs.append(b);
    }
}
function buildPageTabs() {
    const nav = $("page-tabs");
    let group = null;
    PAGES.forEach((p, i) => {
        if (p.group !== group) {
            group = p.group;
            const h = document.createElement("div");
            h.className = "tab-group"; h.textContent = GROUPS[group];
            nav.append(h);
        }
        const b = document.createElement("button");
        b.type = "button"; b.dataset.page = i;
        b.innerHTML = `${i + 1}. ${p.title}<small>${p.short}</small>`;
        b.addEventListener("click", () => setPage(i, true));
        nav.append(b);
    });
    $("engine-commit").textContent = D.commit;
}

/* ---------- speech (browser TTS, Korean) ---------- */
let koVoice = null;
function pickVoice() {
    const voices = speechSynthesis.getVoices();
    koVoice = voices.find(v => /^ko(-|_|$)/i.test(v.lang)) || null;
    $("voice-info").textContent = koVoice ? `한국어 음성: ${koVoice.name}` : (voices.length ? "한국어 음성이 없어 기본 음성으로 읽습니다." : "음성 목록을 불러오는 중…");
}
let enVoice = null;
// Korean for this page's own guidance; the game's sentences are English, read with an English voice.
function speak(text, show = text, lang = "ko-KR") {
    $("caption").textContent = show;
    lastSpoken = text;
    if (muted || !("speechSynthesis" in window)) return;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang;
    if (lang === "ko-KR") { if (koVoice) u.voice = koVoice; }
    else {
        enVoice = enVoice || speechSynthesis.getVoices().find(v => /^en(-|_|$)/i.test(v.lang)) || null;
        if (enVoice) u.voice = enVoice;
    }
    u.rate = 1.05;
    speechSynthesis.speak(u);
}
function announcePage() {
    const p = PAGES[page];
    speak(`${page + 1}페이지. ${p.title}.`);
}

/* ---------- actions ---------- */
function setPage(i, announce = true) {
    if (testHook) return;
    const wasInventory = inInventory();
    page = (i + PAGES.length) % PAGES.length;
    lastDetailId = undefined;
    inventoryHover = null;
    const p = PAGES[page];
    if (p.group === "inventory") {
        inventoryPage = wasInventory ? Math.min(inventoryPage, inventoryFrames().length - 1) : 0;
    }
    if (announce) announcePage();
    if (p.group === "minigame") { startPlay(p.minigame); return; }
    stopPlay();
    rebuild();
}
function announceInventory() {
    const f = frame();
    speak(`${PAGES[page].title}. ${f.groupLabel} ${f.groupPage + 1} / ${f.groupPages} 페이지.`);
}
// A tab: the first page of its category in the current view.
function openInventoryTab(group) {
    const i = inventoryFrames().findIndex(f => f.group === group);
    if (i < 0) return;
    inventoryPage = i; inventoryHover = null; lastDetailId = undefined;
    rebuild(); announceInventory();
}
function turnInventory(delta) {
    const next = inventoryPage + delta;
    if (next < 0 || next >= inventoryFrames().length) {
        speak(next < 0 ? "첫 인벤토리 페이지입니다. F1은 다음 안, F2는 다음 묶음입니다." : "마지막 인벤토리 페이지입니다. F1은 다음 안, F2는 다음 묶음입니다.");
        return;
    }
    inventoryPage = next; inventoryHover = null; lastDetailId = undefined;
    rebuild(); announceInventory();
}

/* ---------- playable minigames (the game engine runs in the test server) ---------- */
async function post(url, body) {
    const r = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});
    const data = await r.json().catch(() => ({error: `HTTP ${r.status}`}));
    if (!r.ok) throw new Error(data.error || `HTTP ${r.status}`);
    return data;
}
// Requests run one at a time, in order, like the game client's queue; a newer minigame drops older replies.
function queue(url, body, token = playToken) {
    playQueue = playQueue.catch(() => {}).then(async () => {
        if (!play || play.done || token !== playToken) return;
        try { applyPlay(await post(url, body), token); }
        catch (error) { if (play && token === playToken) {
            play.error = String(error.message || error);
            clearInterval(playTimer);
            window.dispatchEvent(new CustomEvent("minigame-error", {detail: {key: play.key}}));
            rebuild();
        } }
    });
    return playQueue;
}
function applyPlay(data, token) {
    if (!play || play.done || token !== playToken) return;
    const first = !play.state;
    if (data.done) { finishPlay(data.outcome || "clear"); return; }
    play.state = data.state;
    if (first) {
        window.dispatchEvent(new CustomEvent("minigame-ready", {detail: {key: play.key}}));
    }
    if (gameAudio) {
        if (first) gameAudio.configure(data.state.client_settings?.audio || {});
        gameAudio.handle(data.state, data.sound_events || [], data.sfx || null);
    }
    if (data.tts) {
        const say = () => { if (play && !play.done && token === playToken) speak(data.tts, data.tts, "en-US"); };
        if (data.tts_after_sound) setTimeout(say, Math.max(0, Number(data.tts_delay_ms) || 1000)); else say();
    }
    rebuild();
}
function finishPlay(outcome = "clear") {
    if (!play || play.done) return;
    play.done = true; play.outcome = outcome;
    pointerPressed = false;
    clearInterval(playTimer); playTimer = null;
    gameAudio?.stopAll?.();
    // A small raised check mark accompanies the spoken/visible result, never the main game.
    const dots = Array.from({length: H}, () => Array(W).fill(0));
    if (outcome === "clear") {
        for (let i = 0; i < 6; i++) dots[19 + i][21 + i] = dots[20 + i][21 + i] = 1;
        for (let i = 0; i < 14; i++) dots[24 - i][26 + i] = dots[25 - i][26 + i] = 1;
    }
    play.state = {...play.state, page: "minigame_result", dots,
        time_dots: Array.from({length: TH}, () => Array(TW).fill(0)), inspect_objects: []};
    playQueue = playQueue.then(() => post("/api/mg/stop").catch(() => {}));
    window.dispatchEvent(new CustomEvent("minigame-done", {detail: {key: play.key, outcome}}));
    speak(outcome === "clear" ? "클리어!" : "미니게임을 종료했습니다.");
    rebuild();
}
function startPlay(key) {
    stopPlay(false);
    const token = ++playToken;
    play = {key, state: null, done: false, error: null};
    rebuild();
    queue("/api/mg/start", {key}, token);
    // Fading pins and delayed completions move with time: tick as the game client does (every 100 ms).
    playTimer = setInterval(() => {
        if (!play || play.done || play.error || tickBusy) return;
        tickBusy = true;
        queue("/api/mg/tick", {}, token).finally(() => { tickBusy = false; });
    }, 100);
}
function stopPlay(tell = true) {
    if (!play) return;
    const previous = play;
    clearInterval(playTimer); playTimer = null;
    play = null; playToken++; tickBusy = false;
    gameAudio?.stopAll?.();
    if (tell) playQueue = playQueue.then(() => post("/api/mg/stop").catch(() => {}));
    if (!previous.done) window.dispatchEvent(new CustomEvent("minigame-interrupted", {detail: {key: previous.key}}));
}
// Returns false when no minigame is being played, so the caller falls back to the sample answers.
function playPointer(kind, x, y) {
    if (play?.done) return true;
    if (!play || play.error || !play.state) return false;
    if (gameAudio) {
        if (kind === "move" || kind === "drag") gameAudio.move(x, y);
        else if (kind === "down") { gameAudio.unlock(); gameAudio.inputDown(play.state, x, y); }
        else if (kind === "up") gameAudio.inputUp();
    }
    queue("/api/mg/pointer", {kind, x, y});
    return true;
}
// F1: the next version in the same group (same scene). F2: the first page of the next group.
function nextVersion() {
    const list = siblings();
    const at = list.findIndex(([, i]) => i === page);
    setPage(list[(at + 1) % list.length][1]);
}
function nextGroup() {
    const g = PAGES[page].group;
    let i = page;
    do i = (i + 1) % PAGES.length; while (PAGES[i].group === g && i !== page);
    setPage(i);
}
function click() {
    const o = objectAt(pointerX, pointerY);
    if (testHook) return testHook.onClick(o);
    if (inInventory()) {
        if (o?.type === "tab") { openInventoryTab(o.group); return; }
        speak(CLICK_TEXT, o ? `${CLICK_TEXT} ${describe(o)} · ${o.tts || ""}` : CLICK_TEXT);
        return;
    }
    if (playPointer("down", pointerX, pointerY)) { playPointer("up", pointerX, pointerY); return; }
    speak(CLICK_TEXT, o ? `${CLICK_TEXT} (${describe(o)})` : CLICK_TEXT);
}
function inspect(force = false) {
    if (!detailMode) return;
    const o = objectAt(pointerX, pointerY);
    const id = inInventory() ? slotKey(o) : o ? o.id : null;
    if (!force && id === lastDetailId) return;
    lastDetailId = id;
    if (inInventory()) {
        if (o?.type === "tab" || o?.type === "icon") speak(describe(o));
        else if (o) speak(o.tts || o.label, `${describe(o)} · ${o.tts || ""}`, "en-US");
        return;
    }
    if (play?.state) { if (o) speak(o.description || describe(o), o.description || describe(o), "en-US"); return; }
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
    const moved = Math.floor(x) !== pointerX || Math.floor(y) !== pointerY;
    pointerX = Math.floor(x); pointerY = Math.floor(y); pointerInside = true;
    if (inInventory() && !detailMode) {
        const o = objectAt(pointerX, pointerY);
        if (o && slotKey(o) !== inventoryHover) {
            if (o.type === "tab" || o.type === "icon") speak(describe(o));
            else speak(`${o.label}. ${o.count}.`, describe(o), "en-US");
        }
        inventoryHover = slotKey(o);
    }
    if (moved && (!detailMode || pointerPressed)) playPointer(pointerPressed ? "drag" : "move", pointerX, pointerY);
    inspect();
    draw();
}

/* Keys from the pad adapters (F1-F4, ArrowLeft/ArrowRight) and the keyboard share this table. */
const held = new Set();
function keyDown(key) {
    const k = String(key).toUpperCase();
    if (held.has(k)) return;
    held.add(k);
    if (testHook && k !== "F4") testHook.onKey(k);
    else if (k === "ARROWLEFT") inInventory() ? turnInventory(-1) : setPage(page - 1);
    else if (k === "ARROWRIGHT") inInventory() ? turnInventory(1) : setPage(page + 1);
    else if (k === "F1") nextVersion();
    else if (k === "F2") nextGroup();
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
    // In a minigame press and release are separate, so drags (cooking, brushing, harvesting) work.
    press: () => {
        if (pointerPressed) return;
        pointerPressed = true;
        if (!playPointer("down", pointerX, pointerY)) click();
        draw();
    },
    release: () => {
        if (!pointerPressed) return;
        pointerPressed = false;
        playPointer("up", pointerX, pointerY);
        draw();
    },
};

/* ---------- browser input ---------- */
function toLogical(event) {
    const r = canvas.getBoundingClientRect();
    return [(event.clientX - r.left) / r.width * W, (event.clientY - r.top) / r.height * H];
}
canvas.addEventListener("pointermove", e => movePointer(...toLogical(e)));
canvas.addEventListener("pointerdown", e => { canvas.focus(); movePointer(...toLogical(e)); window.DotdewInput.press(); });
canvas.addEventListener("pointerup", () => window.DotdewInput.release());
canvas.addEventListener("pointerleave", () => {
    if (pointerPressed) window.DotdewInput.release();
    pointerInside = false; lastDetailId = undefined; draw();
});
// Browsers only play sound after a gesture on the page.
window.addEventListener("pointerdown", () => gameAudio?.unlock?.(), {capture: true});
window.addEventListener("keydown", () => gameAudio?.unlock?.(), {capture: true});
canvas.addEventListener("focus", draw);
canvas.addEventListener("blur", draw);

function typing(target) { return ["INPUT", "TEXTAREA", "SELECT"].includes(target?.tagName) || target?.isContentEditable; }
window.addEventListener("keydown", e => {
    if (typing(e.target)) return;
    if (e.key === "Shift") { if (!e.repeat) setDetailMode(true); return; }
    if (["F1", "F2", "F3", "F4"].includes(e.key)) { e.preventDefault(); if (!e.repeat) keyDown(e.key); return; }
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); if (!e.repeat) keyDown(e.key); return; }
    if (/^[1-9]$/.test(e.key) && !e.ctrlKey && !e.altKey && !e.metaKey) {
        // Digits answer during the icon test; otherwise they do nothing (19 pages: use the tabs).
        if (testHook) testHook.onKey(e.key);
        return;
    }
    if ((e.code === "Space" || e.key === "Enter") && !e.target.closest?.("button, a, summary")) {
        e.preventDefault(); if (!e.repeat) click(); return;
    }
    const moves = {a: [-1, 0], d: [1, 0], w: [0, -1], s: [0, 1]};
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
// Used by evaluation.js.
window.CompareApp = {
    data: D, pages: PAGES, versions: VERSIONS, inventories: INVENTORIES, speak,
    showInventory: key => {
        if (testHook) { speak("아이콘 테스트를 먼저 종료하세요."); return; }
        inventoryMode = "packed";
        setPage(PAGES.findIndex(p => p.group === "inventory" && p.inventory === key));
        canvas.scrollIntoView({block: "center", behavior: "smooth"});
    },
    pageIndex: test => PAGES.findIndex(test),
    showPage: i => { if (i < 0) return; setPage(i); canvas.scrollIntoView({block: "center", behavior: "smooth"}); },
    // Show a minigame's page and start it from the beginning (evaluation.js "시작").
    playMinigame: key => {
        const i = PAGES.findIndex(p => p.group === "minigame" && p.minigame === key);
        if (i < 0 || testHook) return false;
        setPage(i);
        canvas.scrollIntoView({block: "center", behavior: "smooth"}); canvas.focus({preventScroll: true});
        return true;
    },
    finishMinigame: (key, outcome) => { if (play?.key === key) finishPlay(outcome); },
    stopMinigame: () => { stopPlay(); rebuild(); },
    startTest: hook => { stopPlay(); testHook = hook; lastDetailId = undefined; rebuild(); canvas.scrollIntoView({block: "center", behavior: "smooth"}); canvas.focus({preventScroll: true}); },
    updateTest: () => { lastDetailId = undefined; rebuild(); },
    endTest: () => { testHook = null; lastDetailId = undefined; rebuild(); },
};

buildPageTabs();
setPage(0, false);
$("caption").textContent = "← → 로 페이지를 넘기고, F1은 같은 묶음의 다음 안, F2는 다음 묶음입니다.";
})();
