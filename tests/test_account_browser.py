"""Offline Playwright fixtures. Set XHS_TEST_BROWSER to a local Chromium executable."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlparse

import xhs_actions as actions

HOME = '<nav><a href="/user/profile/abc">我</a><a href="/chat">消息</a></nav>'
PROFILE = """
<div class="user-name">小雨</div><div class="user-redId">小红书号：123456</div>
<div class="user-interactions"><div><span class="count">9</span><span class="shows">粉丝</span></div></div>
<section class="note-item"><a class="cover" href="/abc/123?xsec_token=example">图</a><span class="title">笔记</span></section>
"""
NOTE = """
<div class="comment-item" id="comment-1">
  <div class="author"><a class="name">小明</a></div><div class="content">你好</div>
  <div class="interactions"><button class="reply" onclick="document.querySelector('.reply-content').hidden=false">回复</button></div>
</div>
<div class="engage-bar-container">
  <div class="reply-content" hidden><div class="reply">回复 小明</div></div>
  <p id="content-textarea" contenteditable="true"></p>
  <button class="btn submit" onclick="document.querySelector('.reds-toast').innerText='评论成功'">发送</button>
</div><div class="reds-toast"></div>
"""
CHAT = """
<div class="xhs-im-conv-item" data-conv-id="group1" data-conv-kind="group">小林</div>
<div class="xhs-im-conv-item" data-conv-id="abc:1" data-conv-kind="c2c"
 onclick="this.classList.add('xhs-im-conv-item--active');document.querySelector('section').hidden=false">
 <span class="xhs-im-conv-item__name">小林</span><span class="xhs-im-conv-item__summary-text">在吗</span>
</div>
<section class="xhs-im-chat-window" hidden>
 <span class="xhs-im-chat-window__header-name">小林</span>
 <div class="chat-item" data-message-id="old"><span class="chat-item__bubble">在吗</span></div>
 <div class="xhs-im-input-bar-editor" contenteditable="true" onkeydown="send(event)"></div>
</section>
<script>
function send(event) {
 if (event.key !== 'Enter') return;
 event.preventDefault();
 let item = document.createElement('div');
 item.className='chat-item'; item.dataset.messageId='new';
 item.innerHTML='<span class="chat-item__bubble chat-item__bubble--me"></span>';
 item.firstChild.innerText=event.target.innerText;
 document.querySelector('section').append(item);
 setTimeout(()=>item.dataset.storeId='43',50);
}
</script>
"""
ORIGINAL_TAB = '<div class="header-tabs"><div class="creator-tab active">上传图文</div></div>'
PUBLISH = """
<div class="header-tabs"><div class="creator-tab active">上传图文</div></div>
<div class="upload-wrapper"><input class="upload-input" type="file" multiple
 onchange="document.querySelector('main').hidden=false"></div>
<button class="text2image-content" onclick="document.querySelector('article').hidden=false">文字配图</button>
<article class="edit-text-item-container" hidden>
  <div contenteditable="true"></div>
  <button class="edit-text-button" onclick="document.querySelector('aside').hidden=false">生成图片</button>
</article>
<aside class="image-editor-container" hidden>
  <button onclick="document.querySelector('main').hidden=false">下一步</button>
</aside>
<main hidden>
 <div class="img-preview-area"><div class="img-container"></div></div>
 <input placeholder="填写标题会有更多赞哦">
 <div class="tiptap" contenteditable="true"></div>
 <button onclick="if (document.querySelector('.tiptap').innerText==='正文') location.href='/publish/success'">发布</button>
</main>
"""


@unittest.skipUnless(os.environ.get("XHS_TEST_BROWSER"), "Set XHS_TEST_BROWSER to test local browser fixtures")
class BrowserTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from playwright.async_api import async_playwright
        pw = await async_playwright().start()
        self.addAsyncCleanup(pw.stop)
        browser = await pw.chromium.launch(executable_path=os.environ["XHS_TEST_BROWSER"])
        self.addAsyncCleanup(browser.close)
        self.page = await browser.new_page(service_workers="block")
        self.page.set_default_timeout(1500)
        actions.watch_limits(self.page)
        self.reserve = Mock()
        self.pages = {"/explore": HOME, "/user/profile/abc": PROFILE, "/explore/123": NOTE,
                      "/chat": CHAT, "/publish/publish": PUBLISH, "/publish/success": "发布成功"}

        async def local(route):
            path = urlparse(route.request.url).path
            if path == "/limited":
                await route.fulfill(status=429, body="limited")
            else:
                await route.fulfill(content_type="text/html; charset=utf-8", body=self.pages.get(path, ""))
        await self.page.route("**/*", local)

    async def test_account_uses_signed_in_profile(self):
        import io
        import json
        import tempfile
        from contextlib import redirect_stdout
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, XHS_PROFILE=tmp):
            import xhs
        with patch.object(xhs, "context", return_value=self.page.context), redirect_stdout(io.StringIO()) as out:
            await xhs.cmd_account(SimpleNamespace(cmd="profile"))
        self.assertEqual(json.loads(out.getvalue())["user_id"], "abc")

    async def test_creator_login_and_draft(self):
        await self.page.goto(actions.CREATOR + "/login")
        with self.assertRaises(actions.ActionError) as exc:
            await actions.wait_for(self.page, self.page.locator(".creator-tab"), "missing")
        self.assertEqual(exc.exception.code, "creator_login")
        await self.page.set_content('<textarea>未发送的草稿</textarea>')
        field = self.page.locator("textarea")
        with self.assertRaises(actions.ActionError) as exc:
            await actions.fill_empty(field, "新内容")
        self.assertEqual(exc.exception.code, "draft")
        self.assertEqual(await field.input_value(), "未发送的草稿")

    async def test_profile_and_comment(self):
        result = await actions.profile(self.page, "/user/profile/abc?from=sidebar")
        self.assertEqual((result["user_id"], result["red_id"], result["followers"]), ("abc", "123456", "9"))
        url = result["notes"][0]["url"]
        self.assertEqual(url, actions.WEB + "/explore/123?xsec_token=example")
        await self.page.goto(url)
        row, = await actions.comment_items(self.page)
        self.assertEqual(row, {"id": "1", "author": "小明", "content": "你好", "replyable": True})
        args = SimpleNamespace(url=url, comment_id=row["id"], content="谢谢")
        result = await actions.reply_comment(self.page, args, url, self.reserve)
        self.assertEqual(result["status"], "sent")
        self.reserve.assert_called_once()
        self.pages["/explore/123"] = NOTE.replace("回复 小明", "回复 小张")
        with self.assertRaises(actions.ActionError) as exc:
            await actions.reply_comment(self.page, args, url, self.reserve)
        self.assertEqual(exc.exception.code, "wrong_target")
        self.reserve.assert_called_once()

    async def test_conversation_and_reply(self):
        args = SimpleNamespace(cmd="messages", conversation_id=None, limit=5)
        async def run():
            await self.page.goto(actions.WEB + "/explore")
            return await actions.messages(self.page, args, self.reserve)
        rows = (await run())["conversations"]
        self.assertEqual([r["id"] for r in rows], ["abc:1"])
        args.conversation_id = rows[0]["id"]
        self.assertEqual((await run())["messages"][0]["content"], "在吗")
        self.reserve.assert_not_called()
        args.cmd, args.content = "reply-message", "在的"
        self.assertEqual((await run())["status"], "sent")
        self.reserve.assert_called_once()
        self.pages["/chat"] = CHAT.replace("header-name\">小林", "header-name\">小张")
        with self.assertRaises(actions.ActionError) as exc:
            await run()
        self.assertEqual(exc.exception.code, "wrong_target")
        self.reserve.assert_called_once()

    async def test_publish(self):
        for files in ([], [str(Path(__file__).resolve())]):
            args = SimpleNamespace(title="标题", content="正文", images=files)
            result = await actions.publish(self.page, args, self.reserve)
            self.assertEqual(result["status"], "submitted")
        self.assertEqual(self.reserve.call_count, 2)

    async def test_img_tab_replicas_and_preflight_no_effects(self):
        tabs = """
        <div class="header-tabs" style="position:fixed;left:-1900px"><div class="creator-tab active">上传图文</div></div>
        <div class="header-tabs" aria-hidden="true" style="opacity:.00001"><div class="creator-tab active">上传图文</div></div>
        <div class="header-tabs"><div class="creator-tab" onclick="window.good++;this.classList.add('active')"><span>上传图文</span></div></div>
        <script>window.good=0;window.sends=0</script>"""
        self.pages["/publish/publish"] = PUBLISH.replace(ORIGINAL_TAB,tabs)
        entry = await actions.inspect_publish_entry(self.page)
        self.assertTrue(entry["image_tab_active"])
        self.assertTrue(entry["clicked_tab"])
        self.assertEqual(entry["submission"],"not_attempted")
        self.assertEqual(await self.page.evaluate("good"),1)
        self.assertEqual(await self.page.locator('input[type=file]').evaluate("el=>el.files.length"),0)
        self.assertTrue(await self.page.locator("article").is_hidden())
        self.assertEqual(await self.page.locator(".tiptap").text_content(),"")
        self.reserve.assert_not_called()

    async def test_img_tab_blocked_overlay_or_warning_never_clicks(self):
        import time
        header = '<div class="header-tabs"><div class="creator-tab" onclick="window.tabClicks++">上传图文</div></div>'
        for guard, code in (('<div style="position:fixed;inset:0;background:white"></div>', "image_tab_unavailable"),
                            ('<div role="alert">操作频繁</div>', "restricted")):
            self.pages["/publish/publish"] = header + guard + "<script>window.tabClicks=0</script>"
            await self.page.goto(actions.PUBLISH)
            with self.assertRaises(actions.ActionError) as caught:
                await actions._image_tab(self.page, time.monotonic())
            self.assertEqual(caught.exception.code, code)
            self.assertEqual(await self.page.evaluate("tabClicks"), 0)

    async def test_img_tab_two_actionable_stop_before_change(self):
        duplicate = '<div class="header-tabs"><div class="creator-tab" onclick="window.tabClicks++">上传图文</div></div>'
        self.pages["/publish/publish"] = PUBLISH.replace(ORIGINAL_TAB, '<script>window.tabClicks=0</script>'+2*duplicate)
        args = SimpleNamespace(title="标题", content="正文", images=[])
        trace = actions.PostTrace()
        with self.assertRaises(actions.ActionError) as caught:
            await actions.publish(self.page,args,self.reserve,trace)
        self.assertEqual(caught.exception.code,"ambiguous_image_tab")
        self.assertEqual(trace.report(caught.exception)["reason"],"locator_not_unique")
        self.assertEqual(trace.submission,"not_attempted")
        self.assertEqual(await self.page.evaluate("tabClicks"),0)
        self.reserve.assert_not_called()

    async def test_stop_on_warning_and_rate_limit(self):
        for html in ('<div role="alert">操作频繁</div>', '<div id="captcha">验证</div>'):
            await self.page.set_content(html)
            with self.assertRaises(actions.ActionError) as exc:
                await actions.submit(self.page, self.reserve, None, None)
            self.assertEqual(exc.exception.code, "restricted")
        self.reserve.assert_not_called()
        for path in ("/website-login/error", "/limited"):
            with self.assertRaises(actions.ActionError) as exc:
                await actions.visit(self.page, actions.WEB + path)
            self.assertEqual(exc.exception.code, "restricted")


    async def test_publish_missing_body_stops_before_click(self):
        self.pages["/publish/publish"] = PUBLISH.replace('class="tiptap"', 'class="unexpected-editor"')
        trace = actions.PostTrace()
        with self.assertRaises(Exception) as caught:
            await actions.publish(self.page, SimpleNamespace(title="fixture",content="private-body",
                                  images=[str(Path(__file__).resolve())]), self.reserve, trace)
        self.assertEqual(trace.report(caught.exception),dict(stage="fill_body", exception="TimeoutError",
                         reason="timeout", page="creator_editor", submission="not_attempted"))
        self.reserve.assert_not_called()
