# Build log

How Hungerly was built with Claude, from the Git history and the project's messages.
Raw material for writing about it, so it includes the parts that went wrong.

| Date (2026) | What happened | Evidence |
|---|---|---|
| Mar 1 to 3 | Showmance, a movie and TV matching app, was built in four phases | `1c0dd8e` to `e55dce2` |
| Jul 3 | Bryce dropped it for restaurants: show data would cost money and the idea was less useful. A design document came first, then the first three stages of code | `58177a5`, `29bf8c8` to `4ccd842` |
| Jul 4 | Icons, badge, hosting, a deploy workflow that runs from a phone, and Lighthouse fixes | `a08c29f`, `a8a7ae3` |
| Jul 9 | An AI code review of the AI-written code fixed 10 bugs. The worst: a couple's room "matched" after one person's swipe | `b48536c` |
| Dec 29 | A second review ran the app instead of only reading it. It listed 29 problems and called the app not ready to deploy, although its tests all passed | `e7b6856`, `REVIEW.md` |
| Dec 29 to 30 | The first four problems were fixed, without a spec | PRs 2 and 3 |
| Dec 30 | A spec was written for the first deploy, committed, and then built | `docs/specs/first-deploy.md`, PR 4 |
| Dec 30 | Forkd was renamed Hungerly, because an app called Forkd already existed | `docs/decisions.md` |
| Dec 30 | First deploy to AWS. Two simulated phones swiped on real restaurants and matched, and the database held only place IDs. It also showed 4-second cold starts, fixed by giving each function more memory | `backend/template.yaml` |
| Dec 30 | Solo mode, spec first. The first run on the live app showed a line about a partner while the room loaded, which the faster local test had missed | `docs/specs/solo-mode.md`, PR 6 |

## What the first spec changed

- **Reading the rules beat fixing the bug.** The review proposed a finer map grid for
  the shared search cache, because a 1-mile search could return places 3 miles away.
  Writing the spec meant checking Google's terms, which don't allow that cache at all.
  Removing it fixed the distance bug, the stale "open now" label and the terms problem
  together.
- **A confident claim in the July design was wrong.** It said place data could be
  cached for 30 days. That applies to coordinates only. The design document repeated
  it, the code followed it, and tests enforced it.
- **Requirements became tests.** "Store only what is allowed" is now a test that plays
  a whole swipe-to-match run and searches the database for a restaurant's name.

## What isn't proven yet

- The GitHub deploy workflow has never run. The first deploy was done by hand.
- The app has been checked in a phone-sized browser, not yet on a real phone.
- Nobody has used the app for a real dinner.
- Most of the app was built from a design document, not from specs. Only the
  first-deploy work and solo mode were spec first.
