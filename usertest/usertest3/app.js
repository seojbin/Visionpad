/* User test 3 (유저테스트 3차): the version-library test page.
 * Versions come from versions/index.js (tools/build.py), the session from config.js. The pad shows the
 * current group's current version: F1 the next version in the group, F2 the next group, ← → the
 * pages within the version. Lower panel: rows 0-1 one 2-pin block per version of the group (the
 * current one raised in full), row 3 one pin per page of the version (the current one in rows 2-3).
 * Evaluation blocks (usertest/common/blocks/) are drawn per group as config.js lists them; answers are
 * kept per participant in this browser until "결과 CSV 저장". */
(() => {
"use strict";
const CONFIG = window.UT3_CONFIG, LIBRARY = window.UT3_VERSIONS || [];
const S = window.UTSession, B = window.UTBlocks;
const $ = id => document.getElementById(id);
const {groups: GROUPS, problems} = S.groups(CONFIG, LIBRARY);
const LABELS_KO = {"Shop": "상점", "Rowan": "로완", "Mine": "광산", "Fishing lake": "낚시터", "Home": "집", "Bed": "침대",
    "Research": "연구", "Kitchen": "부엌", "Flower pot": "화분", "Farm": "농장", "Village": "마을", "Care": "돌보기"};

let saved = {};
try { saved = JSON.parse(localStorage.getItem(CONFIG.store) || "{}") || {}; } catch { saved = {}; }
const result = {participant: saved.participant || "", participants: saved.participants || {}, exportOptions: saved.exportOptions || {}};
function persist() { try { localStorage.setItem(CONFIG.store, JSON.stringify(result)); } catch { speak("브라우저 저장에 실패했습니다. 결과를 CSV로 저장하세요."); } }
const who = () => result.participant.trim();
// Without a participant the pad shows every candidate and nothing is recorded.
const nobody = {picks: S.defaultPicks(GROUPS), blocks: {}};
function me() {
    if (!who()) return nobody;
    const data = result.participants[who()] ||= {picks: S.defaultPicks(GROUPS), blocks: {}};
    data.picks ||= S.defaultPicks(GROUPS); data.blocks ||= {};
    return data;
}

/* ---------- speech ---------- */
let muted = false, lastSpoken = "";
function speak(text, show = text) {
    if (!text) return;
    lastSpoken = text; $("hover").textContent = show;
    if (muted || !("speechSynthesis" in window)) return;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text); u.lang = "ko-KR"; speechSynthesis.speak(u);
}

/* ---------- navigation ---------- */
const nav = {g: 0, v: 0, p: 0};
const picked = g => { const ids = me().picks[g.key] || []; return g.versions.filter(v => ids.includes(v.id)); };
const active = () => GROUPS.filter(g => picked(g).length);
const group = () => active()[nav.g];
const version = () => group() && picked(group())[nav.v];
function lowerPanel() {
    const rows = Array.from({length: 4}, () => Array(40).fill(0)), vs = picked(group()), pages = version().frames.pages.length;
    vs.forEach((_, i) => { const x = 1 + i * 3; if (x + 1 >= 40) return; rows[1][x] = rows[1][x + 1] = 1; if (i === nav.v) rows[0][x] = rows[0][x + 1] = 1; });
    for (let i = 0; i < pages && i < 38; i++) { rows[3][1 + i] = 1; if (i === nav.p) rows[2][1 + i] = 1; }
    return rows;
}
function show(announce = false) {
    const g = group(), v = version();
    if (!g || !v) { pad.show({dots: [], objects: []}); $("group-text").textContent = "–"; return; }
    nav.p = Math.max(0, Math.min(nav.p, v.frames.pages.length - 1));
    const page = v.frames.pages[nav.p];
    // The game's own lower panel when the capture has one (e.g. a page indicator), else the session's.
    const own = (page.time_dots || []).some(row => row.includes("1"));
    if (!pad.overridden) pad.show({...page, time_dots: own ? page.time_dots : null, page: `ut3_${g.key}_${v.id}_${nav.p}`}, lowerPanel());
    $("group-text").textContent = g.title;
    $("version-text").textContent = `${g.letters[v.id]} · ${v.name}`;
    $("page-text").textContent = `${nav.p + 1} / ${v.frames.pages.length}`;
    $("commit-text").textContent = `${v.commit.slice(0, 10)} · ${v.kind}`;
    $("version-desc").textContent = `${g.key}/${v.id} · ${v.description || ""} ${v.kind === "transform" ? `(${v.source.from} + ${v.source.transforms.join(" + ")})` : ""}`;
    $("group-tabs").innerHTML = active().map((x, i) => `<button type="button" data-group="${i}" aria-current="${i === nav.g}">${B.util.esc(x.title)}</button>`).join("");
    $("version-tabs").innerHTML = picked(g).map((x, i) => `<button type="button" data-version="${i}" aria-current="${i === nav.v}">${g.letters[x.id]} ${B.util.esc(x.name)}</button>`).join("");
    if (announce) speak(`${g.title}. ${g.letters[v.id]}안. ${v.frames.pages.length > 1 ? `${nav.p + 1}쪽.` : ""}`);
}
function go(g, v = 0, p = 0) { nav.g = g; nav.v = v; nav.p = p; show(true); }
function onKey(k) {
    const groups = active();
    if (!groups.length) return speak("세션에 고른 안이 없습니다.");
    if (k === "F1") go(nav.g, (nav.v + 1) % picked(group()).length);
    else if (k === "F2") go((nav.g + 1) % groups.length);
    else if (k === "F3") speak(lastSpoken || "다시 들을 안내가 없습니다.");
    else if (k === "ARROWLEFT" || k === "ARROWRIGHT") {
        const next = nav.p + (k === "ARROWRIGHT" ? 1 : -1), pages = version().frames.pages.length;
        if (next < 0 || next >= pages) return speak(next < 0 ? "첫 페이지입니다." : "마지막 페이지입니다.");
        nav.p = next; show(true);
    }
}
function showVersion(g, id) {
    const gi = active().findIndex(x => x.key === g.key), vi = picked(g).findIndex(v => v.id === id);
    if (gi < 0 || vi < 0) return speak("이 안은 이번 세션에 없습니다.");
    if (pad.overridden) return speak("진행 중인 테스트를 먼저 끝내세요.");
    go(gi, vi); $("dotpad").scrollIntoView({block: "center", behavior: "smooth"});
}

const pad = window.UTPad.create({canvas: $("dotpad"), timeCanvas: $("timepad"), speak, onKey,
    onClick: o => speak(o ? "이것은 클릭입니다." : ""),
    describe: o => LABELS_KO[o.label] || o.labelKo || o.label});

/* ---------- session setup ---------- */
function renderPicks() {
    $("picks").innerHTML = GROUPS.map(g => `<fieldset><legend>${B.util.esc(g.title)} <small class="hint">${B.util.esc(g.key)}</small></legend>${
        g.versions.map(v => `<label title="${B.util.esc(v.description || "")}"><input type="checkbox" data-group="${B.util.esc(g.key)}" value="${B.util.esc(v.id)}"${(me().picks[g.key] || []).includes(v.id) ? " checked" : ""}>${g.letters[v.id]} ${B.util.esc(v.name)} <small class="hint">${v.kind} · ${v.status}</small></label>`).join("") || "<span class=hint>버전 없음</span>"
    } ${window.TestExport.checkbox(result, `group:${g.key}`)}</fieldset>`).join("");
    $("session-status").textContent = who() ? `참가자 ${who()}` : "참가자 ID를 입력하세요.";
    $("eval-who").textContent = who() ? `· 참가자 ${who()}` : "";
}
$("picks").addEventListener("change", e => {
    const input = e.target;
    if (input.dataset.export) { result.exportOptions[input.dataset.export] = input.checked; persist(); return; }
    if (!input.dataset.group) return;
    if (pad.overridden) { input.checked = !input.checked; return speak("진행 중인 테스트를 먼저 끝내세요."); }
    const picks = me().picks, ids = new Set(picks[input.dataset.group] || []);
    input.checked ? ids.add(input.value) : ids.delete(input.value);
    const g = GROUPS.find(x => x.key === input.dataset.group);
    picks[g.key] = g.versions.map(v => v.id).filter(id => ids.has(id));
    persist(); nav.g = nav.v = nav.p = 0; renderBlocks(); show();
});

/* ---------- evaluation blocks ---------- */
function renderBlocks() {
    const root = $("blocks");
    root.innerHTML = who() ? "" : "<p class=hint>참가자 ID를 입력하고 '이 참가자로 시작'을 누르면 평가 항목이 나옵니다.</p>";
    if (!who()) return;
    for (const g of active()) {
        const section = document.createElement("div");
        section.innerHTML = `<h3>${B.util.esc(g.title)}</h3>`;
        g.blocks.forEach((block, index) => {
            const def = B.get(block.type);
            const holder = document.createElement("div");
            holder.className = "block";
            if (!def) { holder.innerHTML = `<p class="warn">알 수 없는 블록 ${B.util.esc(block.type)}</p>`; section.append(holder); return; }
            const base = S.context(g, block, me().picks);
            const key = S.blockKey(g, index, block);
            const ctx = {...base, pad, speak, persist, participant: who,
                         store: () => (me().blocks[key] ||= {}), showVersion: id => showVersion(g, id)};
            holder.innerHTML = `<h3 class="hint">${B.util.esc(def.title)}</h3>`;
            const body = document.createElement("div");
            holder.append(body);
            def.render(ctx, body);
            section.append(holder);
        });
        root.append(section);
    }
}

/* ---------- CSV ---------- */
function exportCsv() {
    const rows = S.csvRows(GROUPS, result.participants, {blocks: B, include: key => window.TestExport.selected(result, `group:${key}`)});
    if (rows.length === 1) return speak("저장된 응답이 없습니다.");
    const blob = new Blob(["﻿" + window.TestExport.csv(rows)], {type: "text/csv;charset=utf-8"});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `usertest3_${who() || "participants"}_${new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-")}.csv`;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/* ---------- wiring ---------- */
function startSession() {
    if (pad.overridden) { $("participant").value = result.participant; return speak("진행 중인 테스트를 먼저 끝내세요."); }
    result.participant = $("participant").value.trim();
    if (!who()) return speak("참가자 ID를 입력하세요.");
    me(); persist(); renderPicks(); renderBlocks(); go(0);
}
$("participant").value = result.participant;
$("start-session").addEventListener("click", startSession);
$("participant").addEventListener("keydown", e => { if (e.key === "Enter") startSession(); });
$("export-csv").addEventListener("click", exportCsv);
$("reset-results").addEventListener("click", () => {
    if (!confirm("이 브라우저에 저장된 유저테스트 3차 응답을 모두 지웁니다. CSV로 저장했는지 확인하세요.")) return;
    pad.release(); result.participants = {}; persist(); renderPicks(); renderBlocks(); show();
});
$("mute").addEventListener("click", e => { muted = !muted; if (muted) speechSynthesis?.cancel(); e.currentTarget.textContent = muted ? "음성 꺼짐" : "음성 켜짐"; });
document.querySelectorAll("button[data-key]").forEach(b => b.addEventListener("click", () => { pad.input.keyDown(b.dataset.key); pad.input.keyUp(b.dataset.key); }));
$("group-tabs").addEventListener("click", e => { const i = e.target.closest("[data-group]")?.dataset.group; if (i !== undefined && !pad.overridden) go(Number(i)); });
$("version-tabs").addEventListener("click", e => { const i = e.target.closest("[data-version]")?.dataset.version; if (i !== undefined && !pad.overridden) go(nav.g, Number(i)); });

$("title").textContent = CONFIG.title || "유저테스트 3차";
if (problems.length) { $("problems").hidden = false; $("problems").textContent = `config.js: ${problems.join("; ")}`; }
renderPicks(); renderBlocks(); show();
window.UT3 = {groups: GROUPS, result, nav, exportCsv, onKey, pad};
})();
