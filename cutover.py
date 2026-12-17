"""Evaluate offline network cutover readiness from JSON reports."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("timestamps must include a UTC offset")
    parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    if parsed.utcoffset() is None:
        raise ValueError("timestamps must include a UTC offset")
    return parsed.astimezone(timezone.utc)


def unique_keys(pairs):
    document = {}
    for key, value in pairs:
        if key in document:
            raise ValueError(f"duplicate JSON key: {key}")
        document[key] = value
    return document


def decide(plan, rollback, observations, evaluated_at):
    deadline = timestamp(plan["rollback_deadline"])
    finish = timestamp(plan["planned_finish"])
    now = timestamp(evaluated_at)
    slack = (deadline - finish).total_seconds()
    if (type(plan["rollback_slack_seconds"]) is not int
            or plan["rollback_slack_seconds"] != slack
            or plan["status"] != ("fits" if slack >= 0 else "insufficient_rollback_time")):
        raise ValueError("inconsistent planner status, timestamps, or slack")

    differences = rollback["differences"]
    if (not isinstance(differences, list)
            or rollback["status"] != ("incomplete" if differences else "restored")):
        raise ValueError("inconsistent rollback status or differences")

    checks = observations["checks"]
    if not isinstance(checks, dict) or not checks:
        raise ValueError("checks must be a nonempty object")
    if any(not name.strip() or status not in ("pass", "fail", "pending")
           for name, status in checks.items()):
        raise ValueError("checks require nonblank names and pass, fail, or pending status")

    reasons = []
    if slack < 0:
        reasons.append("The planned finish exceeds the rollback cutoff.")
    if differences:
        reasons.append("The rollback rehearsal did not restore the baseline.")
    for name, status in sorted(checks.items()):
        if status != "pass":
            reasons.append(f"{name}: {status}")

    if now > deadline:
        reasons.append("The rollback cutoff has passed. Escalate immediately.")
    if reasons:
        decision = "hold" if now < deadline else "roll_back"
        if decision == "roll_back" and differences:
            reasons.append("Escalate to the change lead before executing the unverified rollback.")
    else:
        decision = "proceed"
        reasons.append("All checks passed, the plan fits, and the rollback rehearsal restored the baseline.")
    return {
        "decision": decision,
        "evaluated_at": now.isoformat(),
        "rollback_deadline": deadline.isoformat(),
        "reasons": reasons,
    }


def markdown(report):
    labels = {"proceed": "PROCEED", "hold": "HOLD", "roll_back": "ROLL BACK"}
    lines = [
        "# Cutover decision",
        "",
        f"**{labels[report['decision']]}**",
        "",
        f"- Evaluated at `{report['evaluated_at']}`",
        f"- Rollback cutoff `{report['rollback_deadline']}`",
        "",
        "## Reasons",
        "",
    ]
    for reason in report["reasons"]:
        escaped = "".join("\\" + char if char in "\\`*_{}[]<>&~|" else char
                          for char in " ".join(reason.split()))
        lines.append(f"- {escaped}")
    return "\n".join(lines)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True, help="change window planner JSON report")
    parser.add_argument("--rollback", type=Path, required=True, help="rollback rehearsal JSON report")
    parser.add_argument("--checks", type=Path, required=True, help="observed checks JSON")
    parser.add_argument("--at", required=True, help="decision timestamp with UTC offset")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args(argv)
    try:
        report = decide(read_json(args.plan), read_json(args.rollback), read_json(args.checks), args.at)
    except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError) as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2
    print(markdown(report) if args.format == "markdown" else json.dumps(report, indent=2))
    return {"proceed": 0, "hold": 1, "roll_back": 3}[report["decision"]]


if __name__ == "__main__":
    sys.exit(main())
