#!/usr/bin/env bash
# OpenGame Studio 启动脚本模板（按实际路径/用户调整）
set -e

OPENGAME_DIR="${OPENGAME_DIR:-/opt/opengame}"
WORKSPACE_DIR="${MOTION_DATA_DIR:-$HOME/.opengame/workspace}"
PORT="${PORT:-4173}"

cd "$OPENGAME_DIR"

export MOTION_DATA_DIR="$WORKSPACE_DIR"
export APP_BROWSER_PATH="${APP_BROWSER_PATH:-/opt/chrome/chrome-linux64/chrome}"
export OPENGAME_ALLOW_NO_SANDBOX="${OPENGAME_ALLOW_NO_SANDBOX:-1}"
export FFMPEG_PATH="${FFMPEG_PATH:-/usr/bin/ffmpeg}"
export FFPROBE_PATH="${FFPROBE_PATH:-/usr/bin/ffprobe}"
export NODE_OPTIONS="--max-old-space-size=2048"
export PORT

pkill -f "$OPENGAME_DIR/server.ts" 2>/dev/null || true
pkill -f "$OPENGAME_DIR/shared/workspace-studio.ts" 2>/dev/null || true
sleep 1

nohup npm start > /tmp/opengame.log 2>&1 &
echo "OpenGame starting on http://127.0.0.1:${PORT} (log: /tmp/opengame.log)"
echo "Data dir: $MOTION_DATA_DIR"
