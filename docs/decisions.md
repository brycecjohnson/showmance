# Decisions

Newest first. Each entry says what was decided, why, and what it cost.

## 2026-12-30: Solo mode is a list, not a deck of one
Solo mode was the couples app with one person in it. It is now a cuisine picker and a
sortable list, because someone alone usually knows roughly what they want and has nobody
to agree with. A solo room is still a room underneath, so saving, "Places" and Tonight's
Pick are shared code. **Cost:** a second way to show restaurants, and one more endpoint.

## 2026-12-30: Rename Forkd to Hungerly
Bryce found an existing app called Forkd, and the app is growing beyond couples. It was
renamed before the first deploy because AWS resources can't be renamed later without
losing their data. The Google key keeps its old parameter name.

## 2026-12-30: Store place IDs, not restaurant data
The July design cached Google results for 1 to 30 days and copied names, ratings
and photos onto each match, on the belief that Google allowed 30 days. Reading the
terms showed the 30 days covers coordinates only. The cache and the copies were
removed. **Cost:** more Google calls and a slower match list. **Gain:** it
complies, distances are exact, "open now" is current, and there is less code.

## 2026-12-30: Stop at the free allowance instead of relying on alerts
A budget alert sends an email and doesn't stop calls. The backend now counts calls
and refuses at the limit. **Cost:** heavy use can pause the app until next month.

## 2026-12-30: Longer room codes
Codes went from 4 characters (1.7 million combinations) to 6 characters from a set
without look-alikes (about 1 billion). Nothing was deployed, so no old codes exist.

## 2026-07-03: Name the app Forkd, reuse the repo
The room, swipe and match code didn't depend on movies, so it was kept and only the
content changed. Chains stay in the deck, and an empty deck suggests a wider radius.

## 2026-07-03: Restaurants instead of shows
Bryce's reasons: getting the TV show data was going to cost money, and picking a
restaurant was the more useful problem.
