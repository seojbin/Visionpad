/* Evaluation section at the bottom of the page:
 *  1. Likert questions: how well the old and new Village / Home graphics (and icons) were recognized.
 *  2. Icon discrimination test: a few icons (4-8 by default, some repeated, in random order) fill the
 *     12 slots in order from the top left, and the participant answers how many kinds there are. It measures whether the icons can
 *     be told apart from each other, not whether a named icon can be found. Old and new get the same
 *     questions (same counts, kinds and positions; slot N means the same thing in both), in a different order.
 * Results stay in this page (and this browser's storage) until "CSV로 저장" downloads them. */
(() => {
"use strict";
const app = window.CompareApp;
const D = app.data;
const $ = id => document.getElementById(id);
const SIDE = {old:"구버전", new:"신버전"};
const STORE = "tactile-compare-evaluation-v2";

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
const result = {participant: saved.participant || "", likert: saved.likert || {}, trials: saved.trials || [],
                surveys: saved.surveys || {}, exportOptions: saved.exportOptions || {}};
const exports = window.TestExport;
const included = key => exports.selected(result, key);
function saveSurvey() { result.surveys[result.participant.trim()] = {...result.likert}; }
function persist() { saveSurvey(); try { localStorage.setItem(STORE, JSON.stringify(result)); } catch { app.speak("브라우저 저장에 실패했습니다. 결과를 CSV로 저장하세요."); } }

function buildLikert() {
    const root = $("likert");
    root.innerHTML = "";
    for (const g of GROUPS) {
        const box = document.createElement("fieldset");
        box.className = "likert-group";
        const show = ["old", "new"].map(side =>
            `<button type="button" data-page="${pageOf(side, g.scene)}">${SIDE[side]} 패드에 띄우기</button>`).join("");
        box.innerHTML = `<legend>${g.title} ${exports.checkbox(result, `likert:${g.key}`)}</legend><div class="toolbar">${show}</div>`;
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
    renderLikertSummary();
}
$("likert").addEventListener("change", e => {
    if (e.target.type !== "radio") return;
    result.likert[e.target.name] = Number(e.target.value);
    persist();
    renderLikertSummary();
});
function renderLikertSummary() {
    const all = GROUPS.flatMap(g => g.items);
    const done = all.filter(q => result.likert[q.id]).length;
    $("likert-summary").textContent = `응답 ${done} / ${all.length}`;
}

/* ---------- 2. Icon discrimination test (count the kinds) ---------- */
const SLOTS = D.iconRows.flatMap(r => r.slots);   // 12 meanings; item i is slot i in both versions
const randInt = (lo, hi) => lo + Math.floor(Math.random() * (hi - lo + 1));
function shuffle(list) {
    const a = list.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
}
// Each slot's icon is a 12 x 10 box around its object centre (no pins lie outside the boxes).
function boxOf(o) { return {x0: o.x - (o.width >> 1), y0: o.y - (o.height >> 1), w: o.width, h: o.height}; }
function iconBoxes(side) {
    const f = D[side].icons;
    return f.objects.map(o => {
        const b = boxOf(o);
        return {rows: f.dots.slice(b.y0, b.y0 + b.h).map(r => r.slice(b.x0, b.x0 + b.w)), hit_width: o.hit_width, hit_height: o.hit_height};
    });
}
// A question: `count` icons of `kinds` different items (each kind at least once), in random order,
// filling the slots in reading order from the top left (row 1 left to right, then row 2 ...).
// There must be at least as many icons as kinds, so the icon count starts at minKinds.
function makeQuestion(minIcons, maxIcons, minKinds, maxKinds) {
    const count = randInt(Math.max(minIcons, minKinds), maxIcons);
    const kinds = randInt(minKinds, Math.min(maxKinds, count));
    const chosen = shuffle(SLOTS.map((_, i) => i)).slice(0, kinds);
    const items = shuffle([...chosen, ...Array.from({length: count - kinds}, () => chosen[randInt(0, kinds - 1)])]);
    return {count, kinds, placed: items.map((item, i) => ({item, slot: i}))};
}
function questionFrame(side, q) {
    const positions = D[side].icons.objects.map(boxOf);
    const boxes = iconBoxes(side);
    const rows = Array.from({length: 40}, () => Array(60).fill("0"));
    const objects = q.placed.map(({item, slot}) => {
        const b = positions[slot], icon = boxes[item];
        icon.rows.forEach((r, dy) => { for (let dx = 0; dx < b.w; dx++) rows[b.y0 + dy][b.x0 + dx] = r[dx]; });
        return {id: `cell_${slot}`, item, slot, x: b.x0 + (b.w >> 1), y: b.y0 + (b.h >> 1),
                width: b.w, height: b.h, hit_width: icon.hit_width, hit_height: icon.hit_height};
    });
    return {dots: rows.map(r => r.join("")), objects};
}

let run = null;   // {sets, setIndex, questions, order:[question index], trial, answer, frame, started, feedback, maxAnswer}
const side = () => run.sets[run.setIndex];
const question = () => run.questions[run.order[run.trial]];
function prompt(prefix = "") {
    run.answer = null;
    app.speak(`${prefix}${run.trial + 1}번. 아이콘 ${question().count}개가 있습니다. 몇 종류인지 세어 보세요.`);
    run.started = performance.now();
    renderTestStatus();
}
function setAnswer(n) {
    if (!run) return;
    run.answer = Math.max(1, Math.min(run.maxAnswer, n));
    app.speak(`${run.answer}종류`);
    app.updateTest();
    renderTestStatus();
}
function hook() {
    return {
        frame: run.frame,
        panel: {side: side(), sub: `${SIDE[side()]} 아이콘 ${question().count}개 · 몇 종류인지 답하기 · 문항 ${run.trial + 1} / ${run.order.length}`},
        timeDots: () => {
            // Rows 0-1: the chosen answer as raised 2-pin blocks. Row 3: progress through the questions.
            const rows = Array.from({length: 4}, () => Array(40).fill(0));
            for (let i = 0; i < (run.answer || 0); i++) { const x = 1 + i * 3; rows[0][x] = rows[0][x + 1] = rows[1][x] = rows[1][x + 1] = 1; }
            const total = run.order.length;
            for (let i = 0; i < total; i++) { const x = Math.floor(1 + i * 38 / total); rows[3][x] = 1; if (i < run.trial) rows[2][x] = 1; }
            return rows;
        },
        describe: o => `${Math.floor(o.slot / 4) + 1}줄 ${o.slot % 4 + 1}칸`,
        onClick: () => submit(),
        onKey: k => {
            if (k === "ARROWRIGHT") setAnswer((run.answer || 0) + 1);
            else if (k === "ARROWLEFT") setAnswer((run.answer || 2) - 1);
            else if (k === "F3") prompt("다시. ");
            else if (/^[1-9]$/.test(k)) setAnswer(Number(k));
        },
    };
}
function startTest() {
    if (run) return;
    if (!$("participant").value.trim()) { app.speak("참가자 ID를 먼저 입력하세요."); $("participant").focus(); return; }
    const min = Math.max(2, Math.min(12, Number($("test-min").value) || 4));
    const max = Math.max(min, Math.min(12, Number($("test-max").value) || 8));
    $("test-min").value = min; $("test-max").value = max;
    // Kinds: 1 to the largest icon count (12 different icons exist).
    const kmin = Math.max(1, Math.min(max, Number($("test-kmin").value) || 2));
    const kmax = Math.max(kmin, Math.min(max, Number($("test-kmax").value) || 4));
    $("test-kmin").value = kmin; $("test-kmax").value = kmax;
    const n = Math.max(1, Math.min(40, Number($("test-count").value) || 10));
    $("test-count").value = n;
    const choice = $("test-set").value;
    const sets = choice === "both" ? shuffle(["old", "new"]) : choice === "both-fixed" ? ["old", "new"] : [choice];
    const questions = Array.from({length: n}, () => makeQuestion(min, max, kmin, kmax));
    run = {sets, setIndex: 0, questions, order: shuffle(questions.map((_, i) => i)), trial: 0, answer: null,
           feedback: $("test-feedback").checked, maxAnswer: max, session: Date.now().toString(36)};
    run.frame = questionFrame(side(), question());
    app.startTest(hook());
    $("test-start").disabled = true; $("test-stop").disabled = false;
    renderAnswerButtons();
    prompt(`아이콘 구분 테스트를 시작합니다. ${SIDE[side()]} 아이콘. 좌우 키로 종류 수를 고르고 F4로 답하세요. `);
}
function submit(value) {
    if (!run) return;
    if (value !== undefined) run.answer = value;
    if (!run.answer) { app.speak("먼저 좌우 키로 종류 수를 고르세요."); return; }
    const q = question(), v = side();
    const correct = run.answer === q.kinds;
    result.trials.push({
        participant: $("participant").value.trim(), session: run.session, version: v, commit: D.commits[v],
        trial: run.trial + 1, question: run.order[run.trial] + 1, icons: q.count, kinds: q.kinds, answer: run.answer,
        correct, error: run.answer - q.kinds, ms: Math.round(performance.now() - run.started),
        symbols: q.placed.map(p => SLOTS[p.item][v]).join(" "), time: new Date().toISOString(),
    });
    persist();
    renderResults();
    const said = run.feedback ? (correct ? "정답. " : `오답. ${q.kinds}종류였습니다. `) : "기록했습니다. ";
    run.trial++;
    if (run.trial < run.order.length) { run.frame = questionFrame(v, question()); app.startTest(hook()); prompt(said); return; }
    const s = summary(v);
    if (run.setIndex + 1 < run.sets.length) {
        run.setIndex++; run.trial = 0; run.order = shuffle(run.questions.map((_, i) => i));
        run.frame = questionFrame(side(), question());
        app.startTest(hook());
        prompt(`${said}${SIDE[v]} ${s.total}문항 중 ${s.correct}개 정답. 이어서 ${SIDE[side()]} 아이콘입니다. `);
        return;
    }
    finish(`${said}테스트가 끝났습니다. ` + run.sets.map(x => { const t = summary(x); return `${SIDE[x]} ${t.total}문항 중 ${t.correct}개 정답`; }).join(", ") + ".");
}
function finish(text) {
    run = null;
    app.endTest();
    $("test-start").disabled = false; $("test-stop").disabled = true;
    renderAnswerButtons();
    renderTestStatus();
    if (text) app.speak(text);
}
// The participant's latest session for one version.
function summary(v) {
    const who = $("participant").value.trim();
    const mine = result.trials.filter(t => t.version === v && t.participant === who);
    const last = mine.filter(t => t.session === mine.at(-1)?.session);
    const n = last.length || 1;
    return {
        total: last.length, correct: last.filter(t => t.correct).length,
        under: last.filter(t => t.error < 0).length, over: last.filter(t => t.error > 0).length,
        meanError: last.reduce((a, t) => a + Math.abs(t.error), 0) / n, ms: last.reduce((a, t) => a + t.ms, 0) / n,
    };
}
function renderAnswerButtons() {
    const box = $("test-answers");
    box.innerHTML = "";
    if (!run) return;
    for (let i = 1; i <= run.maxAnswer; i++) {
        const b = document.createElement("button");
        b.type = "button"; b.textContent = `${i}종류`;
        b.addEventListener("click", () => submit(i));
        box.append(b);
    }
}
function renderTestStatus() {
    if (!run) { $("test-status").textContent = "대기 중"; return; }
    const q = question();
    $("test-status").textContent = `${SIDE[side()]} · 문항 ${run.trial + 1} / ${run.order.length} · 아이콘 ${q.count}개 · 정답 ${q.kinds}종류 (진행자용) · 선택: ${run.answer ? run.answer + "종류" : "—"}`;
}
function renderResults() {
    const who = $("participant").value.trim();
    const body = $("test-results");
    body.innerHTML = "";
    for (const v of ["old", "new"]) {
        const s = summary(v);
        const tr = document.createElement("tr");
        const has = s.total > 0;
        tr.innerHTML = `<th>${SIDE[v]} <small>${D.commits[v]}</small></th><td><b>${s.correct}</b> / ${s.total}</td>` +
            `<td>${has ? Math.round(s.correct / s.total * 100) + "%" : "—"}</td><td>${has ? s.meanError.toFixed(2) : "—"}</td>` +
            `<td class="wrong">${has ? `적게 ${s.under} · 많게 ${s.over}` : "—"}</td><td>${has ? (s.ms / 1000).toFixed(1) + "초" : "—"}</td>`;
        body.append(tr);
    }
    $("result-count").textContent = `${who || "(이름 없음)"} · 저장된 응답 ${result.trials.length}개`;
}

/* ---------- CSV export ---------- */
function csv(rows) {
    return exports.csv(rows);
}
function exportCsv() {
    const who = $("participant").value.trim();
    const rows = [["section", "participant", "session", "item_or_version", "commit", "trial", "question", "icons_shown", "kinds_actual", "answer", "correct", "error", "ms", "symbols", "time"]];
    saveSurvey();
    if (included("likert")) for (const [participant, answers] of Object.entries(result.surveys))
        for (const g of GROUPS) if (included(`likert:${g.key}`)) for (const q of g.items) {
            if (answers[q.id] == null) continue;
            rows.push(["likert", participant, "", q.text, "", "", "", "", "", answers[q.id], "", "", "", "", ""]);
        }
    if (included("icons")) for (const t of result.trials)
        rows.push(["icon_kinds", t.participant, t.session, t.version, t.commit, t.trial, t.question, t.icons, t.kinds, t.answer, t.correct ? 1 : 0, t.error, t.ms, t.symbols, t.time]);
    if (rows.length === 1) { app.speak("선택한 항목에 저장된 응답이 없습니다. CSV 포함 체크와 응답을 확인하세요."); return; }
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
    result.likert = {}; result.trials = []; result.participant = ""; result.surveys = {};
    $("participant").value = "";
    persist(); buildLikert(); renderResults();
}

$("participant").value = result.participant;
$("participant").addEventListener("input", e => {
    if (run) { e.target.value = result.participant; app.speak("진행 중인 테스트를 종료한 뒤 참가자를 변경하세요."); return; }
    saveSurvey(); result.participant = e.target.value;
    result.likert = {...(result.surveys[result.participant.trim()] || {})};
    persist(); buildLikert(); renderResults();
});
$("test-start").addEventListener("click", startTest);
$("test-stop").addEventListener("click", () => finish("테스트를 중단했습니다."));
$("export-csv").addEventListener("click", exportCsv);
$("reset-results").addEventListener("click", resetAll);
buildLikert();
exports.bind(result, persist);
renderResults();
renderTestStatus();
})();
