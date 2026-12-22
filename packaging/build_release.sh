#!/usr/bin/env bash
# Build release artifacts: .deb (Debian/Ubuntu), linux tar.gz, macos tar.gz, windows zip
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="$(cat VERSION)"
DIST="dist"; rm -rf "$DIST"; mkdir -p "$DIST"
FILES="xhs.py xhs_actions.py mcp_server.py mcp_local_service.py requirements.txt README.md VERSION"

# --- Linux tar.gz ---
STAGE="$DIST/xhs-cli-v$VERSION-linux"
mkdir -p "$STAGE"; cp $FILES install.sh "$STAGE/"
tar czf "$DIST/xhs-cli-v$VERSION-linux.tar.gz" -C "$DIST" "xhs-cli-v$VERSION-linux"

# --- macOS tar.gz ---
STAGE="$DIST/xhs-cli-v$VERSION-macos"
mkdir -p "$STAGE"; cp $FILES "$STAGE/"; cp packaging/install-macos.sh "$STAGE/install.sh"
tar czf "$DIST/xhs-cli-v$VERSION-macos.tar.gz" -C "$DIST" "xhs-cli-v$VERSION-macos"

# --- Windows zip ---
STAGE="$DIST/xhs-cli-v$VERSION-windows"
mkdir -p "$STAGE"; cp $FILES "$STAGE/"; cp packaging/install.ps1 "$STAGE/"
(cd "$DIST" && zip -qr "xhs-cli-v$VERSION-windows.zip" "xhs-cli-v$VERSION-windows")

# --- .deb ---
if command -v dpkg-deb >/dev/null; then
  DEB="$DIST/debroot"
  mkdir -p "$DEB/DEBIAN" "$DEB/opt/xhs-cli" "$DEB/usr/local/bin" "$DEB/lib/systemd/system"
  cp $FILES "$DEB/opt/xhs-cli/"
  cat > "$DEB/DEBIAN/control" <<EOF
Package: xhs-cli
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-venv
Maintainer: sitekeeply
Description: Xiaohongshu CLI and MCP server
EOF
  cat > "$DEB/usr/local/bin/xhs-cli" <<'EOF'
#!/usr/bin/env bash
exec /opt/xhs-cli/.venv/bin/python /opt/xhs-cli/xhs.py "$@"
EOF
  chmod +x "$DEB/usr/local/bin/xhs-cli"
  cat > "$DEB/lib/systemd/system/xhs-mcp.service" <<'EOF'
[Unit]
Description=xhs-cli MCP server (trusted-network Xiaohongshu search, viewing and publishing)
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
WorkingDirectory=/opt/xhs-cli
ExecStart=/opt/xhs-cli/.venv/bin/python /opt/xhs-cli/mcp_server.py --http 18060
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
EOF
  cat > "$DEB/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
cd /opt/xhs-cli
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
.venv/bin/playwright install --only-shell chromium || true
.venv/bin/playwright install-deps chromium >/dev/null 2>&1 || true
systemctl daemon-reload || true
systemctl enable --now xhs-mcp.service || true
echo "xhs-cli installed. Run: xhs-cli login"
EOF
  cat > "$DEB/DEBIAN/prerm" <<'EOF'
#!/bin/sh
systemctl disable --now xhs-mcp.service || true
EOF
  chmod 755 "$DEB/DEBIAN/postinst" "$DEB/DEBIAN/prerm"
  chmod 755 "$DEB/DEBIAN"
  dpkg-deb --build --root-owner-group "$DEB" "$DIST/xhs-cli_${VERSION}_all.deb" >/dev/null
fi

# --- .rpm (if rpmbuild available) ---
if command -v rpmbuild >/dev/null; then
  echo "rpmbuild found — build with packaging/xhs-cli.spec"
fi
cp packaging/xhs-cli.spec "$DIST/" 2>/dev/null || true

ls -la "$DIST" | grep -E "deb|tar.gz|zip"
