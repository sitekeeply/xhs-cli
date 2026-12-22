"""Opt-in local-network MCP service."""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import TCPServer
from http.client import HTTPConnection, HTTPException

PROTOCOL = "2025-03-26"

def finish_origin_rejection(request):
    """After sending 403, allow a small in-flight POST body to drain before close.

    Winsock may reset a connection closed with unread data, hiding the HTTP
    rejection. Never parse, dispatch or log this body. Bound both bytes and
    total time, including when the client does not finish sending.
    """
    if request.command != "POST" or request.headers.get("Transfer-Encoding"):
        return
    lengths = request.headers.get_all("Content-Length") or []
    if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 5:
        return
    left = int(lengths[0])
    if not 0 < left <= 16_384:
        return
    deadline = time.monotonic() + 0.25
    try:
        while left:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            request.connection.settimeout(remaining)
            chunk = request.rfile.read1(min(left, 8192))
            if not chunk:
                return
            left -= len(chunk)
    except OSError:
        pass


def serve(host, port, handler):
    class LocalServer(HTTPServer):
        def server_bind(self):
            # HTTPServer normally reverse-resolves the host; MCP needs no DNS at startup.
            TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]

        def get_request(self):
            sock, peer = super().get_request()
            sock.settimeout(5)
            return sock, peer

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, status, obj=None, **headers):
            body = b"" if obj is None else json.dumps(obj).encode()
            self.send_response(status)
            if obj is not None:
                self.send_header("Content-Type", "application/json")
            for key, value in headers.items():
                self.send_header(key.replace("_", "-"), value)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if body:
                self.wfile.write(body)

        def allowed(self):
            # This API is intended for native clients, not browser JavaScript.
            if self.headers.get_all("Origin"):
                self.send(403)
                finish_origin_rejection(self)
                return False
            return True

        def loopback_control(self):
            if self.path.startswith("/service/") and self.client_address[0] != "127.0.0.1":
                self.send(403)
                return False
            return True

        def do_GET(self):
            if self.loopback_control() and self.allowed():
                self.send(200, {"running": True}) if self.path == "/service/status" else self.send(405, Allow="POST")

        def do_POST(self):
            if not self.loopback_control() or not self.allowed():
                return
            if self.path == "/service/stop":
                self.send(202)
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if self.path != "/mcp":
                self.send(404)
                return
            if self.headers.get_content_type() != "application/json":
                self.send(415)
                return
            lengths = self.headers.get_all("Content-Length") or []
            if len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 7:
                self.send(411)
                return
            size = int(lengths[0])
            if size > 1024 * 1024:
                self.send(413)
                return
            try:
                req = json.loads(self.rfile.read(size))
                if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str):
                    raise ValueError
            except (ValueError, RecursionError, TimeoutError):
                self.send(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}})
                return
            if "id" not in req or req["method"].startswith("notifications/"):
                self.send(202)
                return
            try:
                reply = handler(req)
                if req["method"] == "initialize" and reply and "result" in reply:
                    reply["result"]["protocolVersion"] = PROTOCOL
            except Exception:
                reply = {"jsonrpc": "2.0", "id": req.get("id"), "error": {"code": -32603, "message": "Tool failed"}}
            self.send(200, reply)

    with LocalServer((host, port), Handler) as server:
        server.serve_forever(poll_interval=0.1)

def command(app, port, args, handler):
    parser = argparse.ArgumentParser(prog="MCP service")
    parser.add_argument("action", choices=("start", "stop", "status", "restart", "_run"))
    parser.add_argument("--host", choices=("0.0.0.0", "127.0.0.1"), default="0.0.0.0")
    parser.add_argument("--port", type=int, default=port)
    options = parser.parse_args(args)
    port = options.port
    if not 1 <= port <= 65535:
        parser.error("--port must be between 1 and 65535")
    action = options.action
    try:
        if action == "_run":
            if os.name != "nt":
                os.setsid()
            serve(options.host, port, handler)
            return 0
        base = f"http://127.0.0.1:{port}"
        def request(route, method="GET"):
            connection = HTTPConnection("127.0.0.1", port, timeout=0.4)
            try:
                connection.request(method, "/service/" + route)
                with connection.getresponse() as response:
                    return response.status in (200, 202)
            except (OSError, HTTPException):
                return False
            finally:
                connection.close()

        running = request("status")
        if action in {"stop", "restart"} and running:
            if not request("stop", "POST"):
                raise OSError("Service did not accept stop")
            for _ in range(50):
                if not request("status"):
                    break
                time.sleep(0.1)
            else:
                raise OSError("Service has not stopped")
            time.sleep(0.15)
            running = False
        if action == "stop":
            print("MCP service is stopped.")
            return 0
        if not running and action in {"start", "restart"}:
            argv = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(sys.argv[0])]
            opts = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS}
                    if os.name == "nt" else {"close_fds": False})
            child = subprocess.Popen([*argv, "service", "_run", "--host", options.host, "--port", str(port)], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}, **opts)
            for _ in range(100):
                if request("status"):
                    running = True
                    break
                if child.poll() is not None:
                    break
                time.sleep(0.1)
            if not running:
                raise OSError("Service did not start; check whether its local port is in use")
        print(f"MCP service is running at {base}/mcp" if running else "MCP service is stopped.")
        return 0 if running else 1
    except (OSError, ValueError) as exc:
        print(f"MCP service: {exc}", file=sys.stderr)
        return 1
