# Network Cutover Go/No-Go

[![Tests](https://github.com/iamsamrz/network-cutover-go-no-go/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/iamsamrz/network-cutover-go-no-go/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/iamsamrz/network-cutover-go-no-go)](https://github.com/iamsamrz/network-cutover-go-no-go/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](#quick-start)
[![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fiamsamrz%2Fnetwork-cutover-go-no-go%2Fcoverage-badge%2Fcoverage-badge.json)](https://github.com/iamsamrz/network-cutover-go-no-go/actions/workflows/tests.yml)

Replay a network cutover decision from a window plan, a rollback rehearsal, and observed checks. The offline CLI reads local JSON and produces JSON for automation or Markdown for the change record. The change lead applies the decision.

## Quick start

Use Python 3.9 or later from the repository root.

```sh
python3 cutover.py \
  --plan examples/planner-report.json \
  --rollback examples/rollback-report.json \
  --checks examples/checks-neighbor-down.json \
  --at 2026-12-19T22:35:00-05:00 \
  --format markdown
```

The fictional two-site uplink migration has a **10:35 p.m.** local rollback cutoff. To replay each case, change the checks file and decision time as shown. Pass `--format json` for the same decision in machine-readable form.

| Checks file | Decision time (UTC−05:00) | Decision | Exit |
| --- | --- | --- | --- |
| `checks-healthy.json` | `2026-12-19T22:34:00-05:00` | PROCEED | 0 |
| `checks-neighbor-down.json` | `2026-12-19T22:34:00-05:00` | HOLD | 1 |
| `checks-neighbor-down.json` | `2026-12-19T22:35:00-05:00` | ROLL BACK | 3 |

## Decision rules

- Proceed through the cutoff if the plan fits, the rehearsal restored the baseline, and every check passed.
- Hold before the cutoff if any of those conditions fail. A pending check counts as unresolved.
- Roll back at the cutoff with unresolved conditions. After the cutoff, escalate immediately and record ROLL BACK. If the rehearsal was incomplete, escalate to the change lead before executing the unverified rollback.
- Invalid input exits 2 with an error on stderr.

Use reports and checks for the same cutover. The CLI evaluates the supplied evidence and timestamp offline.

## Report inputs

Generate the plan report with [Network Change Window Planner v1.0.0](https://github.com/iamsamrz/network-change-window-planner/releases/tag/v1.0.0). This demo uses a [two-site plan](examples/window-plan.json) with five minutes of joint validation, so the plan fits exactly. Generate the rehearsal report with [Network Rollback Rehearsal v1.0.0](https://github.com/iamsamrz/network-rollback-rehearsal/releases/tag/v1.0.0) using its restored example. CI runs both upstream release commits and checks that the saved reports match.

Observed checks use a nonempty JSON object under `checks`, mapping names to `pass`, `fail`, or `pending`. Output includes the decision, evaluation time, rollback cutoff, and reasons. Output timestamps use UTC.

See the [changelog](CHANGELOG.md) and [contributing guide](CONTRIBUTING.md).
