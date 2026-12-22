#!/usr/bin/env python3
"""Xiaohongshu MCP. Trusted-LAN HTTP publishing and stdio account operations."""
import json, ntpath, os, subprocess, sys
from pathlib import Path, PureWindowsPath

BASE = Path(__file__).parent
VERSION_FILE = BASE / "VERSION"
VERSION = VERSION_FILE.read_text(encoding="utf-8").strip() if VERSION_FILE.is_file() else "dev"
if getattr(sys, "frozen", False):
    binary = "xhs-cli.exe" if sys.platform == "win32" else "xhs-cli"
    CLI_ARGS = [str(Path(sys.executable).resolve().with_name(binary))]
else:
    CLI_ARGS = [sys.executable, str((BASE / "xhs.py").resolve())]

ACCESS_GUIDANCE = (
    "仅在用户授权且平台允许的范围内操作。优先复用已有结果，不批量轮询或并发抓取。"
    "若用户报告收到小红书警告，或工具返回 restricted、验证码、限流、账号或网络异常，"
    "立即暂停所有小红书联网操作，不要用其他工具探测、重试或绕过限制。"
    "请用户在官方客户端核实并按提示处理，待用户明确确认已解除限制且允许继续后再操作。"
    "减少访问无法保证账号不会受限。"
)

HTTP_TOOLS = [
    {"name": "xhs_search", "description": (
        "在已登录的网页搜索笔记，返回标题、作者、点赞和链接。仅请求所需数量，默认不滚动加载。"
        "有笔记链接时直接用 xhs_read。搜索会检查登录状态，无需先调用 xhs_whoami。"
        "同一任务中复用结果，结果不足时不要自动重复搜索。" + ACCESS_GUIDANCE),
     "inputSchema": {"type": "object", "properties": {
         "keyword": {"type": "string", "description": "本次搜索的单个关键词或短语，避免拆成多次近似搜索。"},
         "limit": {"type": "integer", "minimum": 1, "default": 20, "description": "最多返回的已加载笔记数，默认 20。可少于此数，缩小此值不会减少网页首屏请求。"}},
         "required": ["keyword"]}},
    {"name": "xhs_read", "description": "查看一篇小红书笔记的正文、图片、点赞收藏与评论，comment_items 含评论 ID（只读）",
     "inputSchema": {"type": "object", "properties": {"url": {"type": "string", "description": "单篇小红书笔记链接；优先使用搜索结果原链接并保留查询参数。"}}, "required": ["url"]}},
    {"name": "xhs_whoami", "description": "联网检查小红书登录状态，不发起登录。仅在用户需要查状态时调用，收到警告后不要用它探测限制是否解除。",
     "inputSchema": {"type": "object", "properties": {}}},
]

CONTENT = {"type": "string", "description": "要发布的正文或回复原文。"}
CONFIRM = {"type": "boolean", "default": False,
           "description": "默认仅本地预览。仅在用户明确同意此目标和内容后设为 true 提交一次。"}
CONVERSATION = {"type": "string", "description": "xhs_messages 返回的一对一会话 ID。"}

def account_tool(name, description, properties, required=()):
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": properties,
                            "required": list(required), "additionalProperties": False}}

MEDIA_GUIDANCE = ("HTTP 图片需预先放在服务账号的 ~/xhs-media/ 目录，"
                  "设置 XHS_HTTP_MEDIA_DIR 时改用该目录。传相对文件名，如 cover.jpg。")

HTTP_TOOLS.append(account_tool("xhs_post", "发布图文笔记，默认本地预览。" + MEDIA_GUIDANCE, {
        "title": {"type": "string", "description": "笔记标题。"}, "content": CONTENT,
        "images": {"type": "array", "items": {"type": "string"},
                   "description": "按顺序指定服务主机上的 JPG、PNG 或 WebP。省略时生成标题封面。" + MEDIA_GUIDANCE},
        "private": {"type": "boolean", "default": False,
                    "description": "设为 true 时仅自己可见，无法确认则停止。省略时沿用页面可见范围。"},
        "confirm": CONFIRM}, ("title", "content")))

TOOLS = HTTP_TOOLS + [
    account_tool("xhs_profile", "查看当前登录用户的个人资料、关注、粉丝及已加载的笔记。", {}),
    account_tool("xhs_messages", "列出私聊，指定会话 ID 可查询最近消息，可能标为已读。", {
        "conversation_id": CONVERSATION, "limit": {"type": "integer", "default": 20, "minimum": 1,
                                                   "maximum": 100, "description": "最多返回的会话或消息数。"}}),
    account_tool("xhs_reply_comment", "回复笔记下的指定评论，默认本地预览。", {
        "url": {"type": "string", "description": "笔记 ID 或完整笔记链接。"},
        "comment_id": {"type": "string", "description": "xhs_read 返回的 comment_items[].id。"},
        "content": CONTENT, "confirm": CONFIRM}, ("url", "comment_id", "content")),
    account_tool("xhs_reply_message", "回复已有私聊，默认本地预览。", {
        "conversation_id": CONVERSATION, "content": CONTENT, "confirm": CONFIRM},
        ("conversation_id", "content")),
]

def run_cli(*argv):
    p = subprocess.run([*CLI_ARGS, *argv], capture_output=True, encoding="utf-8", errors="replace", timeout=180)
    return (p.stdout or p.stderr).strip()

def call_tool(name, args):
    if name == "xhs_search":
        return run_cli("search", "-n", str(args.get("limit", 20)), "--", args["keyword"])
    if name == "xhs_read":
        return run_cli("read", "--", args["url"])
    if name == "xhs_whoami":
        return run_cli("whoami")
    if name == "xhs_profile":
        return run_cli("profile")
    if name == "xhs_messages":
        target = [args["conversation_id"]] if "conversation_id" in args else []
        return run_cli("messages", "-n", str(args.get("limit", 20)), "--", *target)
    # Keep user text separate from options, even for a literal "--confirm" message.
    options = ["--content=" + args["content"]]
    if args.get("confirm") is True:
        options.append("--confirm")
    if name == "xhs_post":
        if args.get("private") is True:
            options.append("--private")
        images = args.get("images", [])
        if not isinstance(images, list):
            raise ValueError
        return run_cli("post", "--title=" + args["title"], *options, *("--image=" + i for i in images))
    if name == "xhs_reply_comment":
        return run_cli("reply-comment", *options, "--", args["url"], args["comment_id"])
    if name == "xhs_reply_message":
        return run_cli("reply-message", *options, "--", args["conversation_id"])
    raise ValueError

def _reserved_media_path(path):
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(str(path))
    return any(PureWindowsPath(part).is_reserved() for part in path.parts)


class InvalidHttpImage(ValueError):
    pass


def http_post_args(args):
    """Only expose deliberately staged media to the network; do not access remote file shares."""
    images = args.get("images", [])
    if not isinstance(images, list):
        raise ValueError
    if not images:
        return args
    try:
        folder = Path(os.environ.get("XHS_HTTP_MEDIA_DIR") or (Path.home() / "xhs-media")).resolve(strict=True)
        if not folder.is_dir():
            raise InvalidHttpImage
        staged = []
        for item in images:
            if not isinstance(item, str) or not item or chr(0) in item:
                raise InvalidHttpImage
            win = PureWindowsPath(item)
            # Reject shares, device namespaces and alternate streams before any filesystem lookup.
            if (item.startswith(("//", "\\\\")) or ":" in item[len(win.drive):]
                    or (win.drive and not Path(item).is_absolute()) or ".." in win.parts
                    or _reserved_media_path(win)):
                raise InvalidHttpImage
            candidate = folder / item
            if not candidate.is_relative_to(folder):
                raise InvalidHttpImage
            path = candidate.resolve(strict=True)
            if not path.is_relative_to(folder) or path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"} or not path.is_file():
                raise InvalidHttpImage
            staged.append(str(path))
        return {**args, "images": staged}
    except (ValueError, OSError, RuntimeError):
        raise InvalidHttpImage from None


def handle(req, *, stdio=False):
    method = req.get("method")
    available = TOOLS if stdio else HTTP_TOOLS
    if method == "initialize":
        return {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                "instructions": ACCESS_GUIDANCE,
                "serverInfo": {"name": "xhs-mcp", "version": VERSION}}
    if method == "tools/list":
        return {"tools": available}
    if method == "tools/call":
        p = req.get("params", {})
        try:
            if not isinstance(p, dict) or req.get("id") is None:
                raise ValueError
            name = p.get("name")
            schema = {t["name"]: t["inputSchema"] for t in available}[name]
            args = p.get("arguments", {})
            if not isinstance(args, dict) or type(args.get("confirm", False)) is not bool:
                raise ValueError
            if schema.get("additionalProperties") is False and args.keys() - schema["properties"].keys():
                raise ValueError
            if name == "xhs_post":
                if type(args.get("private", False)) is not bool:
                    raise ValueError
                if not all(isinstance(args.get(key), str) and chr(0) not in args[key] for key in ("title", "content")):
                    raise ValueError
                if not stdio:
                    args = http_post_args(args)
                # A lost child response after confirm is not evidence that nothing was sent.
                try:
                    post = json.loads(call_tool(name, args))
                    if not isinstance(post, dict) or not isinstance(post.get("ok"), bool):
                        raise ValueError
                except (ValueError, subprocess.TimeoutExpired):
                    post = ({"ok": False, "code": "unconfirmed", "msg": "未收到完整结果，请在创作中心核对，不要重发。"}
                            if args.get("confirm") else {"ok": False, "code": "unavailable", "msg": "未能完成预览；未提交。"})
                if not stdio and post.get("status") == "preview" and args.get("images"):
                    post["images"] = p["arguments"]["images"]
                text = json.dumps(post, ensure_ascii=False)
            else:
                text = call_tool(name, args)
        except InvalidHttpImage:
            text = json.dumps({"ok": False, "code": "invalid_image",
                               "msg": "请使用已暂存的 JPG、PNG 或 WebP 图片。" + MEDIA_GUIDANCE}, ensure_ascii=False)
        except (TypeError, ValueError, KeyError, OSError, subprocess.TimeoutExpired):
            text = json.dumps({"ok": False, "msg": "工具不可用、参数错误或执行超时，请核实后再操作。"},
                              ensure_ascii=False)
        result = {"content": [{"type": "text", "text": text}]}
        try:
            if json.loads(text).get("ok") is False:
                result["isError"] = True
        except (ValueError, AttributeError):
            result["isError"] = True
        return result
    if method == "ping":
        return {}
    return None

def legacy_http_server(port):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from socketserver import TCPServer
    from mcp_local_service import finish_origin_rejection

    class LoopbackServer(ThreadingHTTPServer):
        def server_bind(self):
            # No request needs a host name. Avoid blocking startup on reverse DNS.
            TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            body = json.dumps({"ok": True, "service": "xhs-mcp", "tools": [t["name"] for t in HTTP_TOOLS]}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_POST(self):
            if self.headers.get_all("Origin"):
                self.send_error(403)
                finish_origin_rejection(self)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_error(415); return
            lengths = self.headers.get_all("Content-Length") or []
            if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 7:
                self.send_error(411); return
            n = int(lengths[0])
            if n > 1024 * 1024:
                self.send_error(413); return
            try:
                req = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(req, dict):
                    raise ValueError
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
    return LoopbackServer(("127.0.0.1", port), H)


def serve_http(port):
    with legacy_http_server(port) as server:
        print(f"xhs-mcp listening on 127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()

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
    # MCP stdio is UTF-8 even when Windows uses a legacy code page for pipes.
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        if not isinstance(req, dict) or req.get("id") is None:
            continue
        result = handle(req, stdio=True)
        response = {"jsonrpc": "2.0", "id": req["id"]}
        if result is None:
            response["error"] = {"code": -32601, "message": "Method not found"}
        else:
            response["result"] = result
        print(json.dumps(response, ensure_ascii=False), flush=True)

if __name__ == "__main__":
    main()
