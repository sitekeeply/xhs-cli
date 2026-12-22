#!/usr/bin/env bash
# xhs-cli release installer — installs command `xhs-cli` + systemd MCP service
set -euo pipefail
PREFIX="${PREFIX:-/opt/xhs-cli}"
SRC="$(cd "$(dirname "$0")" && pwd)"

if [ "$(id -u)" -ne 0 ]; then echo "请用 root 运行: sudo bash install.sh"; exit 1; fi

echo "==> 安装到 $PREFIX"
mkdir -p "$PREFIX"
cp "$SRC/xhs.py" "$SRC/xhs_actions.py" "$SRC/mcp_server.py" "$SRC/mcp_local_service.py" "$SRC/VERSION" "$SRC/requirements.txt" "$PREFIX/"

if [ ! -x "$PREFIX/.venv/bin/python" ]; then
  python3 -m venv "$PREFIX/.venv" || { apt-get update -qq && apt-get install -y -qq python3-venv; python3 -m venv "$PREFIX/.venv"; }
fi
"$PREFIX/.venv/bin/pip" install -q -r "$PREFIX/requirements.txt"
"$PREFIX/.venv/bin/playwright" install --only-shell chromium
"$PREFIX/.venv/bin/playwright" install-deps chromium >/dev/null 2>&1 || true

cat > /usr/local/bin/xhs-cli <<EOF
#!/usr/bin/env bash
exec "$PREFIX/.venv/bin/python" "$PREFIX/xhs.py" "\$@"
EOF
chmod +x /usr/local/bin/xhs-cli

cat > /etc/systemd/system/xhs-mcp.service <<EOF
[Unit]
Description=xhs-cli MCP server (read-only Xiaohongshu search/view)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$PREFIX
ExecStart=$PREFIX/.venv/bin/python $PREFIX/mcp_server.py --http 18060
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now xhs-mcp.service

echo "==> 完成"
echo "命令:  xhs-cli login | xhs-cli whoami | xhs-cli search 独立站 | xhs-cli read <url>"
echo "MCP:   http://127.0.0.1:18060/mcp  (systemd: xhs-mcp.service)"
systemctl --no-pager --lines=0 status xhs-mcp.service || true
