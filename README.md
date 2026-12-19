# xhs-cli 只读 CLI + MCP

小红书只读工具：扫码登录、关键词搜索、查看笔记。**没有发布/点赞/评论功能。**

原理：Playwright 驱动一个持久化浏览器 profile，扫码登录一次，登录态存在本地 `~/.xhs-cli/profile`；搜索和查看都是打开网页读页面内容，不逆向接口签名。建议装在能正常访问小红书的机器上，登录态只存本地。

## Release 安装（推荐）
下载 release 包 `xhs-cli-v0.1.0.tar.gz`，解压后：
```bash
sudo bash install.sh
xhs-cli login        # 控制台显示二维码，扫码后阻塞到登录成功
xhs-cli search 独立站
xhs-cli read "https://www.xiaohongshu.com/explore/<id>?xsec_token=<token>"
```
install.sh 把命令装到 `/usr/local/bin/xhs-cli`，并注册 systemd 服务 `xhs-mcp.service`（MCP HTTP 端口 18060，开机自启、崩溃重启）。

## 源码安装
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install --only-shell chromium
.venv/bin/python xhs.py login
```

## MCP 服务
工具：`xhs_search` / `xhs_read` / `xhs_whoami`。
- HTTP 模式：`python mcp_server.py --http 18060`，POST JSON-RPC 到 `/mcp`
- stdio 模式：`python mcp_server.py`

## 注意
- 登录态目录里是 cookie，不要外传、不要提交 git。
- 只读、低频使用；账号风险自担，建议用小号。
