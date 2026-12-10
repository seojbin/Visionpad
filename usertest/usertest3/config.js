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
 *             {type: "task", items: [{key, prompt, target: {type?, id?, label?}}]}
 *
 * The groups below are user test 2's display and icon frame tests rebuilt as library versions
 * (tools/usertest2_versions.py), so the page can be tried without new versions.
 */
window.UT3_CONFIG = {
    title: "유저테스트 3차",
    store: "tactile-usertest3-v1",
    groups: [
        {
            key: "display-village", title: "마을 디스플레이",
            versions: ["bottom-engraved", "bottom-outline", "top-engraved", "top-outline"],
            blocks: [
                {type: "task", items: [{key: "shop", prompt: "상점을 찾아 누르세요.", target: {label: "Shop"}}]},
                {type: "likert", items: [
                    {key: "find", text: "원하는 장소를 찾기 쉬웠다."},
                    {key: "satisfaction", text: "이 화면은 전반적으로 만족스러웠다."},
                ]},
                {type: "preference", question: "가장 마음에 드는 마을 화면은?"},
            ],
        },
        {
            key: "display-home", title: "집 디스플레이",
            versions: ["bottom-engraved", "bottom-outline", "top-engraved", "top-outline"],
            blocks: [
                {type: "task", items: [{key: "bed", prompt: "침대를 찾아 누르세요.", target: {label: "Bed"}}]},
                {type: "likert", items: [
                    {key: "furniture", text: "가구의 모양을 알아보기 쉬웠다."},
                    {key: "satisfaction", text: "이 화면은 전반적으로 만족스러웠다."},
                ]},
                {type: "preference", question: "가장 마음에 드는 집 화면은?"},
            ],
        },
        {
            key: "icons", title: "아이콘 프레임",
            versions: ["narrow", "big", "frameless"],
            blocks: [
                {type: "kinds", questions: 3, icons: [4, 8], kinds: [2, 4], order: "random", feedback: false},
                {type: "preference", question: "가장 구분하기 쉬운 프레임은?"},
            ],
        },
    ],
};
