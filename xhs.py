#!/usr/bin/env python3
"""小红书 CLI：登录、阅读、个人资料、图文发布、评论和私聊。"""
import argparse, asyncio, json, os, re, sys, time
from pathlib import Path
from urllib.parse import urlparse
import xhs_actions as actions

BASE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).parent
PROFILE = Path(os.environ.get("XHS_PROFILE", Path.home() / ".xhs-cli" / "profile"))  # 登录态，勿外传
PROFILE.mkdir(parents=True, exist_ok=True)
QR_PNG = Path(os.environ.get("XHS_QR_PATH", PROFILE.parent / "login-qr.png"))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

async def context(pw, headless=True):
    kw = {}
    proxy_url = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    if proxy_url:
        u = urlparse(proxy_url)
        kw["proxy"] = {"server": f"{u.scheme}://{u.hostname}:{u.port}",
                       "username": u.username or "", "password": u.password or ""}
    engine_name = os.environ.get("XHS_BROWSER", "chromium")
    engine = getattr(pw, engine_name)
    exe = os.environ.get("XHS_BROWSER_EXE")
    if not exe:
        # 打包版自带 Chromium：./chromium/**/headless_shell|chrome|Chromium
        for cand in (BASE / "chromium").rglob("*"):
            if cand.is_file() and cand.name in ("chrome-headless-shell", "chrome-headless-shell.exe", "headless_shell", "headless_shell.exe", "chrome", "chrome.exe", "Chromium"):
                exe = str(cand); break
    if exe:
        kw["executable_path"] = exe
    try:
        return await engine.launch_persistent_context(
            str(PROFILE), headless=headless, user_agent=UA,
            viewport={"width": 1280, "height": 900}, locale="zh-CN", **kw)
    except Exception as e:
        if "Executable doesn't exist" not in str(e) and "playwright install" not in str(e):
            raise
        # 首次运行自动下载 Chromium（打包版不依赖系统 Python）
        if getattr(sys, "frozen", False):
            raise RuntimeError("Packaged Chromium is unavailable; reinstall the complete archive") from e
        import subprocess
        print("首次运行，下载 Chromium…", file=sys.stderr, flush=True)
        subprocess.run([sys.executable, "-m", "playwright", "install", "--only-shell", "chromium"],
                       stdout=sys.stderr, check=False)
        return await engine.launch_persistent_context(
            str(PROFILE), headless=headless, user_agent=UA,
            viewport={"width": 1280, "height": 900}, locale="zh-CN", **kw)

def render_qr_terminal(path, width=44):
    """解码二维码内容后按模块精确重画到终端，可直接用手机扫。"""
    from PIL import Image
    # 优先：解码 -> segno 重编码，模块 100% 准确
    try:
        import zxingcpp, segno
        results = zxingcpp.read_barcodes(Image.open(path))
        if results:
            qr = segno.make(results[0].text, error="m")
            matrix = [[bool(c) for c in row] for row in qr.matrix]
            _draw_grid(matrix)
            return
    except Exception:
        pass
    img = Image.open(path).convert("L")
    # 裁掉白边
    bbox = img.point(lambda p: 255 if p < 128 else 0).getbbox()
    if bbox:
        img = img.crop(bbox)
    # 精确采样二维码模块网格（缩放采样会糊掉模块导致扫不出）
    W, H = img.size
    best = None
    for modules in range(21, 178, 4):
        step = W / modules
        score = 0
        for my in range(modules):
            for mx in range(modules):
                cx, cy = int((mx + .5) * step), int((my + .5) * step)
                v = img.getpixel((min(cx, W-1), min(cy, H-1)))
                score += abs(v - (0 if v < 128 else 255))
        score /= modules * modules
        if best is None or score < best[0]:
            best = (score, modules)
    modules = best[1]
    step = W / modules
    grid = [[img.getpixel((min(int((mx+.5)*step), W-1),
                            min(int((my+.5)*step), H-1))) < 128
             for mx in range(modules)] for my in range(modules)]
    _draw_grid(grid)

def _draw_grid(grid):
    # ANSI 背景色画：每模块=两个空格，带 2 模块白边
    modules = len(grid)
    q = 2
    lines = []
    for y in range(-q, modules + q):
        row, cur = "", None
        for x in range(-q, modules + q):
            dark = 0 <= x < modules and 0 <= y < modules and grid[y][x]
            if dark != cur:
                row += "\033[40m" if dark else "\033[47m"
                cur = dark
            row += "  "
        lines.append(row + "\033[0m")
    print("\n".join(lines), flush=True)

def _self_link(page):
    return page.locator('.channel-list a[href*="/user/profile/"]:visible, nav a[href*="/user/profile/"]:visible').filter(
        has_text=re.compile(r"^\s*我\s*$")).first

async def _login_confirmed(page, creator=False):
    if creator:
        return page.url.startswith(actions.CREATOR + "/publish/") and await page.locator(
            ".creator-tab:visible").first.is_visible()
    return await _self_link(page).is_visible()

async def _visible_login_qr(page):
    for selector in (".qrcode-img", "img[class*=qrcode]", ".login-container canvas",
                     "[class*=login] canvas", "[class*=login] img[alt*=二维码]"):
        el = page.locator(selector).first
        if await el.is_visible():
            return el
    # The creator login toggle is itself a small image.
    for image in await page.locator(".sso-login-wrapper img:visible").all():
        box = await image.bounding_box()
        if box and min(box["height"], box["width"]) >= 120:
            return image
    return None

async def cmd_login(args):
    from playwright.async_api import async_playwright
    cancel_path = os.environ.get("XHS_LOGIN_CANCEL")
    gui = args.gui
    print("正在打开小红书官方登录页…", flush=True)
    async with async_playwright() as pw:
        try:
            ctx = await asyncio.wait_for(context(pw), timeout=25)
        except Exception:
            print("无法启动浏览器，请验证安装后重试。", flush=True)
            return 1
        try:
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            actions.watch_limits(page)
            try:
                await page.goto(actions.PUBLISH if args.creator else actions.WEB + "/explore",
                                wait_until="domcontentloaded", timeout=25000)
            except Exception:
                print("无法加载小红书登录页，请检查网络后重试。", flush=True)
                return 1
            await actions.check_page(page)
            if await _login_confirmed(page, args.creator):
                print("已是登录状态。", flush=True)
                return 0
            try:
                if args.creator and not await _visible_login_qr(page):
                    await page.locator(".sso-login-wrapper img:visible").first.click(timeout=5000)
                elif not args.creator:
                    await page.get_by_text("登录", exact=True).first.click(timeout=5000)
            except Exception:
                pass
            print("登录页已打开，正在等待可用的二维码…", flush=True)
            deadline = time.monotonic() + 180
            first_qr_deadline = time.monotonic() + 30
            previous = None
            next_refresh = 0.0
            QR_PNG.parent.mkdir(parents=True, exist_ok=True)
            while time.monotonic() < deadline:
                if cancel_path and Path(cancel_path).exists():
                    print("已取消扫码登录。", flush=True)
                    return 0
                await actions.check_page(page)
                if await _login_confirmed(page, args.creator):
                    print("登录成功，登录态已保存。", flush=True)
                    return 0
                now = time.monotonic()
                if now >= next_refresh:
                    next_refresh = now + 2
                    try:
                        expired = page.get_by_text("二维码已过期", exact=False).first
                        if await expired.is_visible():
                            refresh = page.get_by_text("点击刷新", exact=True).first
                            if await refresh.is_visible():
                                await refresh.click(timeout=1500)
                        el = await _visible_login_qr(page)
                        if el is not None:
                            png = await el.screenshot(timeout=3000)
                            if png != previous:
                                tmp = QR_PNG.with_name(QR_PNG.name + ".tmp")
                                tmp.write_bytes(png)
                                tmp.replace(QR_PNG)
                                print("二维码已更新，请用小红书 APP 扫码。", flush=True)
                                if not gui:
                                    render_qr_terminal(QR_PNG)
                                previous = png
                    except Exception:
                        # A changing login page can detach its QR element; try again briefly.
                        pass
                if previous is None and now >= first_qr_deadline:
                    print("登录页没有显示可用二维码，请在官方客户端确认网络或登录要求后重试。", flush=True)
                    return 1
                await asyncio.sleep(0.5)
            print("等待扫码确认超时，点击扫码登录可重试。", flush=True)
            return 1
        finally:
            try:
                await asyncio.wait_for(ctx.close(), timeout=8)
            except Exception:
                pass

async def _logged_in(ctx, url=actions.WEB + "/explore"):
    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    actions.watch_limits(page)
    await actions.visit(page, url)
    for _ in range(32):
        await actions.check_page(page)
        if await _login_confirmed(page):
            return True
        if await page.locator(".login-container:visible, .login-modal:visible").count():
            break
        await asyncio.sleep(0.25)
    return False

async def cmd_whoami(args):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw, await context(pw) as ctx:
        print(json.dumps({"logged_in": await _logged_in(ctx)}, ensure_ascii=False))

async def cmd_search(args):
    from urllib.parse import quote
    if not args.keyword.strip() or args.limit < 1 or args.scroll < 0:
        raise actions.ActionError("invalid_search", "关键词不能为空，条数须大于零，滚动次数不能为负。")
    from playwright.async_api import async_playwright
    url = f"{actions.WEB}/search_result?keyword={quote(args.keyword.strip(), safe='')}&source=web_search_result_notes"
    async with async_playwright() as pw, await context(pw) as ctx:
        # Check the signed-in navigation on the results page itself.
        if not await _logged_in(ctx, url):
            raise actions.ActionError("login_required", "请先运行 xhs-cli login 扫码登录。")
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.wait_for_timeout(3500)
        await actions.check_page(page)
        previous_count = 0
        for _ in range(args.scroll):
            count = await page.locator("section.note-item, div.note-item").count()
            if count >= args.limit or count <= previous_count:
                break
            previous_count = count
            await page.mouse.wheel(0, 2400); await page.wait_for_timeout(1500)
            await actions.check_page(page)
        items = await page.evaluate("""() => {
          const out = [];
          document.querySelectorAll('section.note-item, div.note-item').forEach(el => {
            const a = el.querySelector('a[href*="/explore/"], a[href*="/search_result/"]');
            const title = el.querySelector('.title, a.title, span')?.innerText?.trim();
            const like = el.querySelector('.like-wrapper .count, .like-count')?.innerText?.trim();
            const author = el.querySelector('.author .name, .author-wrapper .name')?.innerText?.trim();
            if (a && title) out.push({title, likes: like || null, author: author || null,
              url: a.href.startsWith('http') ? a.href : 'https://www.xiaohongshu.com' + a.getAttribute('href')});
          });
          return out;
        }""")
        # 从页面状态里取每条笔记的 xsec_token，拼完整链接并缓存，read 只给 id 即可
        tokens = await page.evaluate("""() => {
          const map = {};
          try {
            const feeds = window.__INITIAL_STATE__.search.feeds._rawValue || [];
            feeds.forEach(f => { if (f.id && f.xsecToken) map[f.id] = f.xsecToken; });
          } catch (e) {}
          return map;
        }""")
        seen, uniq = set(), []
        for it in items:
            nid = it["url"].rstrip("/").split("/")[-1].split("?")[0]
            it["id"] = nid
            if nid in tokens:
                it["xsec_token"] = tokens[nid]
                it["url"] = (f"https://www.xiaohongshu.com/explore/{nid}"
                             f"?xsec_token={tokens[nid]}&xsec_source=pc_search")
            if it["url"] not in seen:
                seen.add(it["url"]); uniq.append(it)
        cache = PROFILE.parent / "tokens.json"
        old = {}
        if cache.exists():
            try: old = json.loads(cache.read_text())
            except Exception: old = {}
        old.update(tokens)
        cache.write_text(json.dumps(old))
        print(json.dumps({"ok": True, "keyword": args.keyword,
                          "count": len(uniq[:args.limit]), "notes": uniq[:args.limit]},
                         ensure_ascii=False, indent=1))

def note_url(value):
    # 只给笔记 id 也行：token 从 search 缓存里取；完整链接原样用
    value = value.strip()
    if value.startswith(("https://xhslink.com/", "http://xhslink.com/")):
        return value.replace("http://", "https://", 1)
    nid = actions.note_id(value)
    if value.startswith("https://"):
        return value
    try:
        token = json.loads((PROFILE.parent / "tokens.json").read_text()).get(nid)
    except (OSError, ValueError, AttributeError):
        token = None
    url = f"{actions.WEB}/explore/{nid}"
    if token:
        url += f"?xsec_token={token}&xsec_source=pc_search"
    return url

async def cmd_read(args):
    from playwright.async_api import async_playwright
    url = note_url(args.url)
    async with async_playwright() as pw, await context(pw) as ctx:
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        actions.watch_limits(page)
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(3500)
        await actions.check_page(page)
        actions.note_id(page.url)
        data = await page.evaluate("""() => {
          const t = s => document.querySelector(s)?.innerText?.trim() || null;
          const imgs = [...document.querySelectorAll('.note-slider img, .media-container img')]
            .map(i => i.src).filter(Boolean);
          const comments = [...document.querySelectorAll('.comment-item .content, .comments-el .content')]
            .slice(0, 20).map(e => e.innerText.trim()).filter(Boolean);
          return {title: t('#detail-title') || t('.title'),
                  author: t('.author-wrapper .name') || t('.username'),
                  body: t('#detail-desc') || t('.desc'),
                  likes: t('.like-wrapper .count'),
                  collects: t('.collect-wrapper .count'),
                  comments_count: t('.chat-wrapper .count'),
                  images: imgs, comments};
        }""")
        data["comment_items"] = await actions.comment_items(page)
        print(json.dumps({"ok": True, "url": page.url, **data}, ensure_ascii=False, indent=1))

async def cmd_account(args):
    if args.cmd != "post":
        return await _account(args)
    trace = actions.PostTrace()
    try:
        return await _account(args, trace)
    except actions.ActionError as exc:
        exc.diagnostic = trace.report(exc)
        raise
    except Exception as exc:
        error = actions.ActionError("unavailable", "操作失败，请检查 diagnostic；提交状态不明时请勿重试。")
        error.diagnostic = trace.report(exc)
        raise error from exc


async def _account(args, trace=None):
    action = actions.prepare(args)
    if action:
        if not args.confirm:
            print(json.dumps({"ok": True, "status": "preview", **action}, ensure_ascii=False))
            return
        if trace:
            trace.mark("submission_guard")
        actions.check_submission(PROFILE, action)

    def reserve():
        actions.check_submission(PROFILE, action, reserve=True)

    if trace:
        trace.mark("browser_start")
    from playwright.async_api import async_playwright
    async with async_playwright() as pw, await context(pw) as ctx:
        if trace:
            trace.mark("open_page")
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        page.set_default_timeout(10000)
        page.set_default_navigation_timeout(25000)
        if args.cmd == "post":
            actions.watch_limits(page)
            result = await actions.publish(page, args, reserve, trace)
        else:
            if not await _logged_in(ctx):
                raise actions.ActionError("login_required", "请先运行 xhs-cli login 扫码登录。")
            if args.cmd == "profile":
                result = await actions.profile(page, await _self_link(page).get_attribute("href"))
            elif args.cmd == "reply-comment":
                result = await actions.reply_comment(page, args, note_url(args.url), reserve)
            else:
                result = await actions.messages(page, args, reserve)
        if trace:
            trace.mark("close_browser")
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=1))

async def check_publish_entry(_args):
    """Independent entry-only diagnostic; cannot accept note content, images or confirmation."""
    trace = actions.PostTrace()
    trace.mark("browser_start")
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as pw, await context(pw) as ctx:
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            page.set_default_navigation_timeout(25000)
            actions.watch_limits(page)
            result = await actions.inspect_publish_entry(page, trace)
    except actions.ActionError as exc:
        exc.diagnostic = trace.report(exc)
        raise
    except Exception as exc:
        error = actions.ActionError("unavailable", "未能检查发布页入口；未尝试发布。")
        error.diagnostic = trace.report(exc)
        raise error from exc
    print(json.dumps({"ok": True, **result}, ensure_ascii=False))


async def smoke_browser(_args):
    import tempfile
    from playwright.async_api import async_playwright
    global PROFILE
    with tempfile.TemporaryDirectory(prefix="xhs-offline-") as home:
        PROFILE = Path(home)
        async with async_playwright() as pw:
            ctx = await context(pw)
            try:
                page = ctx.pages[0] if ctx.pages else await ctx.new_page()
                await page.set_content("<title>offline check</title>")
                if await page.title() != "offline check":
                    raise RuntimeError("Bundled browser did not render fixture")
            finally:
                await ctx.close()

def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="xhs-cli", description="小红书 CLI（发布与回复默认只预览）",
                                 allow_abbrev=False)
    version_file = Path(__file__).with_name("VERSION")
    ap.add_argument("--version", action="version", version="xhs-cli " + version_file.read_text(encoding="ascii").strip())
    sub = ap.add_subparsers(dest="cmd", required=True)
    login = sub.add_parser("login", help="扫码登录（二维码存 login-qr.png）")
    login.add_argument("--gui", action="store_true", help=argparse.SUPPRESS)
    login.add_argument("--creator", action="store_true", help="登录创作服务平台，用于发帖")
    sub.add_parser("whoami", help="检查登录状态")
    s = sub.add_parser("search", help="关键词搜索笔记")
    s.add_argument("keyword"); s.add_argument("-n", "--limit", type=int, default=20)
    s.add_argument("--scroll", type=int, default=0, help="最多滚动加载次数，默认只读取首屏")
    r = sub.add_parser("read", help="查看笔记详情")
    r.add_argument("url")
    actions.add_commands(sub)
    for parser in sub.choices.values():
        parser.allow_abbrev = False
    sub.add_parser("self-test", help="Run an offline browser check with a temporary profile")
    sub.add_parser("check-publish-page", help="仅检查创作平台上传图文入口；不上传、不输入正文、不提交")
    args = ap.parse_args()
    fn = {"login": cmd_login, "whoami": cmd_whoami, "search": cmd_search,
          "read": cmd_read, "self-test": smoke_browser, "check-publish-page": check_publish_entry}.get(args.cmd, cmd_account)
    try:
        result = asyncio.run(fn(args))
    except actions.ActionError as exc:
        payload = {"ok": False, "code": exc.code, "msg": str(exc)}
        if hasattr(exc, "diagnostic"):
            payload["diagnostic"] = exc.diagnostic
        print(json.dumps(payload, ensure_ascii=False))
        return 1
    except Exception:
        if fn != cmd_account:
            raise
        print(json.dumps({"ok": False, "code": "unavailable",
                          "msg": "无法完成操作，请检查浏览器、登录状态和页面。提交结果请在官方客户端核实。"},
                         ensure_ascii=False))
        return 1
    return result if isinstance(result, int) else 0

if __name__ == "__main__":
    raise SystemExit(main())
