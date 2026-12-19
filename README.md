# xhs-cli 只读 CLI + MCP

小红书只读工具：扫码登录、关键词搜索、查看笔记。**没有发布/点赞/评论功能。**

原理：Playwright 驱动一个持久化浏览器 profile，扫码登录一次，登录态存在本地 `~/.xhs-cli/profile`；搜索和查看都是打开网页读页面内容，不逆向接口签名。建议装在能正常访问小红书的机器上，登录态只存本地。

## 安装

从 [Releases](https://github.com/sitekeeply/xhs-cli/releases) 下载对应平台的包。

### Debian / Ubuntu（apt）
```bash
sudo apt install ./xhs-cli_0.2.0_all.deb
```
自动安装 `xhs-cli` 命令和 systemd MCP 服务（`xhs-mcp.service`，开机自启）。

### Fedora / RHEL / CentOS（rpm）
```bash
sudo dnf install ./xhs-cli-0.2.0-1.noarch.rpm
# 或 sudo rpm -ivh xhs-cli-0.2.0-1.noarch.rpm
```

### 其他 Linux
```bash
tar xzf xhs-cli-v0.2.0-linux.tar.gz
cd xhs-cli-v0.2.0-linux && sudo bash install.sh
```

### macOS（Homebrew）
```bash
brew tap sitekeeply/tap
brew install xhs-cli
brew services start xhs-cli   # MCP 服务，可选
```
或手动：解压 `xhs-cli-v0.2.0-macos.tar.gz` 后 `bash install.sh`（装命令 + launchd 服务）。

### Windows
- **MSI**：双击 `xhs-cli-0.2.0.msi` 安装，装完在安装目录以管理员身份运行 `install.ps1` 建运行环境和命令。
- **ZIP**：解压 `xhs-cli-v0.2.0-windows.zip`，管理员 PowerShell 运行 `install.ps1`。

### 源码安装（任意平台，需 Python 3.10+）
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install --only-shell chromium
.venv/bin/python xhs.py login
```

## 使用

```bash
xhs-cli login                 # 控制台显示二维码，扫码后阻塞到登录成功（过期自动刷新）
xhs-cli whoami                # 检查登录状态
xhs-cli search 独立站 -n 20    # 关键词搜索，返回标题/作者/点赞/id/完整链接
xhs-cli read <笔记id>          # 只给 id 即可（需先 search 到过，token 已缓存）
xhs-cli read "<完整链接>"      # 或给带 xsec_token 的完整链接
```

## MCP 服务

工具：`xhs_search` / `xhs_read` / `xhs_whoami`（只读）。

- Linux（deb/rpm/install.sh）：systemd 服务 `xhs-mcp`，HTTP `http://<host>:18060/mcp`，POST JSON-RPC
- macOS：`brew services start xhs-cli` 或 launchd `com.xhs-cli.mcp`
- 手动：`python mcp_server.py --http 18060`（HTTP）或 `python mcp_server.py`（stdio）

## 注意
- 登录态目录里是 cookie，不要外传、不要提交 git。
- 只读、低频使用；账号风险自担，建议用小号。
