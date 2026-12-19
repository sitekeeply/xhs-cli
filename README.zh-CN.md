# xhs-cli

[English](README.md) | [简体中文](README.zh-CN.md)

小红书只读 CLI 和 MCP：扫码登录、按关键词搜索、阅读笔记，不发布、不点赞、不评论。浏览器登录态和 Cookie 仅在本机保管。

## 安装

使用有仓库权限的 GitHub 账号打开[私有发布页](https://github.com/sitekeeply/xhs-cli/releases)。按系统和 CPU 架构下载，用 `SHA256SUMS` 校验。

- **Windows：**完整解压 ZIP，在该目录打开 PowerShell，运行 `.\install.ps1`。新开 cmd 或 PowerShell，运行 `xhs-cli --version`。桌面的 **xhs-cli** 快捷方式打开管理 GUI。未签名的软件可能显示 Windows SmartScreen 提示。

- **macOS（Homebrew）：**准备 Homebrew 和 Python 3，用已登录的 GitHub CLI 执行 `gh repo clone sitekeeply/xhs-cli`，然后 `cd xhs-cli` 和 `bash packaging/brew-install.sh 0.0.1`。脚本下载并校验私有附件，走本机 tap，不公开任何文件。

- **Debian / Ubuntu（apt）：**下载对应 DEB，运行 `sudo apt install ./xhs-cli_0.0.1_amd64.deb`（换成实际下载的文件名）。

## CLI 与 GUI

先用 `xhs-cli --help` 查看命令。`xhs-cli login` 扫码登录，`xhs-cli whoami` 查状态，`xhs-cli search "示例" -n 20` 搜索。Windows GUI 提供本地登录和只读操作。可用 `xhs-cli self-test` 在临时登录目录中打开本地测试页，检查自带 Chromium。

## Agent Skill 与 MCP

先安装 CLI，再在 Codex 项目内运行 `gh skill install sitekeeply/xhs-cli skills/xhs-cli --agent codex --scope project`。要固定版本可加 `--pin 0.0.1`。详见 [SKILLS.md](SKILLS.md)。MCP 以 `xhs-mcp` 为 stdio 命令，无需常驻服务。

## 发布

向 `main` 提交 PR。合并触发 GitHub Actions：先测试、构建并验证安装产物，再为实际通过检查的提交发布同名 Release 和 Git tag。构建失败不发布，也不建发布分支。
