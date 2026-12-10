/* Kinds block: "how many kinds of icon are there?", as in user tests 1 and 2, over the group's icon
 * set versions (kind "iconset"; each version's frames.json has the symbol cells and the slot boxes).
 * Each question places `count` icons of `kinds` different symbols (each at least once) in the slots
 * from the top left; the same questions are asked with every version, each version in its own random
 * order; the version order is random or as configured. On the pad: ← → choose the number, F4 answers,
 * digits 1-9 answer at once, F3 repeats the question.
 * Config: {type: "kinds", questions: 3, icons: [4, 8], kinds: [2, 4], order: "random"|"fixed", feedback: false}
 * Versions must list the same symbols in the same order (item i is the same meaning in every version).
 * Store: {trials: [...]}. CSV: one "icon_kinds" row per answer, columns as in user test 2. */
(() => {
"use strict";
const {esc, shuffle, randInt} = window.UTBlocks.util;

function makeQuestion(meanings, [minIcons, maxIcons], [minKinds, maxKinds], slots, random = Math.random) {
    maxIcons = Math.min(maxIcons, slots);
    const count = randInt(Math.max(minIcons, minKinds), maxIcons, random);
    const kinds = randInt(minKinds, Math.min(maxKinds, count, meanings), random);
    const chosen = shuffle([...Array(meanings).keys()], random).slice(0, kinds);
    const items = shuffle([...chosen, ...Array.from({length: count - kinds}, () => chosen[randInt(0, kinds - 1, random)])], random);
    return {count, kinds, placed: items.map((item, slot) => ({item, slot}))};
}
function questionFrame(frames, q) {
    const rows = Array.from({length: 40}, () => Array(60).fill("0"));
    const objects = q.placed.map(({item, slot}) => {
        const o = frames.slots[slot], cell = frames.cells[item];
        const x0 = o.x - (o.width >> 1), y0 = o.y - (o.height >> 1);
        cell.forEach((r, dy) => { for (let dx = 0; dx < o.width; dx++) if (r[dx] === "1") rows[y0 + dy][x0 + dx] = "1"; });
        return {id: `cell_${slot}`, item, slot, x: o.x, y: o.y, width: o.width, height: o.height, hit_width: o.hit_width, hit_height: o.hit_height};
    });
    return {dots: rows.map(r => r.join("")), objects, page: "kinds_test"};
}
function sameSymbols(versions) {
    const names = v => (v.frames.symbols || []).map(s => s.name).join(" ");
    return versions.every(v => v.kind === "iconset") && versions.every(v => names(v) === names(versions[0]));
}

window.UTBlocks.define("kinds", {
    title: "아이콘 종류 수",
    makeQuestion, questionFrame, sameSymbols,
    render(ctx, root) {
        const versions = ctx.group.versions, cfg = ctx.cfg;
        if (!versions.length || !sameSymbols(versions)) {
            root.innerHTML = `<p class="warn">이 묶음의 안은 모두 같은 기호 목록을 가진 iconset 이어야 합니다.</p>`;
            return;
        }
        root.innerHTML = `<div class="toolbar"><button type="button" data-start>테스트 시작</button><button type="button" data-stop disabled>중단</button>` +
            `<span class="hint">안 ${versions.length}개 × ${cfg.questions || 3}문항, 아이콘 ${(cfg.icons || [4, 8]).join("–")}개, ${(cfg.kinds || [2, 4]).join("–")}종류</span></div>` +
            `<p class="status" data-status></p><div class="answers" data-answers></div><table class="results"><thead><tr><th>안</th><th>정답</th><th>평균 오차</th><th>평균 시간</th></tr></thead><tbody data-results></tbody></table>`;
        const $ = sel => root.querySelector(sel);
        let run = null;
        const meanings = versions[0].frames.symbols;
        const version = () => versions.find(v => v.id === run.order[run.set]);
        const question = () => run.questions[run.perm[run.trial]];
        const results = () => {
            const trials = ctx.store().trials || [];      // this participant's answers
            $("[data-results]").innerHTML = versions.map(v => {
                const mine = trials.filter(t => t.version === v.id), n = mine.length;
                const avg = f => n ? (mine.reduce((s, t) => s + f(t), 0) / n) : 0;
                return `<tr><td>${esc(ctx.letter(v.id))} ${esc(v.name)}</td><td>${mine.filter(t => t.correct).length} / ${n}</td><td>${n ? avg(t => t.error).toFixed(2) : "–"}</td><td>${n ? (avg(t => t.ms) / 1000).toFixed(1) + "초" : "–"}</td></tr>`;
            }).join("");
        };
        const status = () => {
            $("[data-status]").textContent = run ? `${ctx.letter(version().id)} ${version().name} · 문항 ${run.trial + 1} / ${run.perm.length} · 안 ${run.set + 1} / ${run.order.length} · 답 ${run.answer ?? "–"}` : "";
            $("[data-answers]").innerHTML = run ? Array.from({length: run.max}, (_, i) => `<button type="button" data-answer="${i + 1}">${i + 1}</button>`).join("") : "";
        };
        const hook = () => ({
            frame: run.frame,
            timeDots: () => {
                const rows = Array.from({length: 4}, () => Array(40).fill(0));
                for (let i = 0; i < (run.answer || 0); i++) { const x = 1 + i * 3; rows[0][x] = rows[0][x + 1] = rows[1][x] = rows[1][x + 1] = 1; }
                const per = run.perm.length, total = per * run.order.length, done = run.set * per + run.trial;
                for (let i = 0; i < total; i++) { const x = Math.floor(1 + i * 38 / total); rows[3][x] = 1; if (i < done) rows[2][x] = 1; }
                return rows;
            },
            describe: o => `${Math.floor(o.slot / 4) + 1}줄 ${o.slot % 4 + 1}칸`,
            onClick: () => submit(),
            onKey: k => {
                if (k === "ARROWLEFT" || k === "ARROWRIGHT") choose((run.answer || 0) + (k === "ARROWRIGHT" ? 1 : -1));
                else if (/^[1-9]$/.test(k)) submit(Number(k));
                else if (k === "F3") prompt();
            },
        });
        const show = () => { run.frame = questionFrame(version().frames, question()); ctx.pad.override(hook()); };
        const prompt = (prefix = "") => { ctx.speak(`${prefix}${run.trial + 1}번. 아이콘 ${question().count}개가 있습니다. 몇 종류인지 세어 보세요.`); run.started = performance.now(); status(); };
        const choose = n => { run.answer = Math.max(1, Math.min(run.max, n)); ctx.speak(`${run.answer}종류`); ctx.pad.update(); status(); };
        function submit(value) {
            if (!run) return;
            if (value !== undefined) run.answer = Math.max(1, Math.min(run.max, value));
            if (!run.answer) return ctx.speak("먼저 좌우 키로 종류 수를 고르세요.");
            const q = question(), v = version(), correct = run.answer === q.kinds;
            (ctx.store().trials ||= []).push({participant: ctx.participant(), session: run.session, version: v.id, order: run.set + 1,
                trial: run.trial + 1, question: run.perm[run.trial] + 1, icons: q.count, kinds: q.kinds, answer: run.answer,
                correct, error: run.answer - q.kinds, ms: Math.round(performance.now() - run.started),
                symbols: q.placed.map(p => meanings[p.item].name).join(" "), time: new Date().toISOString()});
            ctx.persist(); results();
            const said = run.feedback ? (correct ? "정답. " : `오답. ${q.kinds}종류였습니다. `) : "기록했습니다. ";
            run.answer = null; run.trial++;
            if (run.trial >= run.perm.length) {
                run.set++; run.trial = 0; run.perm = shuffle(run.questions.map((_, i) => i));
                if (run.set >= run.order.length) return stop(`${said}테스트를 마쳤습니다.`);
                show(); return prompt(`${said}다음 안입니다. `);
            }
            show(); prompt(said);
        }
        function stop(text = "테스트를 중단했습니다.") {
            run = null; ctx.pad.release(); ctx.speak(text); status();
            $("[data-start]").disabled = false; $("[data-stop]").disabled = true;
        }
        root.addEventListener("click", e => {
            if (e.target.closest?.("[data-start]")) {
                if (run) return;
                if (!ctx.participant()) return ctx.speak("참가자 ID를 먼저 입력하세요.");
                const icons = cfg.icons || [4, 8], kinds = cfg.kinds || [2, 4], slots = versions[0].frames.slots.length;
                const questions = Array.from({length: cfg.questions || 3}, () => makeQuestion(meanings.length, icons, kinds, slots));
                const ids = versions.map(v => v.id);
                run = {order: cfg.order === "fixed" ? ids : shuffle(ids), set: 0, trial: 0, questions, perm: shuffle(questions.map((_, i) => i)),
                       answer: null, max: Math.min(icons[1], slots), feedback: !!cfg.feedback, session: Date.now().toString(36)};
                $("[data-start]").disabled = true; $("[data-stop]").disabled = false;
                show(); prompt("아이콘 종류 수 테스트를 시작합니다. 좌우 키로 종류 수를 고르고 F4로 답하세요. ");
            } else if (e.target.closest?.("[data-stop]")) stop();
            else if (e.target.dataset?.answer) submit(Number(e.target.dataset.answer));
        });
        results();
    },
    rows(ctx, store) {
        return (store?.trials || []).map(t => {
            const v = ctx.group.versions.find(x => x.id === t.version);
            return {section: "icon_kinds", session: t.session, item: v ? `${ctx.letter(v.id)} ${v.name}` : t.version,
                    choice_or_answer: t.answer, detail: `version order ${t.order}`, trial: t.trial, question: t.question,
                    icons_shown: t.icons, kinds_actual: t.kinds, correct: t.correct ? 1 : 0, error: t.error, ms: t.ms,
                    symbols: t.symbols, time: t.time, version: t.version};
        });
    },
});
})();
