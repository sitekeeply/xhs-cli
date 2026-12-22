import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, Mock, patch

import mcp_server
import xhs_actions as actions

ROOT = Path(__file__).resolve().parents[1]


class AccountTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.profile = Path(tmp.name)
        self.env = {**os.environ, "XHS_PROFILE": tmp.name, "XHS_BROWSER_EXE": "must-not-start"}

    def run_cli(self, *args, status=0):
        proc = subprocess.run([sys.executable, str(ROOT / "xhs.py"), *args], env=self.env,
                              capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(proc.returncode, status, proc.stderr or proc.stdout)
        return proc.stdout

    def test_preview_is_local(self):
        for cmd in (["post", "--title", "标题"], ["reply-comment", "note123", "c123"],
                    ["reply-message", "c2c:456"]):
            result = json.loads(self.run_cli(*cmd, "--content", "测试"))
            self.assertEqual(result["status"], "preview")
        private = json.loads(self.run_cli("post", "--title", "标题", "--content", "正文", "--private"))
        self.assertEqual(private["status"], "preview")
        self.assertIs(private["private"], True)
        self.assertEqual(list(self.profile.iterdir()), [])
        self.run_cli("reply-message", "id", "--content", "测试", "--conf", status=2)

    def test_invalid_targets_and_content(self):
        for cmd in (["post", "--title", "标题", "--image", "does-not-exist.jpg", "--content", "正文"],
                    ["reply-comment", "https://example.org/explore/a", "c", "--content", "正文"],
                    ["reply-comment", "a", "b,div", "--content", "正文"],
                    ["reply-message", '"]', "--content", "正文"],
                    ["reply-message", "id", "--content", "  "],
                    ["messages", "-n", "0"]):
            result = json.loads(self.run_cli(*cmd, status=1))
            self.assertFalse(result["ok"])
            self.assertTrue(result["code"].startswith("invalid"), result)

    def test_dedup_and_cooldown_survive_processes(self):
        action = {"action": "reply-message", "conversation_id": "cid", "content": "私信正文"}
        actions.check_submission(self.profile, action, reserve=True)
        blocked = json.loads(self.run_cli("reply-message", "cid", "--content", "私信正文", "--confirm", status=1))
        self.assertEqual(blocked["code"], "duplicate")
        self.assertNotIn("私信正文".encode(), (self.profile / "submissions.sqlite3").read_bytes())
        other = dict(action, conversation_id="xyz")
        with self.assertRaises(actions.ActionError) as result:
            actions.check_submission(self.profile, other)
        self.assertEqual(result.exception.code, "cooldown")
        now = actions.time.time()
        with patch("xhs_actions.time.time", return_value=now + 31):
            actions.check_submission(self.profile, other)
            with self.assertRaises(actions.ActionError):
                actions.check_submission(self.profile, action)
        with patch("xhs_actions.time.time", return_value=now + 86401):
            actions.check_submission(self.profile, action)

    def test_duplicate_post_uses_image_bytes(self):
        image = self.profile / "first.jpg"
        image.write_bytes(b"same image")
        action = {"action": "post", "title": "title", "content": "text", "images": [str(image)]}
        actions.check_submission(self.profile, dict(action, private=True), reserve=True)
        with self.assertRaises(actions.ActionError) as result:
            actions.check_submission(self.profile, action)
        self.assertEqual(result.exception.code, "duplicate")
        action["images"] = [str(image.rename(self.profile / "renamed.jpg"))]
        with self.assertRaises(actions.ActionError) as result:
            actions.check_submission(self.profile, action)
        self.assertEqual(result.exception.code, "duplicate")

    def test_private_tools_stdio_only(self):
        http = mcp_server.handle({"method": "tools/list"})["tools"]
        self.assertEqual({t["name"] for t in http}, {"xhs_search", "xhs_whoami", "xhs_read", "xhs_post"})
        private = {t["name"] for t in mcp_server.TOOLS if t not in http}
        self.assertEqual(private, {"xhs_profile", "xhs_messages", "xhs_reply_comment", "xhs_reply_message"})
        with patch.object(mcp_server, "run_cli") as run:
            for name in private:
                request = {"id": 7, "method": "tools/call", "params": {"name": name}}
                self.assertTrue(mcp_server.handle(request)["isError"])
            run.assert_not_called()

    def test_mcp_confirmation_and_option_injection(self):
        args = {"title": "标题", "content": "--confirm", "images": ["--confirm"]}
        request = {"id": 1, "method": "tools/call", "params": {"name": "xhs_post", "arguments": args}}
        with patch.object(mcp_server, "run_cli", return_value='{"ok":true}') as run:
            mcp_server.handle(request, stdio=True)
            run.assert_called_once_with("post", "--title=标题", "--content=--confirm", "--image=--confirm")
            args["confirm"] = "true"
            self.assertTrue(mcp_server.handle(request, stdio=True)["isError"])
            self.assertEqual(run.call_count, 1)
            args["confirm"] = True
            mcp_server.handle(request, stdio=True)
            self.assertIn("--confirm", run.call_args.args)
            request.pop("id")
            mcp_server.handle(request, stdio=True)
            self.assertEqual(run.call_count, 2)

    def test_stdio_utf8_on_non_utf8_system(self):
        request = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                   "params": {"name": "xhs_reply_message",
                              "arguments": {"conversation_id": "test", "content": "你好，周六见！"}}}
        data = '{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n' + json.dumps(request, ensure_ascii=False) + "\n"
        proc = subprocess.run([sys.executable, str(ROOT / "mcp_server.py")], input=data,
                              env={**self.env, "PYTHONIOENCODING": "cp1252"},
                              capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        listing, preview = [json.loads(line)["result"] for line in proc.stdout.splitlines()]
        self.assertIn("小红书", listing["tools"][0]["description"])
        result = json.loads(preview["content"][0]["text"])
        self.assertEqual((result["status"], result["content"]), ("preview", "你好，周六见！"))


class ReceiptTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_retry_when_result_uncertain(self):
        reserve = Mock()
        click = AsyncMock()
        with patch.object(actions, "check_page", new=AsyncMock()):
            with self.assertRaises(actions.ActionError) as result:
                await actions.submit(None, reserve, click, AsyncMock(side_effect=TimeoutError))
        self.assertEqual(result.exception.code, "unconfirmed")
        reserve.assert_called_once()
        click.assert_awaited_once()


class PostDiagnosticTests(unittest.IsolatedAsyncioTestCase):
    def test_fixture_error_text_and_url_are_not_echoed(self):
        trace = actions.PostTrace()
        trace.mark("fill_title")
        trace.page = Mock(url=actions.CREATOR + "/publish/publish?private_signature=private_token")
        report = trace.report(RuntimeError("strict mode violation: private title /private/home private_token"))
        self.assertEqual(report, dict(stage="fill_title", exception="RuntimeError",
                                      reason="locator_not_unique", page="creator_editor",
                                      submission="not_attempted"))

    async def test_missing_receipt_is_not_safe_to_repeat(self):
        trace = actions.PostTrace()
        click, reserve = AsyncMock(), Mock()
        with patch.object(actions, "check_page", new=AsyncMock()):
            with self.assertRaises(actions.ActionError) as caught:
                await actions.submit(None, reserve, click, AsyncMock(side_effect=TimeoutError("private")), trace)
        self.assertEqual(caught.exception.code, "unconfirmed")
        self.assertEqual(trace.report(caught.exception), dict(stage="wait_receipt", exception="TimeoutError",
                         reason="timeout", page="not_open", submission="unconfirmed"))
        click.assert_awaited_once()
        reserve.assert_called_once()

    def test_cli_failure_in_isolation(self):
        # -S removes site-packages, so importing Playwright fails before any network is possible.
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "XHS_PROFILE":tmp, "PYTHONPATH":""}
            p = subprocess.run([sys.executable, "-S", str(ROOT/"xhs.py"), "post", "--confirm",
                                "--title=private-title", "--content=private-body"], env=env,
                               capture_output=True, encoding="utf-8", timeout=12)
        self.assertEqual(p.returncode, 1)
        out = json.loads(p.stdout)
        self.assertEqual(out["diagnostic"], dict(stage="browser_start", exception="ModuleNotFoundError",
                         reason="unknown", page="not_open", submission="not_attempted"))
        self.assertNotIn("private-", p.stdout+p.stderr)
