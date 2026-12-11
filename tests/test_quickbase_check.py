#!/usr/bin/env python3
"""Tests for the optional Quickbase syntax check. No network: urlopen is mocked."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
FIXTURE = ROOT / "tests" / "fixtures" / "solution-qbl.yaml"
sys.path.insert(0, str(SCRIPTS / "vendor"))
sys.path.insert(0, str(SCRIPTS))

import check_token  # noqa: E402
import qb_auth  # noqa: E402
import qb_check  # noqa: E402
import store_token  # noqa: E402

SECRET = "b9xyz_secret_token_value"


class FakeKeystore:
    def __init__(self, secret=None, realm=None):
        self.secret, self.realm, self.reads = secret, realm, 0

    def store_name(self):
        return "fake store"

    def read_secret(self, service, account):
        self.reads += 1
        return self.secret

    def exists(self, service, account):
        return self.secret is not None

    def describe(self, service, account):
        return (self.secret is not None, self.realm)

    def write(self, service, account, secret, realm):
        self.secret, self.realm = secret, realm
        return True

    def delete(self, service, account):
        self.secret = None
        return True


class FakeResponse:
    def __init__(self, status, body, headers=None):
        self.status, self.headers = status, headers or {}
        self._stream = io.BytesIO(body.encode())

    def read(self, size=-1):
        return self._stream.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


FINDINGS = {"errors": ["BadProperty: KeyField in $Table_Orders at Line 95, Column 20"],
            "warnings": ["ExtraProperty: Manager in $App_Main at Line 29, Column 15"]}


def keystore(secret=SECRET, realm="myrealm.quickbase.com"):
    return mock.patch.object(qb_auth, "_keystore", return_value=FakeKeystore(secret, realm))


def urlopen_returning(status, payload, headers=None):
    return mock.patch("urllib.request.OpenerDirector.open",
                      return_value=FakeResponse(status, json.dumps(payload), headers))


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = qb_check.main(argv)
    return code, out.getvalue(), err.getvalue()


class QbCheckTests(unittest.TestCase):
    def test_findings_exit_1_with_lines_and_logical_ids(self):
        with keystore(), urlopen_returning(207, FINDINGS) as opened:
            code, out, _ = run_main([str(FIXTURE)])
        self.assertEqual(code, 1)
        self.assertIn("1 error(s), 1 warning(s)", out)
        self.assertIn("line 95", out)
        self.assertIn("$Table_Orders", out)
        self.assertLess(out.index("Errors:"), out.index("Warnings:"))
        request = opened.call_args[0][0]
        self.assertEqual(request.get_header("User-agent"),
                         f"quickbase-qbl-analyzer/{qb_check.skill_version()}")
        self.assertEqual(request.get_header("Qb-realm-hostname"), "myrealm.quickbase.com")
        self.assertNotIn(SECRET, out)

    def test_clean_exit_0(self):
        with keystore(), urlopen_returning(200, {"errors": [], "warnings": []}):
            code, out, _ = run_main([str(FIXTURE)])
        self.assertEqual(code, 0)
        self.assertIn("Accepted", out)

    def test_no_token_exit_2_names_store_token(self):
        with keystore(secret=None, realm=None), urlopen_returning(200, {}) as opened:
            code, out, err = run_main([str(FIXTURE)])
        self.assertEqual(code, 2)
        self.assertIn("store_token.py", err)
        opened.assert_not_called()

    def test_refused_credential_exit_2_and_token_absent(self):
        refused = {"message": f"Unauthorized {SECRET}", "description": "bad token"}
        with keystore(), urlopen_returning(401, refused):
            code, out, err = run_main([str(FIXTURE)])
        self.assertEqual(code, 2)
        self.assertNotIn(SECRET, out + err)
        self.assertIn("refused", err)

    def test_network_failure_exit_2(self):
        import urllib.error
        with keystore(), mock.patch("urllib.request.OpenerDirector.open",
                                    side_effect=urllib.error.URLError("offline")):
            code, _, err = run_main([str(FIXTURE)])
        self.assertEqual(code, 2)
        self.assertNotIn(SECRET, err)

    def test_json_shape(self):
        with keystore(), urlopen_returning(207, FINDINGS):
            code, out, _ = run_main([str(FIXTURE), "--format", "json"])
        report = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(set(report), {"checked", "accepted", "realm", "error_count",
                                       "warning_count", "errors", "warnings"})
        self.assertEqual(report["errors"][0]["logical_id"], "$Table_Orders")
        self.assertEqual(report["errors"][0]["line"], 95)
        self.assertNotIn(SECRET, out)

    def test_json_unavailable_shape(self):
        with keystore(secret=None, realm=None):
            code, out, _ = run_main([str(FIXTURE), "--format", "json"])
        self.assertEqual(code, 2)
        self.assertFalse(json.loads(out)["checked"])

    def test_output_file(self):
        with tempfile.TemporaryDirectory() as tmp, keystore(), urlopen_returning(
                200, {"errors": [], "warnings": []}):
            target = Path(tmp) / "report.json"
            code, out, _ = run_main([str(FIXTURE), "--format", "json", "--output", str(target)])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(target.read_text())["accepted"])

    def test_missing_file_exit_2(self):
        with keystore():
            code, _, err = run_main(["/nonexistent/x.yaml"])
        self.assertEqual(code, 2)


class AnalyzerIntegrationTests(unittest.TestCase):
    def _summary(self, *extra):
        import qbl_analyzer
        out = Path(tempfile.mkdtemp(prefix="qbl-chk-"))
        args = qbl_analyzer.argparse.Namespace(
            qbl_file=FIXTURE, table_schema=None, output_dir=out / "o", label="T",
            quickbase_check="--quickbase-check" in extra)
        return qbl_analyzer.run_summary(args), out / "o"

    def test_without_the_flag_nothing_is_networked_or_imported(self):
        code = ("import sys; sys.argv=['qbl_analyzer.py','summary',%r,'--output-dir',%r];"
                "sys.path.insert(0,%r); import qbl_analyzer, json;"
                "rc=qbl_analyzer.main();"
                "bad=[m for m in ('qb_check','qblparser.syntax_check') if m in sys.modules];"
                "print('MODULES',bad)") % (str(FIXTURE), str(Path(tempfile.mkdtemp()) / "o"),
                                          str(SCRIPTS))
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("MODULES []", result.stdout)

    def test_without_the_flag_no_section_and_no_network(self):
        with mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("network")):
            manifest, out = self._summary()
        self.assertNotIn("quickbase_check", manifest)
        self.assertNotIn("Quickbase syntax check", (out / "solution-digest.md").read_text())

    def test_with_the_flag_adds_the_section(self):
        with keystore(), urlopen_returning(207, FINDINGS):
            manifest, out = self._summary("--quickbase-check")
        self.assertEqual(manifest["quickbase_check"]["error_count"], 1)
        digest = (out / "solution-digest.md").read_text()
        self.assertIn("## Quickbase syntax check", digest)
        self.assertIn("$Table_Orders", digest)
        self.assertNotIn(SECRET, digest + json.dumps(manifest))

    def test_with_the_flag_but_no_token_still_analyses(self):
        with keystore(secret=None, realm=None):
            manifest, out = self._summary("--quickbase-check")
        self.assertTrue(manifest["success"])
        self.assertFalse(manifest["quickbase_check"]["checked"])
        self.assertIn("Not run", (out / "solution-digest.md").read_text())


class TokenScriptTests(unittest.TestCase):
    def test_store_token_refuses_without_a_tty(self):
        err = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO("")), redirect_stderr(err), \
                mock.patch("getpass.getpass", side_effect=AssertionError("prompted")):
            code = store_token.main([])
        self.assertEqual(code, 2)
        self.assertIn("needs a terminal", err.getvalue())

    def test_check_token_never_prints_the_token(self):
        for fmt in ("text", "json"):
            out = io.StringIO()
            with keystore(), redirect_stdout(out):
                code = check_token.main(["--format", fmt])
            self.assertEqual(code, 0)
            self.assertNotIn(SECRET, out.getvalue())
            self.assertIn("myrealm.quickbase.com", out.getvalue())

    def test_check_token_reports_missing(self):
        out = io.StringIO()
        with keystore(secret=None, realm=None), redirect_stdout(out):
            code = check_token.main([])
        self.assertEqual(code, 1)
        self.assertIn("store_token.py", out.getvalue())


if __name__ == "__main__":
    unittest.main()
