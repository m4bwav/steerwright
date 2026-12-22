# AI and project management now (checked 2026-12-22)

What the trackers do with AI, what the research says, and what it means for one person running agents. The tools part is **volatile**: open the source before you quote a feature or a price. Vendor pages describe their own product; nothing here was tested.

How sure each source is: "read" = page opened on 2026-12-22; "read Nov" = opened on 2026-11-09 and not again; "search" = seen in search results only, because the site refuses fetches.

On this page: trackers and their agents, what a run costs, trackers in the repository, closures, agentic work tracking, research, what it means for one maker.

## Trackers: agents as assignees

Since 2025 the trackers treat an agent as somebody you hand an issue to. A person stays the owner and the reviewer.

| Tool | What agents do there, December 2026 | Sources |
|---|---|---|
| Linear | You assign an issue to a person and *delegate* it to an agent; the person stays responsible. Loops run recurring jobs on a schedule or an event. A Priority tab in the inbox holds what needs you. Workbench (beta) runs local and cloud agents side by side and shows which ones need attention | read: [assign and delegate](https://linear.app/docs/assigning-issues), [Loops, 20 July](https://linear.app/changelog/2026-07-20-introducing-loops), [Priority inbox, 3 Sept](https://linear.app/changelog/2026-09-03-priority-inbox), [Workbench, 17 Dec](https://linear.app/changelog/2026-12-17-orbit-launches) |
| Jira | Any work item can go to Claude, Cursor, Codex, GitHub Copilot or Atlassian's own coding agent. Planning from a spec and agent loops are still behind a waitlist | read: [Jira for AI-native development](https://www.atlassian.com/software/jira/dev) (page dated 10 Dec) |
| GitHub | Issues go to Copilot's cloud agent, or to Claude or Codex (public preview, every paid Copilot plan). Issues have their own statuses and each repository a board (public preview); since 21 Dec an agent can leave a *draft issue* for you to review | read: [third-party agents](https://docs.github.com/en/copilot/concepts/agent-capabilities/about-agents/about-third-party-coding-agents), [boards, 10 Dec](https://github.blog/changelog/2026-12-10-issue-statuses-and-repository-boards-public-preview-improvements-public-preview/), [draft issues, 21 Dec](https://github.blog/changelog/2026-12-21-issue-timeline-preview-on-by-default-and-draft-issue-status/) |
| Asana | More than 30 prebuilt AI Teammates and a no-code builder; since 16 Dec a rule can hand a step to one. An official command line (13 Nov) answers in JSON, so an agent with a terminal can read and update tasks | read: [AI Teammates](https://asana.com/product/ai/ai-teammates), [rules](https://forum.asana.com/t/bring-ai-teammates-into-your-rules/1164142), [CLI](https://forum.asana.com/t/new-asana-cli-now-available/1161405) |
| Notion | Custom Agents run on a schedule or a trigger; you can connect a ChatGPT plan to the Notion agent | read: [19 Oct post](https://www.notion.com/blog/notion-ai-more-for-less), [releases](https://www.notion.com/releases) |
| ClickUp, monday.com | An assistant and agents inside the board; how far they go depends on the plan | read: [ClickUp prices](https://clickup.com/pricing), [monday prices](https://monday.com/pricing) |
| Todoist | Tasks from speech (Ramble), and an official MCP server through which outside agents read and write tasks | read: [product updates](https://www.todoist.com/help/todoist/product-updates) |

The AI in these tools is good at drafting a status from activity, suggesting labels and duplicates on intake, and turning notes or speech into tasks. It is weak at noticing what did *not* happen. Its risk scores learn from history, and one maker's project has too little of it.

## What an agent run costs

In 2026 these vendors moved to metered AI credits, so a seat price no longer tells you what a run costs. Set a spending limit before you hand over a batch.

| Tool | Billing | Source, read |
|---|---|---|
| GitHub Copilot | All plans bill by AI credits since 1 June; cloud agents also use Actions minutes. The old "one premium request per session" is gone | [1 June](https://github.blog/changelog/2026-06-01-updates-to-github-copilot-billing-and-plans/), [agents](https://docs.github.com/en/copilot/concepts/agent-capabilities/about-agents/about-third-party-coding-agents) |
| Linear | A coding session costs the tokens at the provider's price plus $0.25 per 20 minutes of sandbox. Your own API key works on every plan; a ChatGPT or Claude subscription does not count as one | [20 Aug](https://linear.app/changelog/2026-08-20-coding-environments), [12 Nov](https://linear.app/changelog/2026-11-12-bring-your-own-key) |
| Notion | Business and Enterprise seats include monthly credits since 19 Oct; more can be bought | [19 Oct](https://www.notion.com/blog/notion-ai-more-for-less) |
| ClickUp | Credits per user and month: Core $9 with 1,000, Business $17 with 1,500 (billed yearly) | [prices](https://clickup.com/pricing) |
| monday.com | Credits per month: Basic $9 a seat with 1,000, Standard $12 with 2,000, Pro $19 with 3,000 (billed yearly) | [prices](https://monday.com/pricing) |

## Trackers that live in the repository

For one maker with agents these fit better than a hosted tracker: the tasks are files or a database next to the code, and any agent can read them. READMEs, releases and licence files read 2026-12-22.

| Tool | What it is | State |
|---|---|---|
| [Backlog.md](https://github.com/MrLesk/Backlog.md) | One Markdown file per task in git, with a command line, a terminal board and a web board. You review the spec, then the plan, then the code; agents put their questions in a "Waiting for you" inbox | MIT, 2.0.5 of 21 Dec 2026 |
| [Beads](https://github.com/gastownhall/beads) | A dependency graph for agents in a versioned Dolt database: `bd ready` lists what nothing blocks, `bd update <id> --claim` takes it. Hash ids, so parallel branches do not collide | MIT, 1.4.2 of 21 Dec 2026 |
| [Task Master](https://github.com/eyaltoledano/claude-task-master) | Splits a requirements document into tasks for coding agents | MIT text under its own licence title; last release March 2026 |
| [markplane](https://github.com/zerowand01/markplane) | Roadmap, epics and tasks as Markdown | Apache-2.0, 0.1.8, small |

Steerwright does not read their task files. A project that uses one shows its commits and log entries as activity; put the few items you want forecast in `sw.py item`.

## Tools that closed

Keep project state in plain files you own, so that a tool's end costs nothing.

- Height, an "autonomous project manager" with AI built in, closed on 24 Sept 2025 ([notice, search](https://alternativeto.net/news/2025/3/height-project-management-tool-to-shut-down-by-september-2025)).
- Vibe Kanban's company closed on 10 April 2026; the board lives on as a community project ([read](https://vibekanban.com/blog/shutdown)).
- Microsoft Project Online ended on 30 Sept 2026 ([read](https://techcommunity.microsoft.com/blog/plannerblog/microsoft-project-online-is-retiring-what-you-need-to-know/4450558)).
- Microsoft To Do's apps stop on 30 June 2027. Tasks are not moved to Planner, and personal accounts need another app ([read](https://9to5google.com/2026/11/20/microsoft-to-do-shut-down-wunderlist/)). Export before then.

## Agentic work tracking

- The unit of work is a **session**: one bounded run with a goal, a result and a handback. Trackers record who delegated it, which agent ran and what came back.
- Review is the bottleneck, and there are numbers for it now. In telemetry from 22,000 developers on 4,000 teams (Faros, March 2026) the median review took 441.5 % longer as teams moved to heavy AI use, and 31.3 % more pull requests were merged with no review at all. GitClear counts about four times the code from daily AI users for about 12 % more output than their own year before. Both sell into this market ([Osmani, O'Reilly Radar, 26 June 2026, read](https://www.oreilly.com/radar/agentic-code-review/)).
- Your attention is the scarce part. The new features above (Linear's Priority tab and Workbench, GitHub's draft issues, Backlog.md's inbox) all do one thing: collect what waits on you. Batch those decisions, make each one quick, and never ask a person what an agent could find out.

## What the research says

- METR's trial of July 2025: 16 experienced open-source developers, 246 tasks in their own large repositories. With AI allowed the tasks took **19 % longer**, while the developers believed they had been 20 % faster ([read Nov](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/)).
- METR's follow-up of Feb 2026 has no clean number: 30 to 50 % of the developers held back tasks they did not want to do without AI. The raw estimates (18 % faster for the original group, 4 % for new people, both intervals crossing zero) are "very weak evidence" in METR's own words ([read Nov](https://metr.org/blog/2026-02-24-uplift-update/)). No newer result of that study was out on 2026-12-22.
- METR's pilot of 30 Nov 2026 compares two models instead of AI with no AI: 17 developers assigned at random, one fixed task, eight hours each. The newer model reached the older one's eight-hour result after about 4.4 hours, 1.8 times as fast, with an interval of 0.98 to 3.7, so not significant ([read](https://metr.org/notes/2026-11-30-measuring-ai-uplift-on-a-fixed-research-task/)). Takeaway from all three: measure finished work, not felt speed.
- Gartner (June 2025) predicts that over 40 % of agentic AI projects will be cancelled by the end of 2027. A prediction, not a measurement; still quoted unchanged in 2026 ([search](https://www.gartner.com/en/newsroom/press-releases/2025-06-25-gartner-predicts-over-40-percent-of-agentic-ai-projects-will-be-canceled-by-end-of-2027)).
- Surveys measure use, not results. Smartsheet's 2026 report: 97 % of 1,651 project professionals try AI and 46 % trust it to act unsupervised ([read](https://www.smartsheet.com/ppm-priorities-report-2026-mobile)). APM, Sept 2025: 70 % of 1,000 say their organisation uses it, against 36 % in 2023 ([read](https://www.apm.org.uk/news/ai-use-in-project-management-nearly-doubles-in-just-two-years-apm-survey-finds/)).
- No strong independent study was found on whether AI-written status reports improve results. The known risk is "watermelon" status, green outside and red inside: a summary built from activity hides the work that stalled, because stalled work makes no activity.

## What this means for one maker with agents

- You are the reviewer and the decider. Your minutes are the budget; agent hours are cheap.
- Give each session a goal, a done check and a handback written to disk.
- Limit what waits on you, not only what is in progress. A pile of unreviewed agent output is the real WIP; the default cap is in [creative-and-solo.md](creative-and-solo.md).
- Count finished things. People overrate their own speed with AI.
- Look for silence. No commits and no log entries is not "on track"; go by the date of the last real progress.
- Write the kill criteria at the start, so that stopping is a planned outcome.
