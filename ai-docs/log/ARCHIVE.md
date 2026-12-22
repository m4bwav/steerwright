# steerwright: short history up to 2026-11-23

What was built and learned before the log became one file per event. Changes with their reasons are in [CHANGELOG.md](../../skills/steerwright/CHANGELOG.md).

## 2026-11-09: 0.1.0 to 0.4.0

- The reference pages came from three research passes. Most of their "checked" dates were not backed by an opened page, so a second pass opened 76 links, corrected several facts and marked every source line.
- First run of `discover` found 63 folders. That breaks any WIP limit, so worktrees and clones fold into their main checkout, plugin folders fold into one entry, and `merge` folds others by hand.
- The first page load took 17 seconds, one `git log` per project. A cache with a fingerprint of the folders brought it to 0.03 seconds when warm.
- The detached server still needed 12 seconds for its first page. Each git call opened a console because the server had none; CREATE_NO_WINDOW brought it to 2.6 seconds. Loading now locks per project instead of once for all.
- Tabling with no date became possible, since "not now, no idea when" is an honest answer. A review page shows the project's HANDOFF and continue prompt, so the person can judge the next actions without opening files.
- The parking lot (`parked`, with a lot and a note) holds work at a good-enough cut that may be picked up again. It counts neither against the WIP limit nor in stall reviews.
- The dashboard hides tabled, done and abandoned projects. Idle active ones stay visible, because the stall review needs them seen.
- The sibling plugins link back to steerwright when `~/.steerwright/server.json` names a URL.

## 2026-11-12 and 2026-11-13: public, one server (0.5.0)

- The repository became public, with a wiki, a banner and a social preview.
- `render(path, query, base)` builds every page without a server, so askwright can mount steerwright at `/steer/`. Without askwright it binds its own port exclusively. On Windows SO_REUSEADDR had let it share a port that was already taken.

## 2026-11-19: inbox and tidy (0.7.0 to 0.11.0)

- `gh search prs --label X` with no owner searches all of GitHub.
- askwright loads `sw.py` by path and does not register the module, so a plain import of a sibling file failed inside its server twice. `sibling_module()` loads the sibling either way. Test a new module import with `sw` loaded by path.
- askwright's server outlives a plugin update. A sibling module must reload when its folder or its date changed.
- `qw.py pid` matches command lines, so an editor showed up as a node process. Filter by the process name.
- `tidy` writes `tidy-summary.json`, so a review never waits for a scan that takes a minute.
- The grindwright and chainwright index pages linked to `file:///` addresses, which browsers refuse from a web page. They now go through `/sib/file`, for listed `.html` files only.
- The first real `tidy --apply` ran twice at the same moment, once by an unattended session and once by hand. Look for a running chain before you start a chained prompt yourself. Its dry run had shown 4 rows and removed thousands of things, because one row stood for many folders.
- When the skill is parked in a person's setup, agents read SKILL.md and never call the Skill tool. Evidence that it triggered is the `sw.py` call.

## 2026-11-23: data on every page (0.12.0)

- A loading shell shows only while the first pass fills the cache, so tests and warm servers render directly. It fetches the page again with `full=1`, which also works under `/steer/`.
- The table helper is one script in `page()`, with paging in the browser at 25 rows.
