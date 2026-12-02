#!/usr/bin/env python3
"""Print today's Breeze login URL. Open it, log in, copy the `apisession` value from the address bar into BREEZE_SESSION in .env."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ccs.breeze_client import login_url  # noqa: E402

if __name__ == "__main__":
    print(login_url())
