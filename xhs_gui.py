"""Native Windows login and search launcher for xhs-cli."""
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk

BASE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).parent
EXE = BASE / "xhs-cli.exe"
NO_CONSOLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def cli_cmd(*args):
    if EXE.is_file():
        return [str(EXE), *args]
    return [sys.executable, str(BASE / "xhs.py"), *args]

def login_worker(events, args, work, proc_box):
    env = {**os.environ, "XHS_QR_PATH": str(work / "qr.png"), "XHS_LOGIN_CANCEL": str(work / "cancel")}
    try:
        with subprocess.Popen(args, cwd=work, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                              creationflags=NO_CONSOLE, bufsize=1) as process:
            proc_box.append(process)
            for line in process.stdout:
                line = line.strip()
                if line:
                    events.put(("login-status", line[:1000]))
            events.put(("login-done", process.wait()))
    except OSError:
        events.put(("login-status", "无法运行 xhs-cli，请检查安装位置或重新安装。"))
        events.put(("login-done", 1))

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("xhs-cli")
        if (BASE / "xhs-cli.ico").is_file():
            self.iconbitmap(str(BASE / "xhs-cli.ico"))
        self.geometry("475x590")
        self.events = Queue()
        self.session = None
        self.close_requested = False
        self.status = tk.StringVar(value="未启动扫码登录")
        ttk.Label(self, textvariable=self.status, wraplength=445).pack(pady=10)
        row = ttk.Frame(self)
        row.pack(pady=6)
        ttk.Button(row, text="刷新状态", command=lambda: self.run("whoami")).pack(side="left", padx=4)
        self.login_button = ttk.Button(row, text="扫码登录", command=self.login)
        self.login_button.pack(side="left", padx=4)
        self.cancel_button = ttk.Button(row, text="取消", command=self.cancel, state="disabled")
        self.cancel_button.pack(side="left", padx=4)
        self.qr_label = ttk.Label(self, text="（二维码显示在这里）")
        self.qr_label.pack(pady=12)
        search_row = ttk.Frame(self)
        search_row.pack(pady=4)
        self.keyword = ttk.Entry(search_row, width=24)
        self.keyword.pack(side="left", padx=4)
        ttk.Button(search_row, text="搜索", command=self.search).pack(side="left")
        self.out = tk.Text(self, height=12, width=58)
        self.out.pack(pady=8, padx=8)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(70, self.drain)

    def set_out(self, text):
        self.out.delete("1.0", "end")
        self.out.insert("end", text[:20000])

    def run(self, *args):
        def task():
            try:
                proc = subprocess.run(cli_cmd(*args), cwd=Path.home(), capture_output=True, encoding="utf-8",
                                      errors="replace", timeout=120, creationflags=NO_CONSOLE)
                result = proc.stdout or proc.stderr or "无输出"
            except (subprocess.TimeoutExpired, OSError):
                result = "操作超时或无法启动，请重试。"
            self.events.put(("command", result))
        threading.Thread(target=task, daemon=True).start()

    def search(self):
        term = self.keyword.get().strip()
        if term:
            self.run("search", term)

    def login(self):
        if self.session is not None:
            return
        tmp = tempfile.TemporaryDirectory(prefix="xhs-login-ui-")
        work = Path(tmp.name)
        box = []
        self.session = {"tmp": tmp, "work": work, "process": box, "seen": None, "cancel": None}
        self.qr_label.configure(image="", text="（等待二维码）")
        self.qr_label.image = None
        self.status.set("正在启动扫码登录…")
        self.set_out("")
        self.login_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        threading.Thread(target=login_worker, args=(self.events, cli_cmd("login", "--gui"), work, box),
                         daemon=True).start()

    def cancel(self):
        session = self.session
        if session is None or session["cancel"] is not None:
            return
        (session["work"] / "cancel").touch()
        session["cancel"] = time.monotonic()
        self.status.set("正在取消…")
        self.cancel_button.configure(state="disabled")

    def close(self):
        if self.session is None:
            self.destroy()
            return
        self.close_requested = True
        self.cancel()

    def drain(self):
        session = self.session
        if session is not None:
            file = session["work"] / "qr.png"
            try:
                stamp = file.stat().st_mtime_ns
                if stamp != session["seen"]:
                    image = tk.PhotoImage(file=str(file))
                    self.qr_label.configure(image=image, text="")
                    self.qr_label.image = image
                    session["seen"] = stamp
            except (OSError, tk.TclError):
                pass
            if session["cancel"] is not None and time.monotonic() - session["cancel"] > 10:
                box = session["process"]
                if box and box[0].poll() is None and not session.get("terminated"):
                    session["terminated"] = True
                    pid = box[0].pid
                    def stop():
                        if box[0].poll() is not None:
                            return
                        if sys.platform == "win32":
                            subprocess.run(["taskkill.exe", "/pid", str(pid), "/t", "/f"],
                                           creationflags=NO_CONSOLE, capture_output=True, timeout=10)
                        else:
                            box[0].terminate()
                    threading.Thread(target=stop, daemon=True).start()
        for _ in range(100):
            try:
                kind, value = self.events.get_nowait()
            except Empty:
                break
            if kind == "login-status":
                self.status.set(value)
                self.out.insert("end", value + "\n")
                if int(self.out.index("end-1c").split(".")[0]) > 80:
                    self.out.delete("1.0", "2.0")
                self.out.see("end")
            elif kind == "login-done":
                if self.session:
                    self.session["tmp"].cleanup()
                    self.session = None
                self.login_button.configure(state="normal")
                self.cancel_button.configure(state="disabled")
                self.qr_label.configure(image="", text="（二维码已清除）")
                self.qr_label.image = None
                if self.close_requested:
                    self.destroy()
                    return
            else:
                self.set_out(value)
        self.after(70, self.drain)

if __name__ == "__main__":
    App().mainloop()
