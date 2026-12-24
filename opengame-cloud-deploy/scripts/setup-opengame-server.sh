#!/usr/bin/env bash
# 在 Ubuntu/Debian 云服务器上安装并配置 OpenGame 自部署环境。
# 用法：sudo bash setup-opengame-server.sh [--help]
# 可配置环境变量：
#   OPENGAME_DIR=/opt/opengame
#   MOTION_DATA_DIR=/root/.opengame/workspace
#   NODE_VERSION=22.21.0
#   INSTALL_FFMPEG=1
#   ALLOW_NO_SANDBOX=1      # 容器禁止 userns 时启用本地补丁（默认 1）
#   SKIP_BUILD=0
set -euo pipefail

if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
fi

OPENGAME_DIR="${OPENGAME_DIR:-/opt/opengame}"
MOTION_DATA_DIR="${MOTION_DATA_DIR:-$HOME/.opengame/workspace}"
NODE_VERSION="${NODE_VERSION:-22.21.0}"
INSTALL_FFMPEG="${INSTALL_FFMPEG:-1}"
ALLOW_NO_SANDBOX="${ALLOW_NO_SANDBOX:-1}"
SKIP_BUILD="${SKIP_BUILD:-0}"

log() { printf '\n[opengame-setup] %s\n' "$*"; }

if [ "$(id -u)" -ne 0 ]; then
  echo "请用 root 或 sudo 运行" >&2
  exit 1
fi

log "1/7 安装系统依赖"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git curl ca-certificates xz-utils python3
if [ "$INSTALL_FFMPEG" = "1" ]; then
  apt-get install -y -qq ffmpeg
fi

log "2/7 检查并安装 Node.js >= 22.18"
need_node=0
if command -v node >/dev/null 2>&1; then
  cur="$(node -v | sed 's/^v//')"
  major="${cur%%.*}"
  rest="${cur#*.}"
  minor="${rest%%.*}"
  if [ "$major" -lt 22 ] || { [ "$major" -eq 22 ] && [ "$minor" -lt 18 ]; }; then need_node=1; fi
else
  need_node=1
fi
if [ "$need_node" = "1" ]; then
  arch="$(uname -m)"
  case "$arch" in
    x86_64|amd64) node_arch="x64" ;;
    aarch64|arm64) node_arch="arm64" ;;
    *) echo "不支持的架构: $arch" >&2; exit 1 ;;
  esac
  mkdir -p /usr/local/lib/nodejs
  url="https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-${node_arch}.tar.xz"
  curl -fsSL "$url" -o /tmp/node.tar.xz
  tar -xJf /tmp/node.tar.xz -C /usr/local/lib/nodejs
  ln -sf "/usr/local/lib/nodejs/node-v${NODE_VERSION}-linux-${node_arch}/bin/node" /usr/local/bin/node
  ln -sf "/usr/local/lib/nodejs/node-v${NODE_VERSION}-linux-${node_arch}/bin/npm" /usr/local/bin/npm
  ln -sf "/usr/local/lib/nodejs/node-v${NODE_VERSION}-linux-${node_arch}/bin/npx" /usr/local/bin/npx
fi
node -v
npm -v

log "3/7 获取 OpenGame 源码"
if [ ! -d "$OPENGAME_DIR/.git" ]; then
  git -c filter.lfs.process= -c filter.lfs.smudge= -c filter.lfs.required=false \
    clone --depth 1 --single-branch --branch main https://github.com/nexu-io/opengame.git "$OPENGAME_DIR"
fi
cd "$OPENGAME_DIR"
git lfs install --local --skip-smudge || true

log "4/7 安装依赖并构建 Studio"
if [ "$SKIP_BUILD" != "1" ]; then
  npm ci --include=optional
  NODE_OPTIONS="--max-old-space-size=3584" npm run build:studio
fi

log "5/7 安装 Chrome for Testing"
CHROME_DIR="/opt/chrome"
if [ ! -x "$CHROME_DIR/chrome-linux64/chrome" ]; then
  cd /tmp
  curl -fsSL "https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions-with-downloads.json" -o cft.json
  url="$(python3 -c 'import json;d=json.load(open("cft.json"));print([x["url"] for x in d["channels"]["Stable"]["downloads"]["chrome"] if x["platform"]=="linux64"][0])')"
  curl -fsSL "$url" -o chrome-linux64.zip
  rm -rf "$CHROME_DIR"
  mkdir -p "$CHROME_DIR"
  python3 -c "import zipfile;zipfile.ZipFile('chrome-linux64.zip').extractall('$CHROME_DIR')"
  chmod +x "$CHROME_DIR/chrome-linux64/chrome" "$CHROME_DIR/chrome-linux64/chrome_crashpad_handler" "$CHROME_DIR/chrome-linux64/chrome_sandbox" 2>/dev/null || true
  chmod -R a+rX "$CHROME_DIR"
fi
cd "$OPENGAME_DIR"

if [ "$ALLOW_NO_SANDBOX" = "1" ]; then
  log "6/7 应用 no-sandbox 环境门控补丁（仅容器无法启用 userns 时需要）"
  python3 - <<'PY'
p = 'browser.ts'
s = open(p).read()
if 'OPENGAME_ALLOW_NO_SANDBOX' not in s:
    s = s.replace(
        "export async function requireLinuxChromiumSandbox(browser: Browser): Promise<void> {\n",
        "export async function requireLinuxChromiumSandbox(browser: Browser): Promise<void> {\n  if (process.env.OPENGAME_ALLOW_NO_SANDBOX === '1') return;\n",
        1,
    )
    open(p, 'w').write(s)
    print('patched browser.ts')
p = 'gateway/game-browser.ts'
s = open(p).read()
if 'OPENGAME_ALLOW_NO_SANDBOX' not in s:
    s = s.replace(
        "? [...GAME_BROWSER_BASE_ARGS, '--disable-dev-shm-usage']",
        "? [...GAME_BROWSER_BASE_ARGS, '--disable-dev-shm-usage', ...(process.env.OPENGAME_ALLOW_NO_SANDBOX === '1' ? ['--no-sandbox'] : [])]",
        1,
    )
    open(p, 'w').write(s)
    print('patched game-browser.ts')
PY
else
  log "6/7 跳过 no-sandbox 补丁"
fi

log "7/7 写启动脚本、安装技能与免费素材策略"
mkdir -p "$MOTION_DATA_DIR" /root/.claude/skills /root/.codex/skills

cat > "$OPENGAME_DIR/start-opengame.sh" <<EOF
#!/usr/bin/env bash
set -e
cd "$OPENGAME_DIR"
export MOTION_DATA_DIR="$MOTION_DATA_DIR"
export APP_BROWSER_PATH="/opt/chrome/chrome-linux64/chrome"
export OPENGAME_ALLOW_NO_SANDBOX="$ALLOW_NO_SANDBOX"
export FFMPEG_PATH="\$(command -v ffmpeg || echo /usr/bin/ffmpeg)"
export FFPROBE_PATH="\$(command -v ffprobe || echo /usr/bin/ffprobe)"
export NODE_OPTIONS="--max-old-space-size=2048"
pkill -f "$OPENGAME_DIR/server.ts" 2>/dev/null || true
pkill -f "$OPENGAME_DIR/shared/workspace-studio.ts" 2>/dev/null || true
sleep 1
nohup npm start > /tmp/opengame.log 2>&1 &
echo "OpenGame starting on http://127.0.0.1:4173 (log: /tmp/opengame.log)"
EOF
chmod +x "$OPENGAME_DIR/start-opengame.sh"

for s in opengame openmotion-game openmotion-design openmotion-media openmotion-video; do
  if [ -d "$OPENGAME_DIR/skills/$s" ]; then
    cp -r "$OPENGAME_DIR/skills/$s" /root/.claude/skills/
    cp -r "$OPENGAME_DIR/skills/$s" /root/.codex/skills/
  fi
done

cat > /root/.claude/CLAUDE.md <<'EOF'
# 素材与媒体生成默认策略（免费优先）

在 OpenGame / OpenMotion 工作流中制作游戏或视频时，默认使用零成本方案，除非用户明确要求并已配置付费供应商：

1. 优先程序化生成：Canvas 2D / SVG / CSS 绘制美术；WebAudio API 合成音效与简单音乐。
2. 需要现成素材时用 `opendesign_catalog` 搜索免费 CC0 素材（OpenGameArt、itch.io、Kenney、PolyHaven 等），记录来源与许可后导入工程。
3. 音效优先 WebAudio；现成音效用 Kenney Audio 等 CC0 包或 jsfxr/sfxr。
4. 付费媒体供应商（fal.ai、Atlas Cloud、WaveSpeedAI、OpenDesign Cloud）默认不调用。
5. 本地开源模型（ComfyUI + FLUX/SD、Piper/Kokoro、Stable Audio Open/MusicGen）生成后作为本地素材导入。
6. 所有素材随工程离线可用，不引外链；在 `design/assets.csv` 记录来源与许可。
EOF
cp /root/.claude/CLAUDE.md /root/.codex/AGENTS.md

log "安装完成"
cat <<EOF

后续手动步骤：
1) 启动 Studio：$OPENGAME_DIR/start-opengame.sh
2) 健康检查：curl -s http://127.0.0.1:4173/api/health
3) 配置 Claude MCP：
   claude mcp add-json --scope user opengame '{"type":"stdio","command":"/usr/local/bin/node","args":["--experimental-strip-types","$OPENGAME_DIR/mcp.ts"],"env":{"MOTION_DATA_DIR":"$MOTION_DATA_DIR"}}'
4) 配置 Codex MCP：
   codex mcp add opengame --env MOTION_DATA_DIR=$MOTION_DATA_DIR -- /usr/local/bin/node --experimental-strip-types $OPENGAME_DIR/mcp.ts
5) 本地访问：ssh -L 4173:127.0.0.1:4173 -N <user>@<host>，浏览器打开 http://localhost:4173/game
6) 不要将 4173 直接暴露公网（源码版 Studio 无登录）。
EOF
