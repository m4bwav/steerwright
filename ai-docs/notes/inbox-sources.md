# Where "waiting on you" and leftovers come from

Formats that `inbox.py` and `tidy.py` read, surveyed 2026-11-19 and brought up to date with 0.13.0 (2026-12-22). Steerwright reads each owner's output and never repeats its logic. Paths starting with `~` are the home folders of the tools; each has its own environment variable to move it.

## Part 1: what waits on the user

### Pull requests

- `gh search prs` with `--assignee`, with `--label needs-review --owner`, and with `--review-requested`, for `github_user` or `@me`. A label search with no owner returns strangers' pull requests.
- Fields: `repository.nameWithOwner`, `number`, `title`, `labels[].name`, `url`. Cleared when merged, closed or unassigned.

### askwright sets

- Answered but unused: `ask.py sweep` prints JSON with the piles `used`, `check`, `todo`, `fresh`, `gone`. An item has `set`, `title`, `project`, `waiting_days`, `answered[]`, `evidence[]`. Never pass `--apply` from a collector. The `check` pile is mostly agent work and counts after 7 days.
- Not answered yet: `~/.askwright/sessions/<key>.json` points to the set folder. A question is open when it is visible (its `show_if` condition holds for the answers so far) and has no answer in the current `rev`. A set that was consumed, applied, superseded or dismissed does not count.
- Page of a set: `/s/<first 12 characters of the key>/` on the server named in `~/.askwright/dashboard/server.json`.
- Verbs: `ask.py consume <set>`, `ask.py dismiss <set>`.

### chainwright

- `chain_index.py list` prints one JSON line per ledger: `{ledger, exists, added, report}`.
- `chains.json`: `project`, `name`, and per chain `{name, prompt, handoff, state, sessions, history[]}`. A chain waits on the user when it stopped for a reason; `finished`, `done`, `running`, `ready` and `ledger` do not.
- Many registered ledgers belong to test runs in the temp folder and no longer exist; skip them.

### HANDOFF.md

- Bullets under a heading that begins with "Waiting on" and names the user: "Waiting on you", "Waiting on Sam (before release)", "Waiting on Sam and Alex". The list ends at the next heading. No verb; the next session edits the file.

### grindwright

- State folders come from `~/.grindwright/runs.jsonl` (`{state, run}`). Do not search the disk for them.
- `WAITING.md` is generated: `- <person>: <goal> (<item id>), answers on <where>, <path>; unblocks N`. Drop a line that points at an askwright set already listed.

### Backlogs

- Markdown files in the folders of `inbox_backlogs`: `- [ ] <text> #S|#M|#L #needs-<name>`. The size tag gives the minutes: S 2, M 10, L 30. Only files directly in the folder are read.

### evergreen units

- `evergreen.py audit --json`: `units[]` with `name`, `status`, `due`, `flags[]`. Agent work, so 0 minutes for the user.

### Looked at and left out

- everkeep keeps state per repository in `~/.everkeep/state/`, but runs rarely, so it is stale. releasewright stores nothing. Publishes that wait for a go-ahead appear as prose in the handoffs and backlogs.

### Which project an item belongs to

By its askwright project name (`sources.askwright` in the registry), then by the first registered path in `paths[]` that contains it. Pull requests and backlog lines often match none and are listed under "no project".

## Part 2: leftovers

- Worktrees: `git worktree list --porcelain` of each main clone. A squash merge leaves the branch outside the default branch, so ask GitHub for the merged pull request too, and compare the branch's last commit with the commits in it.
- Folders named like a worktree with no `.git`: remains of removed worktrees, safe only when nothing but caches is left.
- Branches: `git for-each-ref --format='%(refname:short) %(upstream:track)' refs/heads`. `[gone]` means the remote branch was deleted, which is no proof of a merge.
- Servers: listening ports from `netstat -ano` joined with `qw.py pid`. That command also matches command lines, so check the process name. `~/.steerwright/server.json` can name a dead pid.
- Scratch: session folders under the agents' temp folder. A folder's own date does not change when a file deeper down does; look at the newest file inside.
