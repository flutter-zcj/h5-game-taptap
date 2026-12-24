# 免费素材与媒体生成配置

## 默认策略（零成本）

1. **程序化美术**：Canvas 2D / SVG / CSS 绘制界面、角色、特效、场景；离线可跑、无版权风险。
2. **程序化音频**：WebAudio API 合成落子声、提示音、胜利/失败音效与简单 BGM。
3. **内置免费素材目录**：`opendesign_catalog` 搜索：
   - `models_2d`（OpenGameArt、itch.io、Kenney 等）
   - `models_3d`（PolyHaven 等）
   - `textures`、`audio`（本次实测为空，需要时走外部 CC0 包）
   - 记录 `id/title/provider/sourceUrl/license` 到 `design/assets.csv`。
4. **外部 CC0 音效**：Kenney Audio、jsfxr/sfxr 生成 8-bit 音效，放入 `assets/`。
5. **本地开源模型**：图片 ComfyUI + FLUX/SD；语音 Piper/Kokoro；音乐 Stable Audio Open/MusicGen；生成后作为本地素材导入。
6. **付费供应商默认不调用**：除非用户明确要求并已配置 Key。

## 可选 BYOK 供应商（仅在需要时配置）

| 供应商 | 能力 | 环境变量 / 配置 |
|---|---|---|
| fal.ai | 图片（FLUX Schnell）、视频（Wan 2.2）、语音（Kokoro）、音效（ElevenLabs SFX） | `FAL_KEY` |
| Atlas Cloud | 图片（Nano Banana 2 / Seedream）、视频（Seedance 2.0）、音乐（Suno v4） | `ATLASCLOUD_API_KEY` |
| WaveSpeedAI | 图片/视频/音频多模型 | `WAVESPEED_API_KEY` |
| OpenDesign Cloud | 图片/视频/语音（BytePlus TTS）/音乐（ElevenLabs Music） | `OPENDESIGN_API_KEY` 或 Studio 登录 OpenDesign 账号 |
| Codex（本地） | 仅图片；需最新 Codex + ChatGPT 登录 + `image_generation` | Codex CLI 登录态 |

配置入口：
- Studio → Settings → Model providers：填 Key → 启用 → Sync models → 给 image/video/audio 设置默认路由。
- 或启动脚本环境变量（重启生效）；Key 存于 `$MOTION_DATA_DIR/model-gateway/secrets.json`（0600）。
- MCP：`opendesign_capability_run`（旧版 `openmotion_configure_provider` / `openmotion_set_model_route` / `openmotion_generate_asset`）。

## 已知限制

- `opendesign_asset_write(action="acquire_catalog")` 在纯 CLI 下可能报 `CONVERSATION_NOT_FOUND`（需要 Studio 会话）；用目录搜索 + 手动下载/import 替代。
- `audio` / `textures` 目录当前无结果。
- 费用/免费额度以各供应商官网为准；本 skill 不承诺具体免费额度。
