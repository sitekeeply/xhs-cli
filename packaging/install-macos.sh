#!/usr/bin/env bash
# xhs-cli macOS installer: command + launchd MCP service
set -euo pipefail
PREFIX="${PREFIX:-/usr/local/opt/xhs-cli}"
SRC="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$PREFIX"
cp "$SRC/xhs.py" "$SRC/xhs_actions.py" "$SRC/mcp_server.py" "$SRC/mcp_local_service.py" "$SRC/VERSION" "$SRC/requirements.txt" "$PREFIX/"
[ -x "$PREFIX/.venv/bin/python" ] || python3 -m venv "$PREFIX/.venv"
"$PREFIX/.venv/bin/pip" install -q -r "$PREFIX/requirements.txt"
"$PREFIX/.venv/bin/playwright" install --only-shell chromium
cat > /usr/local/bin/xhs-cli <<EOF
#!/usr/bin/env bash
exec "$PREFIX/.venv/bin/python" "$PREFIX/xhs.py" "\$@"
EOF
chmod +x /usr/local/bin/xhs-cli
PLIST="$HOME/Library/LaunchAgents/com.xhs-cli.mcp.plist"
mkdir -p "$(dirname "$PLIST")"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.xhs-cli.mcp</string>
  <key>ProgramArguments</key><array>
    <string>$PREFIX/.venv/bin/python</string>
    <string>$PREFIX/mcp_server.py</string>
    <string>--http</string><string>18060</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
</dict></plist>
EOF
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "Installed: xhs-cli login | MCP http://127.0.0.1:18060/mcp (launchd com.xhs-cli.mcp)"
