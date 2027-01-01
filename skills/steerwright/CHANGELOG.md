# Changelog: steerwright

Every change to SKILL.md and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`) and lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`); test runs are in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:`, `files:`, and a sentence on what changed.

### C-20270101-2 · 2027-01-01 · the weekly review looks back at what was agreed (0.14.0)
- because: R-20270101-1. An agreed action was stored and never compared with the items: once done, it came back as the first proposal of every later review, and on the project page. A stored "Answer N open questions" stayed beside today's count, and an action that is also an open item was listed twice
- files: scripts/sw.py (`agreed_actions`, `agreed_doc`, `next_actions`, `apply-review` stores the date, `merge` keeps it), SKILL.md (weekly review), references/rituals.md, references/books.md, tests/test_sw.py, version fields
- The review page lists last time's actions as done, open, dropped, or "done or not?" when no item has that title. A title that is only a part of an action ("write the intro" in "write the intro and record the voice") can show it open, never done. Done and dropped ones leave the proposals.
- The review page opens again. Its questions had no background text, and askwright refuses such a set since its 2026-11-11 rule, so `sw.py review` ended with "lint failed" and no page.

### C-20270101-1 · 2027-01-01 · a way out of a blocking unknown (0.13.5)
- because: the stall list named "a blocking unknown, with no next step" and offered no remedy for it; the table rule only parked it. Knapp, Sprint (2016), ch. 4, 12, 13 and 17. Book rule, unverified; no trial with an agent was run
- files: references/rituals.md (Question sprint), references/creative-and-solo.md (what restarts a project, when to table), references/glossary.md, version fields

### C-20261229-1 · 2026-12-29 · a damaged registry is never replaced by an empty one (0.13.4)
- because: `projects.json` that could not be read counted as "no projects yet", and the next `add` wrote the empty one over it, exit code 0. A file cut off by a power failure did it, and so did a byte order mark, which Windows PowerShell writes. Found by running `add` on 13 damaged copies (testwright `badfile`): 3 lost all projects, now none
- files: scripts/sw.py (`load`, `read_text`, `main`, `/ping`), scripts/inbox.py (`record_history`), tests/test_damaged.py
- A registry that cannot be read stops every command with the path, and nothing is written. A byte order mark and UTF-16 are read. `inbox-history.jsonl` keeps lines it cannot read and is left alone while another program holds it. The server still answers `/ping`.

### C-20261224-1 · 2026-12-24 · tidy takes links out of a worktree before Git removes it (0.13.4)
- because: Git follows a junction inside a worktree and deletes the files behind it (#30)
- files: scripts/tidy.py, SKILL.md, tests/test_tidy_links.py

### C-20261223-1 · 2026-12-23 · the inbox reads numbered lists and more headings (0.13.3)
- because: it read only bullets under "## Waiting on NAME". Numbered lists, and lists under "Waits on", "Waiting for" or "Open, needs", were skipped without a word: on one registry nothing was read from 8 of the 12 handoff files that had something waiting
- files: scripts/inbox.py (`handoff_bullets`), SKILL.md (sources of the inbox), tests/test_inbox.py

### C-20261222-9 · 2026-12-22 · eval checks name the call they mean
- because: 6 checks used the key `match`, which no runner reads, so any call of the tool passed; 3 said `absent`, so a prompt that must leave the skill alone was asked to call it. No version change.
- files: evals/evals.json

### C-20261222-8 · 2026-12-22 · 0.13.2: the help explains every command
- because: an agent that starts with `sw.py --help` saw 26 names and had to guess, or read the whole skill.
- files: skills/steerwright/scripts/sw.py, tests/test_help.py (new), version fields
- `sw.py --help` says what each of its 26 commands does. It printed only their names. The list in the script is printed now, and the five commands it lacked (`rename`, `apply-review`, `milestone`, `risk`, `shortcut`) are in it.

### C-20261222-7 · 2026-12-22 · 0.13.1: a git call that runs out of time leaves no lock behind
because: `git status` takes `.git/index.lock` to save a refreshed index. When a time limit kills it on a busy drive, the empty lock stays and every later commit in that repository fails (three times in one night in one repository).
files: scripts/sw.py (GIT_OPTIONAL_LOCKS), tests/test_tidy.py.
Every git that `sw.py`, `inbox.py` and `tidy.py` start runs with `GIT_OPTIONAL_LOCKS=0`, as git's documentation advises for background use.

### C-20261222-1 · 2026-12-22 · 0.13.0: forecasts use only the project's own full weeks
because: R-20261222-1; a two-week-old project finishing 10 items a week with 20 left was forecast at 10 weeks instead of 2, because the weeks before it began and the week still running counted as weeks with nothing done.
files: scripts/sw.py (forecast, monte_carlo, review, project page), references/charts.md, tests/test_known_answers.py.
`sw.py forecast`, the review and the project page share one rule: full 7-day periods ending yesterday, from the first item on, at most 12; single days while there are fewer than 8 such weeks; no forecast before 8 full days. The output names its sample. Percentiles use the nearest rank, as charts.md says.

### C-20261222-2 · 2026-12-22 · 0.13.0: the inbox counts what is really open
because: a partly answered decision page was missing from the inbox, follow-up questions that the page hides were counted as open, and finished or ready chains were listed as stopped. On one real registry 6 pages were missing and 6 were listed without an open question.
files: scripts/inbox.py, scripts/sw.py (open_questions), tests/test_inbox.py, tests/test_known_answers.py.
A set is listed with "n of m still open" when a visible question has no answer in the current revision. Headings such as "Waiting on Sam (before release)" and "Sam and Alex" are read. An unknown `--source` is refused instead of printing an empty list.

### C-20261222-3 · 2026-12-22 · 0.13.0: tidy rates fewer things safe, and runs once at a time
because: a branch with commits made after its pull request was merged was rated safe and deleted with `-D`; a scratch folder counted as old by its top folder's date although a file inside had changed that day; two `--apply` runs could overlap.
files: scripts/tidy.py, tests/test_tidy.py.
Safe now needs the branch's last commit inside the merged pull request, no file in the whole tree younger than the limit, and no fresh commit in a worktree. `--apply` takes `tidy.lock`, rechecks the branch's commit just before the step, and counts what is already gone as done. Scratch folders are one row per temp folder with their number and size, and the summary says how many things `--apply` would remove.

### C-20261222-4 · 2026-12-22 · 0.13.0: `sw.py set`, personal defaults moved to config.json, registry fixes
because: the scripts carried one maker's name, folders and ports as defaults, so nobody else got a useful inbox or tidy; goal, target and path could not be changed after `add`; merging two projects gave two items the same id and dropped milestones and risks.
files: scripts/sw.py, scripts/inbox.py, scripts/tidy.py, SKILL.md, tests/.
New keys `owner`, `github_user`, `discover_roots`, `tidy_roots`, `tidy_keep_ports` and `groups` (see SKILL.md, "Setup once"). An installation that relied on the old defaults sets them once. Also: own items count as activity, a project with no activity is reviewed first instead of last, project kinds are guessed from whole words, items, milestones and risks can be closed by their title as well as by id, a wrong id, date or `--only` value is refused with the valid ones, `discover` searches the current folder instead of the plugin's own.

### C-20261222-5 · 2026-12-22 · Reference pages: agent costs, trackers in the repository, current editions
because: R-20261222-2, R-20261222-3, R-20261222-4, R-20261222-5.
files: references/ai-and-pm-now.md, references/history.md, references/rituals.md, references/glossary.md, references/creative-and-solo.md, evals/evals.json.
The tools part is a table with a separate one for what an agent run costs; four trackers that live in the repository and four closures are named; PMBOK errata, PRINCE2 naming and AI-Native SAFe are added; three dead links are replaced. Pages over 100 lines start with a contents line. New trigger case for trackers, new action case for `set`.

### C-20261222-6 · 2026-12-22 · SKILL.md: setup table, inbox and tidy in their own sections, wider description
because: R-20261222-6; the description missed "stalled", "too many projects at once" and "at this rate", the words people use.
files: SKILL.md, evals/evals.json.
Same length as before. The weakest trigger prompt now shares 78 % of its words with the description (25 % before), the strongest decoy 57 %.

### C-20261127-1 · 2026-11-27 · 0.12.1: read the per-event log
because: everlast 0.8.0 split ai-docs/log.md into ai-docs/log/, one file per event, so open PRs stop conflicting on the log.
files: scripts/sw.py, AGENTS.md.
Activity dates now also come from each event file in ai-docs/log/, and the cache fingerprint watches that folder.

### C-20261123-1 · 2026-11-23 · 0.12.0: loading, paging and data UI on every page
because: request of 2026-11-23: loading indicators, paging and good data presentation on every page.
files: scripts/sw.py, scripts/inbox.py, tests/test_sw.py.
While the first cache warm pass runs, page routes return a loading shell (spinner, skeleton, role=status, aria-busy, elapsed seconds) that fetches the page with full=1 and shows Retry plus server-down text on failure. One table helper sorts headers (aria-sort), adds a filter and 25-row paging with "showing X-Y of N" and the page in the URL hash, shows relative dates with the absolute date in the tooltip, and clips long cells with a more button. Sticky headers, right-aligned tabular numbers, visible focus, reduced motion, a generated-at stamp, an empty state on the projects table and a Retry on the error page.

### C-20261119-10 · 2026-11-19 · 0.11.0: inbox age and load metrics
because: inbox chain step H (ai-docs/plans/inbox-design.md).
files: scripts/inbox.py, scripts/sw.py, SKILL.md, tests/test_inbox.py.
Each fresh inbox run keeps a daily snapshot in inbox-history.jsonl. `sw.py inbox --metrics`, a folded section on /inbox and a chart on each project page show decisions waiting per week, minutes queued and median age, per project. Weeks before the first snapshot are backfilled from today's ages.

### C-20261119-9 · 2026-11-19 · 0.10.0: inbox and tidy on the weekly review
because: inbox chain step G (ai-docs/plans/inbox-design.md).
files: scripts/inbox.py, scripts/tidy.py, scripts/sw.py, SKILL.md, tests/test_inbox.py, tests/test_tidy.py.
Each review set's findings page gains a block with the project's waiting items, all projects' counts and aged items, and the last tidy dry run's counts. No new questions.

### C-20261119-8 · 2026-11-19 · 0.9.0: sw.py tidy --apply
because: inbox chain step F (ai-docs/plans/inbox-design.md).
files: scripts/tidy.py, scripts/sw.py, SKILL.md, tests/test_tidy.py.
`tidy --apply` removes only safe items, rechecking each first, and logs every step with its undo note to tidy-log.jsonl. It stays off until tidy_apply_ok is set, after a look at the dry run.

### C-20261119-7 · 2026-11-19 · sw.py tidy: leftover scan, dry run
because: inbox chain step E (ai-docs/plans/inbox-design.md).
files: scripts/tidy.py, scripts/sw.py, SKILL.md, tests/test_tidy.py.
New `sw.py tidy` lists leftover worktrees, wt folders, branches, local servers and scratch folders, each safe, ask or keep with the reason and an undo note. It deletes and kills nothing.

### C-20261119-6 · 2026-11-19 · 0.8.1: inbox code reloads after a plugin update
- because: 0.8.0 installed but askwright's long-lived server kept 0.7.2's inbox module (sys.modules cache), so the page showed no buttons
- files: scripts/sw.py (sibling_module), tests/test_inbox.py
A sibling module is reloaded when its file is in another folder or its mtime changed.

### C-20261119-5 · 2026-11-19 · 0.8.0: one-click clearing on the inbox page
- because: inbox step D: clear an item through the tool that owns it, without steerwright writing that tool's state
- files: scripts/inbox.py (ask_urls, clear_controls), SKILL.md, tests/test_inbox.py
Rows get an Open button (PR link, or the set's /s/<key>/ page read from askwright's session records and dashboard server.json) and copy buttons for `ask.py consume` and `ask.py dismiss`. The under-2-minutes lane now follows the filters.

### C-20261119-4 · 2026-11-19 · 0.7.2: inbox page loads when sw.py is not in sys.modules
- because: 0.7.1 still gave 500 live (KeyError 'steerwright_mounted'): askwright execs sw.py without registering the module
- files: scripts/sw.py (sibling_module), tests/test_inbox.py
The sibling gets this module as `sw` (a snapshot module when it is not registered), reset on every call so a reload of sw.py reaches it.

### C-20261119-3 · 2026-11-19 · 0.7.1: inbox page loads inside askwright's server
- because: /steer/inbox returned 500 (No module named 'inbox'): askwright loads sw.py by path, off sys.path
- files: scripts/sw.py (sibling_module), tests/test_inbox.py
Sibling modules load through `sibling_module()`, which puts the script folder on sys.path and registers the hosted sw as `sw`.

### C-20261119-2 · 2026-11-19 · 0.7.0: inbox page (`/steer/inbox`)
- because: user request 2026-11-19 (inbox chain step C)
- files: scripts/inbox.py (inbox_page), scripts/sw.py (route, tab), SKILL.md, tests/test_inbox.py
A Waiting on you tab and page: oldest first, grouped by project and kind, filter chips for project, kind and source, a lane of items that clear in under 2 minutes, counts in the tab from the cache only.

### C-20261119-1 · 2026-11-19 · inbox collectors (`sw.py inbox`)
- because: user request 2026-11-19 (one place for everything waiting on the user; survey in ai-docs/notes/inbox-sources.md)
- files: scripts/inbox.py, scripts/sw.py, SKILL.md, tests/test_inbox.py
New read-only `sw.py inbox` gathers eight sources into one normalised list mapped to registry projects. Released in 0.7.0.

### C-20261116-1 · 2026-11-16 · 0.6.0: project page shows who is running and links askwright and grindwright
- because: user request 2026-11-16 (see every agent at work in a project before starting another one; one click between the plugins' project pages)
- files: scripts/sw.py (askwright_project, askwright_page_links, who_is_running, project_page, askwright_projects), tests/test_sw.py
A project page has a Who is running section from askwright's agents.py (status, task, branch and folder, evidence; a failed read or missing askwright says so instead of an empty list) and links to the matching askwright project page and grindwright page when the askwright hub answers. askwright project records get their slug from the file name.

### C-20261114-1 · 2026-11-14 · 0.5.1: apply-review marks the review set used in askwright
- because: askwright's answer sweep (askwright 0.31.0) found all six applied 2026-11-09 weekly reviews still listed as unprocessed: apply-review wrote applied.json but never ran `ask.py consume`, so the week warning kept naming them
- files: scripts/sw.py (mark_consumed), tests/test_sw.py
apply-review now runs askwright's `consume` on each set it applies, with the decision as the note; it records `consumed` in its output and carries on when ask.py is absent. Pair: askwright answer-sweep chain.

### C-20261109-4 · 2026-11-09 · 0.4.0: parking lot tab
- because: user request 2026-11-09 (a parking lot tab with a sub-tab per kind, to choose one finished video to keep improving)
- files: scripts/sw.py, SKILL.md, tests/test_sw.py
New status `parked` with a `lot` and `note`; `sw.py park`; Projects / Parking lot tabs; `/parking?lot=` sub-tabs. Parked projects stay off the main table, the WIP count and stall reviews.

### C-20261109-3 · 2026-11-09 · 0.3.2: hide inactive and finished projects, favicon
- because: user request 2026-11-09 (hide inactive and finished projects; a favicon)
- files: scripts/sw.py, tests/test_sw.py
The dashboard and `sw.py status` show only live projects (active, or tabled with its revisit date reached); tabled, done and abandoned fold into a closed list on the page (`/?all=1` or `status --all` shows everything). Pages carry an SVG ship's-wheel favicon served at /favicon.svg.

### C-20261109-2 · 2026-11-09 · 0.3.1: indefinite tabling, repo traffic page, docs in reviews, down fix
- because: review answers and requests of 2026-11-09 (tabling with no date; the project's docs on the review page; the repo traffic site in the dashboard)
- files: scripts/sw.py, SKILL.md, tests/test_sw.py
- Tabling without a date now parks a project with no revisit date (new review option "Table indefinitely"); `sw.py traffic` serves repo-traffic's built dashboard at /traffic with a link on every page; review one-pagers include the HANDOFF head and continue prompt; apply-review skips superseded sets; `down` also stops a steerwright server that `up` did not start.

### C-20261109-1 · 2026-11-09 · Verified reference facts; made the skill an evergreen unit
- because: R-20261109-1; user request
- files: references/ai-and-pm-now.md, references/history.md, references/charts.md, references/rituals.md; new evergreen.json, RESEARCH.md, CHANGELOG.md, LEARNINGS.md, MAINTENANCE.md
- Fixed wrong or loose facts, replaced dead links, and marked every source line "opened", "via search" or "(unverified)".
