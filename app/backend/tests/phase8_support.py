"""Start a local interop service and wait until it answers /health."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

BACKEND = Path(__file__).resolve().parents[1]
SIGNING_KEY = "phase8-demo-signing-key-32chars!"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class ServiceProcess:
    def __init__(self, module: str, port: int, extra: list[str] | None = None, env: dict[str, str] | None = None):
        self.port = port
        self.lines: list[str] = []
        child_env = os.environ.copy()
        child_env["INTEROP_SIGNING_KEY"] = SIGNING_KEY
        child_env["PYTHONUNBUFFERED"] = "1"
        child_env["OTEL_SDK_DISABLED"] = "true"
        child_env.update(env or {})
        command = [sys.executable, "-m", module, "--host", "127.0.0.1", "--port", str(port)]
        command.extend(extra or [])
        self.proc = subprocess.Popen(
            command,
            cwd=BACKEND,
            env=child_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        self._reader = threading.Thread(target=self._pump, daemon=True)
        self._reader.start()

    def _pump(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.append(line)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def wait_ready(self, timeout: float = 20) -> dict:
        deadline = time.time() + timeout
        last = ""
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"service exited {self.proc.returncode}: {''.join(self.lines[-40:])}")
            try:
                response = httpx.get(f"{self.base_url}/health", timeout=0.5, trust_env=False)
                if response.status_code == 200:
                    return response.json()
            except httpx.HTTPError as exc:
                last = str(exc)
            time.sleep(0.1)
        raise TimeoutError(f"health timeout: {last}; log={''.join(self.lines[-40:])}")

    def stop(self) -> str:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        self._reader.join(timeout=2)
        return "".join(self.lines)
