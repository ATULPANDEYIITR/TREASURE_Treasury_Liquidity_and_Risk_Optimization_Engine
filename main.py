"""Launch the TREASURE treasury analytics dashboard."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from src.server import serve


def load_local_env_file() -> None:
    """Load simple KEY=VALUE entries from .env without overriding the shell."""
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key in {"TREASURE_HOST", "TREASURE_PORT", "TREASURE_MAX_CONCURRENT_ANALYSES", "TREASURE_REQUEST_TIMEOUT_SECONDS"} and value:
            os.environ.setdefault(key, value)


def main() -> None:
    load_local_env_file()
    parser = argparse.ArgumentParser(description="Run the TREASURE treasury liquidity dashboard.")
    parser.add_argument("--host", default=os.getenv("TREASURE_HOST", "127.0.0.1"), help="Bind address (default: 127.0.0.1).")
    try:
        default_port = int(os.getenv("TREASURE_PORT", "8000"))
    except ValueError:
        parser.error("TREASURE_PORT must be an integer between 1 and 65535")
    parser.add_argument("--port", type=int, default=default_port, help="Port (default: 8000).")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    serve(args.host, args.port)


if __name__ == "__main__":
    main()
