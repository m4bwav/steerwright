# steerwright HANDOFF

Status: 0.13.1 (2026-12-22). No build work is open. Left: the wiki, the paid eval run and the next weekly review.

## Where things are

- Code: `skills/steerwright/scripts/`. `sw.py` holds the registry, pages, reviews and forecasts, `inbox.py` what waits on the user, `tidy.py` leftovers. Tests: `python -X utf8 -m unittest discover -s tests`.
- Design: [registry and pages](plans/2026-11-09-design.md), [inbox and tidy](plans/inbox-design.md), [formats of the sources](notes/inbox-sources.md).
- With askwright installed the pages live in its server at `http://127.0.0.1:47631/steer/`. Without it `sw.py serve` uses 47630 or a free port.
- History: `log/`, one file per event. `log/ARCHIVE.md` is a short history of the time before 2026-11-27.
- Wiki: https://github.com/m4bwav/steerwright/wiki. Its own git repository is the source. The home page names 0.12.1, the command list describes 0.4.0.
- This repository is public. Notes about one person's projects, folders, answers and settings go to the private side: `everlast.py resolve <repo> --private` prints the folder.

## Rulings

- Tabling may be indefinite, with no wake date.
- Projects that move together may be merged into one entry that counts once against the WIP limit (`sw.py merge`). A stall inside it is a note, not a review.
- A project's status changes only by the user's answer or explicit word.
- `tidy --apply` removes safe items only, and only after the user has said yes once (`tidy_apply_ok`).
- Weekly reviews start by hand. There is no scheduled task.
- The inbox and tidy work (0.7.0 to 0.11.0) is finished. Its remaining step, the wiki, is item 1 below.

## Next, in order

1. Wiki to 0.13.0: Commands (`inbox`, `tidy`, `set`, `park`, `config.json`), Versions, footer.
2. The paid eval suite for the new SKILL.md, 12 cases. See [TESTS.md](../skills/steerwright/TESTS.md).
3. Optional: read the task files of Backlog.md and Beads, so that such a project gets a forecast.
4. Optional: a repo traffic panel per project, from repo-traffic's CSV.
5. Optional: run an askwright verb from the inbox page. It needs a POST route in askwright; copy buttons cover it today.

## Stop and ask before

Writing into another plugin's state, adding a scheduled task, publishing to a registry.
