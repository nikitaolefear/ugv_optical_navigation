#!/usr/bin/env python3
"""Create role tokens for Beta 1.0 DEMO. Never prints token values."""
from __future__ import annotations

import os
import secrets
import sys
from pathlib import Path


def main() -> None:
    path = Path(sys.argv[1])
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.stat().st_size > 0:
        print("TOKENS_EXIST", path)
        return
    body = "\n".join([
        "BETA_OPERATOR=" + secrets.token_hex(24),
        "BETA_ENGINEER=" + secrets.token_hex(24),
        "BETA_SIMULATOR=" + secrets.token_hex(24),
        "",
    ])
    path.write_text(body, encoding="utf-8")
    os.chmod(path, 0o600)
    print("TOKENS_CREATED", path)


if __name__ == "__main__":
    main()
