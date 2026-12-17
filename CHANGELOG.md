# Changelog

## Unreleased

## [v1.0.0](https://github.com/iamsamrz/network-cutover-go-no-go/releases/tag/v1.0.0)

- Evaluate a planner report, rollback rehearsal report, and observed checks at a supplied decision time.
- Export PROCEED, HOLD, or ROLL BACK with reasons in JSON or Markdown.
- Replay a fictional two-site cutover and recreate the input reports from both upstream releases in CI.

### Quick example

```sh
python3 cutover.py --plan examples/planner-report.json \
  --rollback examples/rollback-report.json \
  --checks examples/checks-neighbor-down.json \
  --at 2026-12-19T22:35:00-05:00 --format markdown
```

The routing neighbor is still down at the cutoff, so the tool reports ROLL BACK and exits 3.
