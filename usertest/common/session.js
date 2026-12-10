/* Session logic shared by the version-library test pages (usertest3 and later); no DOM.
 *
 * UTSession.groups(config, library) resolves each configured group to its versions (config order;
 * "candidates" or no list = every candidate of that group in the library, oldest first) and gives
 * each version a stable letter by its place in that list.
 * UTSession.defaultPicks(groups) is what a new participant is shown: every candidate.
 * UTSession.csvRows(groups, participants, options) builds the CSV: usertest2's columns, then group,
 * version, kind and commit on every row.
 */
(() => {
"use strict";
// User test 2's columns (usertest2/evaluation.js), then the version library's own.
const COLUMNS = ["section", "participant", "session", "item", "choice_or_answer", "detail", "trial", "question", "icons_shown",
    "kinds_actual", "correct", "error", "ms", "symbols", "time", "engine", "notes", "recognized", "attempts", "cleared",
    "group", "version", "kind", "commit"];
const letterOf = i => i < 26 ? String.fromCharCode(65 + i) : `V${i + 1}`;

function groups(config, library) {
    const problems = [];
    const resolved = (config.groups || []).map(g => {
        const own = library.filter(v => v.group === g.key);
        let versions;
        if (!g.versions || g.versions === "candidates") versions = own.filter(v => v.status === "candidate");
        else versions = g.versions.map(id => {
            const v = own.find(x => x.id === id);
            if (!v) problems.push(`${g.key}/${id}: not in the version library`);
            return v;
        }).filter(Boolean);
        const letters = Object.fromEntries(versions.map((v, i) => [v.id, letterOf(i)]));
        return {key: g.key, title: g.title || g.key, versions, letters, blocks: g.blocks || [], config: g};
    });
    return {groups: resolved, problems};
}

function defaultPicks(resolved) {
    return Object.fromEntries(resolved.map(g => [g.key, g.versions.filter(v => v.status === "candidate").map(v => v.id)]));
}

function blockKey(group, index, block) { return `${group.key}|${index}|${block.type}`; }

function context(group, block, picks) {
    const chosen = picks?.[group.key];
    const versions = chosen ? group.versions.filter(v => chosen.includes(v.id)) : group.versions;
    return {group: {key: group.key, title: group.title, versions}, cfg: block,
            letter: id => group.letters[id] || "?", name: id => group.versions.find(v => v.id === id)?.name || id};
}

function csvRows(resolved, participants, {blocks = window.UTBlocks, include = () => true} = {}) {
    const rows = [COLUMNS.slice()];
    for (const [participant, data] of Object.entries(participants || {})) {
        for (const group of resolved) {
            if (!include(group.key)) continue;
            const byId = Object.fromEntries(group.versions.map(v => [v.id, v]));
            group.blocks.forEach((block, index) => {
                const def = blocks.get(block.type);
                const store = data.blocks?.[blockKey(group, index, block)];
                if (!def || !store) return;
                // Answers are exported for every version of the group, picked in this session or not.
                const ctx = context(group, block, null);
                for (const row of def.rows(ctx, store)) {
                    const v = byId[row.version];
                    const full = {...row, participant, group: group.key, version: row.version || "",
                                  kind: v ? v.kind : "", commit: v ? v.commit : group.versions.map(x => `${x.id}:${x.commit}`).join(";")};
                    full.engine = full.commit;
                    rows.push(COLUMNS.map(c => full[c] ?? ""));
                }
            });
        }
    }
    return rows;
}

window.UTSession = {COLUMNS, groups, defaultPicks, blockKey, context, csvRows, letterOf};
})();
