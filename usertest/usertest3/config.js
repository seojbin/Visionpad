/* User test 3 session: which version groups are shown, in what order, and which evaluation blocks
 * apply to each. Adding a test is editing this file, not code.
 *
 * groups[]: {key (the library group), title, versions, blocks}
 *   versions  ids in the order shown (letters A, B, ... follow this order), or "candidates" (default):
 *             every candidate version of the group, oldest first. The experimenter can untick
 *             versions per participant at the start of the session.
 *   blocks    any of (usertest/common/blocks/):
 *             {type: "likert", items: [{key, text}]}
 *             {type: "preference", question?, allowTie?}
 *             {type: "kinds", questions, icons: [min, max], kinds: [min, max], order: "random"|"fixed", feedback}
 *             {type: "task", items: [{key, prompt, page?, target: {type?, id?, label?}}]}
 *               (page: the frame page the task starts on; the target counts only there)
 *
 * The first group is the connected-roads map test (current: main; connected-roads:
 * ut3/map/connected-roads), six location pages in the order of the F1 map. The second compares the
 * inventory frame styles (PR #13) on main with the 2x4 grid and big symbols, set by
 * build.py --setting interaction.inventory.frame_style=<style>; double_side is left out because the game
 * refuses it with big symbols in the 2x4 grid. Its tasks start on the page that holds the target. The
 * third is the inventory grid A/B test (grid-2x4: main; grid-2x3: ut3/inventory/grid-2x3).
 */
window.UT3_CONFIG = {
    title: "유저테스트 3차",
    store: "tactile-usertest3-v1",
    groups: [
        {
            key: "map", title: "장면 간 길 연결",
            versions: ["current", "connected-roads"],
            blocks: [
                {type: "task", items: [
                    {key: "to_village", prompt: "집에서 마을로 가는 길을 찾아 누르세요.", page: "home", target: {label: "Village"}},
                    {key: "to_mine", prompt: "마을에서 광산으로 가는 길을 찾아 누르세요.", page: "village", target: {label: "Mine"}},
                ]},
                {type: "likert", items: [
                    {key: "exits", text: "다른 장소로 나가는 출구를 찾기 쉬웠다."},
                    {key: "connection", text: "장소들이 서로 어떻게 이어져 있는지 이해하기 쉬웠다."},
                    {key: "clutter", text: "화면이 복잡하지 않았다."},
                    {key: "satisfaction", text: "이 화면은 전반적으로 만족스러웠다."},
                ]},
                {type: "preference", question: "어느 쪽이 장소 사이를 이동하기 쉬웠나요?", allowTie: true},
            ],
        },
        {
            key: "frames", title: "인벤토리 프레임 종류",
            versions: ["single", "double-side-out", "none", "lattice", "cross", "cross-mid"],
            blocks: [
                {type: "task", items: [
                    {key: "find_fish", prompt: "연어를 찾아 누르세요.", page: "inventory, every item owned: Fish and minerals page 1", target: {label: "Salmon"}},
                    {key: "find_tool", prompt: "곡괭이를 찾아 누르세요.", page: "inventory, every item owned: Tools page 2", target: {label: "Pickaxe"}},
                ]},
                {type: "likert", items: [
                    {key: "boundary", text: "아이템끼리 경계를 구분하기 쉬웠다."},
                    {key: "symbol", text: "아이템의 모양을 알아보기 쉬웠다."},
                    {key: "clutter", text: "화면이 복잡하지 않았다."},
                    {key: "satisfaction", text: "이 화면은 전반적으로 만족스러웠다."},
                ]},
                {type: "preference", question: "가장 구분하기 쉬운 프레임은?", allowTie: true},
            ],
        },
        {
            key: "inventory", title: "인벤토리 배치",
            versions: ["grid-2x4", "grid-2x3"],
            blocks: [
                {type: "task", items: [
                    {key: "find_fish", prompt: "연어를 찾아 누르세요.", target: {label: "Salmon"}},
                    {key: "find_tool", prompt: "곡괭이를 찾아 누르세요.", target: {label: "Pickaxe"}},
                ]},
                {type: "likert", items: [
                    {key: "boundary", text: "아이템끼리 경계를 구분하기 쉬웠다."},
                    {key: "layout", text: "아이템의 행과 열 배치를 파악하기 쉬웠다."},
                    {key: "paging", text: "탭과 페이지를 넘기며 찾기 쉬웠다."},
                    {key: "satisfaction", text: "이 화면은 전반적으로 만족스러웠다."},
                ]},
                {type: "preference", question: "가장 마음에 드는 인벤토리 배치는?", allowTie: true},
            ],
        },
    ],
};
