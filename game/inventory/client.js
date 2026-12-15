/* Inventory: what the game page shows for this feature. */
DotdewPages.register({
    tasks: {inventory: "Select a dish to use its effect"},
    taskUpdate(state, task) {
        if (state.page === "inventory") {
            const inv = state.inventory;
            const more = inv.tab_page < inv.tab_pages ? "More pages in this tab →" : "Last page in this tab";
            task = `Inventory · ${inv.tab_label} tab ${inv.tab_page}/${inv.tab_pages} · ${more} · Check mark: usable item`;
        }
        return task;
    },
});
