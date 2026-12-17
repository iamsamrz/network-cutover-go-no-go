import contextlib
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cutover import decide, main, markdown, read_json

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class CutoverTests(unittest.TestCase):
    def setUp(self):
        self.plan = read_json(EXAMPLES / "planner-report.json")
        self.rollback = read_json(EXAMPLES / "rollback-report.json")
        self.checks = read_json(EXAMPLES / "checks-healthy.json")
        self.before = "2026-12-19T22:34:00-05:00"
        self.cutoff = "2026-12-20T03:35:00Z"

    def test_sample_decisions_in_both_formats(self):
        for checks, at, code, decision, title in [
            ("healthy", self.before, 0, "proceed", "PROCEED"),
            ("neighbor-down", self.before, 1, "hold", "HOLD"),
            ("neighbor-down", self.cutoff, 3, "roll_back", "ROLL BACK"),
        ]:
            arguments = [
                "--plan", str(EXAMPLES / "planner-report.json"),
                "--rollback", str(EXAMPLES / "rollback-report.json"),
                "--checks", str(EXAMPLES / f"checks-{checks}.json"), "--at", at,
            ]
            with self.subTest(decision=decision):
                result = subprocess.run([sys.executable, str(ROOT / "cutover.py"), *arguments],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["decision"], decision)
                self.assertEqual(report["rollback_deadline"], "2026-12-20T03:35:00+00:00")
                reason = ("Site B routing neighbor: fail" if code else
                          "All checks passed, the plan fits, and the rollback rehearsal restored the baseline.")
                self.assertEqual(report["reasons"], [reason])
                for fmt in ("json", "markdown"):
                    with contextlib.redirect_stdout(io.StringIO()) as out:
                        self.assertEqual(main([*arguments, "--format", fmt]), code)
                    if fmt == "markdown":
                        self.assertIn(f"**{title}**", out.getvalue())
                        self.assertIn(f"- {reason}", out.getvalue())
                    else:
                        self.assertEqual(json.loads(out.getvalue()), report)
