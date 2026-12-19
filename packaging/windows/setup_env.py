#!/usr/bin/env python3
"""PATH + Windows 服务 + 快捷方式（install.bat 调用，无 PowerShell）。"""
import subprocess, sys, winreg
from pathlib import Path

d = Path(sys.argv[1]).resolve()
# machine PATH
try:
    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment", 0,
        winreg.KEY_READ | winreg.KEY_WRITE)
    path, _ = winreg.QueryValueEx(key, "Path")
    if str(d).lower() not in path.lower():
        winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, path.rstrip(";") + ";" + str(d))
    winreg.CloseKey(key)
except OSError as e:
    print("PATH:", e)
# service
py = d / ".venv" / "Scripts" / "python.exe"
q = subprocess.run(["sc", "query", "xhs-mcp"], capture_output=True)
if q.returncode != 0:
    subprocess.run(["sc", "create", "xhs-mcp", "binPath=",
        f'"{py}" "{d / "mcp_server.py"}" --http 18060',
        "start=", "auto", "DisplayName=", "xhs-cli MCP Server"], capture_output=True)
    subprocess.run(["sc", "description", "xhs-mcp",
        "Read-only Xiaohongshu search/view MCP server (HTTP 18060)"], capture_output=True)
    subprocess.run(["sc", "failure", "xhs-mcp", "reset=", "86400", "actions=",
        "restart/3000/restart/3000/restart/3000"], capture_output=True)
subprocess.run(["sc", "start", "xhs-mcp"], capture_output=True)
# shortcuts
subprocess.run(["cscript", "//nologo", str(d / "make-shortcut.vbs"), str(d) + "\\"], capture_output=True)
print("setup_env done")
