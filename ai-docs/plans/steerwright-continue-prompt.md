# steerwright continue prompt

Start in this repository's folder. This prompt does not change between sessions; the state is in [HANDOFF.md](../HANDOFF.md).

## Goal

Keep steerwright, the project management plugin that drives each of a maker's projects to done, tabled or abandoned, correct and current. Work comes from HANDOFF.md's "Next" list.

## Load state

1. Read HANDOFF.md, the newest events in `ai-docs/log/` and the [design note](2026-11-09-design.md). Compare HANDOFF.md's age with the log and the git history, and trust the newer evidence.
2. Read the skills that take part: chainwright for a chain of sessions, askwright for questions, wikiwright for the wiki. Find installed copies through the agent's own plugin list, never by searching its cache.
3. Read the askwright sets that HANDOFF.md names with `ask.py read`. Act on answers. Never fill an unanswered or "not sure" question with its guess.
4. On the owner's computer, also read the private side of this project (`everlast.py resolve <repo> --private`).

## How to work

- Make a worktree and a branch off the remote default branch before you edit.
- Work the "Next" list in order. Skip what waits on the owner and carry on with the rest.
- Hand independent batches (reference checks, tests, wiki) to subagents and keep their short reports.
- Major decisions go on an askwright page while other work carries on. Decide small ones and note them in the log.
- Try `sw.py` on real sibling state only with a scratch `STEERWRIGHT_HOME`.
- Every change to a script gets a test that fails without it.

## Stop and ask before

Writing into another plugin's state, adding a scheduled task, publishing to a registry. If nothing can move without the owner, say what waits and stop early.

## Hand-over, in this order

1. Run evergreen-wrapup on the session if it is installed. Report a failure, never let it block.
2. Write a log event and update HANDOFF.md: status, what waits, the "Next" list.
3. Run chainwright's `chain.py check` on this prompt and fix its findings.
4. Print the start command as the last line: `Execute ai-docs/plans/steerwright-continue-prompt.md`, and name this repository's folder as the place to start.
