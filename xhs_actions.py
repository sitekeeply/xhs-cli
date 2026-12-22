"""Account operations on Xiaohongshu's visible web UI."""
import asyncio
import hashlib
import json
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlparse

WEB = "https://www.xiaohongshu.com"
CREATOR = "https://creator.xiaohongshu.com"
PUBLISH = CREATOR + "/publish/publish?source=official"
MIN_INTERVAL = 30
DUPLICATE_WINDOW = 24 * 3600
ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
NOTE_PATH = re.compile(r"/(?:explore|search_result|discovery/item|user/profile/[\w-]+)/([A-Za-z0-9_-]{1,128})/?")
CONVERSATION = '.xhs-im-conv-item[data-conv-kind="c2c"][data-conv-id]'
CHAT = ".xhs-im-chat-window"
NOTICE = ".reds-toast, .xhs-im-toast, [role=alert], [role=dialog], .d-message, .el-message"
RISK = re.compile(r"安全限制|安全验证|访问验证|滑块验证|请完成验证|过于频繁|"
                  r"(?:操作|搜索|访问|请求)(?:太|过)?频繁|网络存在风险|账号安全提醒|"
                  r"异常访问|账号异常|账号被封|账号受限|禁止发布|暂时无法发送")


class ActionError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class PostTrace:
    """Only emit fixed labels; Playwright messages can contain the post, paths or tokens."""

    def __init__(self):
        self.stage = "validate_input"
        self.submission = "not_attempted"
        self.page = None

    def mark(self, stage):
        self.stage = stage

    def report(self, exc):
        cause = exc.__cause__ if isinstance(exc, ActionError) and exc.__cause__ else exc
        # Do not serialize arbitrary exception messages, traceback, page contents or URL.
        name = type(cause).__name__
        allowed = {"TimeoutError", "Error", "TargetClosedError", "ModuleNotFoundError",
                   "FileNotFoundError", "PermissionError", "OperationalError", "RuntimeError",
                   "AttributeError", "ValueError", "TypeError", "OSError", "ActionError"}
        kind = name if name in allowed else "OtherError"
        reason = "timeout" if name == "TimeoutError" else "unknown"
        if isinstance(exc, ActionError) and exc.code == "ambiguous_image_tab":
            reason = "locator_not_unique"
        if name in {"Error", "RuntimeError", "TargetClosedError"}:
            msg = str(cause)
            for fragment, label in (("strict mode violation", "locator_not_unique"),
                                    ("executable doesn't exist", "missing_browser"),
                                    ("packaged chromium is unavailable", "missing_browser"),
                                    ("target page, context or browser has been closed", "browser_closed"),
                                    ("net::err_", "navigation_failed")):
                if fragment in msg.lower():
                    reason = label
                    break
        route = "not_open"
        if self.page is not None:
            try:
                u = urlparse(self.page.url)
                if u.hostname != "creator.xiaohongshu.com":
                    route = "outside_creator" if u.hostname else "not_open"
                elif u.path.startswith("/login"):
                    route = "creator_login"
                elif u.path.rstrip("/") == "/publish/publish":
                    route = "creator_editor"
                elif u.path.rstrip("/") == "/publish/success":
                    route = "creator_success"
                else:
                    route = "other_creator_page"
            except Exception:
                route = "unknown"
        return dict(stage=self.stage, exception=kind, reason=reason, page=route,
                    submission=self.submission)


def add_commands(sub):
    sub.add_parser("profile", help="查看自己的个人资料和已加载的笔记")
    messages = sub.add_parser("messages", help="查询私聊列表或指定会话的最近消息（打开会话可能标为已读）")
    messages.add_argument("conversation_id", nargs="?", help="不填则列出一对一会话")
    messages.add_argument("-n", "--limit", type=int, default=20, help="最多返回条数（1–100）")
    post = sub.add_parser("post", help="发布图文笔记（默认仅本地预览）")
    post.add_argument("--title", required=True, help="笔记标题")
    post.add_argument("--image", dest="images", action="append", default=[],
                      help="本地图片路径，可重复。省略时用「文字配图」生成标题封面")
    comment = sub.add_parser("reply-comment", help="回复笔记中的指定评论")
    comment.add_argument("url", help="笔记 ID 或完整小红书笔记链接")
    comment.add_argument("comment_id", help="read 返回的 comment_items[].id")
    message = sub.add_parser("reply-message", help="回复指定的一对一会话")
    message.add_argument("conversation_id", help="messages 返回的 conversations[].id")
    for parser in (post, comment, message):
        parser.add_argument("--content", required=True, help="笔记正文或回复内容")
        parser.add_argument("--confirm", action="store_true", help="确认提交一次，省略仅本地预览")


def note_id(value):
    if ID.fullmatch(value):
        return value
    url = urlparse(value)
    match = NOTE_PATH.fullmatch(url.path)
    if url.scheme != "https" or url.netloc != "www.xiaohongshu.com" or url.params or not match:
        raise ActionError("invalid_note", "请使用笔记 ID 或 www.xiaohongshu.com 的 HTTPS 笔记链接。")
    return match[1]


def prepare(args):
    """Validate and preview locally, before launching a browser or uploading files."""
    if args.cmd == "profile":
        return {}
    if args.cmd in ("messages", "reply-message"):
        cid = args.conversation_id
        if cid is not None and not re.fullmatch(r"[A-Za-z0-9_:.@-]{1,200}", cid):
            raise ActionError("invalid_id", "请使用 messages 返回的会话 ID。")
        if args.cmd == "messages":
            if not 1 <= args.limit <= 100:
                raise ActionError("invalid_limit", "条数应在 1 到 100 之间。")
            return {}
        target = {"conversation_id": cid}
    elif args.cmd == "reply-comment":
        if not ID.fullmatch(args.comment_id):
            raise ActionError("invalid_id", "请使用 read 返回的评论 ID。")
        target = {"note_id": note_id(args.url), "comment_id": args.comment_id}
    else:
        if not args.title.strip() or "\n" in args.title or "\r" in args.title:
            raise ActionError("invalid_title", "请填写非空的单行标题。")
        args.images = [str(Path(item).expanduser().resolve()) for item in args.images]
        for item in args.images:
            path = Path(item)
            if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                raise ActionError("invalid_image", "请提供存在的本地 JPG、PNG 或 WebP 图片。")
        target = {"title": args.title, "images": args.images,
                  "cover": "first_image" if args.images else "title_card"}
    if not args.content.strip():
        raise ActionError("invalid_content", "正文或回复不能为空。")
    return {"action": args.cmd, **target, "content": args.content}


def check_submission(profile, action, *, reserve=False):
    """Keep only timestamps and digests. A timeout must not cause a duplicate send."""
    fingerprint = action.copy()
    if action.get("images"):
        fingerprint["images"] = []
        for path in action["images"]:
            digest = hashlib.sha256()
            with open(path, "rb") as image:
                for chunk in iter(lambda: image.read(1024 * 1024), b""):
                    digest.update(chunk)
            fingerprint["images"].append(digest.hexdigest())
    key = hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest()
    with closing(sqlite3.connect(profile / "submissions.sqlite3")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS submissions (digest TEXT PRIMARY KEY, sent REAL)")
        now = time.time()
        db.execute("DELETE FROM submissions WHERE sent <= ?", (now - DUPLICATE_WINDOW,))
        if db.execute("SELECT 1 FROM submissions WHERE digest = ?", (key,)).fetchone():
            raise ActionError("duplicate", "24 小时内已尝试提交相同内容到同一目标，请先核对结果。")
        if db.execute("SELECT 1 FROM submissions WHERE sent > ?", (now - MIN_INTERVAL,)).fetchone():
            raise ActionError("cooldown", "本地保护已暂停提交，两次提交至少间隔 30 秒。")
        if reserve:
            db.execute("INSERT INTO submissions VALUES (?, ?)", (key, now))


def watch_limits(page):
    def observe(response):
        if response.status == 429 and (urlparse(response.url).hostname or "").endswith(".xiaohongshu.com"):
            page.xhs_limited = True
    page.on("response", observe)


async def check_page(page):
    url = urlparse(page.url)
    if getattr(page, "xhs_limited", False) or url.path.startswith(("/website-login/error", "/captcha", "/verify")):
        raise ActionError("restricted", "平台限制了本次访问，请在官方客户端核实。")
    warning = await page.evaluate("""selectors => {
      const visible = el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
      if ([...document.querySelectorAll('#captcha, .captcha-container, .verify-container, iframe[src*="captcha"]')].some(visible))
        return '安全验证';
      return [document.title, ...[...document.querySelectorAll(selectors)].filter(visible)
        .map(el => el.innerText)].join('\\n');
    }""", NOTICE + ", .error-container, .error-page, .xhs-im-chat-window__banned-footer")
    if RISK.search(warning):
        raise ActionError("restricted", "平台提示验证、限流或账号异常，已停止。请在官方客户端核实。")


async def wait_for(page, locator, message, timeout=10):
    deadline = time.monotonic() + timeout
    while True:
        await check_page(page)
        if page.url.startswith(CREATOR + "/login"):
            raise ActionError("creator_login", "创作服务平台需要登录，请运行 xhs-cli login --creator。")
        if await locator.first.is_visible():
            return
        if time.monotonic() >= deadline:
            raise ActionError("unavailable", message)
        await asyncio.sleep(0.25)


async def visit(page, url, origin=WEB):
    await page.goto(url, wait_until="domcontentloaded")
    await check_page(page)
    if not page.url.startswith(origin + "/"):
        raise ActionError("redirect", "页面跳转到了非预期站点，已停止。")


async def profile(page, href):
    url = urlparse(href)
    match = re.fullmatch(r"/user/profile/([\w-]+)/?", url.path)
    if not match:
        raise ActionError("profile_missing", "无法识别当前用户的主页。")
    await visit(page, WEB + url.path + ("?" + url.query if url.query else ""))
    await wait_for(page, page.locator(".user-name:visible"), "未能加载个人资料。")
    if urlparse(page.url).path.rstrip("/") != url.path.rstrip("/"):
        raise ActionError("profile_missing", "页面和当前用户不匹配。")
    return await page.evaluate(r"""id => {
      const text = s => document.querySelector(s)?.innerText.trim() || null;
      const counts = {};
      for (const item of document.querySelectorAll('.user-interactions > *')) {
        const label = item.querySelector('.shows')?.innerText.trim();
        if (label) counts[label] = item.querySelector('.count')?.innerText.trim();
      }
      const notes = [...document.querySelectorAll('.note-item')].map(el => {
        const a = el.querySelector('a.cover[href], a[href*="/explore/"]');
        if (!a) return null;
        const id = a.pathname.split('/').filter(Boolean).pop();
        return {id, title: el.querySelector('.title')?.innerText.trim() || null,
          url: location.origin + '/explore/' + id + a.search};
      }).filter(Boolean);
      return {user_id:id, url:location.origin+location.pathname, nickname:text('.user-name'),
        red_id:text('.user-redId')?.replace(/^小红书号\s*[:：]\s*/, '') || null,
        bio:text('.user-desc'), avatar:document.querySelector('.user-image img, img.user-image, .avatar img')?.src || null,
        following:counts['关注'] || null, followers:counts['粉丝'] || null,
        likes_and_collects:counts['获赞与收藏'] || null, notes};
    }""", match[1])


async def comment_items(page):
    return await page.locator(".comment-item[id^=comment-]").evaluate_all("""els => els.map(el => ({
      id: el.id.slice(8), author: el.querySelector('.author .name, .author-wrapper .name')?.innerText.trim(),
      content: el.querySelector('.content')?.innerText.trim() || '',
      replyable: !!el.querySelector('.interactions .reply')
    }))""")


async def fill_empty(locator, content):
    if await locator.evaluate("el => (el.value || el.innerText || '').trim()"):
        raise ActionError("draft", "输入框中已有内容，已保留草稿并停止。")
    await locator.fill(content)
    await verify_text(locator, content)


async def verify_text(locator, content):
    actual = await locator.evaluate("el => el.value ?? el.innerText")
    if actual.strip().replace("\r\n", "\n") != content.strip().replace("\r\n", "\n"):
        raise ActionError("text_mismatch", "页面内容与输入不一致，已停止。")


async def submit(page, reserve, click, receipt, trace=None):
    if trace:
        trace.mark("pre_submit")
    await check_page(page)
    if trace:
        trace.mark("reserve_submission")
    reserve()
    try:
        if trace:
            trace.submission = "unconfirmed"
            trace.mark("click_publish")
        await click()
        if trace:
            trace.mark("wait_receipt")
        await receipt()
        if trace:
            trace.submission = "confirmed"
    except Exception as exc:
        if isinstance(exc, ActionError) and exc.code == "restricted":
            raise
        raise ActionError("unconfirmed", "未能确认提交结果，请在官方客户端核对，勿重复发送。") from exc


async def reply_comment(page, args, url, reserve):
    await visit(page, url)
    if note_id(page.url) != note_id(args.url):
        raise ActionError("wrong_note", "笔记与指定目标不一致。")
    row = page.locator(f"#comment-{args.comment_id}.comment-item")
    await wait_for(page, row, "未找到这条评论，请通过 read 核对已加载的评论 ID。")
    author = (await row.locator(".author .name, .author-wrapper .name").inner_text()).strip()
    bar = page.locator(".engage-bar-container")
    await row.locator(".interactions .reply").click()
    target = bar.locator(".reply-content .reply")
    await wait_for(page, target, "未进入回复模式，已停止。")
    editor = bar.locator("#content-textarea")
    await fill_empty(editor, args.content)
    button = bar.locator("button.btn.submit")
    await button.click(trial=True)
    if (not author or (await target.inner_text()).strip() != "回复 " + author
            or note_id(page.url) != note_id(args.url) or not await row.is_visible()):
        raise ActionError("wrong_target", "当前回复对象不匹配，已停止。")
    success = page.locator(NOTICE).filter(has_text=re.compile(r"^\s*(评论|回复)成功\s*$"))
    if await success.first.is_visible():
        raise ActionError("stale_receipt", "已有成功提示，无法确认本次操作，已停止。")
    await submit(page, reserve, button.click, lambda: wait_for(page, success, "未收到评论回执。"))
    return {"comment_id": args.comment_id, "author": author, "status": "sent"}


async def chat_rows(page):
    return await page.locator(CHAT + " .chat-item[data-message-id]").evaluate_all("""els => els.map(el => {
      const bubble = el.querySelector('.chat-item__bubble');
      return {id:el.dataset.messageId, stored:!!el.dataset.storeId && el.dataset.storeId !== '0',
        mine:!!el.querySelector('.chat-item__bubble--me, .chat-item__body--right'),
        content:bubble?.innerText.trim() || el.querySelector('img[alt]')?.alt || '[非文本消息]',
        time:el.querySelector('.chat-item__time')?.innerText.trim() || null,
        failed:!!el.querySelector('.chat-item__status-btn--failed'),
        sending:!!el.querySelector('.chat-item__status-loading')};
    })""")


async def messages(page, args, reserve):
    entry = page.locator('a[href="/chat"], a[href^="/chat?"]').filter(has_text="消息")
    await wait_for(page, entry, "当前账号未显示网页版消息入口，请使用官方客户端。")
    await visit(page, WEB + "/chat")
    await wait_for(page, page.locator(".xhs-im-conv-item, .xhs-im-conv-list__empty"),
                   "会话列表未加载，或当前账号不支持网页私聊。")
    cid = args.conversation_id
    if not cid:
        rows = await page.locator(CONVERSATION).evaluate_all("""els => els.map(el => {
          const text = name => el.querySelector('.xhs-im-conv-item__'+name)?.innerText.trim();
          return {id:el.dataset.convId, name:text('name'), preview:text('summary-text') || text('summary'),
            time:text('time'), unread:text('badge') || null};
        })""")
        return {"conversations": rows[:args.limit]}
    row = page.locator(f'{CONVERSATION}[data-conv-id="{cid}"]')
    await wait_for(page, row, "未找到该一对一会话，请先用 messages 核对会话 ID。")
    name = (await row.locator(".xhs-im-conv-item__name").inner_text()).strip()
    await row.click()
    active = page.locator(f'{CONVERSATION}[data-conv-id="{cid}"].xhs-im-conv-item--active')
    header = page.locator(CHAT + "__header-name")

    async def check_target():
        if not await active.is_visible() or not name or (await header.inner_text()).strip() != name:
            raise ActionError("wrong_target", "当前私聊对象不匹配，已停止。")

    await wait_for(page, header, "会话未打开。")
    await wait_for(page, page.locator(CHAT + " .chat-item[data-message-id]"), "当前会话没有加载可见消息。")
    await check_target()
    history = await chat_rows(page)
    if args.cmd == "messages":
        return {"conversation_id": cid, "name": name, "messages": history[-args.limit:]}
    editor = page.locator(CHAT + ' .xhs-im-input-bar-editor[contenteditable="true"]')
    await fill_empty(editor, args.content)
    await check_target()
    previous = {m["id"] for m in history}

    async def receipt():
        for _ in range(40):
            await check_page(page)
            await check_target()
            for msg in reversed(await chat_rows(page)):
                if msg["id"] not in previous and msg["mine"] and msg["content"] == args.content.strip():
                    if msg["failed"]:
                        raise ActionError("failed", "消息发送失败。")
                    if msg["stored"] and not msg["sending"]:
                        return
            await asyncio.sleep(0.25)
        raise ActionError("timeout", "未收到消息回执。")

    await submit(page, reserve, lambda: editor.press("Enter"), receipt)
    return {"conversation_id": cid, "name": name, "status": "sent"}


# The creator page keeps extra tab strips mounted for alternate layouts. "Visible"
# to Playwright (a non-empty layout box) isn't sufficient for an actual pointer target.
_IMAGE_TAB = """() => Array.from(document.querySelectorAll('.header-tabs > .creator-tab')).filter(el => {
  if ((el.innerText || '').trim() !== '上传图文' ||
      el.closest('[hidden], [inert], [aria-hidden="true"], [disabled], [aria-disabled="true"]')) return false;
  for (let n = el; n; n = n.parentElement) {
    const s = getComputedStyle(n);
    if (s.display === 'none' || s.visibility !== 'visible' || Number(s.opacity) < 0.01) return false;
  }
  const r = el.getBoundingClientRect();
  const x0 = Math.max(0, r.left), x1 = Math.min(innerWidth, r.right);
  const y0 = Math.max(0, r.top), y1 = Math.min(innerHeight, r.bottom);
  if (x1 <= x0 || y1 <= y0) return false;
  const hit = document.elementFromPoint((x0 + x1) / 2, (y0 + y1) / 2);
  return hit !== null && el.contains(hit);
})"""


async def _image_tab(page, deadline):
    while True:
        await check_page(page)
        location = urlparse(page.url)
        if location.path.startswith("/login"):
            raise ActionError("creator_login", "创作服务平台需要登录；请在官方创作平台登录。")
        if location.scheme != "https" or location.netloc != "creator.xiaohongshu.com" or location.path.rstrip("/") != "/publish/publish":
            raise ActionError("wrong_page", "未在创作平台的发布页，已停止。")
        # Keep the exact node from one snapshot; never use nth() on a moving list.
        choices = await page.evaluate_handle(_IMAGE_TAB)
        try:
            count = await choices.evaluate("xs => xs.length")
            if count > 1:
                raise ActionError("ambiguous_image_tab", "找到多个可操作的上传图文标签，未点击。")
            if count == 1:
                return (await choices.get_property("0")).as_element()
        finally:
            await choices.dispose()
        if time.monotonic() >= deadline:
            raise ActionError("image_tab_unavailable", "未找到当前视窗内可操作的上传图文标签。")
        await asyncio.sleep(0.15)


async def open_image_tab(page, trace):
    trace.page = page
    trace.mark("navigate_creator")
    await visit(page, PUBLISH + "&target=image", CREATOR)
    trace.mark("select_image_tab")
    deadline = time.monotonic() + 10
    did_click = False
    while True:
        tab = await _image_tab(page, deadline)
        try:
            selected = await tab.evaluate("el => el.classList.contains('active') || el.getAttribute('aria-selected') === 'true'")
            if selected:
                return {"eligible_image_tabs": 1, "image_tab_active": True, "clicked_tab": did_click}
            if not did_click:
                await check_page(page)
                # Normal Playwright actionability checks: never force a click through an overlay.
                await tab.click(timeout=2000)
                did_click = True
        finally:
            await tab.dispose()
        if time.monotonic() >= deadline:
            raise ActionError("image_tab_unavailable", "上传图文标签未激活，已停止。")
        await asyncio.sleep(0.15)


async def inspect_publish_entry(page, trace=None):
    """Only select the image tab; no image selection, editor input or publication."""
    result = await open_image_tab(page, trace or PostTrace())
    await check_page(page)
    return {**result, "status": "entry_ready", "submission": "not_attempted",
            "image_upload_inputs": await page.locator('.upload-wrapper input.upload-input[type=file][multiple]').count(),
            "title_card_choices": await page.locator('.text2image-content:visible').count()}


async def publish(page, args, reserve, trace=None):
    trace = trace or PostTrace()
    await open_image_tab(page, trace)
    if args.images:
        trace.mark("upload_images")
        upload = page.locator('.upload-wrapper input.upload-input[type=file][multiple]')
        await check_page(page)
        await upload.set_input_files(args.images)
    else:
        trace.mark("open_cover_editor")
        await page.locator(".text2image-content").click()
        trace.mark("fill_cover_title")
        cover = page.locator('.edit-text-item-container [contenteditable="true"]:visible').first
        await fill_empty(cover, args.title)
        trace.mark("generate_cover")
        await page.locator(".edit-text-button").click()
        trace.mark("advance_cover")
        next_step = page.locator(".image-editor-container").get_by_text("下一步", exact=True)
        await wait_for(page, next_step, "文字配图未生成，请指定 --image。", timeout=30)
        await next_step.click()
    trace.mark("wait_title_editor")
    title = page.locator('input[placeholder*="标题"]:visible')
    body = page.locator('.tiptap[contenteditable=true]:visible, .ql-editor[contenteditable=true]:visible')
    await wait_for(page, title, "未进入图文编辑页面，请检查图片或登录状态。", timeout=45)
    trace.mark("fill_title")
    await fill_empty(title, args.title)
    trace.mark("fill_body")
    await fill_empty(body, args.content)
    trace.mark("locate_publish_button")
    button = page.get_by_role("button", name=re.compile(r"^发\s*布$"))
    await button.wait_for(state="visible")
    await button.click(trial=True)
    trace.mark("verify_draft")
    await verify_text(title, args.title)
    await verify_text(body, args.content)
    if not page.url.startswith(CREATOR + "/publish/publish"):
        raise ActionError("wrong_page", "发布页已变化，已停止。")
    if args.images and await page.locator(".img-preview-area .img-container").count() != len(args.images):
        raise ActionError("image_count", "页面上的图片数量与指定文件不一致，已停止。")

    async def receipt():
        await page.wait_for_url(re.compile(r"^https://creator\.xiaohongshu\.com/publish/success(?:[/?#]|$)"),
                                wait_until="domcontentloaded", timeout=30000)
        await check_page(page)

    await submit(page, reserve, button.click, receipt, trace)
    return {"status": "submitted", "title": args.title}
