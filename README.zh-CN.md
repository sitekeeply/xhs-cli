# xhs-cli

[English](README.md) | [简体中文](README.zh-CN.md)

小红书只读 CLI 和 MCP：扫码登录、按关键词搜索、阅读笔记，不发布、不点赞、不评论。浏览器登录态和 Cookie 仅在本机保管。

## 安装

预编译程序是目标平台的原生可执行文件：Windows PE、macOS Mach-O、Linux ELF。运行库已随包分发，无需装 Python、pip 或虚拟环境。

无需登录：在[公开 Releases](https://github.com/sitekeeply/xhs-cli/releases)选择版本与架构；可用同版本的 [SHA256SUMS](https://github.com/sitekeeply/xhs-cli/releases/latest/download/SHA256SUMS) 校验。下方命令会自动读取最新版 tag。

### Windows x64 · MSI

[下载最新版](https://github.com/sitekeeply/xhs-cli/releases/latest)中的 `xhs-cli-<版本>-x64.msi` 并双击。安装器设置 PATH 并创建带图标的桌面 GUI 快捷方式。安装后打开新的 cmd 或 PowerShell：

```text
xhs-cli --version
xhs-cli --help
```

目前 Windows 只提供 x64 安装包。

### macOS · Homebrew (Apple Silicon / Intel)

公开 Tap 自动选择架构并验证预编译包，不拉取 CLI 源码，无需 GitHub 登录。

```bash
brew tap sitekeeply/tap
brew trust --cask sitekeeply/tap/xhs-cli-binary
brew install --cask sitekeeply/tap/xhs-cli-binary
xhs-cli --version
xhs-cli --help
```

新的 `xhs-cli-binary` Cask安装的命令仍叫 `xhs-cli`。旧版 `xhs-cli` 公式及后台服务不受影响；新 Cask 和旧公式不能同时链接同名命令。

### Linux · Debian / Ubuntu (APT)

以下是 x86-64；当前只提供 x86-64 DEB。

```bash
repo="https://github.com/sitekeeply/xhs-cli"
release="$(curl -fsSL -o /dev/null -w '%{url_effective}' "$repo/releases/latest")"
version="${release##*/}"
curl -fLO "$repo/releases/download/$version/xhs-cli_${version}_amd64.deb"
sudo apt install "./xhs-cli_${version}_amd64.deb"
xhs-cli --version
xhs-cli --help
```

## CLI 与 GUI

先用 `xhs-cli --help` 查看命令。`xhs-cli login` 扫码登录，`xhs-cli whoami` 查状态，`xhs-cli search "示例" -n 20` 搜索。Windows GUI 提供本地登录和只读操作。可用 `xhs-cli self-test` 在临时登录目录中打开本地测试页，检查自带 Chromium。

## Agent Skill 与 MCP

先安装 CLI，再在 Codex 项目内运行 `gh skill install sitekeeply/xhs-cli skills/xhs-cli --agent codex --scope project`。要固定版本可加 `--pin <release-tag>`。详见 [SKILLS.md](SKILLS.md)。MCP 以 `xhs-mcp` 为 stdio 命令，无需常驻服务。

## 发布

合并到 `main` 后自动按 SemVer 计算版本：不加标签升补丁（例如 `1.0.0 → 1.0.1`）；加 `release:minor` 升次版本（`1.0.1 → 1.1.0`）；加 `release:major` 升大版本（`1.1.0 → 2.0.0`）。不要同时加两个标签。直接推送不触发发布；手动从 `main` 启动时沿用对应 PR 标签，无对应 PR 则升补丁。发布前必须通过平台测试、打包和安装冒烟；通过后为验证过的提交发布同名 tag 和 Release，不建发布分支。

### 常驻 MCP（可选）

使用已安装的 `xhs-mcp service start` 启动，退出终端后继续运行。Agent 的 Streamable HTTP URL：`http://<运行机器的IP>:18060/mcp`。默认监听 `0.0.0.0`；可访问端口的任何设备都能直接调用，不建议暴露到公网。

```sh
xhs-mcp service status
xhs-mcp service restart
xhs-mcp service stop
xhs-mcp service start --host 127.0.0.1 --port 18060
```

使用自定义端口时，查看、停止或重启也需指定同一个 `--port`；重启时可重新指定 `--host`。不自动开机启动。
