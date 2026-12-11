#!/usr/bin/env python3
"""Report whether a token is stored on this machine, and for which realm.

    python3 scripts/check_token.py
    python3 scripts/check_token.py --format json

This reports presence only. It does not read the secret, does not call
Quickbase, and never prints the token. Storing a token is `store_token.py`,
which the user runs in a terminal.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
VENDOR_DIR = SCRIPT_DIR / "vendor"
if VENDOR_DIR.is_dir():
    sys.path.insert(0, str(VENDOR_DIR))
sys.path.insert(0, str(SCRIPT_DIR))

import qb_auth  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    try:
        info = qb_auth.status()
    except Exception as exc:  # noqa: BLE001
        info = {"present": False, "store": "", "realm_host": "", "realm_recorded": False,
                "error": f"the credential store could not be queried: {exc}"}
    ok = bool(info["present"] and info["realm_host"])
    if args.format == "json":
        print(json.dumps(info, sort_keys=True))
    else:
        if info["present"]:
            print(f"token present in: {info['store']}")
            print(f"realm: {info['realm_host'] or '(none recorded)'}")
            if not info["realm_host"]:
                print("store it again with scripts/store_token.py to record the realm")
        else:
            print(info.get("error") or "no token is stored on this machine")
            print("run `python3 scripts/store_token.py` yourself in a terminal")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
