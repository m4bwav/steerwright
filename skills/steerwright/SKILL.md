---
name: steerwright
description: "Project management for one maker with many projects: a registry of every project with its health, local pages with flow charts and Monte Carlo forecasts, weekly keep / table / abandon reviews on askwright pages, an inbox of everything waiting on the user, and a safe cleanup of leftover worktrees, branches and servers. Use on 'how are all my projects doing', 'which ones are stalled', 'I have too many projects going at once', 'should I table X', 'when will X be done at this rate', 'review my projects', 'what is waiting on me', 'clean up the leftover worktrees and old branches', or a question about project management methods and tools (Kanban, Shape Up, kill criteria, a task tracker for coding agents). Not for picking the next task inside one game (grindwright), chaining sessions (chainwright) or drawing one chart (chartwright)."
---

# Steerwright

Every project should be moving, parked on purpose with a wake condition, or closed. Steerwright keeps the list, shows the evidence and asks the user the keep / table / abandon question. The user decides: a project's status changes only on their answer or explicit word.

Script: `scripts/sw.py` (Python 3.9+, standard library), with `inbox.py` and `tidy.py` beside it. Registry: `~/.steerwright/projects.json`. It reads the homes of askwright, chainwright and grindwright and the project folders, and never writes them.

## Commands

| Task | Command |
|---|---|
| Find projects | `sw.py discover [--root DIR] [--since 30] [--apply]`: proposals from the three sibling plugins and from folders with a HANDOFF.md under `--root`, `discover_roots` or the current folder. Folders that hold plugins or skills come as one project; `--no-group` lists each |
| Add, change, rename, merge | `sw.py add NAME --path P --kind game --goal ... --done-when ... [--target DATE]`, `sw.py set NAME [same flags, --target none clears]`, `sw.py rename OLD NEW`, `sw.py merge A B --into C` (C exists) |
| Portfolio, one project | `sw.py status [NAME] [--json] [--all]` |
| Items, milestones, risks | `sw.py item NAME add "title"` (then `done` or `drop` with its id or title), `sw.py milestone NAME add "Vertical slice" --date 2027-02-01`, `sw.py risk NAME add "GPU busy" --likelihood high --impact med --plan ...` |
| Forecast | `sw.py forecast NAME`: 50 / 85 / 95 % dates by Monte Carlo from full weeks of the project's own past (single days while it is younger than 8 weeks; none before 8 days). Quote the sample it prints |
| Weekly review | `sw.py review NAME` writes and serves an askwright set; `sw.py apply-review [NAME]` applies answered sets |
| Close or park by hand | `sw.py table NAME [--revisit DATE] [--wake "..."]` (no date: tabled for good, never wakes by itself), `sw.py abandon NAME --why ... --keep ...`, `sw.py done NAME`, `sw.py activate NAME` |
| Parking lot | `sw.py park NAME --lot LOT [--note "where it stands"]`: good enough for now, may be picked up again. Own tab (`/parking`), outside the WIP count and the stall reviews |
| Limits | `sw.py wip [N]` (default 8), `sw.py stall [WEEKS]` (default 8) |
| What waits on the user | `sw.py inbox [--json] [--fresh] [--source NAME] [--metrics]`, see below |
| Leftovers | `sw.py tidy [--only worktrees, branches, servers or scratch] [--root DIR] [--all] [--json] [--apply]`, see below |
| Pages | `sw.py up` starts the page servers and opens the main page, `sw.py down` stops only what `up` started, `sw.py shortcut` writes a desktop `.cmd`, `sw.py traffic PATH` serves a built repo-traffic dashboard at `/traffic` |

## Setup once

Ask the user for their name, GitHub login and project folders, and write `~/.steerwright/config.json`. Everything is optional:

| Key | For |
|---|---|
| `owner`, `github_user` | The name notes use ("Waiting on Sam", `#needs-sam`) and the login for pull requests. Without them every name counts as the user and GitHub means the signed-in account |
| `discover_roots`, `tidy_roots`, `inbox_backlogs` | Lists of folders: to search for projects, to scan for leftovers (none set: `tidy` needs `--root`), and with backlog files |
| `inbox_aged_days` (14), `tidy_days` (3), `tidy_scratch_days` (7), `tidy_keep_ports` (47630, 47631) | Ages and ports that change what is flagged or kept |
| `groups` | Folders that `discover` proposes as one project, by folder or by a word in the path: `[{"name": "Films", "kind": "film", "under": ["/home/sam/films"], "contains": ["trailer"]}]` |
| `ask_py` | Path of askwright's `ask.py` when it is not found |

## Inbox

Read-only. It gathers pull requests, askwright sets with open questions or unused answers, grindwright WAITING.md, lists under "Waiting on ...", "Waits on ..." or "needs ..." in HANDOFF.md, `#needs-...` backlog lines, stopped chains and due evergreen units, oldest first, by project. Cached for 15 minutes; a source that fails leaves a note instead of stopping the rest. The page `/inbox` adds filters, a lane for what takes under two minutes, a link to each thing, and buttons that *copy* the askwright command that clears it. `--metrics` counts decisions waiting per week, minutes queued and median age; weeks before the first snapshot are a lower bound.

## Tidy

A dry run deletes and stops nothing. `safe`: merged and clean, an empty folder, a stale record. `ask`: only the user can say (files left in a folder, a branch whose last commit is not in its merged pull request, any local server). `keep`: dirty, unmerged, or touched within `tidy_days`.

`--apply` removes only the `safe` items: it scans again, rechecks each just before the step, uses `git worktree remove` without `--force`, never touches a remote or a server, and logs an undo note per step in `~/.steerwright/tidy-log.jsonl`. It is off until the user has seen a dry run and said yes; then set `"tidy_apply_ok": true`. One run at a time (`tidy.lock`).

On Windows, Git before 2.54 follows a junction (`mklink /J`, a linked `node_modules` for example) when it removes a worktree, and deletes the files of the real folder. So `--apply` takes every link out of the worktree first: the link only, never what it leads to. A link that cannot be taken out keeps the worktree and is named in the result. When Git then refuses, the links go back. If the run is cut off in between, they are in `<worktree>-links-<random>` beside the worktree. Not covered: a link that a running program makes while the removal runs, so stop dev servers and installs in old worktrees first. The undo note brings back the branch and the worktree, not ignored files or links.

## Weekly review

Only when the user asks. For each active project, quietest first when over the WIP limit:

1. `sw.py review NAME`. It checks the kill criteria: no progress for the stall weeks, 85 % forecast past the target, over the WIP limit, no definition of done, open questions. Its guess is low confidence. The page also shows what was agreed last time and which of it is done, the HANDOFF, what waits on the user and the last tidy counts.
2. Say that the page is up. Name the agreed actions marked "done or not?" and ask about them: no item has their title, so the script cannot know. Never fill an unanswered question with the guess.
3. Later `sw.py apply-review`. Keep stores the next three actions, table the revisit date and wake condition, abandon the post-mortem. Then move what is reusable from an abandoned project into the right plugin or note.

## Advice

Answer from the references and name the method ("Annie Duke's kill criteria..."). Use real numbers from `sw.py status --json` and `forecast`, and give a forecast as a range with its confidence, never one date.

- [charts.md](references/charts.md): which chart for which question, how to compute and read it.
- [rituals.md](references/rituals.md): which rituals fit a solo maker with agents, and a cadence.
- [creative-and-solo.md](references/creative-and-solo.md): film, game, music, art and book production; finish or kill; WIP limits.
- [ai-and-pm-now.md](references/ai-and-pm-now.md): what trackers do with agents and what it costs, trackers that live in the repository, research. Volatile.
- [history.md](references/history.md), [glossary.md](references/glossary.md), [books.md](references/books.md): where methods come from and their current editions, terms, reading list.

## Rules

- Read-only over sibling plugins. Stop a process by its PID only. Pages bind to 127.0.0.1.
- `STEERWRIGHT_HOME` moves only steerwright's own files. For a scratch test move `ASKWRIGHT_HOME`, `CHAINWRIGHT_HOME` and `GRINDWRIGHT_HOME` too, or the user's real open questions are counted.
- Item counts come from grindwright ledgers and `sw.py item`. A project without either gets a chart of commits and log entries, which is activity, not scope.

## Step 0: freshness (every use, one read)

Read `evergreen.json` next to this file. If `verify_at_use` is true, re-check the due `volatile_claims` before relying on them, then stamp them (`evergreen.py claims <unit> --stamp due`). If `contradiction` is set or today is on or after `next_due`, tell the user in one line, do the task with the current content, then run `evergreen-refresh` in the same session. If `tests.failing` is non-empty, say so and run `evergreen-tune` after the task.

## While working: capture learnings

If the user corrects you, the same error happens twice, a workaround is found, or an environment fact is discovered, write it to `LEARNINGS.md` (format in MAINTENANCE.md). If a learning proves a claim wrong, fix it, log it in `CHANGELOG.md`, and set `contradiction` in `evergreen.json`.

## Maintenance

Evergreen unit (tier `moderate`). Files: `evergreen.json`, [RESEARCH.md](RESEARCH.md), [CHANGELOG.md](CHANGELOG.md), [LEARNINGS.md](LEARNINGS.md), [TESTS.md](TESTS.md), [MAINTENANCE.md](MAINTENANCE.md). Refresh with `evergreen-refresh`; test with `evergreen-test`.
