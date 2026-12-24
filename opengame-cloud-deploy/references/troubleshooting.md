# 错误复盘、预防检查与未验证项

## A. 错误 → 原因 → 修正 → 下次预防检查

| # | 现象/错误 | 原因 | 本次修正 | 下次预防检查 |
|---|---|---|---|---|
| 1 | `kex_exchange_identification: Connection closed` | 本机代理 TUN 拦截 SSH | `ssh -b $(ipconfig getifaddr en0) ...` 绑定物理网卡 | 首次连接失败先换 `-b <物理网卡IP>`；在脚本里显式支持 `SSH_BIND_IP` |
| 2 | macOS `base64: invalid option -- w` | BSD base64 无 `-w0` | 用 `python3` 做 base64 编解码 | 跨平台脚本统一用 Python 编解码，不依赖 GNU coreutils |
| 3 | 服务器 `unzip: command not found` | 精简容器未装 unzip | `python3 -c "import zipfile; zipfile.ZipFile(...).extractall(...)"` | 部署前检查工具；优先 Python 标准库 |
| 4 | OpenGame 启动报 Node 版本不足 | 服务器 Node 22.14 < 要求 22.18 | 升级到 22.21 并验证 `node -v` | 安装前读 `package.json engines` 并显式校验 |
| 5 | `npm run build:studio` OOM / exit 137 | 4GB cgroup 默认 2GB 堆 | `NODE_OPTIONS=--max-old-space-size=3584` | 构建前查 `memory.max`；≤4GB 必设堆上限 |
| 6 | 模型返回空流/超时/500 | 第三方网关部分模型不可用；`/v1/responses` 对 grok 报 500 | 逐个实测，主模型换 `grok-4.7`；Codex 固定 0.94 + chat | 配置 CLI 前先跑模型矩阵测试（chat/tools/stream/messages/responses） |
| 7 | Codex 0.180 报 chat wire API 不支持 | 新版 Codex 移除了 `wire_api="chat"`，而端点无 Responses | 安装 `@openai/codex@0.94.0` 到 `/opt/codex094` 并软链；原版备份 | 先确认端点能力再选 Codex 版本；软链前备份原二进制 |
| 8 | Claude Code 401/404 | `ANTHROPIC_BASE_URL` 错填了 `/v1` 或协议不匹配 | 根地址 + `/v1/messages` 实测通过 | Claude 用站点根；OpenAI 用带 `/v1` 的 base_url；配置后必须 `claude -p` 实测 |
| 9 | MCP 列表 Connected 但 Agent 找不到工作区 | MCP 的 `MOTION_DATA_DIR` 与 Studio 不一致 | 统一为 `/root/.opengame/workspace` | 配置后跑 `tools/list` + `opendesign_discover` 双重验证 |
| 10 | `opendesign_project_write` create 参数报错 | create 不接受 description/controls | 拆成 create（title/prompt）+ update_meta（description/controls） | 调用前先读工具 schema；不确定字段先做最小调用 |
| 11 | `opendesign_file_write` 报 `Only game text source may be written` | files 里包含 `game.json` 或传了 `entry` | 只写 `index.html`、`logic.js` | 不通过 file_write 写元数据；game.json 交给服务端 |
| 12 | 后续 MCP 调用找不到项目 | create 返回的是服务端 UUID，不是自定义 slug | 全部后续调用改用返回的 UUID | 从 create 响应中提取 `projectId` 并持久化到变量 |
| 13 | playtest 报 “Could not verify active Chromium PID and network namespaces and Seccomp-BPF sandboxing” | root 启动 Chromium 需 `--no-sandbox`，而 OpenGame 强制校验沙箱激活；容器禁止 userns，Playwright Chromium 无 `chrome-sandbox`，SUID helper 也不可用 | 安装 Chrome for Testing；给 OpenGame 打 `OPENGAME_ALLOW_NO_SANDBOX=1` 门控补丁：`browser.ts` 提前 return，`gateway/game-browser.ts` 在 Linux 参数追加 `--no-sandbox`；`APP_BROWSER_PATH` 指向 Chrome | 部署前先跑 `unshare -Ur echo ok`；能非 root+userns 就不用补丁；必须补丁时记录改动并在升级 OpenGame 后重打 |
| 14 | 自动 `capture_cover` 只有棋盘+白底，无 HUD | 封面抓取为 game-only 模式，透明画布落在白底上 | 用最新 playtest 首屏截图覆盖 `assets/cover.png`，`update_meta` 刷新缓存 | 每次 capture 后下载图片人工检查；不信任成功状态 |
| 15 | playtest 断言 `playerCount` 期望 1 实际 0 | 未提供真实输入，游戏状态未变化 | 在 scripts 里加入 `action` 落子 + `wait`，检查 `stateChanged:true` | playtest 必须带真实输入脚本，并检查 visualVerification/console errors |
| 16 | simulate 挂机路线不失败 / 标准路线不胜 | 未实现 tick 超时或路线走法未针对同一 AI 验证 | `meta.serverTick=true` + `applyAction` 处理 tick；本地 Node 搜索出 5 步必胜路线 | 上传前本地跑 `runSelfTests` + reference + idle 三条验证 |
| 17 | `opendesign_asset_write acquire_catalog` 报 `CONVERSATION_NOT_FOUND` | 该动作依赖 Studio 会话上下文 | 改用 `opendesign_catalog` 搜索拿到 `sourceUrl`，下载后放 `assets/` 或 `import` | 纯 CLI 场景先测 catalog 搜索；acquire 失败走手动下载导入 |
| 18 | `audio` / `textures` 目录搜索 0 条 | 当前免费目录未收录音频/贴图 | 音效走 WebAudio 合成 / Kenney CC0 包；贴图程序化绘制 | 设计前先探测目录容量；为空时直接走程序化方案 |
| 19 | Studio 内 Codex 模型列表为空 | Codex 0.94 app-server 协议与新版发现逻辑不匹配 | Studio 内选 Claude Code；独立 `codex` CLI 正常 | 明确区分“Studio 集成”与“独立 CLI”；交付说明写清 |
| 20 | API Key 在对话中明文出现 | 用户直接贴出 Key | 仅写入 CLI 配置；建议轮换 | Skill/文档/日志一律脱敏，不保存 Key |

## B. Chromium 沙箱补丁参考（仅在无法启用 userns 时）

1. 确认 `unshare -Ur echo ok` 失败（容器 seccomp 禁止 userns）。
2. 下载 Chrome for Testing（`chrome-linux64.zip`），解压到 `/opt/chrome`，确保 `chrome`、`chrome_crashpad_handler`、`chrome-sandbox` 可执行。
3. 修改 `/opt/opengame/browser.ts`：
   ```ts
   export async function requireLinuxChromiumSandbox(browser: Browser): Promise<void> {
     if (process.env.OPENGAME_ALLOW_NO_SANDBOX === '1') return;
     ...
   }
   ```
4. 修改 `/opt/opengame/gateway/game-browser.ts`：Linux baseArgs 末尾按环境变量追加 `'--no-sandbox'`。
5. 启动脚本设置：
   ```bash
   export APP_BROWSER_PATH=/opt/chrome/chrome-linux64/chrome
   export OPENGAME_ALLOW_NO_SANDBOX=1
   ```
6. 重启后重跑 playtest。升级 OpenGame 后需检查补丁是否仍在。

## C. 未验证 / 待确认（不要当作已验证结论）

- Studio UI 内 Super Agent 一句话端到端生成（浏览器工具当时不可用，仅验证了后端、Agent 发现与 MCP 驱动流程）。
- `docker-compose.cloud.yml`、`local-bridge`（`om_brg_*`）、公网 TLS 反代 + Basic Auth 未实测。
- `opendesign_asset_write acquire_catalog` 的替代路径（搜索 → 下载 → import）未做完整端到端验证。
- `audio` / `textures` 免费目录为空；外部 CC0 音频导入未端到端验证。
- Studio 内 Codex 集成（模型发现为空）未修复；独立 codex CLI 已验证。
- Codex Image（ChatGPT 登录 + `image_generation`）、trailer/视频生成未测试。
- 本地补丁修改了 OpenGame 源码，属于环境适配，不是上游官方开关；升级可能覆盖。
