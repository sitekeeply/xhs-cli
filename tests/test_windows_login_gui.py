import sys
import time
from unittest import TestCase, skipUnless
from unittest.mock import patch

FAKE_CLI = r"""
import os, pathlib, struct, time, zlib
def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag+data))
png = b'\x89PNG\r\n\x1a\n'
png += chunk(b'IHDR', struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
png += chunk(b'IDAT', zlib.compress(b'\x00\x55\x75\xcc')) + chunk(b'IEND', b'')
for i in range(500):
    print("earlier output " + "z" * 256, flush=True)
p=pathlib.Path(os.environ["XHS_QR_PATH"]); p.write_bytes(png)
print("isolated fixture ready", flush=True)
cancel=pathlib.Path(os.environ["XHS_LOGIN_CANCEL"])
for _ in range(100):
    if cancel.exists():
        print("isolated fixture cancelled", flush=True)
        break
    time.sleep(0.1)
"""

@skipUnless(sys.platform == "win32", "Tk UI fixture requires a Windows desktop")
class WindowsLoginGuiTest(TestCase):
    def test_button_receives_image_and_cancel_while_worker_runs(self):
        import xhs_gui
        app = xhs_gui.App()
        app.withdraw()
        def wait_until(check, limit=12):
            deadline = time.monotonic() + limit
            while time.monotonic() < deadline:
                app.update()
                if check():
                    return True
                time.sleep(0.03)
            return False
        try:
            with patch.object(xhs_gui, "cli_cmd", return_value=[sys.executable, "-c", FAKE_CLI]):
                app.login_button.invoke()
            self.assertTrue(wait_until(lambda: app.session and app.session["seen"] is not None
                                       and app.status.get() == "isolated fixture ready"),
                            "GUI must consume output and paint the fixture image while child still runs")
            self.assertIsNone(app.session["process"][0].poll())
            app.cancel_button.invoke()
            self.assertTrue(wait_until(lambda: app.session is None), "Cancellation must close the child")
            self.assertEqual(app.status.get(), "isolated fixture cancelled")
        finally:
            if app.session:
                app.cancel()
                wait_until(lambda: app.session is None, 12)
            app.destroy()
