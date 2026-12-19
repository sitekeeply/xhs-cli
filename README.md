# xhs-cli 只读 CLI + MCP

小红书只读工具：扫码登录、关键词搜索、查看笔记。**没有发布/点赞/评论功能。**

原理：Playwright 驱动一个持久化浏览器 profile，扫码登录一次，登录态存在本地 `~/.xhs-cli/profile`；搜索和查看都是打开网页读页面内容，不逆向接口签名。建议装在能正常访问小红书的机器上，登录态只存本地。

## 安装

Release 为私有，先用已有仓库权限的 GitHub 账号登录。下载后可按同一 Release 的 SHA256SUMS 校验。Agent 安装见 [SKILLS.md](SKILLS.md)。

- **Windows**：下载并完整解压对应架构 ZIP；用 PowerShell 运行解压目录的 install.ps1，安装后重开 cmd 或 PowerShell，再运行 xhs-cli --version。桌面 xhs-cli 快捷方式打开管理 GUI。未签名程序可能显示 SmartScreen 提示。
- **macOS · Homebrew**：使用有权限的 gh 克隆私有仓库后，进入目录运行 bash packaging/brew-install.sh 0.0.1。脚本下载对应架构的私有 Release 包、验 SHA-256，并使用本机 Homebrew tap 安装；不会创建公共 tap。
- **Linux · Debian/Ubuntu**：下载 xhs-cli_0.0.1_amd64.deb，运行 sudo apt install ./xhs-cli_0.0.1_amd64.deb。示例版本需与实际附件一致。

## 使用

```bash
xhs-cli login                 # 控制台显示二维码，扫码后阻塞到登录成功（过期自动刷新）
xhs-cli whoami                # 检查登录状态
xhs-cli search 独立站 -n 20    # 关键词搜索，返回标题/作者/点赞/id/完整链接
xhs-cli read <笔记id>          # 只给 id 即可（需先 search 到过，token 已缓存）
xhs-cli read "<完整链接>"      # 或给带 xsec_token 的完整链接
```

## MCP

安装后可在 MCP 客户端中把命令设为 `xhs-mcp`，使用 stdio，不需要常驻服务。源码运行可用 `python mcp_server.py`。仅提供搜索、阅读和查看登录状态。

## 注意
- 登录态目录里是 cookie，不要外传、不要提交 git。
- 只读、低频使用；账号风险自担，建议用小号。
