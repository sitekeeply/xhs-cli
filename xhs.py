#!/usr/bin/env python3
"""xhs — 小红书只读 CLI：扫码登录、关键词搜索、查看笔记。无发布/互动功能。"""
import argparse, asyncio, json, os, re, sys, time
from pathlib import Path
from urllib.parse import urlparse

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
        print("首次运行，下载 Chromium…", flush=True)
        subprocess.run([sys.executable, "-m", "playwright", "install", "--only-shell", "chromium"], check=False)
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

async def _login_confirmed(page):
    # Require a rendered signed-in self link; a blank/error page is not success.
    own_profile = page.locator('a[href*="/user/profile/"]').filter(
        has_text=re.compile(r"^\s*我\s*$"))
    return await own_profile.first.is_visible()

async def _visible_login_qr(page):
    for selector in (".qrcode-img", "img[class*=qrcode]", ".login-container canvas",
                     "[class*=login] canvas", "[class*=login] img[alt*=二维码]"):
        el = page.locator(selector).first
        if await el.is_visible():
            return el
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
            try:
                await page.goto("https://www.xiaohongshu.com/explore",
                                wait_until="domcontentloaded", timeout=25000)
            except Exception:
                print("无法加载小红书登录页，请检查网络后重试。", flush=True)
                return 1
            if await _login_confirmed(page):
                print("已是登录状态。", flush=True)
                return 0
            try:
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
                if await _login_confirmed(page):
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

async def _page_logged_in(page):
    # web_session cookie 游客也有，不能用它判断；看页面是否还有登录墙
    try:
        txt = await page.evaluate("() => document.body.innerText.slice(0, 800)")
    except Exception:
        return False
    return "登录后" not in txt and "扫码" not in txt

async def _logged_in(ctx):
    page = ctx.pages[0] if ctx.pages else await ctx.new_page()
    await page.goto("https://www.xiaohongshu.com/explore", wait_until="domcontentloaded")
    await page.wait_for_timeout(3000)
    return await _page_logged_in(page)

async def cmd_whoami(args):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        ctx = await context(pw)
        print(json.dumps({"logged_in": await _logged_in(ctx)}, ensure_ascii=False))
        await ctx.close()

async def cmd_search(args):
    from playwright.async_api import async_playwright
    from urllib.parse import quote
    async with async_playwright() as pw:
        ctx = await context(pw)
        if not await _logged_in(ctx):
            print(json.dumps({"ok": False, "msg": "未登录，先运行 xhs login 扫码"}, ensure_ascii=False))
            await ctx.close(); return
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        url = f"https://www.xiaohongshu.com/search_result?keyword={quote(args.keyword)}&source=web_search_result_notes"
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(3500)
        for _ in range(max(0, args.scroll)):
            await page.mouse.wheel(0, 2400); await page.wait_for_timeout(1500)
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
        await ctx.close()

async def cmd_read(args):
    from playwright.async_api import async_playwright
    # 只给笔记 id 也行：token 从 search 缓存里取；完整链接原样用
    if args.url.startswith("http"):
        url = args.url
    else:
        nid = args.url.strip()
        token = None
        cache = PROFILE.parent / "tokens.json"
        if cache.exists():
            try: token = json.loads(cache.read_text()).get(nid)
            except Exception: pass
        url = f"https://www.xiaohongshu.com/explore/{nid}"
        if token:
            url += f"?xsec_token={token}&xsec_source=pc_search"
    async with async_playwright() as pw:
        ctx = await context(pw)
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(3500)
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
        print(json.dumps({"ok": True, "url": url, **data}, ensure_ascii=False, indent=1))
        await ctx.close()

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
    ap = argparse.ArgumentParser(prog="xhs", description="小红书只读 CLI（搜索/查看，无发布）")
    version_file = Path(__file__).with_name("VERSION")
    ap.add_argument("--version", action="version", version="xhs-cli " + version_file.read_text(encoding="ascii").strip())
    sub = ap.add_subparsers(dest="cmd", required=True)
    login = sub.add_parser("login", help="扫码登录（二维码存 login-qr.png）")
    login.add_argument("--gui", action="store_true", help=argparse.SUPPRESS)
    sub.add_parser("whoami", help="检查登录状态")
    s = sub.add_parser("search", help="关键词搜索笔记")
    s.add_argument("keyword"); s.add_argument("-n", "--limit", type=int, default=20)
    s.add_argument("--scroll", type=int, default=2, help="滚动加载次数")
    r = sub.add_parser("read", help="查看笔记详情")
    r.add_argument("url")
    sub.add_parser("self-test", help="Run an offline browser check with a temporary profile")
    args = ap.parse_args()
    fn = {"login": cmd_login, "whoami": cmd_whoami, "search": cmd_search, "read": cmd_read, "self-test": smoke_browser}[args.cmd]
    result = asyncio.run(fn(args))
    return result if isinstance(result, int) else 0

if __name__ == "__main__":
    raise SystemExit(main())
