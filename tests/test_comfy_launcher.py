"""Tests for ComfyUI launcher, log tailing, batch script invariants, and UI wiring."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.comfy_launcher import read_log_tail


class TestComfyLauncherAndScripts(unittest.TestCase):
    def test_read_log_tail_missing_and_trimming(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "comfyui.log"
            self.assertEqual(read_log_tail(log, lines=10), [])

            lines = [f"line {i}" for i in range(1, 26)] + ["", "   "]
            log.write_text("\n".join(lines), encoding="utf-8")
            tail = read_log_tail(log, lines=10)
            self.assertEqual(len(tail), 10)
            self.assertEqual(tail[0], "line 16")
            self.assertEqual(tail[-1], "line 25")

    def test_hardware_cli_vram_flag(self) -> None:
        out = subprocess.check_output(
            [sys.executable, "-m", "app.hardware", "--vram-flag"],
            cwd=str(ROOT),
            text=True,
        ).strip()
        self.assertIn(out, {"--cpu", "--lowvram", "--normalvram", "--highvram"})

    def test_start_bat_fixes(self) -> None:
        text = (ROOT / "start.bat").read_text(encoding="utf-8")
        # No broken for /f quoting around python.exe
        self.assertNotIn("for /f \"delims=\" %%F in ('\"%VENV_PY%\" -c", text)
        # Uses safe redirect + CLI flag
        self.assertIn("-m app.hardware --vram-flag", text)
        # Visible ComfyUI window (never /MIN) and cmd /k keeps window open on crash
        self.assertNotIn("/MIN", text)
        self.assertIn('start "ComfyUI Local Engine" cmd /k', text)
        self.assertIn("--vram-flag=%VRAM_FLAG%", text)
        # Logs to logs\comfyui.log and uses bounded wait timeout
        self.assertIn(r"logs\comfyui.log", text)
        self.assertIn("-m app.comfy_launcher --wait --timeout 90", text)

    def test_stop_bat_fixes(self) -> None:
        text = (ROOT / "stop.bat").read_text(encoding="utf-8")
        self.assertIn("EnableDelayedExpansion", text)
        self.assertIn("!TARGET_PID!", text)
        self.assertIn("7860, 8188", text)
        self.assertIn("Get-NetTCPConnection", text)
        self.assertIn("taskkill /PID", text)

    def test_setup_runner_quotes_yaml_base_path(self) -> None:
        text = (ROOT / "app" / "setup_runner.py").read_text(encoding="utf-8")
        self.assertIn('base_path: "{base_str}"', text)

    def test_ui_and_server_restart_and_log_tail(self) -> None:
        server = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
        self.assertIn('"/api/comfy/restart"', server)
        self.assertIn('"/api/comfy/logs"', server)
        self.assertIn('"comfy_log_tail"', server)

        html = (ROOT / "app" / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="restartComfyBtn"', html)
        self.assertIn('id="comfyOfflinePanel"', html)
        self.assertIn('id="comfyLogTail"', html)

        js = (ROOT / "app" / "frontend" / "app.js").read_text(encoding="utf-8")
        self.assertIn("ComfyUI Online", js)
        self.assertIn("/api/comfy/restart", js)
        self.assertIn("comfy_log_tail", js)


if __name__ == "__main__":
    unittest.main()
