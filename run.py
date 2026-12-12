"""Start the whole CricBot stack for local development.

    source CricBot_env/bin/activate
    python run.py            # rasa + actions + gateway + frontend
    python run.py --no-frontend

Ctrl+C stops everything. Child output goes to ./logs/<name>.log.
"""
import argparse
import os
import shutil
import socket
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "logs"
BIN = Path(sys.executable).parent  # use the active venv's rasa, not whatever is first on PATH


def rasa_cmd(*args):
    exe = BIN / "rasa"
    return [str(exe if exe.exists() else "rasa"), *args]


def services(with_frontend):
    items = [
        ("rasa", rasa_cmd("run", "--enable-api", "--cors", "http://localhost:3000"), ROOT),
        ("actions", rasa_cmd("run", "actions"), ROOT),
        ("gateway", [sys.executable, "-m", "gateway.app"], ROOT),
    ]
    if with_frontend:
        items.append(("frontend", [shutil.which("npm") or "npm", "start"], ROOT / "frontend"))
    return items


PORTS = {"rasa": 5005, "actions": 5055, "gateway": 8081, "frontend": 3000}


def port_busy(port):
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-frontend", action="store_true")
    args = parser.parse_args()

    if not (ROOT / ".env").exists():
        print("warning: .env not found - copy .env.example to .env first", file=sys.stderr)
    if not list((ROOT / "models").glob("*.tar.gz")):
        print("warning: no trained model in ./models - run `rasa train` first", file=sys.stderr)

    try:
        import settings
        PORTS["gateway"] = settings.GATEWAY_PORT
    except ImportError:
        pass
    busy = [(n, p) for n, p in PORTS.items() if (n != "frontend" or not args.no_frontend) and port_busy(p)]
    if busy:
        for name, port in busy:
            print("port %d (%s) is already in use - stop the old process (lsof -ti :%d | xargs kill)"
                  % (port, name, port), file=sys.stderr)
        return 1

    LOGS.mkdir(exist_ok=True)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))  # same cleanup as Ctrl+C
    procs = []
    try:
        for name, cmd, cwd in services(not args.no_frontend):
            log = open(LOGS / ("%s.log" % name), "w")
            procs.append((name, subprocess.Popen(cmd, cwd=cwd, stdout=log, stderr=subprocess.STDOUT,
                                                 start_new_session=True), log))
            print("started %-8s (logs/%s.log)" % (name, name))
        while True:
            time.sleep(2)
            for name, proc, _ in procs:
                if proc.poll() is not None:
                    print("%s exited with code %s - see logs/%s.log" % (name, proc.returncode, name), file=sys.stderr)
                    return 1
    except KeyboardInterrupt:
        print("\nstopping...")
        return 0
    finally:
        for _, proc, log in procs:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
        for _, proc, log in procs:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
            log.close()


if __name__ == "__main__":
    sys.exit(main())

# source CricBot_env/bin/activate
# python run.py
# deactivate
