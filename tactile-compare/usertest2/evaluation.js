/* User test 2 evaluation (bottom of the page):
 *  1. Display preference: for Village and Home, the favourite of four versions (menu bottom/top x
 *     furniture engraved/outlined), with an optional note.
 *  2. Icon kind test: the same questions in three frame styles (narrow double-sided frame, big frame,
 *     no frame), 3 questions each by default = 9. A question puts a few icons (some repeated) in the
 *     slots from the top left; the participant answers how many kinds there are.
 *  3. Minigames: per minigame, timed attempts, whether the goal was recognized without help, and one
 *     satisfaction Likert item. "시작" starts the minigame on the pad from the beginning (played on the
 *     real game engine, see app.js) and the timer; the attempt is recorded as cleared when the game
 *     finishes the minigame ("minigame-done"), or by the experimenter's clear / fail buttons.
 * Results stay in this browser until "결과 CSV 저장" downloads them. */
(() => {
"use strict";
const app = window.CompareApp;
const D = app.data;
const $ = id => document.getElementById(id);
const STORE = "tactile-usertest2-v1";
const AGREE = ["전혀 아니다", "아니다", "보통", "그렇다", "매우 그렇다"];
const VARIANT = Object.fromEntries(D.iconVariants.map((v, i) => [v.key, {...v, letter: String.fromCharCode(65 + i)}]));

let saved = {};
try { saved = JSON.parse(localStorage.getItem(STORE) || "{}") || {}; } catch { saved = {}; }
const result = {participant: saved.participant || "", display: saved.display || {}, notes: saved.notes || {},
                trials: saved.trials || [], attempts: saved.attempts || [], likert: saved.likert || {}};
function persist() { try { localStorage.setItem(STORE, JSON.stringify(result)); } catch {} }
const who = () => $("participant").value.trim();
function esc(s) { return String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }

/* ---------- 1. display preference ---------- */
function buildDisplay() {
    const root = $("display-pref");
    root.innerHTML = "";
    for (const s of D.scenes) {
        const box = document.createElement("fieldset");
        box.className = "likert-group";
        const show = app.versions.map(v =>
            `<button type="button" data-page="${app.pageIndex(p => p.group === "display" && p.scene === s.key && p.version.key === v.key)}">${v.letter} 띄우기</button>`).join("");
        box.innerHTML = `<legend>${s.title}</legend><div class="toolbar">${show}</div>` +
            `<div class="likert-q">가장 마음에 드는 ${s.title} 화면은?</div><div class="choice-grid" role="radiogroup" aria-label="${s.title} 선호">` +
            app.versions.map(v => `<label><input type="radio" name="display_${s.key}" value="${v.key}"${result.display[s.key] === v.key ? " checked" : ""}><span>${v.letter}</span><small>${v.text}</small></label>`).join("") +
            `</div><input class="memo" data-note="${s.key}" placeholder="이유 (선택)" value="${esc(result.notes[s.key] || "")}">`;
        root.append(box);
    }
    root.querySelectorAll("button[data-page]").forEach(b => b.addEventListener("click", () => app.showPage(Number(b.dataset.page))));
    renderDisplaySummary();
}
$("display-pref").addEventListener("change", e => {
    if (e.target.type !== "radio") return;
    result.display[e.target.name.replace("display_", "")] = e.target.value;
    persist(); renderDisplaySummary();
});
$("display-pref").addEventListener("input", e => {
    if (!e.target.dataset.note) return;
    result.notes[e.target.dataset.note] = e.target.value;
    persist();
});
function renderDisplaySummary() {
    $("display-summary").textContent = `응답 ${D.scenes.filter(s => result.display[s.key]).length} / ${D.scenes.length}`;
}

/* ---------- 2. icon kind test ---------- */
const MEANINGS = D.iconMeanings;   // 12 meanings; item i is the same meaning in every frame style
const randInt = (lo, hi) => lo + Math.floor(Math.random() * (hi - lo + 1));
function shuffle(list) {
    const a = list.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
}
function boxOf(o) { return {x0: o.x - (o.width >> 1), y0: o.y - (o.height >> 1), w: o.width, h: o.height}; }
// `count` icons of `kinds` different meanings (each at least once), in random order, filling the slots in
// reading order from the top left.
function makeQuestion(minIcons, maxIcons, minKinds, maxKinds) {
    const count = randInt(Math.max(minIcons, minKinds), maxIcons);
    const kinds = randInt(minKinds, Math.min(maxKinds, count));
    const chosen = shuffle(MEANINGS.map((_, i) => i)).slice(0, kinds);
    const items = shuffle([...chosen, ...Array.from({length: count - kinds}, () => chosen[randInt(0, kinds - 1)])]);
    return {count, kinds, placed: items.map((item, i) => ({item, slot: i}))};
}
function questionFrame(variant, q) {
    const icons = D.icons[variant];
    const rows = Array.from({length: 40}, () => Array(60).fill("0"));
    const objects = q.placed.map(({item, slot}) => {
        const o = icons.objects[slot], b = boxOf(o), cell = icons.cells[item];
        cell.forEach((r, dy) => { for (let dx = 0; dx < b.w; dx++) rows[b.y0 + dy][b.x0 + dx] = r[dx]; });
        return {id: `cell_${slot}`, item, slot, x: o.x, y: o.y, width: b.w, height: b.h, hit_width: o.hit_width, hit_height: o.hit_height};
    });
    return {dots: rows.map(r => r.join("")), objects};
}

let run = null;
const variant = () => run.sets[run.setIndex];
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
    const v = VARIANT[variant()];
    return {
        frame: run.frame,
        panel: {title: `${v.letter} ${v.title}`, short: v.letter, sub: `아이콘 ${question().count}개 · 몇 종류인지 답하기 · 문항 ${run.trial + 1} / ${run.order.length} · 프레임 ${run.setIndex + 1} / ${run.sets.length}`},
        timeDots: () => {
            // Rows 0-1: the chosen answer as raised 2-pin blocks. Row 3: progress through all questions.
            const rows = Array.from({length: 4}, () => Array(40).fill(0));
            for (let i = 0; i < (run.answer || 0); i++) { const x = 1 + i * 3; rows[0][x] = rows[0][x + 1] = rows[1][x] = rows[1][x + 1] = 1; }
            const per = run.order.length, total = per * run.sets.length, done = run.setIndex * per + run.trial;
            for (let i = 0; i < total; i++) { const x = Math.floor(1 + i * 38 / total); rows[3][x] = 1; if (i < done) rows[2][x] = 1; }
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
    const min = Math.max(2, Math.min(12, Number($("test-min").value) || 4));
    const max = Math.max(min, Math.min(12, Number($("test-max").value) || 8));
    $("test-min").value = min; $("test-max").value = max;
    const kmin = Math.max(1, Math.min(max, Number($("test-kmin").value) || 2));
    const kmax = Math.max(kmin, Math.min(max, Number($("test-kmax").value) || 4));
    $("test-kmin").value = kmin; $("test-kmax").value = kmax;
    const n = Math.max(1, Math.min(20, Number($("test-count").value) || 3));
    $("test-count").value = n;
    const keys = D.iconVariants.map(v => v.key);
    const sets = $("test-set").value === "random" ? shuffle(keys) : keys;
    const questions = Array.from({length: n}, () => makeQuestion(min, max, kmin, kmax));
    run = {sets, setIndex: 0, questions, order: shuffle(questions.map((_, i) => i)), trial: 0, answer: null,
           feedback: $("test-feedback").checked, maxAnswer: max, session: Date.now().toString(36)};
    run.frame = questionFrame(variant(), question());
    app.startTest(hook());
    $("test-start").disabled = true; $("test-stop").disabled = false;
    renderAnswerButtons();
    prompt(`아이콘 종류 인식 테스트를 시작합니다. 프레임 ${sets.length}종, 각 ${n}문항. 좌우 키로 종류 수를 고르고 F4로 답하세요. `);
}
function submit(value) {
    if (!run) return;
    if (value !== undefined) run.answer = value;
    if (!run.answer) { app.speak("먼저 좌우 키로 종류 수를 고르세요."); return; }
    const q = question(), v = variant();
    const correct = run.answer === q.kinds;
    result.trials.push({
        participant: who(), session: run.session, variant: v, order: run.setIndex + 1,
        trial: run.trial + 1, question: run.order[run.trial] + 1, icons: q.count, kinds: q.kinds, answer: run.answer,
        correct, error: run.answer - q.kinds, ms: Math.round(performance.now() - run.started),
        symbols: q.placed.map(p => MEANINGS[p.item].symbol).join(" "), time: new Date().toISOString(),
    });
    persist();
    renderResults();
    const said = run.feedback ? (correct ? "정답. " : `오답. ${q.kinds}종류였습니다. `) : "기록했습니다. ";
    run.trial++;
    if (run.trial < run.order.length) { run.frame = questionFrame(v, question()); app.startTest(hook()); prompt(said); return; }
    if (run.setIndex + 1 < run.sets.length) {
        run.setIndex++; run.trial = 0; run.order = shuffle(run.questions.map((_, i) => i));
        run.frame = questionFrame(variant(), question());
        app.startTest(hook());
        prompt(`${said}다음 프레임입니다. `);
        return;
    }
    finish(`${said}테스트가 끝났습니다. ` + run.sets.map(x => { const t = summary(x); return `${VARIANT[x].title} ${t.total}문항 중 ${t.correct}개 정답`; }).join(", ") + ".");
}
function finish(text) {
    run = null;
    app.endTest();
    $("test-start").disabled = false; $("test-stop").disabled = true;
    renderAnswerButtons();
    renderTestStatus();
    if (text) app.speak(text);
}
// The participant's latest session for one frame style.
function summary(v) {
    const mine = result.trials.filter(t => t.variant === v && t.participant === who());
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
    const q = question(), v = VARIANT[variant()];
    $("test-status").textContent = `${v.letter} ${v.title} · 문항 ${run.trial + 1} / ${run.order.length} · 아이콘 ${q.count}개 · 정답 ${q.kinds}종류 (진행자용) · 선택: ${run.answer ? run.answer + "종류" : "—"}`;
}
function renderResults() {
    const body = $("test-results");
    body.innerHTML = "";
    for (const v of D.iconVariants) {
        const s = summary(v.key), has = s.total > 0;
        const tr = document.createElement("tr");
        tr.innerHTML = `<th>${VARIANT[v.key].letter} ${v.title}</th><td><b>${s.correct}</b> / ${s.total}</td>` +
            `<td>${has ? Math.round(s.correct / s.total * 100) + "%" : "—"}</td><td>${has ? s.meanError.toFixed(2) : "—"}</td>` +
            `<td class="wrong">${has ? `적게 ${s.under} · 많게 ${s.over}` : "—"}</td><td>${has ? (s.ms / 1000).toFixed(1) + "초" : "—"}</td>`;
        body.append(tr);
    }
    $("result-count").textContent = `${who() || "(이름 없음)"} · 아이콘 ${result.trials.length}문항 · 미니게임 ${result.attempts.length}회 기록`;
}

/* ---------- 3. minigames ---------- */
const running = {};   // minigame key -> {started, recognized}
let ticker = null;
const fmt = ms => (ms / 1000).toFixed(1) + "초";
function gameStats(key) {
    const list = result.attempts.filter(a => a.minigame === key && a.participant === who());
    const cleared = list.filter(a => a.outcome === "clear");
    return {
        n: list.length, recognized: list.filter(a => a.recognized).length, cleared: cleared.length,
        meanClear: cleared.length ? cleared.reduce((s, a) => s + a.ms, 0) / cleared.length : null, list,
    };
}
function buildGames() {
    const root = $("games");
    root.innerHTML = "";
    for (const m of D.minigames) {
        const page = app.pageIndex(p => p.group === "minigame" && p.minigame === m.key);
        const card = document.createElement("div");
        card.className = "game"; card.dataset.game = m.key;
        const q = `${m.title} 미니게임은 만족스러웠다.`;
        card.innerHTML = `<h3>${m.title}</h3>` +
            `<div class="toolbar"><button type="button" data-act="show"${page < 0 ? " disabled title=\"패드 화면 없음 (게임의 상점 안에서 진행)\"" : ""}>패드에서 열기</button>` +
            `<button type="button" data-act="start">시작</button><button type="button" data-act="clear" disabled>클리어</button><button type="button" data-act="fail" disabled>실패·포기</button></div>` +
            `<label class="check"><input type="checkbox" data-act="recognized" disabled> 도움 없이 목표를 알아봄 (인식 성공)</label>` +
            `<div class="timer">—</div><div class="stats"></div><div class="attempts"></div>` +
            `<div class="likert-q" style="margin-top:8px">${q}</div><div class="likert-scale" role="radiogroup" aria-label="${q}">` +
            AGREE.map((label, i) => `<label><input type="radio" name="mg_${m.key}" value="${i + 1}"${result.likert[m.key] === i + 1 ? " checked" : ""}><span>${i + 1}</span><small>${label}</small></label>`).join("") +
            `</div>`;
        card.querySelector('[data-act="show"]').addEventListener("click", () => app.showPage(page));
        card.querySelector('[data-act="start"]').addEventListener("click", () => {
            // Start the minigame from its beginning on the pad, then time it.
            if (page >= 0) app.playMinigame(m.key);
            startAttempt(m.key);
        });
        card.querySelector('[data-act="clear"]').addEventListener("click", () => endAttempt(m.key, "clear"));
        card.querySelector('[data-act="fail"]').addEventListener("click", () => endAttempt(m.key, "fail"));
        card.querySelector('[data-act="recognized"]').addEventListener("change", e => { if (running[m.key]) running[m.key].recognized = e.target.checked; });
        card.addEventListener("change", e => {
            if (e.target.name !== `mg_${m.key}`) return;
            result.likert[m.key] = Number(e.target.value);
            persist();
        });
        root.append(card);
        renderGame(m.key);
    }
}
function card(key) { return document.querySelector(`.game[data-game="${key}"]`); }
function startAttempt(key) {
    running[key] = {started: performance.now(), at: new Date().toISOString(), recognized: false};
    const c = card(key);
    c.querySelector('[data-act="recognized"]').checked = false;
    renderGame(key);
    if (!ticker) ticker = setInterval(() => Object.keys(running).forEach(renderTimer), 100);
}
function endAttempt(key, outcome) {
    const r = running[key];
    if (!r) return;
    delete running[key];
    result.attempts.push({participant: who(), minigame: key, outcome, recognized: r.recognized,
                          ms: Math.round(performance.now() - r.started), time: r.at});
    persist();
    if (!Object.keys(running).length) { clearInterval(ticker); ticker = null; }
    renderGame(key);
    renderResults();
}
// The game finished the minigame on the pad: a running attempt counts as cleared.
window.addEventListener("minigame-done", e => { if (running[e.detail.key]) endAttempt(e.detail.key, "clear"); });
function renderTimer(key) {
    const r = running[key];
    card(key).querySelector(".timer").textContent = r ? fmt(performance.now() - r.started) : "—";
}
function renderGame(key) {
    const c = card(key), on = !!running[key];
    c.querySelector('[data-act="start"]').disabled = on;
    c.querySelector('[data-act="clear"]').disabled = !on;
    c.querySelector('[data-act="fail"]').disabled = !on;
    c.querySelector('[data-act="recognized"]').disabled = !on;
    renderTimer(key);
    const s = gameStats(key);
    c.querySelector(".stats").innerHTML = s.n
        ? `시도 <b>${s.n}</b>회 · 인식률 <b>${Math.round(s.recognized / s.n * 100)}%</b> (${s.recognized}/${s.n}) · 클리어 ${s.cleared}회 · 평균 클리어 시간 <b>${s.meanClear === null ? "—" : fmt(s.meanClear)}</b>`
        : "아직 기록 없음";
    c.querySelector(".attempts").innerHTML = s.list.map((a, i) =>
        `${i + 1}. ${a.outcome === "clear" ? "클리어" : "실패"} · ${fmt(a.ms)} · ${a.recognized ? "인식함" : "인식 못함"}`).join("<br>");
}

/* ---------- CSV export ---------- */
function csv(rows) {
    const cell = v => { const s = String(v ?? ""); return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    return rows.map(r => r.map(cell).join(",")).join("\r\n");
}
function exportCsv() {
    const rows = [["section", "participant", "session", "item", "choice_or_answer", "detail", "trial", "question", "icons_shown", "kinds_actual", "correct", "error", "ms", "symbols", "time", "engine"]];
    for (const s of D.scenes) {
        const v = app.versions.find(x => x.key === result.display[s.key]);
        rows.push(["display_preference", who(), "", s.title, v ? v.letter : "", v ? v.text : "", "", "", "", "", "", "", "", "", result.notes[s.key] || "", D.commit]);
    }
    for (const t of result.trials)
        rows.push(["icon_kinds", t.participant, t.session, VARIANT[t.variant]?.title || t.variant, t.answer, `frame order ${t.order}`, t.trial, t.question, t.icons, t.kinds, t.correct ? 1 : 0, t.error, t.ms, t.symbols, t.time, D.commit]);
    for (const m of D.minigames) {
        const s = gameStats(m.key);
        rows.push(["minigame_summary", who(), "", m.title, s.n ? (s.recognized / s.n).toFixed(3) : "", `attempts ${s.n}, cleared ${s.cleared}, recognition rate in choice column`, "", "", "", "", "", "", s.meanClear === null ? "" : Math.round(s.meanClear), "", "", D.commit]);
        rows.push(["minigame_likert", who(), "", `${m.title} 미니게임은 만족스러웠다.`, result.likert[m.key] ?? "", "1-5", "", "", "", "", "", "", "", "", "", D.commit]);
    }
    for (const a of result.attempts) {
        const m = D.minigames.find(x => x.key === a.minigame);
        rows.push(["minigame_attempt", a.participant, "", m ? m.title : a.minigame, a.outcome, a.recognized ? "recognized" : "not recognized", "", "", "", "", a.outcome === "clear" ? 1 : 0, "", a.ms, "", a.time, D.commit]);
    }
    const blob = new Blob(["﻿" + csv(rows)], {type: "text/csv;charset=utf-8"});
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `usertest2_${who() || "participant"}_${new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-")}.csv`;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function resetAll() {
    if (!confirm("이 브라우저에 저장된 유저테스트 2차 응답과 기록을 모두 지웁니다. CSV로 저장했는지 확인하세요.")) return;
    if (run) finish("");
    for (const k of Object.keys(running)) delete running[k];
    Object.assign(result, {display: {}, notes: {}, trials: [], attempts: [], likert: {}, participant: ""});
    $("participant").value = "";
    persist(); buildDisplay(); buildGames(); renderResults();
}

$("participant").value = result.participant;
$("participant").addEventListener("input", e => {
    result.participant = e.target.value; persist(); renderResults();
    D.minigames.forEach(m => renderGame(m.key));
});
$("test-start").addEventListener("click", startTest);
$("test-stop").addEventListener("click", () => finish("테스트를 중단했습니다."));
$("export-csv").addEventListener("click", exportCsv);
$("reset-results").addEventListener("click", resetAll);
buildDisplay();
buildGames();
renderResults();
renderTestStatus();
})();
