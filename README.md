# steerwright

![A ship's brass helm wheel facing a calm sea of small islands with lighthouses, one glowing route on the water leading ahead](https://raw.githubusercontent.com/m4bwav/steerwright/main/.github/images/banner.jpg)

Project management for one maker with many projects. Steerwright keeps a list of every project, shows how each one is moving, and asks the keep, table or abandon question once a week, so projects end as done, tabled or abandoned instead of drifting.

It sits on top of three sibling plugins and only reads their files:

- **askwright** decision pages: open and answered questions, and where the weekly review asks its question.
- **chainwright** chained sessions: running chains, continue prompts, HANDOFF.md.
- **grindwright** ledgers: items by lane and state, which feed the flow charts and forecast.

## What you get

- A registry at `~/.steerwright/projects.json`, filled by `sw.py discover` and kept by hand.
- A local main page: every project with a health colour, last activity, open asks, running chains, grind counts and next action, a WIP warning and tabled projects whose revisit date has come.
- A page per project: burn-up, cumulative flow, throughput, cycle time, aging work, a Monte Carlo forecast as a date range, milestones, risks and the decision log. The forecast uses only full weeks of the project's own past and names its sample.
- An inbox of everything that waits on you, across all projects: pull requests, unanswered decision pages, handoff notes, backlog lines, stopped chains. `sw.py inbox`, or the "Waiting on you" tab.
- A safe cleanup of what agent sessions leave behind: `sw.py tidy` lists merged worktrees and branches, empty folders, old scratch folders and local servers, and changes nothing. `--apply` removes only what it can prove safe, after you have allowed it once, with an undo note for every step.
- Your repo-traffic dashboard on the same site: `sw.py traffic PATH` once, then a "repo traffic" link on every page opens it at `/traffic`.
- Weekly reviews show the project's HANDOFF and continue prompt, and a project can be tabled indefinitely (no wake date).
- `sw.py up` and a desktop shortcut that start all the page servers; `sw.py down` stops what it started plus steerwright's own server.
- One server: with askwright 0.29.0 or later installed, the pages live inside askwright's shared server at `http://127.0.0.1:47631/steer/`. Without askwright, `sw.py serve` runs its own server on 47630, or on a free port when another program holds 47630 (the next start tries that port again). `--own` forces its own server.
- Reference notes on project management from Gantt to flow metrics and AI tools in 2026, used for advice.

## Quick start

```
python skills/steerwright/scripts/sw.py discover            # proposals only
python skills/steerwright/scripts/sw.py discover --apply    # write them
python skills/steerwright/scripts/sw.py up                  # open the pages
python skills/steerwright/scripts/sw.py review "My game"    # weekly review on an askwright page
python skills/steerwright/scripts/sw.py apply-review        # apply the answers
python skills/steerwright/scripts/sw.py inbox               # what waits on you
python skills/steerwright/scripts/sw.py tidy --root DIR     # leftovers under DIR, a dry run
```

Your name, GitHub login and project folders go into `~/.steerwright/config.json`; the keys are in [SKILL.md](skills/steerwright/SKILL.md) under "Setup once". Coming from 0.12 or older: these values used to be built in for one person, so set `owner`, `discover_roots`, `tidy_roots` and `inbox_backlogs` once.

New to this? Start with [Getting started](https://github.com/m4bwav/steerwright/wiki/Getting-Started). [Python 3.9 or later](https://github.com/m4bwav/steerwright/wiki/Install-Python), standard library only. Tests: `python -m unittest discover -s tests`.

## Works with

steerwright is the hub: it reads what its siblings leave on disk and links to their pages.

- [askwright](https://github.com/m4bwav/askwright): steerwright lists every open askwright set across projects, starts the askwright server if it isn't running, and puts "answer N questions" at the top of your actions. One place shows what is waiting on you.
- [grindwright](https://github.com/m4bwav/grindwright): it shows the grind ledger by lane and rebuilds grindwright's index, so you can see where each project's work is going.
- [chainwright](https://github.com/m4bwav/chainwright): it lists chain runs with their sessions and ledgers. chainwright and grindwright pages link back to the hub when it is installed.

## Install

Google Antigravity: `agy plugin install https://github.com/m4bwav/steerwright`.

## Licence

MIT. See [LICENSE](LICENSE). Security: [SECURITY.md](SECURITY.md).
