# xhs-cli

[English](README.md) | [简体中文](README.zh-CN.md)

A read-only Xiaohongshu CLI and MCP server for QR-code sign-in, keyword search, and reading notes. It does not post, like, or comment. Keep the local browser profile and its cookies private.

## Install

Use a GitHub account with access to the private [releases](https://github.com/sitekeeply/xhs-cli/releases). Match the OS and CPU architecture, then check the asset against `SHA256SUMS`.

- **Windows:** Extract the whole ZIP, open PowerShell in that folder, and run `.\install.ps1`. Open a new Command Prompt or PowerShell and run `xhs-cli --version`. The desktop **xhs-cli** shortcut opens the management GUI. Unsigned builds can show a Windows SmartScreen warning.

- **macOS (Homebrew):** With Homebrew, Python 3, and an authenticated GitHub CLI, run `gh repo clone sitekeeply/xhs-cli`, then `cd xhs-cli` and `bash packaging/brew-install.sh 0.0.1`. The script verifies and installs the authenticated asset with a local tap; nothing is made public.

- **Debian / Ubuntu (apt):** Download the matching DEB and run `sudo apt install ./xhs-cli_0.0.1_amd64.deb` (substitute the actual filename).

## CLI and GUI

Start with `xhs-cli --help`. Use `xhs-cli login` to sign in, `xhs-cli whoami` to check status, and `xhs-cli search "example" -n 20` to search. The Windows GUI offers local sign-in and read-only controls. The optional `xhs-cli self-test` checks bundled Chromium using a temporary profile and a local page.

## Agent skill and MCP

Install the CLI first. In your Codex project run `gh skill install sitekeeply/xhs-cli skills/xhs-cli --agent codex --scope project`. To pin a version, add `--pin 0.0.1`. See [SKILLS.md](SKILLS.md). For MCP, configure `xhs-mcp` as a stdio command; it does not require a background service.

## Releases

Open a PR against `main`. A merged PR triggers GitHub Actions: test, build and smoke-test packages, then publish the GitHub Release and its matching tag for the tested commit. Failed builds publish neither. No release branch is created.
