#!/usr/bin/env python3
"""xhs MCP server (stdio, JSON-RPC) — 只读工具: xhs_search / xhs_read / xhs_whoami"""
import json, subprocess, sys
from pathlib import Path

BASE = Path(__file__).parent
VERSION_FILE = BASE / "VERSION"
VERSION = VERSION_FILE.read_text(encoding="utf-8").strip() if VERSION_FILE.is_file() else "dev"
if getattr(sys, "frozen", False):
    binary = "xhs-cli.exe" if sys.platform == "win32" else "xhs-cli"
    CLI_ARGS = [str(Path(sys.executable).resolve().with_name(binary))]
else:
    CLI_ARGS = [sys.executable, str((BASE / "xhs.py").resolve())]

TOOLS = [
    {"name": "xhs_search", "description": "按关键词搜索小红书笔记，返回标题/作者/点赞/链接（只读，需先用 xhs-cli login 登录）",
     "inputSchema": {"type": "object", "properties": {
         "keyword": {"type": "string", "description": "用于搜索小红书笔记的关键词。"}, "limit": {"type": "integer", "default": 20, "description": "最多返回多少条笔记，默认 20 条。"}},
         "required": ["keyword"]}},
    {"name": "xhs_read", "description": "查看一篇小红书笔记的正文、图片、点赞收藏与评论（只读）",
     "inputSchema": {"type": "object", "properties": {"url": {"type": "string", "description": "单篇小红书笔记链接；优先使用搜索结果原链接并保留查询参数。"}}, "required": ["url"]}},
    {"name": "xhs_whoami", "description": "检查现有小红书登录状态，不会发起登录",
     "inputSchema": {"type": "object", "properties": {}}},
]

def run_cli(*argv):
    p = subprocess.run([*CLI_ARGS, *argv], capture_output=True, encoding="utf-8", errors="replace", timeout=180)
    return (p.stdout or p.stderr).strip()

def call_tool(name, args):
    if name == "xhs_search":
        return run_cli("search", args["keyword"], "-n", str(args.get("limit", 20)))
    if name == "xhs_read":
        return run_cli("read", args["url"])
    if name == "xhs_whoami":
        return run_cli("whoami")
    return json.dumps({"ok": False, "msg": f"unknown tool {name}"})

def handle(req):
    method = req.get("method")
    if method == "initialize":
        return {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                "serverInfo": {"name": "xhs-readonly", "version": VERSION}}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        p = req.get("params", {})
        return {"content": [{"type": "text", "text": call_tool(p.get("name"), p.get("arguments", {}))}]}
    if method == "ping":
        return {}
    return None

def serve_http(port):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            body = json.dumps({"ok": True, "service": "xhs-mcp", "tools": [t["name"] for t in TOOLS]}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            try:
                req = json.loads(self.rfile.read(n) or b"{}")
            except Exception:
                req = {}
            result = handle(req)
            if result is None:
                resp = {"jsonrpc": "2.0", "id": req.get("id"),
                        "error": {"code": -32601, "message": "unknown method"}}
            else:
                resp = {"jsonrpc": "2.0", "id": req.get("id"), "result": result}
            body = json.dumps(resp, ensure_ascii=False).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    print(f"xhs-mcp listening on 127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()

def main():
    if sys.argv[1:2] == ["service"]:
        from mcp_local_service import command

        def rpc(req):
            result = handle(req)
            response = {"jsonrpc": "2.0", "id": req["id"]}
            if result is None:
                response["error"] = {"code": -32601, "message": "Method not found"}
            else:
                response["result"] = result
            return response

        raise SystemExit(command("xhs-cli", 18060, sys.argv[2:], rpc))
    if len(sys.argv) > 2 and sys.argv[1] == "--http":
        serve_http(int(sys.argv[2])); return
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        method, rid = req.get("method"), req.get("id")
        if method == "initialize":
            result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                      "serverInfo": {"name": "xhs-readonly", "version": VERSION}}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            p = req.get("params", {})
            text = call_tool(p.get("name"), p.get("arguments", {}))
            result = {"content": [{"type": "text", "text": text}]}
        elif method == "ping":
            result = {}
        else:
            if rid is None:
                continue
            print(json.dumps({"jsonrpc": "2.0", "id": rid,
                              "error": {"code": -32601, "message": f"unknown method {method}"}}), flush=True)
            continue
        if rid is not None:
            print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": result}), flush=True)

if __name__ == "__main__":
    main()
