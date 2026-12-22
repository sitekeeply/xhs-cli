"""Trusted-network publishing: loopback RPC and mock submission only."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request

import mcp_server as mcp


class HttpPostTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "staged"
        self.folder.mkdir()
        self.picture = self.folder / "cover.jpg"
        self.picture.write_bytes(b"offline image fixture")
        self.outside = Path(tmp.name) / "outside.jpg"
        self.outside.write_bytes(b"not staged")
        env = patch.dict(os.environ, XHS_HTTP_MEDIA_DIR=str(self.folder))
        env.start()
        self.addCleanup(env.stop)

    @staticmethod
    def request(**extra):
        return {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "xhs_post", "arguments": {"title": "Fixture", "content": "--confirm", **extra}}}

    def test_http_media_is_confined_and_private(self):
        with patch.object(mcp, "run_cli", return_value='{"ok":true,"status":"preview"}') as run:
            preview = mcp.handle(self.request(images=["cover.jpg"]))
            self.assertEqual(json.loads(preview["content"][0]["text"])["images"], ["cover.jpg"])
            self.assertNotIn(str(self.folder), str(preview))
            self.assertIn("--image=" + str(self.picture.resolve()), run.call_args.args)
            self.assertNotIn("--confirm", run.call_args.args)
            for invalid in (str(self.outside), "../outside.jpg", "missing.jpg", "bad.txt", None,
                            "//example.invalid/share/h.jpg", "https://example.invalid/h.jpg"):
                with self.subTest(image=invalid):
                    result = mcp.handle(self.request(images=[invalid], confirm=True))
                    self.assertTrue(result["isError"])
                    self.assertEqual(json.loads(result["content"][0]["text"])["code"], "invalid_image")
            self.assertEqual(run.call_count, 1)

    def test_media_instructions_and_private_preview(self):
        spec = next(t for t in mcp.handle({"method": "tools/list"})["tools"] if t["name"] == "xhs_post")
        props = spec["inputSchema"]["properties"]
        self.assertEqual(props["private"]["default"], False)
        error = mcp.handle(self.request(images=["missing.jpg"]))
        for message in (spec["description"], props["images"]["description"], error["content"][0]["text"]):
            self.assertIn("~/xhs-media/", message)
            self.assertIn("XHS_HTTP_MEDIA_DIR", message)
            self.assertIn("cover.jpg", message)
            self.assertNotIn(str(self.folder), message)

        with patch.object(mcp, "run_cli", return_value='{"ok":true,"status":"preview"}') as run:
            for invalid in ("true", 1, None, []):
                self.assertTrue(mcp.handle(self.request(private=invalid, confirm=True))["isError"])
            run.assert_not_called()
            mcp.handle(self.request(private=True))
            run.assert_called_once_with("post", "--title=Fixture", "--content=--confirm", "--private")

    def test_symlink_outside_media_is_rejected(self):
        relative = "alias.jpg"
        try:
            (self.folder / relative).symlink_to(self.outside)
        except OSError:
            if os.name != "nt":
                raise
            # Windows directory junctions don't require the symbolic-link privilege.
            outside_dir = self.outside.parent / "private"
            outside_dir.mkdir()
            self.outside.rename(outside_dir / "photo.jpg")
            alias_dir = self.folder / "alias"
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(alias_dir), str(outside_dir)],
                           capture_output=True, check=True)
            relative = "alias/photo.jpg"
        with patch.object(mcp, "run_cli") as run:
            self.assertTrue(mcp.handle(self.request(images=[relative], confirm=True))["isError"])
            run.assert_not_called()

    def test_strict_confirmation_and_uncertain_subprocess(self):
        with patch.object(mcp, "run_cli", side_effect=subprocess.TimeoutExpired("cli", 180)) as run:
            for bad in ("true", 1, None, {}, []):
                self.assertTrue(mcp.handle(self.request(confirm=bad))["isError"])
            self.assertTrue(mcp.handle(self.request(title=123))["isError"])
            self.assertTrue(mcp.handle(self.request(extra=True))["isError"])
            self.assertTrue(mcp.handle(self.request(content=chr(0)))["isError"])
            run.assert_not_called()
            result = mcp.handle(self.request(confirm=True))
            self.assertEqual(json.loads(result["content"][0]["text"])["code"], "unconfirmed")
            run.assert_called_once()
        with patch.object(mcp, "run_cli", return_value="private stderr"):
            result = mcp.handle(self.request(confirm=True))
            self.assertNotIn("private stderr", str(result))
            self.assertEqual(json.loads(result["content"][0]["text"])["code"], "unconfirmed")

    def test_legacy_http_confirm_reaches_mock_once(self):
        # Run the second HTTP entry point on an OS-assigned loopback port.
        # Bind synchronously: no readiness race or arbitrary startup deadline.
        with patch("socket.getfqdn", side_effect=AssertionError("unexpected reverse DNS")):
            server = mcp.legacy_http_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 6)
        self.addCleanup(server.shutdown)
        opener = build_opener(ProxyHandler({}))
        url = "http://127.0.0.1:%d/mcp" % server.server_port
        def rpc(req, headers=None):
            request = Request(url, headers={"Content-Type": "application/json", **(headers or {})},
                              data=json.dumps(req).encode())
            with opener.open(request, timeout=4) as response:
                return json.load(response)["result"]
        listing = rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual({t["name"] for t in listing["tools"]}, {"xhs_read", "xhs_search", "xhs_whoami", "xhs_post"})
        with patch.object(mcp, "run_cli", return_value='{"ok":true,"status":"fixture"}') as run:
            rpc(self.request(confirm=True))
            run.assert_called_once_with("post", "--title=Fixture", "--content=--confirm", "--confirm")
            for headers, expected in (({"Origin": "https://example.invalid"}, 403), ({"Content-Type": "text/plain"}, 415)):
                with self.assertRaises(HTTPError) as ctx:
                    rpc(self.request(confirm=True), headers)
                self.assertEqual(ctx.exception.code, expected)
            self.assertEqual(run.call_count, 1)
