# Adopting a running project

Use this guide when the project already shares something with the client: status decks, weekly emails, trackers, wiki or Notion pages, a shared Drive folder, dashboards, meeting-note pages or release notes. It sits beside Steps 1 to 7, not after them. Do the inventory below while you give the brief in [Step 1](01-project-brief.md), and carry on through Steps 5 to 7.

A new project and a running project get equal billing, and the steps are the same. The difference is that a running project has a baseline: what the client already sees.

**The principle: existing artefacts are claims, not sources.** A hand-built report can be out of date, can name a tool the project does not use, and can simply be wrong. Treat it as a baseline to check against the registry and the repos, never as the truth.

## You do, with the agent

1. **Inventory every client-shared artefact.** Status decks, weekly emails, trackers, wiki or Notion pages, shared Drive folders, dashboards, meeting-note pages, release notes. For each one, record who maintains it and how often.
2. **Mark what each one covers.** For each artefact, say which Delivery Hub page it covers (release notes, timeline, security, hours, sprints) and which parts it does not cover.
3. **Make the baseline a source.** Tag each artefact as a source in `registry.yml` with the visibility the client already has, and use it as the acceptance test for the shadow cycle in [Step 7](07-weekly-rhythm.md).
4. **Check its claims.** The agent compares each claim in the artefact with the facts in the registry and the repos, and lists every claim as `matches`, `contradicts` or `unverifiable`, with the evidence. You see the list in the review in [Step 6](06-review-and-publish.md).
5. **Decide per artefact:** keep it as it is, fold it into the Delivery Hub, or retire it after the shadow cycle.
6. **Never overwrite a client-shared artefact without your approval.** The agent drafts replacement text only, and checks each claim in it against the facts before it asks you to accept it. A correction can be wrong too.

## What gets written

If the baseline is a published Delivery Hub page, the agent parses it into proposals, one per section, stamped with the page's version (`extract_from_page`, see [scripts](../scripts/README.md)). Once you accept them, the `hub/` files are the source and the page is checked against them: the repo must never be older than the page. Releases are matched by id, never by position, because the page may list them newest first.

**Stage 1 lands as one pull request.** A running project usually moves into the layout after Step 5, when `validate` is strict, so a pull request with only part of Stage 1 (for example one function folder) fails. Put every Stage 1 file and folder in a single pull request, authored by you: as PM you hold all four functions until you hand them over in [Step 3](03-team-registry.md), and a Stage 1 migration is a change you may make across folders even after that (`git.cross_function_prs`). There is no partial or migration mode. See [the layout](repo-layout.md), rule 9.

**Fields the page does not show.** Some required values cannot be read from an existing page: the release a capability arrived in, when a security claim was last verified, and the week blocks for past weeks. Mark a value unknown where its schema allows that. Otherwise infer it from the repos, the registry and the meeting summaries, and set `inferred: true` on that item (a capability item, a security card, a milestone or a week block). The flag is never shown on the client page. `validate` lists every file that holds an inferred value, so the reviewer in [Step 6](06-review-and-publish.md) can confirm each one; remove the flag once a value is confirmed.

**Past weeks on the page.** The page keeps every week file and shows earlier weeks through its week switcher, so a running project can add the weeks before it adopted the layout. Put each one together from the meeting summaries of every client-visible meeting held that week, the release changes dated in it, the merged pull requests' descriptions and the client-visible chat digests. Use only what was said or known in that week, not what happened later. Set `reconstructed: {date: <today>}` on each such block: the client sees a Reconstructed badge and a note saying when it was put together. Give each decided item its `meeting` when the week had meetings other than the weekly sync, and leave a week with nothing recorded as a file with empty parts. The weeks go to the person as one proposal, like any other `hub/` change.

The inventory and the decisions go in `project.yml` (fictional example):

```yaml
shared_artefacts:
  - id: weekly-status
    kind: status-page          # status deck, email, tracker, wiki page, dashboard, release notes
    owner: dana
    cadence: weekly
    covers: [release-notes, timeline]
    not_covered: [security, hours]
    decision: undecided        # keep | fold-into-hub | retire-after-shadow-cycle | undecided
conflicts:
  - id: C-1
    claim: "Work is tracked in the client's issue tool"
    stated_by: weekly-status
    date: 2026-10-02
    status: contradicts        # matches | contradicts | unverifiable | resolved
    evidence: "That tool shows no issues; the work is in the repos' pull requests"
```

**Done when** every client-shared artefact is in the inventory with a decision, every claim in each baseline has a status, every contradiction is resolved or recorded as an open item, and every value that could not be read from the baseline is marked unknown or `inferred: true`.

## If it goes wrong

- A claim cannot be checked because its source has no connector: mark it `unverifiable` and say what you would need to check it. Do not guess.
- The baseline changes while you work: the agent re-reads it just before presenting proposals, and proposals based on the old version become `superseded` (see [Step 5](05-seed-starting-data.md)).
- The client's page and the repos disagree and you cannot tell which is right: keep the claim as a `conflicts` entry with status `unverifiable` and ask the person who maintains the artefact.

Back to [how onboarding works](README.md).
