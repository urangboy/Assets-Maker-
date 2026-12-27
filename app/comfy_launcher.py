"""Reliable ComfyUI launcher, live log teeing, health wait loop, and cleanup helper."""

from __future__ import annotations

import argparse
import os
import platform
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from .config import (
    COMFY_DIR,
    COMFY_HOST,
    COMFY_LOG_FILE,
    COMFY_PID_FILE,
    COMFY_PORT,
    COMFY_URL,
    LOGS_DIR,
    ROOT_DIR,
    RUNTIME_DIR,
)
from .hardware import detect_hardware


def _timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def read_log_tail(log_path: Path = COMFY_LOG_FILE, lines: int = 10) -> list[str]:
    """Return the last N non-empty lines from a log file safely."""
    if lines <= 0 or not log_path.exists():
        return []
    try:
        content = log_path.read_text(encoding="utf-8", errors="replace")
        all_lines = [ln.rstrip("\r\n") for ln in content.splitlines() if ln.strip()]
        return all_lines[-lines:]
    except Exception as exc:
        return [f"[error reading {log_path.name}: {exc}]"]


def is_comfy_online(timeout: float = 2.0) -> bool:
    """Return True if ComfyUI /system_stats responds HTTP 200."""
    try:
        req = urllib.request.Request(f"{COMFY_URL}/system_stats", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _read_pid(pid_file: Path = COMFY_PID_FILE) -> int | None:
    try:
        if not pid_file.exists():
            return None
        val = int(pid_file.read_text(encoding="utf-8").strip())
        return val if val > 0 else None
    except Exception:
        return None


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if platform.system() == "Windows":
        try:
            out = subprocess.check_output(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=4,
            )
            return str(pid) in out
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _kill_pid_tree(pid: int) -> None:
    if pid <= 0:
        return
    if platform.system() == "Windows":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass


def _kill_port_listeners_windows(port: int) -> None:
    if platform.system() != "Windows":
        return
    ps_cmd = (
        f"Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue "
        "| Select-Object -ExpandProperty OwningProcess -Unique "
        "| ForEach-Object { if ($_ -gt 0) { taskkill /PID $_ /T /F | Out-Null } }"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_cmd],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def stop_comfyui() -> None:
    """Stop any running ComfyUI instance recorded in PID file or listening on COMFY_PORT."""
    pid = _read_pid(COMFY_PID_FILE)
    if pid:
        _kill_pid_tree(pid)
    _kill_port_listeners_windows(COMFY_PORT)
    if platform.system() == "Windows":
        ps_cmd = (
            "Get-CimInstance Win32_Process | "
            "Where-Object { $_.CommandLine -like '*ComfyUI*main.py*' -or $_.CommandLine -like '*app.comfy_launcher*--run*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    try:
        COMFY_PID_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def get_venv_python() -> Path:
    if platform.system() == "Windows":
        cand = RUNTIME_DIR / "venv" / "Scripts" / "python.exe"
    else:
        cand = RUNTIME_DIR / "venv" / "bin" / "python"
    return cand if cand.exists() else Path(sys.executable)


def _append_log(log_file: Path, text: str) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with open(log_file, "a", encoding="utf-8", errors="replace") as fh:
        fh.write(text)
        fh.flush()


def run_comfyui_with_logging(vram_flag: str | None = None) -> int:
    """Run ComfyUI in the foreground, teeing stdout+stderr live into logs/comfyui.log."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    main_py = COMFY_DIR / "main.py"

    if not vram_flag:
        vram_flag = detect_hardware().comfy_vram_mode or "--normalvram"

    header = (
        f"\n{'=' * 72}\n"
        f"[{_timestamp()}] Starting ComfyUI Local Engine\n"
        f"  Python:    {sys.executable}\n"
        f"  ComfyUI:   {main_py}\n"
        f"  VRAM Flag: {vram_flag}\n"
        f"  URL:       {COMFY_URL}\n"
        f"  CWD:       {ROOT_DIR}\n"
        f"{'=' * 72}\n"
    )
    print(header, end="", flush=True)
    _append_log(COMFY_LOG_FILE, header)

    if not main_py.exists():
        msg = (
            f"[{_timestamp()}] [ERROR] ComfyUI main.py not found at: {main_py}\n"
            "Run setup.bat to install ComfyUI.\n"
        )
        print(msg, end="", flush=True)
        _append_log(COMFY_LOG_FILE, msg)
        return 1

    extra_yaml = COMFY_DIR / "extra_model_paths.yaml"
    try:
        from .setup_runner import write_extra_model_paths_yaml

        extra_yaml = write_extra_model_paths_yaml()
    except Exception:
        base_str = str(ROOT_DIR.resolve()).replace("\\", "/")
        extra_yaml.parent.mkdir(parents=True, exist_ok=True)
        extra_yaml.write_text(
            f'lowpoly_character_creator:\n'
            f'    base_path: "{base_str}"\n'
            f'    is_default: true\n'
            f'    checkpoints: models/checkpoints/\n'
            f'    loras: models/loras/\n'
            f'    vae: models/vae/\n'
            f'    diffusion_models: models/diffusion_models/\n'
            f'    clip_vision: models/clip_vision/\n'
            f'    controlnet: models/controlnet/\n'
            f'    ipadapter: models/ipadapter/\n'
            f'    background_removal: models/background_removal/\n',
            encoding="utf-8",
        )
    cmd = [
        sys.executable,
        "-u",
        str(main_py),
        "--listen",
        COMFY_HOST,
        "--port",
        str(COMFY_PORT),
        "--preview-method",
        "auto",
        "--extra-model-paths-config",
        str(extra_yaml),
        vram_flag,
    ]
    cmd_line_msg = f"[{_timestamp()}] Command: {' '.join(cmd)}\n\n"
    print(cmd_line_msg, end="", flush=True)
    _append_log(COMFY_LOG_FILE, cmd_line_msg)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    exit_code = 1
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(COMFY_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        COMFY_PID_FILE.write_text(str(proc.pid), encoding="utf-8")

        assert proc.stdout is not None
        with open(COMFY_LOG_FILE, "a", encoding="utf-8", errors="replace") as fh:
            for line in proc.stdout:
                sys.stdout.write(line)
                sys.stdout.flush()
                fh.write(line)
                fh.flush()

        exit_code = proc.wait()
    except KeyboardInterrupt:
        msg = f"\n[{_timestamp()}] ComfyUI interrupted by user.\n"
        print(msg, end="", flush=True)
        _append_log(COMFY_LOG_FILE, msg)
        exit_code = 0
    except Exception as exc:
        msg = f"\n[{_timestamp()}] [ERROR] Failed to launch ComfyUI: {exc}\n"
        print(msg, end="", flush=True)
        _append_log(COMFY_LOG_FILE, msg)
        exit_code = 1
    finally:
        try:
            COMFY_PID_FILE.unlink(missing_ok=True)
        except OSError:
            pass

    if exit_code != 0:
        footer = (
            f"\n{'!' * 72}\n"
            f"[{_timestamp()}] [CRASH] ComfyUI exited with code {exit_code}.\n"
            f"Full log saved to: {COMFY_LOG_FILE}\n"
            "Review the traceback above before closing this window.\n"
            f"{'!' * 72}\n"
        )
        print(footer, end="", flush=True)
        _append_log(COMFY_LOG_FILE, footer)
    else:
        msg = f"\n[{_timestamp()}] ComfyUI exited cleanly (code 0).\n"
        print(msg, end="", flush=True)
        _append_log(COMFY_LOG_FILE, msg)

    return exit_code


def wait_for_comfyui(timeout_sec: int = 90) -> int:
    """Wait until ComfyUI answers HTTP /system_stats, exits early, or times out."""
    deadline = time.monotonic() + max(1, timeout_sec)
    start = time.monotonic()
    seen_pid = False

    while time.monotonic() < deadline:
        if is_comfy_online(timeout=2.0):
            elapsed = int(time.monotonic() - start)
            print(f"[OK] ComfyUI is online at {COMFY_URL} ({elapsed}s).", flush=True)
            return 0

        pid = _read_pid(COMFY_PID_FILE)
        if pid:
            seen_pid = True
            if not _is_pid_alive(pid):
                print(
                    f"[ERROR] ComfyUI process (PID {pid}) exited before becoming ready.",
                    flush=True,
                )
                _print_recent_log()
                return 1
        elif seen_pid and (time.monotonic() - start) > 3.0:
            # PID file appeared then was removed on exit
            print("[ERROR] ComfyUI stopped before becoming ready.", flush=True)
            _print_recent_log()
            return 1

        elapsed = int(time.monotonic() - start)
        if elapsed > 0 and elapsed % 5 == 0:
            print(f"  ...still waiting for ComfyUI ({elapsed}s / {timeout_sec}s)", flush=True)
        time.sleep(1.0)

    print(
        f"\n[ERROR] Timed out after {timeout_sec}s waiting for ComfyUI at {COMFY_URL}.",
        flush=True,
    )
    print(f"Check the visible ComfyUI window and log file: {COMFY_LOG_FILE}", flush=True)
    _print_recent_log()
    return 1


def _print_recent_log() -> None:
    tail = read_log_tail(COMFY_LOG_FILE, lines=20)
    if tail:
        print("\n--- Last lines of logs/comfyui.log ---", flush=True)
        for ln in tail:
            print(f"  {ln}", flush=True)
        print("--------------------------------------\n", flush=True)
    else:
        print("  (logs/comfyui.log is empty or has not been created yet)", flush=True)


def spawn_comfyui_window(vram_flag: str | None = None) -> int | None:
    """Spawn ComfyUI in a visible console window on Windows (or detached process elsewhere)."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    py_exe = str(get_venv_python())
    if not vram_flag:
        vram_flag = detect_hardware().comfy_vram_mode or "--normalvram"

    if platform.system() == "Windows":
        # cmd /k keeps the visible console window open if ComfyUI crashes
        cmd_str = f'cmd /k ""{py_exe}" -m app.comfy_launcher --run --vram-flag={vram_flag}"'
        proc = subprocess.Popen(
            cmd_str,
            cwd=str(ROOT_DIR),
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
        return proc.pid

    proc = subprocess.Popen(
        [py_exe, "-m", "app.comfy_launcher", "--run", f"--vram-flag={vram_flag}"],
        cwd=str(ROOT_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return proc.pid


def main() -> int:
    parser = argparse.ArgumentParser(description="ComfyUI launcher and health helper")
    parser.add_argument("--run", action="store_true", help="Run ComfyUI foreground with live log teeing")
    parser.add_argument("--wait", action="store_true", help="Wait for ComfyUI to come online")
    parser.add_argument("--stop", action="store_true", help="Stop ComfyUI cleanly")
    parser.add_argument("--vram-flag", default=None, help="Override ComfyUI VRAM flag")
    parser.add_argument("--timeout", type=int, default=90, help="Wait timeout in seconds")
    args = parser.parse_args()

    if args.stop:
        stop_comfyui()
        return 0
    if args.wait:
        return wait_for_comfyui(timeout_sec=args.timeout)
    if args.run:
        return run_comfyui_with_logging(vram_flag=args.vram_flag)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
