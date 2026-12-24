# OpenGame 游戏工程契约与 MCP 参数要点

## 1. 工程最小结构

```text
games/<projectId>/
├── index.html        # 游戏本体（Canvas/DOM/WebAudio，单文件可跑）
├── logic.js          # 确定性规则 + AI + 仿真路线 + 自测（ESM）
├── game.json         # 由服务端管理；不要通过 opendesign_file_write 写
├── assets/           # 图片/音频/cover.png 等
└── design/           # 可选：plan.md、assets.csv（validate 会提示但非阻塞）
```

`opendesign_file_write` 只允许写“游戏文本源码”（`index.html`、`logic.js`、css/js 等），写入 `game.json` 会报 `Only game text source may be written`；也不要传 `entry` 参数。

## 2. MCP 工具（Kernel v2，共 15 个）

- 发现：`opendesign_discover`、`opendesign_catalog`
- 读写：`opendesign_project_read/write`、`opendesign_file_read/write`、`opendesign_asset_read/write`
- 执行：`opendesign_verify`、`opendesign_studio_action`、`opendesign_capability_run`
- 任务：`opendesign_job_read/write`
- 发布/展示：`opendesign_publish`、`opendesign_present`

关键参数坑：

| 工具 | 正确用法 | 常见错误 |
|---|---|---|
| `opendesign_project_write` create | `{action:"create", studio:"game", title, prompt, genre?, style?, setting?, orientation?, multiplayer?}` | 传 `description` / `controls` 会被忽略或拒绝；应改用 `update_meta` |
| create 返回值 | 服务端生成 UUID 作为 `projectId` | 继续用自定义 id 调后续工具会找不到项目 |
| `opendesign_project_write` update_meta | `{action:"update_meta", studio:"game", projectId, title, description, controls}` | 忘记传 projectId |
| `opendesign_project_write` set_status | `{action:"set_status", studio:"game", projectId, status:"ready"}` | status 只在 create 的枚举 `building/ready/failed` 中 |
| `opendesign_file_write` | `{action:"write", studio:"game", projectId, files:[{path,content}], summary}` | 包含 `game.json`、传 `entry` |
| `opendesign_verify` | `{studio:"game", projectId, verifier:"validate"|"simulate"|"playtest", ...}` | 把 projectId 写成 slug |
| `opendesign_studio_action` | `{studio:"game", projectId, action:"capture_cover", params?:{delayMs,waitForReadyMs}}` | 不检查生成图效果 |

`opendesign_discover {"target":"workspace"}` 返回工作区与 `game/design/motion` 三个 Studio，可作为 MCP 连通性探针。

## 3. logic.js 契约（仿真与浏览器共用）

必须导出（ESM）：

```js
export const meta = { minPlayers: 1, maxPlayers: 1, serverTick: true };
export function setup(ctx, players) { /* 初始 state */ }
export function validateAction(state, player, action) { /* 返回 boolean */ }
export function applyAction(state, player, action, ctx) { /* 返回新 state；不能修改入参 */ }
export function isGameOver(state) { /* { over: boolean, winners: string[] } */ }
export function viewFor(state) { /* 给客户端的视图，<1MiB */ }
export function summarize(state) { /* 给仿真的摘要，<32KiB */ }
export function referenceRoute() { /* [{fromTick, toTick, action}]，标准路线必胜 */ }
export function runSelfTests() { /* { testName: { pass, detail } } */ }
```

要点：
- `meta.serverTick: true` 时，运行时每 tick 调 `applyAction(state, null, {type:'tick'}, ctx)`；在 `applyAction` 里处理 `tick` 分支实现回合计时/挂机判负。
- `simulate` 需要“标准路线赢 + 挂机路线输”：挂机判负时间必须 < `maxTicks`（本次设 1800 tick，`maxTicks=2500`）。
- `referenceRoute` 的走法必须先用本地 Node 搜索脚本针对同一 AI 验证，再固化到 `logic.js`。
- 沙箱限制：禁止 `Math.random()`、`Date.now()` 等不确定性；随机用 `ctx.random`。
- 状态对象尽量纯 JSON（避免 TypedArray 直接序列化），每步返回新对象（immutable）。
- 自测至少覆盖：胜负检测、四子不胜、AI 应手、非法落子、超时判负。

## 4. index.html 与 `window.__omGame`

浏览器侧必须暴露：

```js
window.__omGame = {
  getState() { /* 含 phase/result/board/turn/moves/score/aiThinking 等 */ },
  getStats() { /* score/moves/result/remainingMs 等 */ },
  sendAction(action) { /* 支持 place/restart/undo/hint/setDifficulty 等 */ },
  runSelfTests() { /* 合并 logic.runSelfTests() + UI 检查 */ }
};
```

页面要求：
- 无控制台错误、无失败请求；所有素材离线可用，不引外链。
- 移动端与桌面自适应；`pointerdown` 兼容鼠标/触摸；不要依赖悬停才能操作。
- 音效优先 WebAudio 合成；首次交互后再创建/恢复 `AudioContext`。
- 若使用 `OpenDesignGameSDK`，用 `try/catch` 包裹，独立运行时回退 `localStorage`。

## 5. 验证命令与判定

- `validate`：`{studio:"game", projectId, verifier:"validate", requireSelfTests:true}` → 看 `passed:true`、`hasLogicModule:true`；可选 `design/` 文档缺失只是 warning。
- `simulate`：`{studio:"game", projectId, verifier:"simulate", scripts:"reference", maxTicks:2500}` 与 `scripts:"idle"` → 分别应获胜/失败。
- `playtest`：必须带真实输入脚本，否则 `playerCount` 等断言可能为 0：

```json
{
  "studio": "game",
  "projectId": "<UUID>",
  "verifier": "playtest",
  "durationMs": 8000,
  "requireSelfTests": true,
  "scripts": [
    {"type": "action", "action": {"type": "place", "row": 7, "col": 7}},
    {"type": "wait", "ms": 900}
  ]
}
```

判定：`visualVerification: "verified"`、`failedRequests: []`、无 console errors、`explicitInputsRun: true`、`stateChanged: true`、自测全 pass。`playtest` 结果没有单一 `passed` 布尔值时按这些字段综合判断。

## 6. 封面

- `capture_cover` 在纯 Canvas 游戏上可能只截到透明棋盘 + 白底（无 HUD），效果差。
- 处理：从 `.diagnostics/playtests/<projectId>/` 找最新 `*initial*.png`（完整 UI 试玩首屏），覆盖 `games/<projectId>/assets/cover.png`，再调用 `update_meta` 刷新时间戳/缓存。
- 每次生成后必须下载图片人工检查，不能只看工具返回成功。

## 7. game.json 参考字段

服务端通常已自动生成/管理；如需了解字段：`id/title/description/genre/style/setting/multiplayer/maxPlayers/status/cover/entry/controls/orientation/tags/runtimeKits/i18n/remix`。`i18n` 可含 `zh-CN` 与 `en` 的 title/description/controls；`remix.params` 为 `[key, min, max, default]` 数组。
