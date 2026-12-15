#!/usr/bin/env python3
"""Start GramPool on this computer.

    python run.py                 install what is missing, start the API (port 8000) and the screens (port 5173),
                                  then open http://localhost:5173
    python run.py --built         build the screens once and serve everything from the API on one port, exactly as
                                  in production: http://localhost:8000
    python run.py --api-only      only the API
    python run.py --web-only      only the screens (the API must already be running)
    python run.py --no-install    skip the pip and npm installs
    python run.py --port 8001     run the API on another port
    python run.py --reload        restart the API when a backend file changes

On this computer the site runs in development mode: the sign-in code is shown on screen, the admin's number is
9000000001 and the hub supervisor's is 9000000002 (change them in backend/.env). Stop with Ctrl+C.
Works on Windows, macOS and Linux with Python 3.11 to 3.13 (3.12 recommended) and Node 20 or newer.
On Windows, if "python" opens the Store or is a different version:  py -3.12 run.py
"""
from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
WIN = os.name == "nt"
VENV = BACKEND / ".venv"
VPY = VENV / ("Scripts/python.exe" if WIN else "bin/python")

try:  # print rupee signs and Kannada even when the console is not UTF-8
    sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
except Exception:  # noqa: BLE001
    pass


def say(msg: str) -> None:
    print(f"[run] {msg}", flush=True)


# ---------------------------------------------------------------------------------------------- Python side
def check_python() -> None:
    v = sys.version_info
    if v < (3, 11):
        say(f"Python {platform.python_version()} is too old for GramPool. Install Python 3.12 from python.org, then run:"
            f"  {'py -3.12 run.py' if WIN else 'python3.12 run.py'}")
        sys.exit(1)
    if v >= (3, 14):
        say(f"Note: Python {platform.python_version()} is very new; if a package fails to install, use Python 3.12 "
            f"({'py -3.12 run.py' if WIN else 'python3.12 run.py'}).")


def ensure_venv() -> None:
    if VPY.exists():
        return
    say(f"creating backend/.venv with Python {platform.python_version()}")
    subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])


def pip_install() -> None:
    req = BACKEND / "requirements.txt"
    stamp = VENV / ".grampool-installed"
    digest = hashlib.sha256(req.read_bytes()).hexdigest()
    if stamp.exists() and stamp.read_text().strip() == digest:
        return
    say("installing the API's Python packages (the first run takes a minute or two)")
    subprocess.call([str(VPY), "-m", "pip", "install", "--disable-pip-version-check", "-q", "--upgrade", "pip"])
    if subprocess.call([str(VPY), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(req)],
                       cwd=BACKEND) == 0:
        stamp.write_text(digest)
        return
    say("pip could not install the packages; the error above names the one that failed. "
        "Python 3.12 from python.org is the safest choice.")
    sys.exit(1)


def port_state(port: int) -> str:
    """'free', 'grampool' (our API already answers there) or 'busy' (something else holds the port)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
            if r.status == 200 and b'"ok"' in r.read():
                return "grampool"
    except Exception:  # noqa: BLE001
        pass
    with socket.socket() as s:
        s.settimeout(0.5)
        return "busy" if s.connect_ex(("127.0.0.1", port)) == 0 else "free"


def relay(proc: subprocess.Popen, tag: str, tail: deque, ready: threading.Event | None = None,
          ready_text: str = "") -> None:
    assert proc.stdout is not None
    for raw in proc.stdout:
        line = raw.rstrip("\r\n")
        tail.append(line)
        print(f"[{tag}] {line}", flush=True)
        if ready is not None and ready_text and ready_text in line:
            ready.set()


def spawn(cmd: list[str], cwd: Path, env: dict) -> subprocess.Popen:
    kw: dict = {"cwd": str(cwd), "env": env, "stdout": subprocess.PIPE, "stderr": subprocess.STDOUT, "text": True,
                "encoding": "utf-8", "errors": "replace", "bufsize": 1}
    if WIN:
        kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    else:
        kw["start_new_session"] = True
    return subprocess.Popen(cmd, **kw)


def stop(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        if WIN:
            subprocess.call(["taskkill", "/T", "/F", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
        else:
            os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=10)
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass


def start_api(port: int, reload: bool, dist: Path | None = None):
    cmd = [str(VPY), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)]
    if reload:
        cmd.append("--reload")
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8",
               PUBLIC_URL=os.environ.get("PUBLIC_URL", f"http://localhost:{port if dist else 5173}"))
    if dist is not None:
        env["FRONTEND_DIST"] = str(dist)
    proc = spawn(cmd, BACKEND, env)
    tail: deque = deque(maxlen=80)
    threading.Thread(target=relay, args=(proc, "api", tail), daemon=True).start()
    t0 = time.time()
    while time.time() - t0 < 180:
        if proc.poll() is not None:
            break
        if port_state(port) == "grampool":
            return proc, tail
        time.sleep(0.5)
    time.sleep(0.3)
    text = "\n".join(tail).lower()
    say("The API did not start. Its last lines are above.")
    if "address already in use" in text or "error while attempting to bind" in text or "10048" in text:
        say(f"Port {port} is taken by another program. Close it, or run:  python run.py --port {port + 1}")
    elif "modulenotfounderror" in text or "no module named" in text:
        say("A Python package is missing. Delete backend/.venv and run python run.py again to reinstall.")
    elif "secret_key" in text:
        say("APP_ENV=production needs SECRET_KEY in backend/.env (or remove APP_ENV for a local run).")
    stop(proc)
    sys.exit(1)


# ---------------------------------------------------------------------------------------------- web side
def find_npm() -> str | None:
    npm = shutil.which("npm.cmd") if WIN else None
    return npm or shutil.which("npm")


def build_web(install: bool) -> Path | None:
    """npm install (first time) and npm run build: the API then serves frontend/dist itself."""
    npm = find_npm()
    if not npm:
        say("Node.js is not installed (npm was not found). Install Node 20 or newer from nodejs.org and run again.")
        return None
    if install and not (FRONTEND / "node_modules").exists():
        say("installing the screens' packages (npm install, first run only)")
        if subprocess.call([npm, "install"], cwd=str(FRONTEND)) != 0:
            say("npm install failed (see above). Fix that, then run again.")
            return None
    say("building the screens (npm run build)")
    if subprocess.call([npm, "run", "build"], cwd=str(FRONTEND)) != 0:
        say("The build failed (see above).")
        return None
    return FRONTEND / "dist"


def start_web(api_port: int, install: bool, open_browser: bool):
    npm = find_npm()
    if not npm:
        say("Node.js is not installed (npm was not found). Install Node 20 or newer from nodejs.org and run again.")
        return None
    if install and not (FRONTEND / "node_modules").exists():
        say("installing the screens' packages (npm install, first run only)")
        if subprocess.call([npm, "install"], cwd=str(FRONTEND)) != 0:
            say("npm install failed (see above). Fix that, then run again.")
            return None
    env = dict(os.environ, VITE_API_PROXY=f"http://127.0.0.1:{api_port}")
    proc = spawn([npm, "run", "dev", "--", "--port", "5173", "--strictPort"], FRONTEND, env)
    ready = threading.Event()
    threading.Thread(target=relay, args=(proc, "web", deque(maxlen=80), ready, "Local:"), daemon=True).start()
    if ready.wait(90):
        say("GramPool is running: open http://localhost:5173  (Ctrl+C stops both servers)")
        accounts()
        if open_browser:
            try:
                webbrowser.open("http://localhost:5173")
            except Exception:  # noqa: BLE001
                pass
    return proc


def accounts() -> None:
    if os.environ.get("APP_ENV", "").lower() == "production":
        return
    say("Sign in with any 10-digit number as a buyer, helper or seller; the code appears on screen.")
    say("Admin: 9000000001 (create the first hub)   Hub supervisor: 9000000002   (backend/.env can change these)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Start GramPool on this computer.")
    ap.add_argument("--built", action="store_true", help="build the screens and serve everything from the API port")
    ap.add_argument("--api-only", action="store_true")
    ap.add_argument("--web-only", action="store_true")
    ap.add_argument("--no-install", action="store_true")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--reload", action="store_true", help="restart the API when a backend file changes")
    ap.add_argument("--port", type=int, default=8000, help="API port (default 8000)")
    args = ap.parse_args()

    api = web = None
    try:
        if not args.web_only:
            check_python()
            state = port_state(args.port)
            if state == "grampool":
                say(f"A GramPool API is already running on port {args.port}; using it.")
            elif state == "busy":
                say(f"Port {args.port} is taken by another program. Close it, or run:  python run.py --port "
                    f"{args.port + 1}")
                return 1
            else:
                ensure_venv()
                if not args.no_install:
                    pip_install()
                dist = None
                if args.built:
                    dist = build_web(not args.no_install)
                    if dist is None:
                        return 1
                say(f"starting the API on http://127.0.0.1:{args.port} ...")
                api, _ = start_api(args.port, args.reload, dist)
                say(f"API ready: http://127.0.0.1:{args.port}/api/health  (API docs: /api/docs)")
                if args.built:
                    say(f"GramPool is running: open http://localhost:{args.port}  (Ctrl+C stops it)")
                    accounts()
                    if not args.no_browser:
                        try:
                            webbrowser.open(f"http://localhost:{args.port}")
                        except Exception:  # noqa: BLE001
                            pass
        if not args.api_only and not args.built:
            web = start_web(args.port, not args.no_install, not args.no_browser)
            if web is None and api is None:
                return 1
        while True:
            time.sleep(0.5)
            if api is not None and api.poll() is not None:
                say("The API stopped (its last lines are above). Stopping the screens too.")
                return 1
            if web is not None and web.poll() is not None:
                say("The screens' dev server stopped.")
                return 0 if api is None else 1
            if api is None and web is None:
                return 0
    except KeyboardInterrupt:
        say("stopping ...")
        return 0
    finally:
        stop(web)
        stop(api)


if __name__ == "__main__":
    sys.exit(main())
