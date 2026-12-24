#!/usr/bin/env python3
"""在 OpenGame 服务器上验证 stdio MCP 连通性。

用法:
  python3 probe-mcp.py [--data-dir /root/.opengame/workspace] [--mcp /opt/opengame/mcp.ts]
                       [--node /usr/local/bin/node]
退出码 0 表示 initialize / tools/list / opendesign_discover 均成功。
"""
import argparse
import json
import os
import select
import subprocess
import sys
import time


def rpc(proc, mid, method, params=None, timeout=40):
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}}) + "\n")
    proc.stdin.flush()
    end = time.time() + timeout
    while time.time() < end:
        ready, _, _ = select.select([proc.stdout], [], [], 0.5)
        if not ready:
            continue
        line = proc.stdout.readline()
        if not line:
            break
        try:
            msg = json.loads(line)
        except Exception:
            continue
        if msg.get("id") == mid:
            return msg
    raise TimeoutError(method)


def main():
    ap = argparse.ArgumentParser(description="Probe OpenGame stdio MCP server.")
    ap.add_argument("--data-dir", default=os.environ.get("MOTION_DATA_DIR", "/root/.opengame/workspace"))
    ap.add_argument("--mcp", default="/opt/opengame/mcp.ts")
    ap.add_argument("--node", default="/usr/local/bin/node")
    args = ap.parse_args()

    env = os.environ.copy()
    env["MOTION_DATA_DIR"] = args.data_dir
    proc = subprocess.Popen(
        [args.node, "--experimental-strip-types", args.mcp],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        env=env, text=True, bufsize=1,
    )
    try:
        init = rpc(proc, 1, "initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "opengame-probe", "version": "1.0"},
        })
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}) + "\n")
        proc.stdin.flush()
        print("INIT:", json.dumps(init.get("result", {}).get("serverInfo", {}), ensure_ascii=False))

        tools = rpc(proc, 2, "tools/list")
        names = [t.get("name") for t in tools.get("result", {}).get("tools", [])]
        print(f"TOOLS: {len(names)}")
        print("NAMES:", ", ".join(names))

        discover = rpc(proc, 3, "tools/call", {"name": "opendesign_discover", "arguments": {"target": "workspace"}})
        res = discover.get("result", {})
        text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        print("DISCOVER_ERROR:", res.get("isError"))
        print("DISCOVER:", text[:500])
        ok = (not res.get("isError")) and len(names) > 0
        return 0 if ok else 1
    finally:
        proc.kill()


if __name__ == "__main__":
    sys.exit(main())
