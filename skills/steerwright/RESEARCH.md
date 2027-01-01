# Research: steerwright

Findings that back SKILL.md and the files in `references/`. Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md.

Topic: Project management methods, flow metrics, AI-for-PM tools, solo/creative production practice. Tier `moderate`; dates of the last and next check are in `evergreen.json`.

## Current understanding

- The trackers treat agents as assignees and keep a person as the owner (Linear, Jira, GitHub, Asana, Notion, ClickUp, monday.com). Since mid-2026 they charge for agent runs in metered credits, not in the seat price.
- Their newest features collect what waits on a person: Linear's Priority tab and Workbench, GitHub's draft issues, Backlog.md's inbox. That is the bottleneck, and vendor telemetry now puts numbers on it.
- For one maker with agents a tracker inside the repository (Backlog.md, Beads) fits better than a hosted one.
- Evidence on AI speed-up is still weak: METR found 19 % slower in early 2025 and could not get a clean number for late 2025. Its November 2026 pilot compares two models, not AI with no AI.
- A throughput forecast stands on which periods count. Full periods of the project's own life, empty ones included; about 8 to 12 of them.
- Method standards: PMBOK 8 (Nov 2025, second printing with errata), PRINCE2 version 7, Scrum Guide 2020, Kanban Guide May 2025, SAFe with an AI-Native variant beside Core SAFe since June 2026.
- Trackers die (Height, Project Online, Vibe Kanban's company, Microsoft To Do in 2027); keep state in plain files.

## Open questions

- Is there an open copy of the Army's TC 7-0.1, *After Action Reviews*? Army sites refuse automated reading.
- Does METR publish the redesigned developer study? Nothing newer than February 2026 was out on 2026-12-22.
- Should steerwright read the task files of Backlog.md and Beads, so that such a project gets a real forecast?
- Does a new Smartsheet or PMI survey for 2027 appear in January or February?

## Search plan

Four tracks; every refresh runs at least one query on each, scoped to the time since the last check, with the year. Open vendor and standards pages before any coverage of them. pmi.org, gartner.com, army.mil and alternativeto.net refuse fetches, so mark those "search". `curl` with a browser user agent reads all the other pages named here.

Subject (methods, tools and what they cost):

- Tools: `linear.app/changelog`, `github.blog/changelog` (Copilot, Projects, issues), `atlassian.com/software/jira/dev`, `asana.com/product/ai/ai-teammates`, `notion.com/releases`, `clickup.com/pricing`, `monday.com/pricing`, `todoist.com/help/todoist/product-updates`
- Billing: `<tool> AI credits pricing change <month> <year>`
- Closures: `"project management" tool shutting down OR sunset OR acquired <year>`
- Standards: `scrumguides.org/revisions.html`, `kanbanguides.org`, `framework.scaledagile.com/blog`, `PMBOK errata OR "9th edition" <year>`, `PRINCE2 new edition PeopleCert <year>`
- Research: `metr.org/notes` and `metr.org/blog`, `faros.ai/research`, `Gartner agentic AI projects prediction <year>`, `Smartsheet PPM priorities report <year>`
- Official forums, announcements first: GitHub Community `https://github.com/orgs/community/discussions/categories/copilot-news-and-announcements`, Asana Forum `https://forum.asana.com/c/18/l/latest.json?order=created` (then `/t/<id>.json`), ClickUp `https://feedback.clickup.com/announcements`, Atlassian Community `https://community.atlassian.com/forums/categories/jira-articles-board` (titles only without a browser), monday Community `https://community.monday.com/` (not readable without a browser)

Tooling (skills, servers and trackers for agents):

- GitHub releases of `MrLesk/Backlog.md`, `gastownhall/beads`, `eyaltoledano/claude-task-master`, `zerowand01/markplane`
- `https://registry.modelcontextprotocol.io/v0/servers?search=kanban` (and `search=roadmap`; `search=project` returns mostly other things)
- `path:SKILL.md "project portfolio" OR "keep table abandon"` on GitHub code search; `npx skills find "project management"`

Practice (how one person runs many projects with agents):

- `hn.algolia.com/api/v1/search_by_date?query=project management agents&tags=story`
- `oreilly.com/radar` and `simonwillison.net` on review load and parallel agents; `solo developer many projects agents workflow <year>`
- `solo game developer production scope <year>`, `indie film production schedule practice <year>`

Testing (is a forecast, a cleanup or a skill right):

- `throughput forecast backtest OR calibration Monte Carlo <year>`; `actionableagile.com` blog; Focused Objective spreadsheets
- `https://code.claude.com/docs/en/skills`, `https://code.claude.com/docs/en/plugin-evals`, `https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices`
- Known answers first: run `tests/test_known_answers.py`, then every URL in `references/` with curl

Best sources: vendor changelogs, the standards bodies, metr.org. Noisy: "best alternatives" listicles, Skywork pages, search results for "project" in the MCP registry.

## Findings log

Newest first.

### R-20270101-1 · 2027-01-01 · Practice: open the week with result against expectation (Beck and Andres)
- Summary: Kent Beck with Cynthia Andres, *Extreme Programming Explained*, 2nd edition (2004), ch. 7 (Weekly Cycle): compare last week's result with what was expected, then choose; ch. 12: plan about as much as was finished last week. The authors' experience, no measurement. The forecast here gives a range from up to 12 weeks and stays the better tool for dates; the simple rule only helps to choose the week's list.
- Checked on one registry of 30 projects (642 items): next actions are the same as before for all 30. Of 636 different titles none matches another item, so a wrong "done" is unlikely. Only 2 projects had agreed actions, both in free words that no item has, so "done or not?" will be the usual answer until actions are item titles.
- Left out: a finding that names the state where work piles up (ch. 11). `rituals.md` has it monthly with the cumulative flow chart, and the inbox counts what waits on the person. Slack is in `rituals.md` too.
- Track: practice
- Sources: the book
- Magnitude: 0.15
- Applied: C-20270101-2

### R-20261222-1 · 2026-12-22 · Which periods a throughput forecast may count
- Summary: the script drew from "the last 12 weeks" for every project. For a two-week-old project that finishes 10 a week with 20 left it answered 10 weeks at 50 % where the arithmetic gives 2, because weeks before the project and the running week entered as zeros. Magennis gives the size rule: the chance that the next value falls inside the range of n samples is (n - 1) / (n + 1), so 78 % at 8 and 83 % at 11.
- Track: testing
- Sources: https://www.hanssamios.com/dokuwiki/_media/forecasting_using_data_-_troy_magennis_agile_2016_.pdf (slides 7 to 11, read)
- Magnitude: 0.5
- Applied: C-20261222-1

### R-20261222-2 · 2026-12-22 · Trackers bill agent runs in credits
- Summary: GitHub bills every Copilot plan by AI credits since 1 June 2026, so "one premium request per session" was wrong. Notion put monthly credits into its Business and Enterprise seats on 19 Oct, so "sold as an add-on" was wrong. ClickUp and monday.com sell seats with a monthly number of credits. Linear charges the provider's token price plus $0.25 per 20 minutes and takes your own API key since 12 Nov. New in the same period: Linear Loops, Priority inbox and Workbench, Jira work items to Claude, Cursor, Codex or Copilot, GitHub issue statuses, boards and draft issues, an Asana command line. Via beat project-management: the GitHub notes.
- Track: subject
- Sources: the pages linked in references/ai-and-pm-now.md, read 2026-12-22
- Magnitude: 0.4
- Applied: C-20261222-5

### R-20261222-3 · 2026-12-22 · Trackers that live in the repository
- Summary: Backlog.md (MIT, 2.0.5) keeps one Markdown file per task and asks the person to review spec, plan and code; Beads (MIT, 1.4.2) keeps a dependency graph for agents; Task Master has had no release since March 2026; markplane is small. Licence files read. The MCP registry lists 15 kanban servers, most of them for hosted boards; none adds something these four lack. Response: point.
- Track: tooling
- Sources: https://github.com/MrLesk/Backlog.md, https://github.com/gastownhall/beads, https://github.com/eyaltoledano/claude-task-master, https://github.com/zerowand01/markplane, https://registry.modelcontextprotocol.io/v0/servers?search=kanban
- Magnitude: 0.3
- Applied: C-20261222-5

### R-20261222-4 · 2026-12-22 · Closures and current editions
- Summary: Project Online ended 30 Sept 2026, Vibe Kanban's company closed 10 April 2026, Microsoft To Do's apps stop on 30 June 2027 without moving tasks. PMBOK 8 has an errata list for its second printing with two inverted formulas. PRINCE2 was renamed in January 2026 with no new edition. AI-Native SAFe was announced 16 June 2026 beside Core SAFe. Scrum Guide 2020 and Kanban Guide May 2025 are unchanged.
- Track: subject
- Sources: https://techcommunity.microsoft.com/blog/plannerblog/microsoft-project-online-is-retiring-what-you-need-to-know/4450558, https://9to5google.com/2026/11/20/microsoft-to-do-shut-down-wunderlist/, https://vibekanban.com/blog/shutdown, https://www.pmi.org/-/media/pmi/documents/public/pdf/pmbok-standards/pg8-errata---second-printing.pdf, https://framework.scaledagile.com/blog/ai-native-safe-is-the-operating-model-for-the-ai-native-organization (all read); PRINCE2 through search results
- Magnitude: 0.2
- Applied: C-20261222-5

### R-20261222-5 · 2026-12-22 · Review load has numbers; METR's pilot compares two models
- Summary: Faros telemetry (22,000 developers, March 2026) has the median review 441.5 % longer and 31.3 % more pull requests merged unread under heavy AI use; vendor data. METR's pilot of 30 Nov 2026 found a newer model 1.8 times as fast as an older one on one task, not significant. No new result of the developer study.
- Track: practice
- Sources: https://www.oreilly.com/radar/agentic-code-review/, https://metr.org/notes/2026-11-30-measuring-ai-uplift-on-a-fixed-research-task/ (read)
- Magnitude: 0.2
- Applied: C-20261222-5

### R-20261222-6 · 2026-12-22 · Skill authoring and eval docs
- Summary: a description may hold 1,024 characters and is written in the third person with the words people use; a reference page over 100 lines should start with a list of its contents; references stay one level below SKILL.md. `claude plugin eval` got fixes in several Claude Code releases but nothing that changes this suite. No published backtest of throughput forecasts was found since November.
- Track: testing
- Sources: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices, https://code.claude.com/docs/en/skills, https://code.claude.com/docs/en/plugin-evals (read)
- Magnitude: 0.1
- Applied: C-20261222-6

### R-20261109-1 · 2026-11-09 · Verification pass on reference files
- Summary: 76 URLs status-checked; key facts confirmed by opening pages or search. Corrected: METR "18% faster" is METR's own late-2025 raw estimate (marked unreliable by METR), not a blog number; Asana "30+ agents / chief of AI staff June 2026" unconfirmed (Asana Dash is "AI chief of staff"); Notion Custom Agents launched 24 Feb 2026, credits from 4 May 2026; monday.com relaunch 6 May 2026; Agent HQ Claude/Codex 4 Feb 2026; Kanban Guide current v2025.5; PMBOK 8 has 40 processes, 7th sold until 2026-07-08. Dead links: GTD episode 43, TOCICO BoK page, TC 25-20 PDF, workmanagementhub roundup.
- Track: subject
- Sources: metr.org/blog/2026-02-24-uplift-update, linear.app/changelog (three entries), github.blog/changelog/2026-07-23, asana.com/inside-asana/spring-release-2026, smartsheet.com/ppm-priorities-report-2026-mobile, kanbanguides.org/english, scrumguides.org
- Magnitude: minor
- Applied: C-20261109-1
