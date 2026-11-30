# Setting up the weekly scheduled run (Claude Cowork)

**Goal.** The Delivery Hub update starts by itself at your weekly slot, drafts everything and waits for you. When you reply in the run's own session and approve, it finishes the job: it accepts the proposals you approved, publishes, opens and merges the pull request, and cleans up. On its own it only drafts ([Step 7](../07-weekly-rhythm.md)).

**Before you set it up.** Steps 0 to 7 are done, one weekly run has worked in a normal session (the project's `runbook.md`), and [before you start](../before-you-start.md) is done for weekly runs: the parent folder of the delivery checkout attached, delete permission on it, the token file in place and network egress allowed.

## What you do, once

1. **Pick the slot.** The day `rules.counting.week_ends` names, late in your working day. A weekly sync held after the run, or held on the next calendar day in the counting time zone, belongs to the next week's block.
2. **Lay out the folder.** Keep the delivery checkout and a clone of every repo in `code.repos` side by side in one parent folder, with an empty `_worktrees/` folder for the run's scratch worktrees. The run works only in a worktree, never in your checkouts.
3. **Sign in.** The connectors your registry names (meetings, Drive, calendar), and the chat tools in the built-in browser that the registry reads by browser.
4. **Write the project's run notes.** In the delivery repo, add `project/internal/hub-operations/weekly-task.md`: the task's name and slot, the folder path, the artefact links, the one command for refreshing the clones, the approval rules, and any workaround your project needs. Point to it from `runbook.md`. Project details then change through pull requests, not by editing the task.
5. **Create the scheduled task.** In the delivery project's Claude project, ask Claude to create a weekly scheduled task with the prompt below. Set it to require your computer, because the folder is there, and turn on push notifications so a waiting run reaches your phone. Check in your account that a run can reach the folder ([decisions and verification](../../admin/decisions-and-verification.md), item 26).

## The prompt

Write it in four steps. The drafting step is [the hub update prompt](../../templates/hub-update-prompt.md); the rest wraps it.

1. **Refresh, then wait.** Send the person one command that fetches every clone and fast-forwards the delivery checkout's base branch, then stop until they reply "done" ("skip" ends the run). The agent never fetches, pulls or pushes in the person's checkouts.
2. **Draft.** Read `weekly-task.md`, then follow the hub update prompt and the runbook. Before drafting, check that last week's branch reached the base branch (item 5 of [before a weekly run](../session-readiness.md#before-a-weekly-run)). Ask every question in one batch ("Ask once, then produce" in `AGENTS.md`), together with any request to show the browser pane.
3. **Review, then wait.** Send the preview and drafts of any other client artefact the week changes, and the review summary. On request, show each proposal with its exact page text.
4. **On the person's yes.** Accept the approved proposals; read each live artefact, publish the approved build to the same address and record the page version in `state.yml`; commit through `scripts/sync.py`; if the session cannot push, give one command that pushes every branch that needs it; open the pull request; once CI passes and the person approved merging, merge it, check that a build from the merged base branch matches the published page, remove the worktree, and give one command that updates the person's local base branch and deletes the finished branch.

Put these rules in the prompt too:

- The three gates (accepting proposals, publishing, merging) each need the person's explicit yes in that run's session. One reply may cover several. With no reply, nothing is published or merged.
- Whenever the person must run something, give one command that does everything needed at that point.
- Notify the person only when the run is waiting on them or has failed.

## Pitfalls seen in practice

- **Hidden browser pane.** A hidden pane can render nothing. Ask the person to show it before reading. Where a chat tool's page loads history lazily, the agent may read it through the signed-in page's own client calls, never handling a token, and must withhold any message that matches a credential pattern before reading it.
- **Worktree paths.** The session's git may record absolute paths of its own machine; follow item 4 of [before a weekly run](../session-readiness.md#before-a-weekly-run).
- **Counts on the day of the run.** Pass `--today <week ending>` to `count_prs.py`. Merges later that day count toward the week but appear only in the next run's recount, which changes that week's number.
- **Long transcripts.** A tool may save a long transcript to a file instead of returning it. Copy that file into the repo; do not retype it.
- **Rewriting YAML.** Keep each file's line width and its comments, so the diff shows only real changes; edit files with inline comments as text.
- **Checking the live page.** Rebuild last week's `hub/` files and compare with the live page; they should differ only in the generated date. Then the preview's differences are exactly this week's changes.
- **Last week never pushed.** A branch the page was published from but that was never pushed leaves the base branch a week behind; item 5 of [before a weekly run](../session-readiness.md#before-a-weekly-run) catches it.

**Done when** the task is in your scheduled tasks, set to require your computer, `weekly-task.md` is merged, and a first scheduled run has reached the review step.

## If it goes wrong

- The run did not start: the computer was off or the desktop app closed. Run the same prompt in a session.
- A changed prompt has no effect: on a task that requires a computer, approve the new prompt on that computer.
- The session cannot push: the agent gives you one push command ([before you start](../before-you-start.md#6-when-the-session-cannot-push)).
- The run cannot reach the folder: it asks for access once; approve it on the computer.

Back to [Path A: Claude Cowork](cowork.md).
