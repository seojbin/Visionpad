/* Preference block: the favourite version of the group (or "차이 없음") and an optional reason.
 * Config: {type: "preference", question?, allowTie?}. Store: {choice: versionId | "tie", reason}.
 * CSV: one "preference" row: choice = the letter, detail = the version's name, notes = the reason. */
(() => {
"use strict";
const {esc} = window.UTBlocks.util;

window.UTBlocks.define("preference", {
    title: "선호",
    render(ctx, root) {
        const store = ctx.store(), versions = ctx.group.versions;
        const question = ctx.cfg.question || `가장 마음에 드는 ${ctx.group.title} 안은?`;
        const name = `pref_${ctx.group.key}`;
        const options = versions.map(v => [v.id, ctx.letter(v.id), v.name]);
        if (ctx.cfg.allowTie) options.push(["tie", "=", "차이 없음"]);
        root.innerHTML = `<div class="toolbar">${versions.map(v => `<button type="button" data-show="${esc(v.id)}">${esc(ctx.letter(v.id))} 띄우기</button>`).join("")}</div>` +
            `<div class="question">${esc(question)}</div><div class="choices" role="radiogroup" aria-label="${esc(question)}">` +
            options.map(([id, letter, text]) => `<label><input type="radio" name="${esc(name)}" value="${esc(id)}"${store.choice === id ? " checked" : ""}><span>${esc(letter)}</span><small>${esc(text)}</small></label>`).join("") +
            `</div><input class="memo" data-reason placeholder="이유 (선택)" value="${esc(store.reason || "")}">`;
        root.addEventListener("change", e => { if (e.target.name === name) { ctx.store().choice = e.target.value; ctx.persist(); } });
        root.addEventListener("input", e => { if (e.target.dataset?.reason !== undefined) { ctx.store().reason = e.target.value; ctx.persist(); } });
        root.addEventListener("click", e => { const id = e.target.closest?.("[data-show]")?.dataset.show; if (id) ctx.showVersion(id); });
    },
    rows(ctx, store) {
        if (!store?.choice && !store?.reason) return [];
        const v = ctx.group.versions.find(x => x.id === store.choice);
        return [{section: "preference", item: ctx.group.title, choice_or_answer: v ? ctx.letter(v.id) : (store.choice === "tie" ? "=" : ""),
                 detail: v ? v.name : (store.choice === "tie" ? "차이 없음" : ""), notes: store.reason || "", version: v ? v.id : ""}];
    },
});
})();
