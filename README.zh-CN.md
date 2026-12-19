# xhs-cli

[English](README.md) | [简体中文](README.zh-CN.md)

小红书只读 CLI 和 MCP：扫码登录、按关键词搜索、阅读笔记，不发布、不点赞、不评论。浏览器登录态和 Cookie 仅在本机保管。

## 安装

发布包包含各平台独立可执行文件（Windows PE、macOS Mach-O、Linux ELF）。Python 运行库已内置，日常安装和运行无需单独安装 Python、pip，也不用建虚拟环境。

[私有 Releases](https://github.com/sitekeeply/xhs-cli/releases)：先用有仓库权限的 GitHub 账号登录。附件的 SHA-256 校验见同一 Release 的 `SHA256SUMS`。

### Windows x64 · MSI

下载并双击 **xhs-cli-0.0.1-x64.msi**，按安装界面操作。安装器将 CLI 加入系统 PATH，并创建带图标的桌面 **xhs-cli** 快捷方式，双击打开 GUI。也可在下载目录用 PowerShell 安装：

```powershell
msiexec.exe /i ".\xhs-cli-0.0.1-x64.msi"
```

安装完新开 cmd 或 PowerShell 验证：

```text
xhs-cli --version
xhs-cli --help
```

另有 Windows x64 ZIP，完整解压后运行 `.\install.ps1` 可做当前用户安装。安装包未签名，Windows 可能提示。

### macOS · Homebrew (Apple Silicon / Intel)

需要 Homebrew 和拥有此仓库及私有 Tap 访问权限的 GitHub 账号。先用已登录的 GitHub CLI 配置 Git 认证；Homebrew 自动选择 Apple Silicon/Intel，下载并校验预编译安装包，不拉取或编译 CLI 源码。

```bash
brew install gh  # if needed
gh auth status
gh auth setup-git
brew tap sitekeeply/private-tools
brew trust --formula sitekeeply/private-tools/xhs-cli
brew install sitekeeply/private-tools/xhs-cli
xhs-cli --version
xhs-cli --help
```

### Linux · Debian / Ubuntu (APT)

下载与系统架构一致的 DEB。下例为 x86-64：

```bash
gh auth status
gh release download 0.0.1 -R sitekeeply/xhs-cli -p xhs-cli_0.0.1_amd64.deb
sudo apt install ./xhs-cli_0.0.1_amd64.deb
xhs-cli --version
xhs-cli --help
```

当前 Linux DEB 仅提供 x86-64。

## CLI 与 GUI

先用 `xhs-cli --help` 查看命令。`xhs-cli login` 扫码登录，`xhs-cli whoami` 查状态，`xhs-cli search "示例" -n 20` 搜索。Windows GUI 提供本地登录和只读操作。可用 `xhs-cli self-test` 在临时登录目录中打开本地测试页，检查自带 Chromium。

## Agent Skill 与 MCP

先安装 CLI，再在 Codex 项目内运行 `gh skill install sitekeeply/xhs-cli skills/xhs-cli --agent codex --scope project`。要固定版本可加 `--pin 0.0.1`。详见 [SKILLS.md](SKILLS.md)。MCP 以 `xhs-mcp` 为 stdio 命令，无需常驻服务。

## 发布

向 `main` 提交 PR。合并触发 GitHub Actions：先测试、构建并验证安装产物，再为实际通过检查的提交发布同名 Release 和 Git tag。构建失败不发布，也不建发布分支。
