# xhs-cli

[English](README.md) | [简体中文](README.zh-CN.md)

This project is licensed under the [MIT + NO CLAUDE License (MITNC-1.0)](https://github.com/sitekeeply/xhs-cli/blob/main/LICENSE).

A Xiaohongshu CLI and MCP server for QR sign-in, search, reading and publishing notes, viewing your own profile, replying to comments, and managing one-to-one conversations. Keep the local browser profile and its cookies private.

## Installation

These are prebuilt native executables: Windows PE, macOS Mach-O, and Linux ELF. The runtime is bundled; no system Python, pip, or virtual environment is needed.

No GitHub sign-in is needed. Choose a version and architecture on the [public Releases page](https://github.com/sitekeeply/xhs-cli/releases) and verify against that version's [SHA256SUMS](https://github.com/sitekeeply/xhs-cli/releases/latest/download/SHA256SUMS). The commands below resolve the latest release tag automatically.

### Windows x64 · MSI

Download `xhs-cli-<version>-x64.msi` from the [latest release](https://github.com/sitekeeply/xhs-cli/releases/latest), then double-click it. The installer sets PATH and creates an icon-bearing desktop GUI shortcut. Open a new Command Prompt or PowerShell when finished:

```text
xhs-cli --version
xhs-cli --help
```

Windows packages currently target x64.

### macOS · Homebrew (Apple Silicon / Intel)

The public tap selects your architecture and verifies the prebuilt archive. No CLI source checkout or GitHub sign-in is needed.

```bash
brew tap sitekeeply/tap
brew trust --cask sitekeeply/tap/xhs-cli-binary
brew install --cask sitekeeply/tap/xhs-cli-binary
xhs-cli --version
xhs-cli --help
```

The new `xhs-cli-binary` cask still installs the `xhs-cli` command. It does not alter the legacy formula or its service. The cask and the old formula cannot both link the same commands.

For manual macOS installs, keep the extracted folder intact. The executables use the adjacent `_xhs-cli`, `_xhs-mcp` and `chromium` directories.

### Linux · Debian / Ubuntu (APT)

The commands below target x86-64. The DEB currently targets x86-64 only.

```bash
repo="https://github.com/sitekeeply/xhs-cli"
release="$(curl -fsSL -o /dev/null -w '%{url_effective}' "$repo/releases/latest")"
version="${release##*/}"
curl -fLO "$repo/releases/download/$version/xhs-cli_${version}_amd64.deb"
sudo apt install "./xhs-cli_${version}_amd64.deb"
xhs-cli --version
xhs-cli --help
```

## CLI and GUI

Start with `xhs-cli --help`. Use `xhs-cli login` to sign in, `xhs-cli whoami` to check status, and `xhs-cli search "example" -n 20` to search. The Windows GUI offers local sign-in and read-only controls. The optional `xhs-cli self-test` checks bundled Chromium using a temporary profile and a local page.

### Profile, notes and direct messages

```bash
xhs-cli profile
xhs-cli read "NOTE_URL"
xhs-cli messages -n 10
xhs-cli messages "CONVERSATION_ID" -n 20
```

`profile` opens your own page and returns your name, Xiaohongshu ID, bio, following, followers, likes and saves, and currently loaded notes. Pass a full `notes[].url` to `read`, including the query string. Alongside the original `comments` text list, `comment_items` includes IDs and a `replyable` flag.

`messages` lists loaded one-to-one conversations. Use `conversations[].id` for history and replies. Opening a conversation may mark it as read. Group chats and the stranger inbox are excluded. If your account has no web inbox, the conversation is unavailable, or verification is required, use the official client.

### Publishing and replying

These commands preview locally by default, without uploading images or opening a conversation. Check the recipient, content and attachments, then append `--confirm` to the intended command to submit once.

```bash
xhs-cli post --title "Weekend walk" --content "Sunset by the river" --image "./sunset.jpg"
xhs-cli reply-comment "NOTE_URL" "COMMENT_ID" --content "Thanks for the suggestion!"
xhs-cli reply-message "CONVERSATION_ID" --content "Saturday works for me."
```

Publishing uses the account signed in to the creator platform. If prompted, run `xhs-cli login --creator` and check the account before scanning. Repeat `--image` for additional local JPG, PNG or WebP files. Omitting images uses the web editor’s 文字配图 feature to create a title card if available. Confirmed operations may upload images before final submission. A `submitted` result indicates a successful submission, with moderation pending as applicable.

For a post visible only to you, include `--private` in both preview and submission (MCP uses `"private": true`). The CLI verifies the creator’s visibility setting before submission and stops if it cannot confirm it. Otherwise it keeps the page setting, which may be public. Body checks preserve paragraphs, blank lines and literal `#hashtags`. The CLI does not select suggested topics.

The CLI enforces 30 seconds between submission attempts per browser profile and blocks identical attempts to the same target for 24 hours. Its local submission log stores timestamps and digests only. These safeguards cannot guarantee uninterrupted account access. Detected verification prompts, rate limits or account restrictions stop the operation. Check the official client after a timeout or `unconfirmed` result. The CLI never automatically resends.

On the service host, `xhs-cli check-publish-page` checks the signed-in creator page. It may select the one actionable image tab, then reports which entry controls are present. It does not enter text, upload, or submit a post. Multiple actionable matches stop the check instead of choosing one arbitrarily.

## Agent skill and MCP

Install the CLI first. In your Codex project run `gh skill install sitekeeply/xhs-cli skills/xhs-cli --agent codex --scope project`. To pin a version, add `--pin <release-tag>`. See [SKILLS.md](SKILLS.md). For MCP, configure `xhs-mcp` as a stdio command. It runs without a background service.

Local stdio includes `xhs_profile`, `xhs_messages`, `xhs_post`, `xhs_reply_comment` and `xhs_reply_message`. Publishing and replies preview by default and require the boolean `confirm=true` to submit. Both HTTP endpoints expose the original `xhs_search`, `xhs_read` and `xhs_whoami` plus **`xhs_post`**. There is **no authentication**: anyone who can reach this port can publish as the signed-in account. Use only on a trusted private network, never on a public route. The confirmation flag is **not** access control.

For HTTP publishing, copy approved JPG, PNG or WebP images to the **service host** first. Create the service account’s `~/xhs-media/` directory if needed, or set `XHS_HTTP_MEDIA_DIR` before startup. HTTP cannot upload client files or read files outside that directory.

After staging `cover.jpg`, preview the post by calling `xhs_post` with these arguments.

```json
{"title":"Weekend walk","content":"Sunset by the river\n\n#walking","images":["cover.jpg"],"private":true}
```

Review the preview, then add `"confirm": true` to those same arguments to submit once. Omit `images` for a title card. Profile, messages and replies remain stdio-only.

## Releases

In GitHub Actions, select **test** or **Release CLI** and click **Run workflow**. Pushes and pull requests do not trigger workflows. For a release, select `main`. The default is a patch bump. Use either `release:minor` or `release:major` on the merged PR matching that commit to change the bump. The workflow publishes the tag and release only after platform tests, packaging and smoke tests pass.

### Optional background MCP service

Run the installed `xhs-mcp service start` to keep MCP running after closing the terminal. Agent Streamable HTTP URL: `http://<host-ip>:18060/mcp`. The default bind is `0.0.0.0`; anyone who can reach the port can invoke tools. Do not expose it to the public Internet.

```sh
xhs-mcp service status
xhs-mcp service restart
xhs-mcp service stop
xhs-mcp service start --host 127.0.0.1 --port 18060
```

Pass the same `--port` to status, stop or restart if customized; specify `--host` again on restart. This does not auto-start at boot.
