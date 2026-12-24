---
name: opengame-cloud-deploy
description: Deploy self-hosted OpenGame Studio with Claude/Codex CLIs, MCP and free-asset game workflow on a cloud server. Use for remote setup, API wiring or workbench replication. Not for paid media keys.
---

# OpenGame 云服务器部署与游戏开发

在远程云服务器（Linux 容器/VPS）上自部署 OpenGame，接入本地 CLI 作为 AI 大脑，并通过 MCP 完成“创建 → 校验 → 试玩 → 封面”的游戏开发闭环。

## 1. 目标、场景、输入与完成标准

**目标**：让自部署环境达到接近 `apps.open-design.ai` 工作台的效果：Studio 可视化 + 模板/技能手册 + 本地 Agent 驱动 + 自动化 QA 闭环；默认零付费素材方案。

**适用场景 / 触发词**：
- “在服务器/云电脑上部署 OpenGame”“自部署 OpenGame 工作台”“复刻 apps.open-design.ai”
- “把 Codex CLI / Claude Code 接到 OpenGame”“配置 OpenGame MCP”
- “用 game workflow 做一个游戏并校验试玩”
- 需要把第三方 OpenAI/Anthropic 兼容 API 接入本地 CLI

**不适用**：付费媒体供应商（fal/Atlas/WaveSpeed）开通与计费、纯本地单机安装、仅询问概念不落地。

**输入**：
- 服务器 SSH 主机、端口、用户、密码或密钥（本地需能直连，必要时绕过代理 TUN）
- 模型 API：Base URL、Key、可用模型名（OpenAI Chat / Anthropic Messages 兼容性）
- 游戏需求（题材、玩法、美术/音效偏好）

**完成标准**（逐项验证，不靠口头声明）：
1. SSH 可登录；服务器环境盘点完成（OS、内存、Node、包管理器、已有 CLI）。
2. API 实测通过：`/chat/completions` 工具调用 + 流式；Claude Code 另测 `/v1/messages`；Codex 确认端点支持 `responses` 还是仅 `chat`。
3. `claude -p` 与 `codex exec` 各返回测试标记；Claude Code `claude mcp list` 显示 Connected。
4. OpenGame 源码安装完成，`/api/health` 的 `ready/editorReady/ffmpeg` 为 true，`/game` 返回 200。
5. Chromium + FFmpeg 可用，`playtest` 能启动浏览器并完成真实输入。
6. Claude Code 与 Codex 的 MCP 均已配置，`tools/list` 返回 15 个 `opendesign_*` 工具，`opendesign_discover` 能读到工作区。
7. 两份 CLI 的技能目录均含 5 个 OpenGame 技能；免费素材策略已写入 `CLAUDE.md` / `AGENTS.md`。
8. 游戏工程：`validate` 通过；`simulate` 标准路线获胜 + 挂机路线失败；`playtest` `visualVerification: verified`、无控制台错误、真实输入后 `stateChanged: true`；封面已生成且人工检查过。
9. 给出 SSH 隧道访问命令；提醒不要裸奔公网 4173。

## 2. 架构与关键决策

| 层 | 位置 | 说明 |
|---|---|---|
| Studio + 后端 + 工作区 | 云服务器 | 网页 UI、工程文件、QA 浏览器/FFmpeg、MCP `/mcp` 或 stdio |
| AI Agent（大脑） | 本地 CLI 或服务器 CLI | OpenGame 不自带模型；CLI 调第三方 API（或本地模型端点） |
| 素材生成 | 可选 BYOK 或免费方案 | 默认程序化 + CC0；付费供应商仅在明确要求且配置 Key 时使用 |

关键决策：
- **单用户首选源码安装 + SSH 隧道**（零公网暴露）；多人/浏览器随时访问再上 `docker-compose.cloud.yml` + TLS 反代 + `local-bridge` 或 `om_mcp_*`。
- **工作区目录与 Studio 一致**：`MOTION_DATA_DIR` 必须同时用于 Studio 启动和 MCP 启动，且放仓库外。
- **Claude Code 用 Anthropic 协议**：`ANTHROPIC_BASE_URL` 填站点根（不带 `/v1`）；OpenAI 兼容的 `base_url` 通常带 `/v1`。
- **Codex 版本按端点能力选**：端点支持 `/responses` 用新版；仅支持 `/chat/completions` 时固定 Codex `0.94.0` 并 `wire_api="chat"`。
- **Chromium 沙箱**：优先非 root + user namespace；容器禁止 userns 时用环境变量门控的本地补丁（`OPENGAME_ALLOW_NO_SANDBOX=1`）。
- **游戏规则与渲染分离**：`index.html`（Canvas/DOM/WebAudio）+ `logic.js`（确定性规则、AI、仿真路线、自测）+ `game.json`（由服务端管理，不通过 file_write 写）。
- **免费优先**：程序化 Canvas/SVG + WebAudio；需要现成素材用 `opendesign_catalog` 搜 CC0；不主动调用付费生成。

## 3. 标准流程

> 脚本位于本技能 `scripts/`，模板在 `assets/`，细节在 `references/`。命令中的占位符替换为实际值。

### Step 0：本地 SSH 自检
```bash
# 若本机开代理 TUN 导致 kex_exchange_identification 断开，绑定物理网卡绕过
IP=$(ipconfig getifaddr en0 2>/dev/null || ip -4 addr show scope global | awk '/inet /{print $2}' | cut -d/ -f1 | head -1)
ssh -b "$IP" -p "$PORT" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=15 "$USER@$HOST" 'echo SSH_OK'
```
记录可用的 SSH 命令形式，后续所有远程操作复用（交互密码用 expect 包装，避免明文写入文档）。

### Step 1：盘点服务器
检查 OS、CPU/内存 cgroup、磁盘、Node 版本、`unzip`/`zip`、Chrome/FFmpeg、已有 `claude`/`codex`、Docker、systemd、userns 能力（`unshare -Ur echo ok`）。

### Step 2：测试模型 API
- 用 `curl` 或 Python 请求 `/v1/chat/completions`，带 tools + stream 验证；逐个测试候选模型（延迟、空流、超时、`/v1/responses` 支持）。
- Claude Code 额外测 `POST /v1/messages`（含 tools）。
- 选可用模型作为主模型；记录不可用模型与原因。

### Step 3：配置并实测两个 CLI
- 备份原配置（带时间戳）。
- Claude Code：`~/.claude/settings.json` 写入 `ANTHROPIC_BASE_URL`（根地址）、`ANTHROPIC_AUTH_TOKEN`、模型别名；`claude -p "Reply SERVER_OK"` 验证。
- Codex：写 `~/.codex/config.toml`（`model_provider`、`base_url`、`wire_api`、`experimental_bearer_token`、`model`）；端点仅支持 chat 时安装 `@openai/codex@0.94.0` 到 `/opt/codex094` 并软链到 PATH（原版备份为 `codex-0.180.bak`）；`codex exec` 验证。
- 不把 Key 写进技能、仓库或日志。

### Step 4：安装 OpenGame 并启动 Studio
```bash
git -c filter.lfs.process= -c filter.lfs.smudge= -c filter.lfs.required=false clone --depth 1 --single-branch --branch main https://github.com/nexu-io/opengame.git /opt/opengame
cd /opt/opengame && git lfs install --local --skip-smudge
npm ci --include=optional
NODE_OPTIONS=--max-old-space-size=3584 npm run build:studio   # 4GB 容器必须加堆上限
```
安装/升级 Node 到 ≥22.18（本次用 22.21）。数据目录放在 `/root/.opengame/workspace` 或 `/home/<user>/.opengame/workspace`。
启动脚本模板见 `assets/start-opengame.sh`（包含 `MOTION_DATA_DIR`、`APP_BROWSER_PATH`、`FFMPEG_PATH`、`NODE_OPTIONS`、`OPENGAME_ALLOW_NO_SANDBOX`）。

### Step 5：浏览器与 FFmpeg
- 安装 FFmpeg。
- 先尝试非 root + userns；不可用时使用 Chrome for Testing（含 `chrome-sandbox`），并在 OpenGame 源码加环境变量门控补丁（见 `references/troubleshooting.md` 的“Chromium 沙箱”）。
- 健康检查：`curl -s http://127.0.0.1:4173/api/health`，确认 `ready/editorReady/ffmpeg`。

### Step 6：配置 MCP 与技能
- Claude：`claude mcp add-json --scope user opengame '{"type":"stdio","command":"/usr/local/bin/node","args":["--experimental-strip-types","/opt/opengame/mcp.ts"],"env":{"MOTION_DATA_DIR":"<工作区>"}}'`
- Codex：`codex mcp add opengame --env MOTION_DATA_DIR=<工作区> -- /usr/local/bin/node --experimental-strip-types /opt/opengame/mcp.ts`
- 技能：把 `/opt/opengame/skills/{opengame,openmotion-game,openmotion-design,openmotion-media,openmotion-video}` 复制到 `~/.claude/skills/` 与 `~/.codex/skills/`。
- 免费素材策略：复制 `assets/CLAUDE.md` 到 `~/.claude/CLAUDE.md` 和 `~/.codex/AGENTS.md`。
- 实测：运行 `scripts/probe-mcp.py`（在服务器上），确认 15 工具 + `opendesign_discover` 返回工作区。

### Step 7：用 game workflow 开发游戏
1. `opendesign_project_write action=create studio=game title=... prompt=...` → **记下返回的 UUID**（不是自定义 projectId）。
2. `opendesign_project_write action=update_meta studio=game projectId=<UUID> title=... description=... controls=...`
3. 本地先写好 `index.html` + `logic.js`，用 Node 跑通 `logic.js` 自测与仿真路线（参考 `assets/logic-template.js` 与 `references/opengame-contract.md`）。
4. `opendesign_file_write action=write studio=game projectId=<UUID> files=[{path:"index.html",...},{path:"logic.js",...}] summary=...`（**不要包含 game.json、不要传 entry**）。
5. 校验：`opendesign_verify` 依次跑 `validate`（requireSelfTests）、`simulate`（reference 与 idle）、`playtest`（带真实输入 scripts，见 `references/opengame-contract.md`）。
6. 封面：`opendesign_studio_action action=capture_cover`；下载检查图片，若只是透明棋盘+白底，用最新 playtest 首屏截图替换 `assets/cover.png`，再 `update_meta` 刷新时间戳。
7. `opendesign_project_write action=set_status status=ready`；重新 `validate` 确认。

### Step 8：交付访问方式
```bash
ssh -b "$IP" -p "$PORT" -L 4173:127.0.0.1:4173 -N "$USER@$HOST"
# 浏览器打开 http://localhost:4173/game
```
提醒：源码版 Studio 无登录，公网访问必须加反代认证（Basic Auth / Cloudflare Access / Tailscale）。

## 4. 免费素材策略（默认）

- 程序化 Canvas/SVG/CSS + WebAudio 合成（音效、简单 BGM），零依赖、离线可跑。
- 现成素材：`opendesign_catalog` 搜索 `models_2d` / `models_3d` / `textures` / `audio`（OpenGameArt、itch.io、PolyHaven 等），优先 CC0；记录来源与许可到 `design/assets.csv`。
- 音效：Kenney Audio 等 CC0 包，或 jsfxr/sfxr 生成后放 `assets/`。
- 付费供应商（fal / Atlas / WaveSpeed / OpenDesign Cloud）默认不调用；仅在用户明确要求并已配置 Key 时使用。
- 详细说明与配置入口见 `references/media-free-policy.md`。

## 5. 整改记录（用户意见 → 原因 → 最终做法）

| 用户意见 | 原因 | 最终做法 |
|---|---|---|
| “要在服务器上开发，不是本机” | 需要远程工作区 + 本地/远程 Agent 协作 | 自部署 Studio 在服务器，源码安装 + SSH 隧道；给出 cloud compose + local-bridge 备选 |
| “AI Agent 是调用第三方平台 API” | 澄清 OpenGame 不含模型 | 明确 BYOA：CLI 调第三方 API；媒体生成另走 BYOK/免费方案 |
| “MCP 对接了吗？技能都放 CLI 里” | 仅启动 Studio 不等于 CLI 可驱动 | 两个 CLI 都注册 MCP，5 个技能复制到两处，实测 tools/list |
| “先用免费方式” | 控制成本、避免 Key 依赖 | 验证 CC0 目录；写免费优先策略到两份 CLI 记忆；音效走 WebAudio |
| “沉淀为 skill，其他云电脑复用” | 流程长、坑多 | 本 skill + 脚本 + 模板 + 错误预防清单 |

## 6. 错误 → 预防检查

完整清单见 `references/troubleshooting.md`，核心预防项：
- SSH 前先判断本地 TUN/代理，失败换 `-b <物理网卡IP>`；密码输入用 expect 临时脚本，不写入文档。
- macOS 的 `base64` 无 `-w0`，统一用 `python3` 编解码；服务器缺 `unzip` 用 `python3 -m zipfile`。
- 构建前确认 Node ≥22.18；4GB 容器加 `--max-old-space-size=3584`。
- 配置 CLI 前先实测模型与协议：空流/超时模型剔除；`/responses` 不可用就固定 Codex 0.94 + chat。
- `ANTHROPIC_BASE_URL` 不带 `/v1`；OpenAI `base_url` 带 `/v1`。
- MCP 的 `MOTION_DATA_DIR` 必须与 Studio 一致；验证要跑到 `tools/list` + `opendesign_discover`。
- MCP 调用：create 只传 title/prompt；description/controls 走 update_meta；file_write 不写 game.json、不传 entry；后续 projectId 用返回的 UUID。
- 游戏逻辑先在本地 Node 验证 `runSelfTests` + reference 胜利 + idle 失败，再上传。
- `playtest` 必须带真实输入 scripts 并检查 `stateChanged`、`visualVerification`、console errors；截图/封面必须人工看。
- Chromium：先测 `unshare -Ur`；不可用再打 `OPENGAME_ALLOW_NO_SANDBOX=1` 门控补丁（升级 OpenGame 后需重打）。
- 自动 `capture_cover` 效果差时用 playtest 首屏截图替换，并 `update_meta` 刷新缓存。
- API Key 不写进 skill/仓库；对话泄露后建议轮换。

## 7. 未验证 / 待确认

- Studio UI 内 Super Agent 一句话端到端生成未实测（仅接口/Agent 发现/MCP 驱动验证）。
- `docker-compose.cloud.yml` + `local-bridge` + 公网反代认证未实测。
- `opendesign_asset_write acquire_catalog` 在纯 CLI 报 `CONVERSATION_NOT_FOUND`；替代“目录搜索 + 手动下载导入”未端到端验证。
- `audio` / `textures` 目录当前为空；外部 CC0 音频导入未端到端验证。
- Studio 内 Codex 模型发现为空（0.94 app-server 协议不匹配）；Studio 用 Claude Code，独立 codex 正常。
- Codex Image（ChatGPT 登录 + `image_generation`）、trailer/视频生成未测试。
- 本地补丁属于对 OpenGame 源码的修改，上游更新可能覆盖。

## 8. 资源索引

- `scripts/setup-opengame-server.sh`：服务器端一键安装/配置（Node、OpenGame、Chrome、FFmpeg、补丁、启动脚本、技能与策略）。
- `scripts/probe-mcp.py`：在服务器上验证 MCP 工具列表与 `opendesign_discover`。
- `scripts/verify-game.py`：对指定项目跑 validate / simulate / playtest / capture_cover 并打印摘要。
- `assets/start-opengame.sh`：启动脚本模板。
- `assets/CLAUDE.md`：免费素材默认策略（同时作为 Codex AGENTS.md）。
- `assets/logic-template.js`：确定性游戏逻辑模板（serverTick、referenceRoute、自测）。
- `references/opengame-contract.md`：游戏工程契约、MCP 参数坑、playtest/封面细节。
- `references/troubleshooting.md`：错误原因、修正、预防检查、未验证项。
- `references/media-free-policy.md`：免费素材与可选 BYOK 供应商说明。
