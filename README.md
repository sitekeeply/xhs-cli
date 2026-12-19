# xhs-cli

[English](README.md) | [简体中文](README.zh-CN.md)

A read-only Xiaohongshu CLI and MCP server for QR-code sign-in, keyword search, and reading notes. It does not post, like, or comment. Keep the local browser profile and its cookies private.

## Installation

The releases contain native executables (Windows PE, macOS Mach-O, Linux ELF). The Python runtime is bundled; installing and running the binaries does not require Python, pip, or a virtual environment.

[Private releases](https://github.com/sitekeeply/xhs-cli/releases): sign in to a GitHub account with repository access. Compare downloaded packages to the SHA-256 hashes in `SHA256SUMS`.

### Windows x64 · MSI

Download and double-click **xhs-cli-0.0.1-x64.msi**. The installer adds the CLI to the system PATH and creates an icon-bearing **xhs-cli** desktop shortcut for the GUI. You can also launch the installer from PowerShell in your downloads directory:

```powershell
msiexec.exe /i ".\xhs-cli-0.0.1-x64.msi"
```

After installation, open a new Command Prompt or PowerShell:

```text
xhs-cli --version
xhs-cli --help
```

An x64 ZIP is also available. Extract it and run `.\install.ps1` for a per-user install. Windows may prompt for these unsigned packages.

### macOS · Homebrew (Apple Silicon / Intel)

Requires Homebrew and GitHub access to this repository and the private tap. Configure Git authentication with the signed-in GitHub CLI. Homebrew selects Apple Silicon or Intel, downloads a verified prebuilt package, and does not clone or compile the CLI source.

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

Download a DEB for your CPU architecture. Example for x86-64:

```bash
gh auth status
gh release download 0.0.1 -R sitekeeply/xhs-cli -p xhs-cli_0.0.1_amd64.deb
sudo apt install ./xhs-cli_0.0.1_amd64.deb
xhs-cli --version
xhs-cli --help
```

The Linux DEB currently targets x86-64.

## CLI and GUI

Start with `xhs-cli --help`. Use `xhs-cli login` to sign in, `xhs-cli whoami` to check status, and `xhs-cli search "example" -n 20` to search. The Windows GUI offers local sign-in and read-only controls. The optional `xhs-cli self-test` checks bundled Chromium using a temporary profile and a local page.

## Agent skill and MCP

Install the CLI first. In your Codex project run `gh skill install sitekeeply/xhs-cli skills/xhs-cli --agent codex --scope project`. To pin a version, add `--pin 0.0.1`. See [SKILLS.md](SKILLS.md). For MCP, configure `xhs-mcp` as a stdio command; it does not require a background service.

## Releases

Open a PR against `main`. A merged PR triggers GitHub Actions: test, build and smoke-test packages, then publish the GitHub Release and its matching tag for the tested commit. Failed builds publish neither. No release branch is created.
