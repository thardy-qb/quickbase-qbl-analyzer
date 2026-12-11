from __future__ import annotations

import hashlib
import json
import re
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Mapping, Optional, Sequence, Union

from ._version import __version__


ENDPOINT = "https://api.quickbase.com/v1/solutions/syntaxcheck"

_REALM_DOMAIN = ".quickbase.com"
_HOST_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_SCHEME = re.compile(r"^https?://", re.IGNORECASE)
_ORIGINAL_STATUS = "X-QBL-ORIGINAL-STATUS"


class _RefuseRedirects(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SyntaxCheckError(
            f"{ENDPOINT} refused a redirect (HTTP {code}); redirects are never followed "
            "because the request carries a credential")


_OPENER = urllib.request.build_opener(_RefuseRedirects)


class SyntaxCheckError(RuntimeError):
    pass


class SyntaxCheckCredentialError(SyntaxCheckError):

    def __init__(self, message: str, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


class RealmHostError(SyntaxCheckError):
    pass


_FINDING = re.compile(
    r"^(?P<code>[A-Za-z]+):\s*(?P<detail>.*?)"
    r"(?:\s+at Line (?P<line>\d+), Column (?P<column>\d+))?$"
)
_PARSE_ERROR = re.compile(
    r"^Provided QBL is not able to be parsed\b.*?"
    r"(?:\s+at line (?P<line>\d+), column (?P<column>\d+)(?:, index \d+)?)?\s*$",
    re.IGNORECASE | re.DOTALL,
)
_WITH_PROPERTY = re.compile(r"^(?P<property>\S+)\s+in\s+(?P<logical_id>\$\S+)\s*(?P<message>.*)$")
_WITHOUT_PROPERTY = re.compile(r"^in\s+(?P<logical_id>\$\S+)\s*(?P<message>.*)$")
_MISSING_PROPERTY = re.compile(r"Missing required property (?P<property>\S+)")
_UNSUPPORTED_TYPE = re.compile(r"Unsupported node type (?P<qbl_type>QB::\S+)")


@dataclass(frozen=True)
class Finding:

    severity: str
    code: str
    message: str
    logical_id: Optional[str] = None
    qbl_property: Optional[str] = None
    qbl_type: Optional[str] = None
    line: Optional[int] = None
    column: Optional[int] = None
    raw: str = ""

    def key(self) -> tuple:
        return (self.severity, self.code, self.qbl_property, self.qbl_type, self.logical_id)


def parse_finding(text: str, severity: str) -> Finding:
    parse_error = _PARSE_ERROR.match(text.strip())
    if parse_error:
        return Finding(
            severity=severity,
            code="ParseError",
            message=text.strip(),
            line=int(parse_error.group("line")) if parse_error.group("line") else None,
            column=int(parse_error.group("column")) if parse_error.group("column") else None,
            raw=text,
        )
    match = _FINDING.match(text.strip())
    if not match:
        return Finding(severity=severity, code="Unparsed", message=text.strip(), raw=text)

    code = match.group("code")
    detail = (match.group("detail") or "").strip()
    line = int(match.group("line")) if match.group("line") else None
    column = int(match.group("column")) if match.group("column") else None

    logical_id = qbl_property = None
    message = detail

    without = _WITHOUT_PROPERTY.match(detail)
    with_property = _WITH_PROPERTY.match(detail)
    if without:
        logical_id = without.group("logical_id")
        message = without.group("message").strip()
    elif with_property:
        qbl_property = with_property.group("property")
        logical_id = with_property.group("logical_id")
        message = with_property.group("message").strip()

    missing = _MISSING_PROPERTY.search(message)
    if missing:
        qbl_property = missing.group("property")

    unsupported = _UNSUPPORTED_TYPE.search(message)
    qbl_type = unsupported.group("qbl_type") if unsupported else None

    return Finding(
        severity=severity,
        code=code,
        message=message or detail,
        logical_id=logical_id,
        qbl_property=qbl_property,
        qbl_type=qbl_type,
        line=line,
        column=column,
        raw=text,
    )


@dataclass(frozen=True)
class SyntaxCheckResult:

    findings: List[Finding]
    status: int
    original_status: Optional[int] = None


def normalize_realm_host(value: str) -> str:
    text = value.strip().lower() if isinstance(value, str) else ""
    text = _SCHEME.sub("", text)
    if text.endswith("/"):
        text = text.rstrip("/")
    labels = text.split(".") if text else []
    if not labels or not all(_HOST_LABEL.match(label) for label in labels):
        raise RealmHostError(
            "realm_host is not a Quickbase realm hostname - expected something "
            "like `myrealm` or `myrealm.quickbase.com`")
    return text if len(labels) > 1 else text + _REALM_DOMAIN


def _read_body(qbl: Union[str, bytes, Path]) -> bytes:
    if isinstance(qbl, bytes):
        return qbl
    if isinstance(qbl, Path):
        return qbl.read_bytes()
    text = str(qbl)
    if "\n" not in text:
        try:
            candidate = Path(text)
            if candidate.is_file():
                return candidate.read_bytes()
        except (OSError, ValueError):
            pass
    return text.encode("utf-8")


def _header(headers: Any, name: str) -> Optional[str]:
    if headers is None:
        return None
    try:
        value = headers.get(name)
        if value is not None:
            return str(value)
        items = headers.items()
    except AttributeError:
        return None
    for key, item in items:
        if str(key).lower() == name.lower():
            return str(item)
    return None


def _int_or_none(value: Optional[str]) -> Optional[int]:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _lines(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [item if isinstance(item, str)
                else json.dumps(item, sort_keys=True) if isinstance(item, (dict, list))
                else str(item)
                for item in value]
    return [value if isinstance(value, str) else str(value)]


def _findings(payload: Mapping[str, Any]) -> List[Finding]:
    out = [parse_finding(text, "error") for text in _lines(payload.get("errors"))]
    out += [parse_finding(text, "warning") for text in _lines(payload.get("warnings"))]
    return out


def _finding_payload(payload: Any) -> Optional[Mapping[str, Any]]:
    if not isinstance(payload, dict):
        return None
    if "errors" in payload or "warnings" in payload:
        return payload
    description = payload.get("description")
    if isinstance(description, str):
        try:
            description = json.loads(description)
        except ValueError:
            return None
    if isinstance(description, list) and description:
        return {"errors": description}
    if isinstance(description, dict) and ("errors" in description or "warnings" in description):
        return description
    return None


def _scrub(text: str, token: str) -> str:
    return text.replace(token, "[token]") if token else text


def _describe(payload: Any, raw: str) -> str:
    if isinstance(payload, dict):
        parts = [str(payload[key]).strip() for key in ("message", "description")
                 if payload.get(key) not in (None, "")]
        if parts:
            return ": ".join(parts)[:300]
    return raw.strip()[:300]


def _interpret(status: int, headers: Any, raw: str, token: str) -> SyntaxCheckResult:
    original = _int_or_none(_header(headers, _ORIGINAL_STATUS))
    effective = original if original is not None else status
    try:
        payload = json.loads(raw)
    except ValueError:
        payload = None

    found = _finding_payload(payload)
    if found is not None and effective in (401, 403) and found is not payload:
        found = None
    if found is not None:
        return SyntaxCheckResult(_findings(found), status, original)

    if effective in (401, 403):
        raise SyntaxCheckCredentialError(
            f"the endpoint refused the credential ({effective}): the token is "
            "missing, expired, was not created in this realm, or the user "
            "cannot use the syntax check"
            + (f" - {_scrub(_describe(payload, raw), token)}" if _describe(payload, raw) else ""),
            effective)
    if effective >= 400 or not 200 <= status < 300:
        raise SyntaxCheckError(f"HTTP {effective}: {_scrub(_describe(payload, raw), token)}")
    raise SyntaxCheckError(f"unexpected response: {_scrub(raw.strip()[:300], token)}")


def _submit(body: bytes, realm_header: str, token: str, timeout: int,
            user_agent: Optional[str]) -> SyntaxCheckResult:
    token = token.strip() if isinstance(token, str) else ""
    if not token:
        raise SyntaxCheckError("no Quickbase user token was given")
    agent = user_agent if user_agent else f"qblparser/{__version__}"
    for label, value in (("token", token), ("user_agent", agent)):
        if "\r" in value or "\n" in value:
            raise SyntaxCheckError(f"{label} contains a line break")

    request = urllib.request.Request(
        ENDPOINT,
        data=body,
        method="POST",
        headers={
            "Authorization": f"QB-USER-TOKEN {token}",
            "Content-Type": "application/x-yaml",
            "QB-Realm-Hostname": realm_header,
            "User-Agent": agent,
            "X-QBL-Errors-As-Success": "true",
        },
    )

    try:
        with _OPENER.open(request, timeout=timeout) as response:
            status = getattr(response, "status", None)
            if status is None:
                status = response.getcode() if hasattr(response, "getcode") else 200
            headers = getattr(response, "headers", None)
            raw = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        if 300 <= exc.code < 400:
            raise SyntaxCheckError(
                f"{ENDPOINT} refused a redirect (HTTP {exc.code}); redirects are never "
                "followed because the request carries a credential") from None
        status, headers = exc.code, exc.headers
        try:
            raw = exc.read().decode("utf-8", "replace") if exc.fp else ""
        except OSError:
            raw = ""
    except (socket.timeout, TimeoutError) as exc:
        raise SyntaxCheckError(f"no response from {ENDPOINT} within {timeout}s") from None
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            raise SyntaxCheckError(
                f"no response from {ENDPOINT} within {timeout}s") from None
        raise SyntaxCheckError(
            f"could not reach {ENDPOINT}: {_scrub(str(exc.reason), token)}") from None
    except OSError as exc:
        raise SyntaxCheckError(
            f"could not read the response from {ENDPOINT}: {_scrub(str(exc), token)}") from None

    return _interpret(int(status), headers, raw, token)


def check_detailed(qbl_text_or_path: Union[str, bytes, Path], *, realm_host: str,
                   token: str, timeout: int = 120,
                   user_agent: Optional[str] = None) -> SyntaxCheckResult:
    host = normalize_realm_host(realm_host)
    return _submit(_read_body(qbl_text_or_path), host, token, timeout, user_agent)


def check(qbl_text_or_path: Union[str, bytes, Path], *, realm_host: str, token: str,
          timeout: int = 120, user_agent: Optional[str] = None) -> List[Finding]:
    return check_detailed(qbl_text_or_path, realm_host=realm_host, token=token,
                          timeout=timeout, user_agent=user_agent).findings


def submission_digest(text: str) -> str:
    normalized = text.replace("\r\n", "\n").rstrip("\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def summarize(findings: Sequence[Finding]) -> str:
    errors = [f for f in findings if f.severity == "error"]
    warnings = [f for f in findings if f.severity == "warning"]
    lines = [f"{len(errors)} error(s), {len(warnings)} warning(s)"]
    for finding in errors + warnings:
        location = f" (line {finding.line})" if finding.line else ""
        lines.append(f"  [{finding.severity}] {finding.code}: {finding.message}{location}")
    return "\n".join(lines)
