/* Shared only by the standalone user-test pages. Unchecking never deletes answers. */
window.TestExport = {
    selected(result, key) { return result.exportOptions?.[key] !== false; },
    checkbox(result, key) {
        return `<label class="export-option"><input type="checkbox" data-export="${key}"${this.selected(result, key) ? " checked" : ""}> CSV 포함</label>`;
    },
    bind(result, persist) {
        document.querySelectorAll("[data-export]").forEach(input => {
            input.checked = this.selected(result, input.dataset.export);
        });
        document.getElementById("evaluation").addEventListener("change", e => {
            if (!e.target.matches("[data-export]")) return;
            result.exportOptions ||= {};
            result.exportOptions[e.target.dataset.export] = e.target.checked;
            persist();
        });
    },
    csv(rows) {
        const cell = value => {
            const text = String(value ?? "");
            return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
        };
        return rows.map(row => row.map(cell).join(",")).join("\r\n");
    },
};
