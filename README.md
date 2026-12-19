# xhs-cli

[English](README.md) | [简体中文](README.zh-CN.md)

A read-only Xiaohongshu CLI and MCP server for QR-code sign-in, keyword search, and reading notes. It does not post, like, or comment. Keep the local browser profile and its cookies private.

## Installation

These are prebuilt native executables: Windows PE, macOS Mach-O, and Linux ELF. The runtime is bundled; no system Python, pip, or virtual environment is needed.

No GitHub sign-in is needed. Choose a version and architecture on the [public Releases page](https://github.com/sitekeeply/xhs-cli/releases) and verify against that version's [SHA256SUMS](https://github.com/sitekeeply/xhs-cli/releases/download/0.0.1/SHA256SUMS). The examples below pin 0.0.1.

### Windows x64 · MSI

[Download and double-click xhs-cli-0.0.1-x64.msi](https://github.com/sitekeeply/xhs-cli/releases/download/0.0.1/xhs-cli-0.0.1-x64.msi). The installer sets PATH and creates an icon-bearing desktop GUI shortcut. Open a new Command Prompt or PowerShell when finished:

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

### Linux · Debian / Ubuntu (APT)

The commands below target x86-64. The DEB currently targets x86-64 only.

```bash
curl -fLO "https://github.com/sitekeeply/xhs-cli/releases/download/0.0.1/xhs-cli_0.0.1_amd64.deb"
sudo apt install ./xhs-cli_0.0.1_amd64.deb
xhs-cli --version
xhs-cli --help
```

## CLI and GUI

Start with `xhs-cli --help`. Use `xhs-cli login` to sign in, `xhs-cli whoami` to check status, and `xhs-cli search "example" -n 20` to search. The Windows GUI offers local sign-in and read-only controls. The optional `xhs-cli self-test` checks bundled Chromium using a temporary profile and a local page.

## Agent skill and MCP

Install the CLI first. In your Codex project run `gh skill install sitekeeply/xhs-cli skills/xhs-cli --agent codex --scope project`. To pin a version, add `--pin 0.0.1`. See [SKILLS.md](SKILLS.md). For MCP, configure `xhs-mcp` as a stdio command; it does not require a background service.

## Releases

Open a PR against `main`. A merged PR triggers GitHub Actions: test, build and smoke-test packages, then publish the GitHub Release and its matching tag for the tested commit. Failed builds publish neither. No release branch is created.
