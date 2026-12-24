# 素材与媒体生成默认策略（免费优先）

在 OpenGame / OpenMotion 工作流中制作游戏或视频时，默认使用零成本方案，除非用户明确要求并已配置付费供应商：

1. **优先程序化生成**：用 Canvas 2D / SVG / CSS 绘制界面、角色、特效、场景；用 WebAudio API 实时合成音效与简单音乐（参考 `gomoku-zen` 的做法）。不依赖外部素材，效果可控、无版权风险。
2. **需要现成素材时用免费素材库**：用 `opendesign_catalog` 搜索 `models_2d` / `models_3d` / `textures` / `audio`（来源 OpenGameArt、itch.io、Kenney 等），优先选择 CC0 / 免费授权；记录来源与授权信息。下载后放入工程 `assets/` 或通过 `opendesign_asset_write(action="import", sourcePath=...)` 导入。
3. **音效补充**：优先 WebAudio 合成；需要现成音效时使用 Kenney Audio 等 CC0 音效包，或 jsfxr/sfxr 生成 8-bit 音效，生成后放入 `assets/`。
4. **付费媒体供应商默认不调用**：fal.ai、Atlas Cloud、WaveSpeedAI、OpenDesign Cloud 的图片/视频/音乐/语音生成仅在用户明确要求且 Key 已配置时使用；不要主动提交付费任务。
5. **本地开源模型**：图片可用本机 ComfyUI + FLUX/SD，语音可用 Piper/Kokoro，音乐可用 Stable Audio Open/MusicGen；生成后作为本地素材导入工程。
6. 所有素材必须随工程可离线运行，不引用外链图片/音频；并在 `design/assets.csv` 或工程说明中记录素材来源与许可。
