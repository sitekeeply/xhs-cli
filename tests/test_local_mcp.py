import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import unittest
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "mcp_server.py"

class LocalMcpTests(unittest.TestCase):
    def test_detached_http_lifecycle_and_stdio(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        binary = os.environ.get("MCP_TEST_BINARY")
        exe = [binary] if binary else [sys.executable, str(ENTRY)]
        def service(action):
            return subprocess.run(exe + ["service", action, "--port", str(port), "--host", os.getenv("MCP_TEST_BIND", "0.0.0.0")],
                                  capture_output=True, text=True, timeout=25)
        self.addCleanup(service, "stop")
        opener = build_opener(ProxyHandler({}))
        def rpc(method, headers=None, params=None):
            req = Request(f"http://127.0.0.1:{port}/mcp", headers={"Content-Type": "application/json", **(headers or {})},
                          data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode())
            with opener.open(req, timeout=25 if binary else 5) as res:
                return json.load(res)
        for action in ("start", "status", "restart"):
            result = service(action)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(rpc("initialize")["result"]["protocolVersion"], "2025-03-26")
        http_names = {tool["name"] for tool in rpc("tools/list")["result"]["tools"]}
        self.assertEqual(http_names, {"xhs_search", "xhs_read", "xhs_whoami", "xhs_post"})
        def post(**args):
            result = rpc("tools/call", params={"name": "xhs_post", "arguments": {
                "title": "Fixture", "content": "Offline preview", **args}})["result"]
            return json.loads(result["content"][0]["text"])
        self.assertEqual(post()["status"], "preview")
        self.assertEqual(post(confirm=False)["status"], "preview")
        self.assertFalse(post(confirm="true")["ok"])
        with self.assertRaises(HTTPError) as ctx:
            rpc("tools/list", {"Origin": "https://example.test"})
        self.assertEqual(ctx.exception.code, 403)
        # Headers and body may arrive separately. The client must still see the
        # HTTP rejection, not a Winsock connection reset; never issue a write.
        body = b'{"jsonrpc":"2.0","id":3,"method":"tools/list"}'
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.putrequest("POST", "/mcp")
            connection.putheader("Origin", "https://example.test")
            connection.putheader("Content-Type", "application/json")
            connection.putheader("Content-Length", str(len(body)))
            connection.endheaders()
            time.sleep(.03)
            connection.send(body)
            with connection.getresponse() as response:
                self.assertEqual(response.status, 403)
        finally:
            connection.close()
        self.assertEqual(service("stop").returncode, 0)
        self.assertEqual(service("status").returncode, 1)
        result = subprocess.run(exe, input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n',
                                capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        local_names = {tool["name"] for tool in json.loads(result.stdout)["result"]["tools"]}
        self.assertEqual(local_names - http_names,
                         {"xhs_profile", "xhs_messages", "xhs_reply_comment", "xhs_reply_message"})
