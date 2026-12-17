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

    def test_pending_and_past_deadline(self):
        self.checks["checks"]["Site B routing neighbor"] = "pending"
        self.assertEqual(decide(self.plan, self.rollback, self.checks, self.before)["decision"], "hold")
        report = decide(self.plan, self.rollback, self.checks, "2026-12-20T03:35:01Z")
        self.assertEqual(report["decision"], "roll_back")
        self.assertIn("The rollback cutoff has passed. Escalate immediately.", report["reasons"])

    def test_bad_plan_and_incomplete_rehearsal(self):
        self.plan.update(planned_finish="2026-12-20T03:45:00Z",
                         rollback_slack_seconds=-600, status="insufficient_rollback_time")
        self.rollback.update(status="incomplete", differences=[{"key": "temporary VLAN"}])
        report = decide(self.plan, self.rollback, self.checks, self.before)
        self.assertEqual(report["decision"], "hold")
        self.assertEqual(len(report["reasons"]), 2)
        report = decide(self.plan, self.rollback, self.checks, self.cutoff)
        self.assertEqual(report["decision"], "roll_back")
        self.assertIn("Escalate to the change lead", report["reasons"][-1])

    def test_invalid_reports(self):
        original = [self.plan, self.rollback, self.checks, self.before]
        for index, override in [
            (0, {"rollback_slack_seconds": True}), (0, {"status": "unknown"}),
            (0, {"rollback_slack_seconds": 10}), (1, {"status": "incomplete"}),
            (1, {"differences": {}}), (2, {"checks": {}}), (2, {"checks": []}),
            (2, {"checks": {" ": "fail"}}), (2, {"checks": {"site": "unknown"}}),
            (3, None), (3, "2026-12-20T03:35:00"),
        ]:
            args = copy.deepcopy(original)
            if index == 3:
                args[index] = override
            else:
                args[index].update(override)
            with self.subTest(override=override), self.assertRaises(ValueError):
                decide(*args)

    def test_invalid_cli_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text('{"status":0,"status":1}')
            args = ["--plan", str(path), "--rollback", str(path),
                    "--checks", str(path), "--at", self.before]
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as error:
                self.assertEqual(main(args), 2)
            self.assertEqual(out.getvalue(), "")
            self.assertIn("duplicate JSON key", error.getvalue())

    def test_markdown_escapes_observed_check_names(self):
        report = decide(self.plan, self.rollback, {"checks": {"Site [A]\n<em>": "fail"}}, self.before)
        self.assertIn(r"Site \[A\] \<em\>: fail", markdown(report))
