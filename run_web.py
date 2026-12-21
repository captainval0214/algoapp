from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "server.py"
FRONTEND = ROOT / "frontend"

COMMANDS = (
    [sys.executable, str(SERVER)],
    [
        sys.executable,
        "-m",
        "http.server",
        "5500",
        "--bind",
        "127.0.0.1",
        "--directory",
        str(FRONTEND),
    ],
)


def main() -> None:
    if not SERVER.is_file():
        raise FileNotFoundError(f"Backend server not found: {SERVER}")
    if not FRONTEND.is_dir():
        raise FileNotFoundError(f"Frontend directory not found: {FRONTEND}")

    processes: list[subprocess.Popen[bytes]] = []

    try:
        for command in COMMANDS:
            processes.append(subprocess.Popen(command, cwd=ROOT))

        print("API:      http://127.0.0.1:8001")
        print("Frontend: http://127.0.0.1:5500")
        print("Press Ctrl+C to stop both servers.", flush=True)

        while True:
            for process in processes:
                exit_code = process.poll()
                if exit_code is not None:
                    raise RuntimeError(
                        f"A server stopped unexpectedly (exit code {exit_code})."
                    )
            time.sleep(0.25)

    except KeyboardInterrupt:
        print("\nStopping servers...", flush=True)

    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()

        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()