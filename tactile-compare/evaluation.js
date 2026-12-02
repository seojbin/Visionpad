/* Evaluation section at the bottom of the page:
 *  1. Likert questions: how well the old and new Village / Home graphics (and icons) were recognized.
 *  2. Icon discrimination test: the 12 icons of one version are shuffled into the 12 slots; speech names a
 *     target and the participant finds it on the pad and clicks. The success count is recorded per version.
 * Results stay in this page (and this browser's storage) until "CSV로 저장" downloads them. */
(() => {
"use strict";
const app = window.CompareApp;
const D = app.data;
const $ = id => document.getElementById(id);
const SIDE = {old:"구버전", new:"신버전"};
const STORE = "tactile-compare-evaluation-v1";

/* ---------- 1. Likert ---------- */
const AGREE = ["전혀 아니다", "아니다", "보통", "그렇다", "매우 그렇다"];
const COMPARE = ["구버전이 훨씬 높음", "구버전이 조금 높음", "비슷함", "신버전이 조금 높음", "신버전이 훨씬 높음"];
const pageOf = (side, scene) => app.pages.findIndex(p => p.side === side && (scene ? p.scene === scene : p.kind === "icons"));
const GROUPS = [
    ...D.scenes.map(s => ({
        key: s.key, title: `${s.title} 그래픽`, scene: s.key,
        items: [
            {id: `${s.key}_old`, text: `구버전 ${s.title} 그래픽에서 물체를 알아보기 쉬웠다.`, scale: AGREE},
            {id: `${s.key}_new`, text: `신버전 ${s.title} 그래픽에서 물체를 알아보기 쉬웠다.`, scale: AGREE},
            {id: `${s.key}_compare`, text: `어느 쪽 ${s.title} 그래픽의 인지율이 높았습니까?`, scale: COMPARE},
        ],
    })),
    {key: "icons", title: "아이콘", scene: null, items: [
        {id: "icons_old", text: "구버전 아이콘은 서로 구분하기 쉬웠다.", scale: AGREE},
        {id: "icons_new", text: "신버전 아이콘은 서로 구분하기 쉬웠다.", scale: AGREE},
        {id: "icons_compare", text: "어느 쪽 아이콘이 서로 구분하기 쉬웠습니까?", scale: COMPARE},
    ]},
];

let saved = {};
try { saved = JSON.parse(localStorage.getItem(STORE) || "{}") || {}; } catch { saved = {}; }
const result = {participant: saved.participant || "", likert: saved.likert || {}, trials: saved.trials || []};
function persist() { try { localStorage.setItem(STORE, JSON.stringify(result)); } catch {} }

function buildLikert() {
    const root = $("likert");
    root.innerHTML = "";
    for (const g of GROUPS) {
        const box = document.createElement("fieldset");
        box.className = "likert-group";
        const show = ["old", "new"].map(side =>
            `<button type="button" data-page="${pageOf(side, g.scene)}">${SIDE[side]} 패드에 띄우기</button>`).join("");
        box.innerHTML = `<legend>${g.title}</legend><div class="toolbar">${show}</div>`;
        for (const q of g.items) {
            const row = document.createElement("div");
            row.className = "likert-row";
            row.innerHTML = `<div class="likert-q">${q.text}</div><div class="likert-scale" role="radiogroup" aria-label="${q.text}">` +
                q.scale.map((label, i) => `<label><input type="radio" name="${q.id}" value="${i + 1}"${result.likert[q.id] === i + 1 ? " checked" : ""}><span>${i + 1}</span><small>${label}</small></label>`).join("") +
                `</div>`;
            box.append(row);
        }
        root.append(box);
    }
    root.querySelectorAll("button[data-page]").forEach(b => b.addEventListener("click", () => app.showPage(Number(b.dataset.page))));
    root.addEventListener("change", e => {
        if (e.target.type !== "radio") return;
        result.likert[e.target.name] = Number(e.target.value);
        persist();
        renderLikertSummary();
    });
    renderLikertSummary();
}
function renderLikertSummary() {
    const all = GROUPS.flatMap(g => g.items);
    const done = all.filter(q => result.likert[q.id]).length;
    $("likert-summary").textContent = `응답 ${done} / ${all.length}`;
}

/* ---------- 2. Icon discrimination test ---------- */
const SLOTS = D.iconRows.flatMap(r => r.slots);
// The name to ask for is what that version's icon shows ("로완 → 사람": old asks 로완, new asks 사람).
function nameOf(slot, side) { const parts = slot.label.split("→").map(s => s.trim()); return side === "old" ? parts[0] : parts[parts.length - 1]; }
function object(name) {
    const last = name.charCodeAt(name.length - 1);
    const batchim = last >= 0xAC00 && last <= 0xD7A3 && (last - 0xAC00) % 28 !== 0;
    return name + (batchim ? "을" : "를");
}
function shuffle(list) {
    const a = list.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
}
// Each slot's icon is a 12 x 10 box around its object centre (no pins lie outside the boxes).
function boxOf(o) { return {x0: o.x - (o.width >> 1), y0: o.y - (o.height >> 1), w: o.width, h: o.height}; }
function iconParts(side) {
    const f = D[side].icons;
    return f.objects.map((o, i) => {
        const b = boxOf(o);
        return {item: i, rows: f.dots.slice(b.y0, b.y0 + b.h).map(r => r.slice(b.x0, b.x0 + b.w)), hit_width: o.hit_width, hit_height: o.hit_height};
    });
}
function shuffledFrame(side) {
    const positions = D[side].icons.objects.map(boxOf);
    const parts = shuffle(iconParts(side));
    const rows = Array.from({length: 40}, () => Array(60).fill("0"));
    const objects = parts.map((part, slot) => {
        const b = positions[slot];
        part.rows.forEach((r, dy) => { for (let dx = 0; dx < b.w; dx++) rows[b.y0 + dy][b.x0 + dx] = r[dx]; });
        return {id: `cell_${slot}`, item: part.item, slot, x: b.x0 + (b.w >> 1), y: b.y0 + (b.h >> 1),
                width: b.w, height: b.h, hit_width: part.hit_width, hit_height: part.hit_height};
    });
    return {dots: rows.map(r => r.join("")), objects};
}

let run = null;   // {sets:[side,...], setIndex, order:[item,...], trial, frame, started, feedback, reshuffle}
function currentSide() { return run.sets[run.setIndex]; }
function targetName() { return nameOf(SLOTS[run.order[run.trial]], currentSide()); }
function prompt(prefix = "") {
    app.speak(`${prefix}${run.trial + 1}번. ${object(targetName())} 찾아 누르세요.`);
    run.started = performance.now();
    renderTestStatus();
}
function hook() {
    return {
        frame: run.frame,
        panel: {side: currentSide(), sub: `${SIDE[currentSide()]} 아이콘 12개를 무작위로 배치했습니다. 문항 ${run.trial + 1} / ${run.order.length}`},
        timeDots: () => {
            // Progress: one raised pin pair per finished question, across the 40-pin width.
            const rows = Array.from({length: 4}, () => Array(40).fill(0));
            const total = run.order.length;
            for (let i = 0; i < total; i++) {
                const x = 2 + i * 3;
                rows[3][x] = rows[3][x + 1] = 1;
                if (i < run.trial) rows[0][x] = rows[0][x + 1] = rows[1][x] = rows[1][x + 1] = rows[2][x] = rows[2][x + 1] = 1;
            }
            return rows;
        },
        describe: o => `${Math.floor(o.slot / 4) + 1}줄 ${o.slot % 4 + 1}칸`,
        onClick: o => {
            if (!o) { app.speak("빈 곳입니다. 아이콘 위에서 누르세요."); return; }
            answer(o.item);
        },
        onKey: k => {
            if (k === "ARROWRIGHT") answer(null);
            else if (k === "F3") prompt("다시. ");
        },
    };
}
function startTest() {
    if (run) return;
    const choice = $("test-set").value;
    const sets = choice === "both" ? shuffle(["old", "new"]) : choice === "both-fixed" ? ["old", "new"] : [choice];
    run = {sets, setIndex: 0, trial: 0, order: shuffle(SLOTS.map((_, i) => i)),
           reshuffle: $("test-reshuffle").checked, feedback: $("test-feedback").checked};
    run.frame = shuffledFrame(currentSide());
    app.startTest(hook());
    $("test-start").disabled = true; $("test-stop").disabled = false; $("test-skip").disabled = false;
    prompt(`아이콘 구분 테스트를 시작합니다. ${SIDE[currentSide()]} 아이콘 ${run.order.length}개. `);
}
function answer(item) {
    if (!run) return;
    const target = run.order[run.trial];
    const side = currentSide();
    const correct = item === target;
    result.trials.push({
        participant: $("participant").value.trim(), version: side, commit: D.commits[side],
        trial: run.trial + 1, target: nameOf(SLOTS[target], side), target_symbol: SLOTS[target][side],
        chosen: item === null ? "(모름)" : nameOf(SLOTS[item], side), chosen_symbol: item === null ? "" : SLOTS[item][side],
        correct, ms: Math.round(performance.now() - run.started), time: new Date().toISOString(),
    });
    persist();
    renderResults();
    const said = item === null ? "넘어갑니다. " : run.feedback ? (correct ? "정답. " : "오답. ") : "기록했습니다. ";
    run.trial++;
    if (run.trial < run.order.length) {
        if (run.reshuffle) run.frame = shuffledFrame(side);
        app.startTest(hook());
        prompt(said);
        return;
    }
    const s = summary(side);
    if (run.setIndex + 1 < run.sets.length) {
        run.setIndex++; run.trial = 0; run.order = shuffle(SLOTS.map((_, i) => i));
        run.frame = shuffledFrame(currentSide());
        app.startTest(hook());
        prompt(`${said}${SIDE[side]} ${s.total}개 중 ${s.correct}개 성공. 이어서 ${SIDE[currentSide()]} 아이콘입니다. `);
        return;
    }
    finish(`${said}테스트가 끝났습니다. ` + run.sets.map(v => { const t = summary(v); return `${SIDE[v]} ${t.total}개 중 ${t.correct}개`; }).join(", ") + ".");
}
function finish(text) {
    run = null;
    app.endTest();
    $("test-start").disabled = false; $("test-stop").disabled = true; $("test-skip").disabled = true;
    renderTestStatus();
    if (text) app.speak(text);
}
// Latest session of this participant for one version: the trials since the last "trial 1".
function summary(side) {
    const who = $("participant").value.trim();
    const mine = result.trials.filter(t => t.version === side && t.participant === who);
    let start = 0;
    mine.forEach((t, i) => { if (t.trial === 1) start = i; });
    const last = mine.slice(start);
    const correct = last.filter(t => t.correct).length;
    const ms = last.length ? last.reduce((n, t) => n + t.ms, 0) / last.length : 0;
    return {total: last.length, correct, ms, wrong: last.filter(t => !t.correct)};
}
function renderTestStatus() {
    $("test-status").textContent = run
        ? `${SIDE[currentSide()]} · 문항 ${run.trial + 1} / ${run.order.length} · 목표: ${targetName()} (진행자용)`
        : "대기 중";
}
function renderResults() {
    const who = $("participant").value.trim();
    const body = $("test-results");
    body.innerHTML = "";
    for (const side of ["old", "new"]) {
        const s = summary(side);
        const tr = document.createElement("tr");
        const rate = s.total ? Math.round(s.correct / s.total * 100) : 0;
        const wrong = s.wrong.map(t => `${t.target} → ${t.chosen}`).join(", ") || "—";
        tr.innerHTML = `<th>${SIDE[side]} <small>${D.commits[side]}</small></th><td><b>${s.correct}</b> / ${s.total}</td><td>${s.total ? rate + "%" : "—"}</td><td>${s.total ? (s.ms / 1000).toFixed(1) + "초" : "—"}</td><td class="wrong">${wrong}</td>`;
        body.append(tr);
    }
    $("result-count").textContent = `${who || "(이름 없음)"} · 저장된 응답 ${result.trials.length}개`;
}

/* ---------- CSV export ---------- */
function csv(rows) {
    const cell = v => { const s = String(v ?? ""); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    return rows.map(r => r.map(cell).join(",")).join("\r\n");
}
function exportCsv() {
    const who = $("participant").value.trim();
    const rows = [["section", "participant", "question_or_version", "commit", "trial", "target", "target_symbol", "chosen", "chosen_symbol", "correct", "answer_or_ms", "time"]];
    for (const g of GROUPS) for (const q of g.items)
        rows.push(["likert", who, q.text, "", "", "", "", "", "", "", result.likert[q.id] ?? "", ""]);
    for (const t of result.trials)
        rows.push(["icon_test", t.participant, t.version, t.commit, t.trial, t.target, t.target_symbol, t.chosen, t.chosen_symbol, t.correct ? 1 : 0, t.ms, t.time]);
    const blob = new Blob(["﻿" + csv(rows)], {type: "text/csv;charset=utf-8"});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `tactile-compare_${who || "participant"}_${new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-")}.csv`;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function resetAll() {
    if (!confirm("이 브라우저에 저장된 리커트 응답과 테스트 기록을 모두 지웁니다. CSV로 저장했는지 확인하세요.")) return;
    if (run) finish("");
    result.likert = {}; result.trials = []; result.participant = "";
    $("participant").value = "";
    persist(); buildLikert(); renderResults();
}

$("participant").value = result.participant;
$("participant").addEventListener("input", e => { result.participant = e.target.value; persist(); renderResults(); });
$("test-start").addEventListener("click", startTest);
$("test-stop").addEventListener("click", () => finish("테스트를 중단했습니다."));
$("test-skip").addEventListener("click", () => answer(null));
$("export-csv").addEventListener("click", exportCsv);
$("reset-results").addEventListener("click", resetAll);
buildLikert();
renderResults();
renderTestStatus();
})();
