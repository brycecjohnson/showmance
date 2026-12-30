# Spec: solo mode

Status: written 2026-12-30, before the code it describes.

## Why

Bryce: "a single user mode that would help you sort by cuisine and give you options.
Not just a group or couple thing. that is a differentiator."

Today "Solo Mode" is the couples app with one person in it: 20 cuisine cards to swipe,
then a deck where every like is saved. That is a lot of work for someone who already
knows they want Thai.

## Goal

One person goes from opening the app to a list of places worth eating at in a few taps,
with no partner, no room code and no cuisine round.

## Requirements

**S1. Short setup.** Location, then budget, then straight to picking a cuisine. The
location and budget are remembered.

**S2. Pick a cuisine, get a list.** All 20 cuisines and "Anything" are on one screen.
One tap shows up to 20 nearby places at once, within the chosen radius and budget.
Another cuisine is one more tap.

**S3. Sort it.** Best (rating, less a little for distance), nearest, or cheapest.
Sorting covers the whole list and doesn't call Google again. Places with no known price
go last when sorting by cheapest.

**S4. Save it.** A place can be saved to the "Places" list from the list or its details.
A saved place still appears in later lists, marked as saved. Saving uses the same
resend-until-saved path as swipes.

**S5. Nothing about couples.** Someone alone never sees a room code, "matched" or
"your partner". Swiping stays available on its own tab.

**S6. Same Google rules.** Nothing but place IDs stored, credits shown, calls counted,
and an outage shown as an outage (see [first-deploy.md](first-deploy.md)).

**S7. Couples see no change.**

## Design

- New endpoint `GET /options/{code}?cuisine={id or any}`. It makes one Google search, so
  "Anything" searches for restaurants in general instead of running every cuisine. It
  ignores what the person has swiped: a list is for looking, not for using up.
- The radius, budget and ranking rules move from the deck into shared code, so the list
  and the deck can't drift apart.
- Photos for the 10 best places only. The rest show an icon.
- The chosen cuisine is in the page address, so nothing is searched until a tap asks.

## What this costs in use

One tap is 1 search and up to 10 photos. Alone, that is about 95 lists a month with
photos, and up to 950 without, from the same allowance the couples deck uses.

## Not in this spec

Removing a saved place, picking several cuisines at once, inviting a partner into a solo
room, and lists for couples.
