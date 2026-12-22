Name:           xhs-cli
Version:        0.2.0
Release:        1%{?dist}
Summary:        Xiaohongshu CLI + MCP server
License:        MIT
BuildArch:      noarch
Requires:       python3 >= 3.10

%description
Xiaohongshu CLI + MCP server (notes, publishing, comments and messages).

%install
mkdir -p %{buildroot}/opt/xhs-cli %{buildroot}/usr/local/bin %{buildroot}/usr/lib/systemd/system
cp %{_sourcedir}/xhs.py %{_sourcedir}/xhs_actions.py %{_sourcedir}/mcp_server.py %{_sourcedir}/mcp_local_service.py %{_sourcedir}/requirements.txt %{_sourcedir}/README.md %{_sourcedir}/VERSION %{buildroot}/opt/xhs-cli/
printf '#!/usr/bin/env bash\nexec /opt/xhs-cli/.venv/bin/python /opt/xhs-cli/xhs.py "$@"\n' > %{buildroot}/usr/local/bin/xhs-cli
chmod +x %{buildroot}/usr/local/bin/xhs-cli

%post
cd /opt/xhs-cli
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
.venv/bin/playwright install --only-shell chromium || true
systemctl daemon-reload || true
systemctl enable --now xhs-mcp.service || true

%files
/opt/xhs-cli
/usr/local/bin/xhs-cli

%changelog
* Sat Dec 19 2026 sitekeeply - 0.2.0-1
- Multi-platform release packaging
