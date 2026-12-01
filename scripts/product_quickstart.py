"""In-process product quickstart. MOCK auth, no Docker, no published package.

Run from the repository root:

    set PYTHONPATH=app/backend
    app\\backend\\.venv\\Scripts\\python.exe scripts\\product_quickstart.py
"""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from kp.main import app


def main() -> int:
    started = time.perf_counter()
    with TestClient(app) as client:
        allowed = client.post(
            "/v1/agents/inventory-hint/invoke",
            headers={"Authorization": "Bearer manager"},
            json={"message": "stock", "stream": False},
        )
        denied = client.post(
            "/v1/agents/inventory-hint/invoke",
            headers={"Authorization": "Bearer guest"},
            json={"message": "stock", "stream": False},
        )
    elapsed = time.perf_counter() - started
    print(f"allowed={allowed.status_code} denied={denied.status_code} seconds={elapsed:.3f}")
    print("cleanup=process exit; no containers were started")
    return 0 if allowed.status_code == 200 and denied.status_code == 403 else 1


if __name__ == "__main__":
    raise SystemExit(main())
