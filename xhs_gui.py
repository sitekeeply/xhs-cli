#!/usr/bin/env python3
"""xhs-cli Windows 窗口程序：服务启停、扫码登录、基本信息。"""
import os, json, subprocess, sys, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

BASE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).parent
PY = BASE / ".venv" / "Scripts" / "python.exe"
if not PY.exists():
    PY = Path(sys.executable)
CLI = BASE / "xhs.py"
QR = Path(os.environ.get("XHS_PROFILE", Path.home() / ".xhs-cli" / "profile")).parent / "login-qr.png"

EXE = BASE / "xhs-cli.exe"
def cli_cmd(*args):
    if EXE.exists():
        return [str(EXE), *args]
    return [str(PY), str(CLI), *args]

def run_cli(*args, timeout=120):
    p = subprocess.run(cli_cmd(*args), capture_output=True,
                       text=True, timeout=timeout, cwd=str(BASE))
    return (p.stdout or p.stderr).strip()

def service_state():
    p = subprocess.run(["sc.exe", "query", "xhs-mcp"], capture_output=True, text=True)
    if "RUNNING" in p.stdout:
        return "运行中"
    if "STOPPED" in p.stdout:
        return "已停止"
    return "未安装"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("xhs-cli")
        if (BASE / "xhs-cli.ico").exists():
            self.iconbitmap(str(BASE / "xhs-cli.ico"))
        self.geometry("460x620")
        self.status = tk.StringVar(value="加载中…")
        ttk.Label(self, textvariable=self.status, wraplength=430).pack(pady=10)
        row = ttk.Frame(self); row.pack(pady=4)
        ttk.Button(row, text="启动服务", command=lambda: self.service("start")).pack(side="left", padx=4)
        ttk.Button(row, text="停止服务", command=lambda: self.service("stop")).pack(side="left", padx=4)
        ttk.Button(row, text="刷新状态", command=self.refresh).pack(side="left", padx=4)
        ttk.Button(self, text="扫码登录", command=self.login).pack(pady=8)
        self.qr_label = ttk.Label(self, text="（二维码显示在这里）")
        self.qr_label.pack(pady=6)
        srow = ttk.Frame(self); srow.pack(pady=4)
        self.keyword = ttk.Entry(srow, width=24); self.keyword.insert(0, "独立站")
        self.keyword.pack(side="left", padx=4)
        ttk.Button(srow, text="搜索", command=self.search).pack(side="left")
        self.out = tk.Text(self, height=14, width=58)
        self.out.pack(pady=8, padx=8)
        self.status.set("xhs-cli ready; sign in only when requested.")

    def log(self, text):
        self.out.delete("1.0", "end"); self.out.insert("end", text)

    def refresh(self):
        def job():
            try:
                who = run_cli("whoami", timeout=60)
            except Exception as e:
                who = str(e)
            self.status.set(f"MCP 服务：{service_state()}    登录状态：{who}")
        threading.Thread(target=job, daemon=True).start()

    def service(self, action):
        def job():
            p = subprocess.run(["sc.exe", action, "xhs-mcp"], capture_output=True, text=True)
            self.log(p.stdout + p.stderr)
            self.refresh()
        threading.Thread(target=job, daemon=True).start()

    def login(self):
        self.log("正在生成二维码，用小红书扫码并在手机确认…")
        def job():
            proc = subprocess.Popen(cli_cmd("login"), cwd=str(BASE),
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            shown = False
            for _ in range(120):
                if QR.exists() and not shown:
                    try:
                        img = tk.PhotoImage(file=str(QR))
                        img = img.zoom(2, 2)
                        self.qr_label.configure(image=img, text="")
                        self.qr_label.image = img
                        shown = True
                    except Exception:
                        pass
                if proc.poll() is not None:
                    break
                proc.wait(timeout=2) if False else None
                import time; time.sleep(2)
            out = proc.stdout.read() if proc.stdout else ""
            self.log(out or "登录流程结束")
            self.refresh()
        threading.Thread(target=job, daemon=True).start()

    def search(self):
        kw = self.keyword.get().strip()
        self.log(f"搜索「{kw}」中…")
        def job():
            try:
                self.log(run_cli("search", kw, "-n", "10", timeout=120))
            except Exception as e:
                self.log(str(e))
        threading.Thread(target=job, daemon=True).start()

if __name__ == "__main__":
    App().mainloop()
