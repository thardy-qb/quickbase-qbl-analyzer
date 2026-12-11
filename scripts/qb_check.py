#!/usr/bin/env python3
"""Check a QBL file with Quickbase's syntax check (optional, needs a stored token).

    python3 scripts/qb_check.py <file.qbl.yaml> [--format text|json] [--output FILE]

Quickbase's syntax check reads a QBL document and reports the warnings and
errors the platform would raise. It does not change anything in your realm. The
file is sent to https://api.quickbase.com/v1/solutions/syntaxcheck, so this is
the one step in this Skill that uses the network, and it runs only when you ask
for it.

The Quickbase user token comes from the operating system's credential store,
where `store_token.py` put it, and is read immediately before the request. It is
never taken from arguments, files or the environment, and is never printed.

Exit codes: 0 accepted with no errors, 1 errors found, 2 could not check
(no token, credential refused, network, unreadable file).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
VENDOR_DIR = SCRIPT_DIR / "vendor"
if VENDOR_DIR.is_dir():
    sys.path.insert(0, str(VENDOR_DIR))
sys.path.insert(0, str(SCRIPT_DIR))

import qb_auth  # noqa: E402

STORE_HINT = ("Store a token yourself in a terminal with "
              "`python3 scripts/store_token.py`; do not paste it into a chat.")


class CheckUnavailable(RuntimeError):
    """The check could not be performed. The message never holds the token."""


def skill_version() -> str:
    try:
        return (SCRIPT_DIR.parent / "VERSION").read_text(encoding="utf-8").strip() or "unknown"
    except OSError:
        return "unknown"


def _record(finding: Any) -> Dict[str, Any]:
    return {
        "severity": finding.severity,
        "code": finding.code,
        "message": finding.message,
        "logical_id": finding.logical_id,
        "property": finding.qbl_property,
        "line": finding.line,
        "column": finding.column,
    }


def run_check(path: Path) -> Dict[str, Any]:
    """Check one file and return a report. Raises `CheckUnavailable` if it cannot."""
    path = Path(path).expanduser()
    if not path.is_file():
        raise CheckUnavailable(f"file not found: {path}")
    try:
        realm_host = qb_auth.stored_realm_host()
        # The secret is read here, once, immediately before the request.
        token = qb_auth.request_headers(realm_host)["Authorization"].split(" ", 1)[1]
    except qb_auth.AuthError as exc:
        raise CheckUnavailable(str(exc)) from None
    from qblparser import syntax_check  # imported only when a check is requested

    try:
        result = syntax_check.check_detailed(
            path, realm_host=realm_host, token=token,
            user_agent=f"quickbase-qbl-analyzer/{skill_version()}")
    except syntax_check.SyntaxCheckCredentialError as exc:
        raise CheckUnavailable(
            f"Quickbase refused the stored token: {str(exc).replace(token, '[token]')}. "
            + STORE_HINT) from None
    except syntax_check.SyntaxCheckError as exc:
        raise CheckUnavailable(str(exc).replace(token, "[token]")) from None
    except OSError as exc:
        raise CheckUnavailable(f"could not read {path.name}: {type(exc).__name__}") from None
    finally:
        token = ""
    records = [_record(f) for f in result.findings]
    errors = [r for r in records if r["severity"] == "error"]
    warnings = [r for r in records if r["severity"] == "warning"]
    return {
        "checked": True,
        "accepted": not errors,
        "realm": realm_host,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }


def _where(item: Dict[str, Any]) -> str:
    parts = []
    if item.get("line"):
        parts.append(f"line {item['line']}")
    if item.get("logical_id"):
        parts.append(item["logical_id"])
    return f" ({', '.join(parts)})" if parts else ""


def format_text(report: Dict[str, Any]) -> str:
    lines = [f"Quickbase syntax check: {report['error_count']} error(s), "
             f"{report['warning_count']} warning(s)"]
    for title, key in (("Errors", "errors"), ("Warnings", "warnings")):
        if report[key]:
            lines += ["", f"{title}:"]
            lines += [f"  {i['code']}: {i['message']}{_where(i)}" for i in report[key]]
    if report["accepted"]:
        lines += ["", "Accepted: no errors."]
    return "\n".join(lines)


def digest_lines(section: Dict[str, Any]) -> List[str]:
    """Markdown for the digest, from a report or an unavailable record."""
    lines = ["## Quickbase syntax check", ""]
    if not section.get("checked"):
        lines += [f"Not run: {section.get('reason', 'unavailable')}", ""]
        return lines
    lines.append(f"- Realm: `{section['realm']}`")
    lines.append(f"- Errors: {section['error_count']}")
    lines.append(f"- Warnings: {section['warning_count']}")
    lines.append("")
    for title, key in (("Errors", "errors"), ("Warnings", "warnings")):
        if section[key]:
            lines += [f"### {title}", ""]
            lines += [f"- `{i['code']}`: {i['message']}{_where(i)}" for i in section[key]]
            lines.append("")
    return lines


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check a QBL file with Quickbase's syntax check.")
    parser.add_argument("qbl_file", type=Path)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--output", type=Path, default=None,
                        help="write the report to this file instead of printing it")
    args = parser.parse_args(argv)
    try:
        report = run_check(args.qbl_file)
    except CheckUnavailable as exc:
        reason = str(exc)
        if args.format == "json":
            print(json.dumps({"checked": False, "reason": reason, "how_to_store_a_token": STORE_HINT}))
        else:
            print(f"Could not check: {reason}", file=sys.stderr)
            if "store_token.py" not in reason:
                print(STORE_HINT, file=sys.stderr)
        return 2
    text = (json.dumps(report, indent=2, sort_keys=True) if args.format == "json"
            else format_text(report))
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.output}: {report['error_count']} error(s), "
              f"{report['warning_count']} warning(s)")
    else:
        print(text)
    return 0 if report["accepted"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
