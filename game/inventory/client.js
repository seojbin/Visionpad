/* Inventory: what the game page shows for this feature. */
DotdewPages.register({
    tasks: {inventory: "Select a dish to use its effect"},
    taskUpdate(state, task) {
        if (state.page === "inventory") task = `Inventory · ${state.inventory.tab_label} tab ${state.inventory.tab_page}/${state.inventory.tab_pages} · Owned items only`;
        return task;
    },
});
