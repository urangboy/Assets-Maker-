"""Tests for setup.bat, Install-and-Run.bat, setup_runner logging, and downloader retries."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestSetupScriptsAndLogging(unittest.TestCase):
    def test_batch_files_use_crlf(self) -> None:
        for name in ("Install-and-Run.bat", "setup.bat", "start.bat", "stop.bat"):
            raw = (ROOT / name).read_bytes()
            bare_lf = raw.replace(b"\r\n", b"").count(b"\n")
            self.assertEqual(bare_lf, 0, f"{name} contains {bare_lf} Unix LF-only line endings")

    def test_setup_bat_logs_and_checks_errors(self) -> None:
        text = (ROOT / "setup.bat").read_text(encoding="utf-8")
        self.assertNotIn("enabledelayedexpansion", text.lower())
        self.assertIn(r"logs\setup.log", text)
        self.assertIn("SETUP_LOG", text)
        self.assertIn("Tee-Object -FilePath $env:SETUP_LOG -Append", text)
        self.assertIn("goto :fail", text)
        self.assertIn("Get-Content -LiteralPath $env:SETUP_LOG -Tail 20", text)
        self.assertIn("pause", text)
        self.assertIn("app.setup_runner", text)
        # No broken for /f quoting around python --version
        self.assertNotIn("for /f \"tokens=2 delims= \" %%V in ('%%P --version", text)

    def test_install_and_run_bat_only_starts_after_setup_ok(self) -> None:
        text = (ROOT / "Install-and-Run.bat").read_text(encoding="utf-8")
        self.assertIn('call "%~dp0setup.bat" --auto %*', text)
        self.assertIn('set "SETUP_EXIT=%ERRORLEVEL%"', text)
        self.assertIn('if not "%SETUP_EXIT%"=="0"', text)
        self.assertIn("start.bat was NOT launched", text)
        self.assertIn("[OK] Setup completed cleanly! Starting LowPoly Character Creator...", text)
        self.assertIn('call "%~dp0start.bat"', text)
        self.assertIn("Get-Content -LiteralPath $env:SETUP_LOG -Tail 20", text)
        self.assertIn("pause", text)

    def test_setup_runner_logs_failure_traceback_and_run_output(self) -> None:
        # Stub httpx only if not installed in this environment
        fake_httpx = mock.MagicMock()
        with mock.patch.dict(sys.modules, {"httpx": sys.modules.get("httpx", fake_httpx)}):
            from app import setup_runner

            with tempfile.TemporaryDirectory() as tmp:
                log_file = Path(tmp) / "setup.log"

                # _run must tee subprocess stdout+stderr to setup.log
                setup_runner._run(
                    [sys.executable, "-c", "import sys; print('hello-out'); print('hello-err', file=sys.stderr)"],
                    log_file=log_file,
                )
                logged = log_file.read_text(encoding="utf-8")
                self.assertIn("hello-out", logged)
                self.assertIn("hello-err", logged)

                # main() must log full traceback and return 1 on failure (never silent exit)
                old_log = setup_runner.SETUP_LOG_FILE
                setup_runner.SETUP_LOG_FILE = log_file
                try:
                    with mock.patch.object(setup_runner, "ensure_runtime_dirs"), \
                         mock.patch.object(setup_runner, "detect_hardware", side_effect=RuntimeError("boom-setup-err")):
                        rc = setup_runner.main(["--auto", "--no-shortcut"])
                finally:
                    setup_runner.SETUP_LOG_FILE = old_log

                self.assertEqual(rc, 1)
                logged_after = log_file.read_text(encoding="utf-8")
                self.assertIn("boom-setup-err", logged_after)
                self.assertIn("Traceback (most recent call last):", logged_after)

    def test_downloader_safe_replace_retries_permission_error(self) -> None:
        fake_httpx = mock.MagicMock()
        with mock.patch.dict(sys.modules, {"httpx": sys.modules.get("httpx", fake_httpx)}):
            from app.downloader import ModelDownloader

            with tempfile.TemporaryDirectory() as tmp:
                src = Path(tmp) / "model.part"
                dst = Path(tmp) / "model.safetensors"
                src.write_bytes(b"weights")

                real_replace = Path.replace
                attempts = {"n": 0}

                def flaky_replace(self_path: Path, target: Path):
                    attempts["n"] += 1
                    if attempts["n"] < 3:
                        raise PermissionError("simulated AV lock")
                    return real_replace(self_path, target)

                with mock.patch.object(Path, "replace", flaky_replace):
                    ModelDownloader._safe_replace(src, dst, retries=5, delay_sec=0.01)

                self.assertEqual(attempts["n"], 3)
                self.assertTrue(dst.exists())
                self.assertFalse(src.exists())
                self.assertEqual(dst.read_bytes(), b"weights")

    def test_downloader_has_retry_logic(self) -> None:
        src = (ROOT / "app" / "downloader.py").read_text(encoding="utf-8")
        self.assertIn("max_retries", src)
        self.assertIn("_safe_replace", src)
        self.assertIn("httpx.Timeout(", src)


if __name__ == "__main__":
    unittest.main()
