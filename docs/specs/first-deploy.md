# Spec: first deploy

Status: written 2026-12-30, before the code it describes.
Covers REVIEW.md items A5 to A10. A1 to A4 came earlier and have no spec.

## Goal

Two people can open Forkd at a public address, swipe on real restaurants near
them, and see their matches. It costs nothing in normal use, and a stranger who
finds the address can't run up a bill.

## What Google allows

Checked 2026-12-30 against the
[Places policies](https://developers.google.com/maps/documentation/places/web-service/policies),
[photo docs](https://developers.google.com/maps/documentation/places/web-service/place-photos),
[service terms](https://cloud.google.com/maps-platform/terms/maps-service-terms) and
[price list](https://developers.google.com/maps/billing-and-pricing/pricing).

| Data | May we store it? |
|---|---|
| Place ID | Yes, with no time limit |
| Latitude and longitude of a place | Up to 30 days |
| Geocoded address and coordinates | Yes, for the end user who asked, not shared between users |
| Name, rating, price, hours, address, photo link | No permission found, so no |
| Photo name | No |

Showing the data requires a visible "Google Maps" credit, any third-party
provider's credit, and the photographer's credit next to a full-size photo.

| Call | Free each month | After that, per 1,000 |
|---|---|---|
| Nearby search with rating and price | 1,000 | $35 |
| Place details with rating and price | 1,000 | $20 |
| Photo | 1,000 | $7 |
| Geocoding | 10,000 | $5 |

## Requirements

**R1. Store only what is allowed (A9).** The database holds place IDs and our own
data (rooms, tastes, swipes, matches, visited). Names, ratings and photos are
fetched when a screen needs them. Nothing from Google is saved by the server, the
phone's storage or the service worker.

- *Check:* after a full swipe-to-match run, no restaurant name, rating or photo
  link appears anywhere in the table.

**R2. Credit Google and photographers (A9).** Every screen that shows restaurant
data shows "Google Maps". Full-size photos show the photographer's name.
Thumbnails may leave it out, because tapping one opens the full-size photo.

**R3. Stay inside the chosen radius (A5).** No card is farther away than the
radius the couple picked.

**R4. An outage looks like an outage (A6).** If Google fails, the deck and the
match list show an error with a retry. "You've seen every spot nearby!" appears
only when every search worked and nothing was left.

**R5. Swipes survive a bad connection (A7).** A swipe that can't be saved is kept
on the phone and resent when the connection returns, when the app is reopened, or
after the next swipe that saves. It is not shown again meanwhile. Resending never
duplicates a match or resets a place marked as visited.

**R6. A hard stop on spending (A8).** The backend counts Google calls per month
and refuses to go past a limit set just under the free allowance. The API
throttles requests. Room codes are long enough that guessing one is not practical.

- *Check:* with the limit reached, no request leaves for Google.

**R7. A deploy can't quietly ship the demo (A10).** A production build without an
API address fails. The setup guide lists every permission the deploy needs.

**R8. The name is Forkd.** *(Later that day it became Hungerly.)* No screen, resource name or document calls the app
Showmance, except where the history is being told.

## Design

- **No shared cache of search results.** Each deck is searched live around the
  room's exact location, which also settles R3 without a finer grid.
- **Remember place IDs only.** For 24 hours the room keeps the IDs each cuisine
  search returned. Once a person has swiped all of them, that cuisine is skipped
  without calling Google again.
- **Matches hold a place ID and dates.** The match list asks for details when it
  opens. The "new matches" badge uses a version of the call that never touches
  Google.
- **Calls run in parallel,** because without a cache a deck needs up to 6 searches
  and 20 photos every time.
- **Monthly counters** live in the same table and are reserved before calling.

## What this costs in use

One deck of 20 cards is up to 6 searches and 20 photos, so photos run out first:
about 47 decks, or 940 cards, a month for everyone using the app. Opening the
match list uses one details call per match, and one photo per unvisited match.
When photos run out, cards still work without them. When searches run out, the
deck shows the error screen until the next month.

## Not in this spec

Details sheet with hours and phone (B1), budgets per person (B2), a compatibility
score that uses both people (B3), partner status (B4), checks on every pull
request (C2), and the App Store.

## Only Bryce can do

Create the Google key with daily quotas, store it in AWS, and decide when to
deploy.
