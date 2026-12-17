# Contributing

Use fictional plan data. Run the same tests and coverage check used by CI.

```sh
python3 -m unittest discover -s tests -v
python3 -m pip install 'coverage==7.15.4'
python3 -m coverage erase
python3 -m coverage run -m unittest discover -s tests
python3 -m coverage combine
python3 -m coverage report --fail-under=95
```

GitHub Actions runs on Python 3.9 and 3.14. The Python 3.14 job requires at least 95% combined line and branch coverage. Record user-facing changes under [Unreleased](CHANGELOG.md#unreleased).
