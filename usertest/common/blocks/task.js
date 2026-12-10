/* Task block: "find X" on a version, timed. The experimenter starts a task for a version; the pad
 * shows that version (← → still turn its pages), the prompt is spoken and the timer runs. A press on
 * an object that matches the target is a success; a press elsewhere says "아닙니다" and counts as a
 * wrong press. The experimenter can end it as a failure (실패·포기).
 * Config: {type: "task", items: [{key, prompt, target: {type?, id?, label?, symbol?}}]} - an object
 * matches when every given target field equals the object's.
 * Store: {attempts: [{version, item, success, ms, wrong, time, session}]}. CSV: one "task" row each. */
(() => {
"use strict";
const {esc} = window.UTBlocks.util;

function matches(target, o) {
    if (!o || !target) return false;
    const keys = Object.keys(target);
    return keys.length > 0 && keys.every(k => o[k] === target[k]);
}

window.UTBlocks.define("task", {
    title: "찾기 과제",
    matches,
    render(ctx, root) {
        const items = ctx.cfg.items || [], versions = ctx.group.versions;
        root.innerHTML = `<table class="block-table"><thead><tr><th>과제</th>${versions.map(v => `<th>${esc(ctx.letter(v.id))} <small>${esc(v.name)}</small></th>`).join("")}</tr></thead><tbody>` +
            items.map(it => `<tr><th>${esc(it.prompt)}</th>${versions.map(v => `<td><button type="button" data-start="${esc(it.key)}" data-version="${esc(v.id)}">시작</button> <span data-summary="${esc(it.key)}|${esc(v.id)}"></span></td>`).join("")}</tr>`).join("") +
            `</tbody></table><div class="toolbar"><button type="button" data-fail disabled>실패·포기</button><span class="status" data-status></span></div>`;
        const $ = sel => root.querySelector(sel);
        let run = null;
        const summary = () => {
            const attempts = ctx.store().attempts || [];
            root.querySelectorAll("[data-summary]").forEach(el => {
                const [item, version] = el.dataset.summary.split("|");
                const mine = attempts.filter(a => a.item === item && a.version === version);
                const ok = mine.filter(a => a.success);
                el.textContent = mine.length ? `${ok.length}/${mine.length} 성공${ok.length ? ` · ${(ok.reduce((s, a) => s + a.ms, 0) / ok.length / 1000).toFixed(1)}초` : ""}` : "";
            });
        };
        function end(success) {
            if (!run) return;
            (ctx.store().attempts ||= []).push({version: run.version.id, item: run.item.key, success, ms: Math.round(performance.now() - run.started),
                                                wrong: run.wrong, time: new Date().toISOString(), session: run.session});
            ctx.persist();
            run = null; ctx.pad.release(); summary();
            $("[data-fail]").disabled = true; $("[data-status]").textContent = "";
            ctx.speak(success ? "찾았습니다." : "과제를 마쳤습니다.");
        }
        const hook = () => ({
            frame: run.pages[run.page],
            onClick: o => { if (matches(run.item.target, o)) end(true); else { run.wrong++; ctx.speak("아닙니다."); } },
            onKey: k => {
                if (k === "F3") ctx.speak(run.item.prompt);
                else if (k === "ARROWLEFT" || k === "ARROWRIGHT") {
                    const next = run.page + (k === "ARROWRIGHT" ? 1 : -1);
                    if (next >= 0 && next < run.pages.length) { run.page = next; ctx.pad.override(hook()); }
                }
            },
        });
        root.addEventListener("click", e => {
            const start = e.target.closest?.("[data-start]");
            if (start) {
                if (run) return ctx.speak("진행 중인 과제를 먼저 끝내세요.");
                if (!ctx.participant()) return ctx.speak("참가자 ID를 먼저 입력하세요.");
                const version = versions.find(v => v.id === start.dataset.version), item = items.find(i => i.key === start.dataset.start);
                run = {version, item, pages: version.frames.pages, page: 0, wrong: 0, started: performance.now(), session: Date.now().toString(36)};
                ctx.pad.override(hook());
                $("[data-fail]").disabled = false;
                $("[data-status]").textContent = `${ctx.letter(version.id)} · ${item.prompt}`;
                ctx.speak(item.prompt);
            } else if (e.target.closest?.("[data-fail]")) end(false);
        });
        summary();
    },
    rows(ctx, store) {
        const items = Object.fromEntries((ctx.cfg.items || []).map(i => [i.key, i]));
        return (store?.attempts || []).map(a => ({section: "task", session: a.session, item: items[a.item]?.prompt || a.item,
            choice_or_answer: a.success ? "success" : "fail", detail: `wrong presses ${a.wrong}`, correct: a.success ? 1 : 0,
            ms: a.ms, time: a.time, version: a.version}));
    },
});
})();
