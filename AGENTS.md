# AGENTS.md

steerwright: one skill, `skills/steerwright/`. `scripts/sw.py` holds the registry, discover, pages, reviews, forecasts and up/down; `inbox.py` what waits on the user; `tidy.py` leftovers. Design: `ai-docs/plans/`. State: `ai-docs/HANDOFF.md`, log `ai-docs/log/` (one file per event, `everlast.py log`).

- Public repo (since 2026-11-12). No hosted CI; run the tests locally: `python -X utf8 -m unittest discover -s tests`.
- No personal data in this repo: no names, project names, folders, ports or answers of one person, in code, tests or notes. Such values live in `~/.steerwright/config.json`, such notes on the private side (`everlast.py resolve <repo> --private`). A test looks for machine paths in the scripts.
- A release changes the version in `.claude-plugin/plugin.json` and `VERSION` in `sw.py` together (a test compares them) and gets CHANGELOG entries.
- Scripts: standard library only, Python 3.9+, UTF-8, LF. Every change gets a test. Tests use scratch homes (`STEERWRIGHT_HOME`, `ASKWRIGHT_HOME`, `CHAINWRIGHT_HOME`, `GRINDWRIGHT_HOME`), never the real ones.
- Read-only over sibling plugins' state. Kill processes by PID only.
- Plain short sentences, no em dashes, relative links. No AI attribution anywhere.
