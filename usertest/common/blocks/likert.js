/* Likert block: each config item (1-5, "전혀 아니다" .. "매우 그렇다") for every version of the group.
 * Config: {type: "likert", items: [{key, text}]}. Store: {ratings: {versionId: {itemKey: 1..5}}}.
 * CSV: one "likert" row per answer, item = the version's letter and name, question = the item text. */
(() => {
"use strict";
const {esc, AGREE} = window.UTBlocks.util;

window.UTBlocks.define("likert", {
    title: "리커트",
    render(ctx, root) {
        const store = ctx.store();
        store.ratings ||= {};
        const versions = ctx.group.versions;
        root.innerHTML = `<table class="block-table"><thead><tr><th>문항</th>${versions.map(v =>
            `<th><button type="button" data-show="${esc(v.id)}">${esc(ctx.letter(v.id))} 띄우기</button><small>${esc(v.name)}</small></th>`).join("")}</tr></thead><tbody>` +
            (ctx.cfg.items || []).map(q => `<tr><th>${esc(q.text)}</th>${versions.map(v => `<td><div class="scale" role="radiogroup" aria-label="${esc(ctx.letter(v.id))} ${esc(q.text)}">${
                AGREE.map((text, i) => `<label title="${text}"><input type="radio" name="lk_${esc(ctx.group.key)}_${esc(v.id)}_${esc(q.key)}" value="${i + 1}" data-version="${esc(v.id)}" data-item="${esc(q.key)}"${store.ratings[v.id]?.[q.key] === i + 1 ? " checked" : ""}><span>${i + 1}</span></label>`).join("")}</div></td>`).join("")}</tr>`).join("") +
            "</tbody></table>";
        root.addEventListener("change", e => {
            const input = e.target;
            if (!input.dataset?.item) return;
            const ratings = ctx.store().ratings ||= {};
            (ratings[input.dataset.version] ||= {})[input.dataset.item] = Number(input.value);
            ctx.persist();
        });
        root.addEventListener("click", e => { const id = e.target.closest?.("[data-show]")?.dataset.show; if (id) ctx.showVersion(id); });
    },
    rows(ctx, store) {
        const rows = [];
        for (const v of ctx.group.versions) for (const q of ctx.cfg.items || []) {
            const answer = store?.ratings?.[v.id]?.[q.key];
            if (answer == null) continue;
            rows.push({section: "likert", item: `${ctx.letter(v.id)} ${v.name}`, question: q.text, choice_or_answer: answer,
                       detail: "1-5", version: v.id});
        }
        return rows;
    },
});
})();
