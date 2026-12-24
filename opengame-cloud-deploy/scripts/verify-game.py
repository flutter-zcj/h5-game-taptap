#!/usr/bin/env python3
"""对 OpenGame 游戏项目运行 validate / simulate / playtest / capture_cover。

用法:
  python3 verify-game.py --project-id <UUID> [--steps validate,simulate,playtest,cover]
                         [--data-dir /root/.opengame/workspace] [--max-ticks 2500]
                         [--duration-ms 8000] [--actions '[[7,7],[7,8]]']
"""
import argparse
import json
import os
import select
import subprocess
import sys
import time


class Mcp:
    def __init__(self, node, mcp, data_dir):
        env = os.environ.copy()
        env["MOTION_DATA_DIR"] = data_dir
        self.proc = subprocess.Popen(
            [node, "--experimental-strip-types", mcp],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=env, text=True, bufsize=1,
        )
        self._id = 0
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "verify-game", "version": "1.0"}})
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}) + "\n")
        self.proc.stdin.flush()

    def rpc(self, method, params=None, timeout=240):
        self._id += 1
        mid = self._id
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": mid, "method": method, "params": params or {}}) + "\n")
        self.proc.stdin.flush()
        end = time.time() + timeout
        while time.time() < end:
            ready, _, _ = select.select([self.proc.stdout], [], [], 0.5)
            if not ready:
                continue
            line = self.proc.stdout.readline()
            if not line:
                break
            try:
                msg = json.loads(line)
            except Exception:
                continue
            if msg.get("id") == mid:
                return msg
        raise TimeoutError(method)

    def call(self, name, args, timeout=240):
        msg = self.rpc("tools/call", {"name": name, "arguments": args}, timeout)
        res = msg.get("result", {})
        text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        return res.get("isError"), text

    def close(self):
        self.proc.kill()


def short(text, limit=900):
    return text if len(text) <= limit else text[:limit] + "..."


def main():
    ap = argparse.ArgumentParser(description="Verify an OpenGame game project over MCP.")
    ap.add_argument("--project-id", required=True)
    ap.add_argument("--steps", default="validate,simulate,playtest,cover")
    ap.add_argument("--data-dir", default=os.environ.get("MOTION_DATA_DIR", "/root/.opengame/workspace"))
    ap.add_argument("--mcp", default="/opt/opengame/mcp.ts")
    ap.add_argument("--node", default="/usr/local/bin/node")
    ap.add_argument("--max-ticks", type=int, default=2500)
    ap.add_argument("--duration-ms", type=int, default=8000)
    ap.add_argument("--actions", default="[[7,7],[7,8]]", help="playtest 落子序列 JSON，如 [[7,7],[7,8]]")
    args = ap.parse_args()
    steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    pid = args.project_id
    mcp = Mcp(args.node, args.mcp, args.data_dir)
    try:
        if "validate" in steps:
            err, txt = mcp.call("opendesign_verify", {
                "studio": "game", "projectId": pid, "verifier": "validate", "requireSelfTests": True})
            print("VALIDATE:", err, short(txt, 700))
        if "simulate" in steps:
            for route in ("reference", "idle"):
                err, txt = mcp.call("opendesign_verify", {
                    "studio": "game", "projectId": pid, "verifier": "simulate",
                    "scripts": route, "maxTicks": args.max_ticks})
                print(f"SIMULATE[{route}]:", err, short(txt, 500))
        if "playtest" in steps:
            actions = json.loads(args.actions)
            scripts = []
            for row, col in actions:
                scripts.append({"type": "action", "action": {"type": "place", "row": row, "col": col}})
                scripts.append({"type": "wait", "ms": 900})
            err, txt = mcp.call("opendesign_verify", {
                "studio": "game", "projectId": pid, "verifier": "playtest",
                "durationMs": args.duration_ms, "requireSelfTests": True, "scripts": scripts})
            print("PLAYTEST:", err, short(txt, 1200))
        if "cover" in steps:
            err, txt = mcp.call("opendesign_studio_action", {
                "studio": "game", "projectId": pid, "action": "capture_cover",
                "params": {"delayMs": 2000, "waitForReadyMs": 15000}})
            print("COVER:", err, short(txt, 500))
    finally:
        mcp.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
