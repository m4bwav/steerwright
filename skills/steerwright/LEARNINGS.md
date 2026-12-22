# Learnings: steerwright

Procedural lessons for SKILL.md. Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md (LEARNINGS-FORMAT). Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a workaround, an environment fact, a stated preference, or a failure in use. Trigger and Hypothesis are required. Promote after three confirmations; retire when harmful > helpful.

## Active

### L-001 · 2026-11-09 · "Checked" lines written by agents that did not open sources are not checks
- Trigger: 2026-11-09 verification pass found the reference files marked "checked 2026-11-09" though most sources were never opened; several facts were wrong (METR 18%, Asana agent count)
- Hypothesis: research agents write the check date from the task date, not from what they fetched
- Rule: mark each source line "opened", "via search" or "(unverified)"; a bare date proves nothing
- Evidence: C-20261109-1
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-11-09

### L-002 · 2026-11-09 · `detached-server-git-console`: a detached Windows server opens a console per subprocess
- Trigger: the first page load took about 10 s longer than the same code run in a terminal
- Hypothesis: a server started with DETACHED_PROCESS has no console, so Windows makes one for each git call
- Rule: pass CREATE_NO_WINDOW (0x08000000) to every subprocess the server runs
- Evidence: scripts/sw.py and scripts/inbox.py use NO_WINDOW for all their calls (C-20261222-2 added the last one)
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-22

### L-003 · 2026-12-22 · `forecast-sample-own-life`: periods before the project, and the running one, are not zeros
- Trigger: the forecast for a two-week-old test project came out at 10 weeks where the arithmetic gives 2
- Hypothesis: the sample was "the last 12 weeks" for every project, so empty weeks from before it existed were drawn as weeks with nothing finished
- Rule: try a forecast on a case with a known answer (10 a week, 20 left, 2 weeks) before you trust it; count full periods from the first item on, ending yesterday
- Evidence: R-20261222-1, C-20261222-1, tests/test_known_answers.py
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-22

### L-004 · 2026-12-22 · `safe-means-newest-file`: a folder's own date says nothing about its content
- Trigger: a dry run on a real temp folder rated 255 session folders safe that held a file changed within the last week
- Hypothesis: a folder's date changes only when a direct child is added or removed, not when a file deeper down is written; in the same way a merged pull request says nothing about commits made on the branch afterwards
- Rule: before anything is rated safe to delete, look at the newest file in the whole tree, and at whether the branch's last commit is inside the merged pull request
- Evidence: C-20261222-3, tests/test_tidy.py
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-22

### L-005 · 2026-12-22 · `defaults-belong-in-config`: one person's name, ports and folders do not belong in a public script
- Trigger: a fresh installation's inbox listed nothing and its tidy scanned folders that did not exist
- Hypothesis: the tool grew on one computer, and its owner's values were written into the code as defaults
- Rule: such values go into `~/.steerwright/config.json`; without them the script takes a neutral default or asks for a flag
- Evidence: C-20261222-4, the test "scripts hold no machine paths" in tests/test_known_answers.py
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-22
