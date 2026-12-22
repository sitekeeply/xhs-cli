# xhs-cli

[English](README.md) | [简体中文](README.zh-CN.md)

本项目采用 [MIT + NO CLAUDE 许可证（MITNC-1.0）](https://github.com/sitekeeply/xhs-cli/blob/main/LICENSE)。

小红书 CLI 和 MCP 支持扫码登录、搜索和阅读笔记、查看自己的资料、发布图文、回复评论、查询和回复一对一私聊。浏览器登录态和 Cookie 保存在本机。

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

手动安装 macOS 压缩包时，请保留完整目录。`xhs-cli` 和 `xhs-mcp` 需要同级的 `_xhs-cli`、`_xhs-mcp` 和 `chromium` 文件夹。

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

### 个人资料、笔记和私聊

```bash
xhs-cli profile
xhs-cli read "笔记完整链接"
xhs-cli messages -n 10
xhs-cli messages "会话ID" -n 20
```

`profile` 从“我”进入个人主页，返回昵称、小红书号、简介、关注、粉丝、获赞与收藏及已加载的笔记。用 `notes[].url` 读取笔记，保留链接的查询参数。`read` 保留原有的 `comments` 文本列表，新增 `comment_items`，可用其中 `replyable` 为真的评论 ID 回复。

`messages` 列出网页已加载的一对一会话，使用 `conversations[].id` 查最近消息或回复。打开会话可能标为已读。没有网页“消息”入口、看不到目标会话或需要验证时，请使用官方客户端。命令不会展开群聊和陌生人收件箱。

### 发帖与回复

以下命令默认只在本机预览，不上传文件、不打开会话。核对目标、内容和图片后，在对应命令末尾加 `--confirm` 提交一次。

```bash
xhs-cli post --title "周末散步" --content "河边的晚霞" --image "./sunset.jpg"
xhs-cli reply-comment "笔记完整链接" "评论ID" --content "谢谢你的建议！"
xhs-cli reply-message "会话ID" --content "周六可以。"
```

发帖使用创作服务平台的登录账号。如果提示登录，请用 `xhs-cli login --creator` 扫码并确认账号。可重复指定 `--image`，支持本地 JPG、PNG、WebP。省略时调用网页“文字配图”制作标题封面，账号未开放该功能时请提供图片。确认后图片可能在最终提交前上传到平台。`submitted` 表示平台显示提交成功，审核状态以平台为准。

仅自己可见的笔记请在预览和提交时都加 `--private`（MCP 用 `"private": true`）。工具会在提交前核对页面的可见范围，无法确认就停止。省略时沿用页面设置，可能公开发布。正文支持多段落、空行和 `#话题` 原文，工具不会自动选中候选话题。

同一浏览器配置下，两次提交至少间隔 30 秒，24 小时内拦截向同一目标重复提交相同内容的尝试。提交记录仅保留时间和摘要。这些是本地保护设置，不能保证账号免受限制。检测到验证提示、限流或账号限制会停止。收到 `unconfirmed` 或超时请先在官方客户端查结果，工具不会自动重发。

在运行机器上可用 `xhs-cli check-publish-page` 检查创作平台图文入口（需要已有创作平台登录）。它只确认或切换可操作的「上传图文」页签并统计下一步入口，不输入笔记、不上传、不点击发布，也不表示平台已经接受投稿。两个标签都可操作时将停止，不会任取一个。

## Agent Skill 与 MCP

先安装 CLI，再在 Codex 项目内运行 `gh skill install sitekeeply/xhs-cli skills/xhs-cli --agent codex --scope project`。要固定版本可加 `--pin <release-tag>`。详见 [SKILLS.md](SKILLS.md)。MCP 以 `xhs-mcp` 为 stdio 命令，无需常驻服务。

本机 stdio 提供 `xhs_profile`、`xhs_messages`、`xhs_post`、`xhs_reply_comment`、`xhs_reply_message`。发帖与回复默认预览，只有布尔值 `confirm=true` 才会提交。两种 HTTP 服务都提供原有的 `xhs_search`、`xhs_read`、`xhs_whoami`，并新增 **`xhs_post`**。**没有鉴权：任何能连上端口的设备都能用已登录账号发帖。** 仅限可信私有网络，不要暴露到公网。`confirm` 不是访问控制。

HTTP 配图要先复制到**服务主机**。默认使用服务账号的 `~/xhs-media/`，目录不存在时请先创建。启动前可用 `XHS_HTTP_MEDIA_DIR` 指定其他目录。只放允许发布的 JPG、PNG、WebP 文件。HTTP 不会从客户端上传图片，也不能读取目录外的文件。

例如，将 `cover.jpg` 放入素材目录后，用以下参数调用 `xhs_post` 预览。

```json
{"title":"周末散步","content":"河边的晚霞\n\n#散步","images":["cover.jpg"],"private":true}
```

核对预览后，保留原参数并添加 `"confirm": true` 提交一次。省略 `images` 时使用文字配图。个人资料、私信与回复仍只通过 stdio 提供。

## 发布

在 GitHub Actions 中选择 `test` 或 `Release CLI`，点击「运行工作流」。推送代码和合并拉取请求不会自动运行。发布时选择 `main`，默认递增补丁版本。当前提交对应的已合并拉取请求可通过 `release:minor` 或 `release:major` 指定版本增幅，不能同时使用两个标签。平台测试、打包和安装验证通过后，工作流为该提交创建版本标签并发布。

### 常驻 MCP（可选）

使用已安装的 `xhs-mcp service start` 启动，退出终端后继续运行。Agent 的 Streamable HTTP URL：`http://<运行机器的IP>:18060/mcp`。默认监听 `0.0.0.0`；可访问端口的任何设备都能直接调用，不建议暴露到公网。

```sh
xhs-mcp service status
xhs-mcp service restart
xhs-mcp service stop
xhs-mcp service start --host 127.0.0.1 --port 18060
```

使用自定义端口时，查看、停止或重启也需指定同一个 `--port`；重启时可重新指定 `--host`。不自动开机启动。
