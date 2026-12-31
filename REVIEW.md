# Hungerly review

Reviewed 2026-12-29 at commit `984bd52`. The list below is kept up to date; the
details further down describe the app as it was on that day.

Items A5 to A10 were done together under `docs/specs/first-deploy.md`. That also
settled B5, B6, B9 and C6. B8 is closed as "won't do": photos may not be stored.

## Summary

The app is in good shape as a demo. It is **not ready to deploy**: some bugs
only appear with real data, and a few already show up in the demo.

- Build passes. 28 frontend and 44 backend tests pass. The SAM template lints clean.
- Lint has 3 old problems (`PosterImage.tsx`, `RoomContext.tsx`).
- The GitHub deploy workflow has never run. The first deploy was done by hand.

**Recommended order:** fix section A, merge the PR, deploy, then use it for real
dinners before starting on the App Store.

How each finding was checked:
**[R]** reproduced by running it, **[C]** read from the code,
**[V]** still needs checking against an outside source or a real phone.

---

## To-do list

### A. Fix before the first deploy

- [x] **A1. Address "Set" button runs off the screen** [R]
- [x] **A2. The last few restaurants are shown twice** [R]
- [x] **A3. Only 6 cuisines are ever searched, picked alphabetically** [R]
- [x] **A4. Leaving a room locks you out of it for good** [R]
- [x] **A5. 1-mile search can return places 3 miles away** [R]
- [x] **A6. A Google outage looks like "You've seen every spot nearby!"** [R]
- [x] **A7. Failed swipes are lost, though the app says "we'll retry"** [C]
- [x] **A8. Limit how much a stranger could spend on your Google key** [C]
- [x] **A9. Google caching and attribution rules** [V]
- [x] **A10. Deploy workflow and setup gaps** [R/C]

### B. Fix before relying on it for real dinners

- [ ] **B1. Detail sheet will be mostly empty with real data** [C]
- [ ] **B2. Second partner overwrites the first partner's budget** [R]
- [ ] **B3. Compatibility score ignores your partner** [C]
- [ ] **B4. No sign of whether your partner has joined** [C]
- [x] **B5. "Open now" can be up to a day old** [C]
- [x] **B6. Swiping right again un-marks a visited place** [R]
- [x] **B7. Failed room join moves on as if it worked** [R]
- [x] **B8. Restaurant photos are never cached offline** [C]
- [x] **B9. Slow first deck: up to 26 Google calls, one at a time** [C]

### C. Cleanup

- [ ] **C1.** Update `react-router-dom` (2 high-severity advisories in shipped packages) and run `npm audit fix` for the dev tools
- [ ] **C2.** Run tests, lint and build automatically on every PR
- [ ] **C3.** Enlarge small tap targets: Settings buttons are 36px high and the share icon is 28px; the project rule is 44px
- [ ] **C4.** Ignore arrow keys while the detail sheet is open; they swipe the card behind it [R]
- [ ] **C5.** Let the match-list price filter handle free places
- [x] **C6.** Expire the in-memory cache in `places.py`, which currently ignores its time limits
- [ ] **C7.** Fix the 3 lint problems
- [ ] **C8.** Share the repeated room/membership check across the 7 handlers that copy it
- [ ] **C9.** Bring `CLAUDE.md`, `DESIGN.md` and the PR title up to date
- [ ] **C10.** Protect the database from accidental deletion (`DeletionPolicy: Retain`, point-in-time recovery)

### D. Only you can do these

- [ ] **D1.** Create the Google key, restrict it to Places (New) and Geocoding, and set **daily quotas** as well as the budget alert
- [ ] **D2.** Add the AWS secrets to GitHub and the Google key to AWS Parameter Store
- [ ] **D3.** Merge the PR (the deploy button does not appear until then; see A10)
- [ ] **D4.** Test on two iPhones, including after "Add to Home Screen"
- [ ] **D5.** Use it for a week of real dinners before Stage 5 (App Store)

---

## Details: A

### A1. Address "Set" button runs off the screen
On a 390px-wide phone the button ends at 414px, so it is cut off. At 320px it is
completely hidden. Anyone who declines GPS then has to guess that the keyboard's
Return key works.
**Fix:** add `min-width: 0` to `.location-setup__input`. Also let Continue accept
a typed address without pressing Set.

### A2. The last few restaurants are shown twice
Swiping through all 21 demo restaurants took 26 swipes; five came back. The app
requests more cards before the latest swipe has saved, so the server returns the
card you just dismissed.
**Fix:** in `useCards.ts`, remember every place already shown and filter it out.

### A3. Only 6 cuisines are ever searched
`get_cards` sorts the liked cuisines by name and keeps the first 6. With all 20
liked, it searched only BBQ, breakfast, burgers, café, Chinese and dessert.
Pizza, sushi and Thai never appear, and the app then says you have seen everything.
**Fix:** when a member runs out of cards, move on to the next 6 cuisines. Only
report "no more" once all are used.

### A4. Leaving a room locks you out of it for good
Leaving only clears the phone. The server still counts you, so rejoining returns
"Room is already full". Clearing Safari data or changing phones does the same.
iPhones are also expected to keep Safari and Home Screen storage separate, so
joining in Safari and then installing could trigger it [V].
**Fix:** add a real "leave" call that frees the slot, plus a private rejoin link
or code for each person.

### A5. 1-mile search can return places 3 miles away
Results are cached for a grid square about 3 miles across, but fetched around the
first person's exact spot. A search at the other end of the square returned a
place 3.0 miles away.
**Fix:** use a finer grid for small radii, search slightly wider, and drop anything
outside the chosen radius.

### A6. A Google outage looks like an empty neighborhood
With Google failing, the API returns success with zero cards. A bad key on launch
day would look like "no restaurants near you".
**Fix:** return an error when every search fails. The retry screen already exists.

### A7. Failed swipes are lost
The message promises a retry that does not exist, so a lost right-swipe can mean
a missed match.
**Fix:** queue failed swipes on the phone and resend them.

### A8. Limit how much a stranger could spend
There is no login or rate limit. Anyone who finds the API address can create rooms
and trigger paid searches. The current search fields appear to fall under Google's
Enterprise price: 1,000 free a month, then $35 per 1,000. A budget alert only
emails you; it does not stop spending. Four-character room codes can also be guessed.
**Fix:** add API throttling, set daily Google quotas (D1), and lengthen room codes.

### A9. Google caching and attribution rules
The design assumes restaurant data may be cached for 30 days. Search results of
Google's documentation suggest otherwise:

- Place IDs may be kept indefinitely.
- Photo names must not be cached. The app caches photo links for 7 days and stores
  them on matches for up to 30.
- Names, ratings and similar content are restricted beyond specific exceptions.
- Google and photo-author attribution is required. The app shows none.

I could not open Google's own pages from this environment. **Read them before
building the fix**, because this may change what is stored with each match:
[policies](https://developers.google.com/maps/documentation/places/web-service/policies),
[photos](https://developers.google.com/maps/documentation/places/web-service/place-photos),
[pricing](https://developers.google.com/maps/billing-and-pricing/pricing).
Check the photo price too: one deck can request 20 photos.

### A10. Deploy workflow and setup gaps
- GitHub shows "Run workflow" only for workflows on the default branch. `main` has
  none, so the phone deploy described in the README **cannot work until the PR is
  merged**.
- The README's AWS permission list leaves out IAM, which the template needs in order
  to create its Lambda role.
- If the API address is missing at build time, the site silently ships in **demo
  mode with fake restaurants**. The workflow should stop instead.

## Details: B

### B1. Detail sheet will be mostly empty with real data
Hours, phone, website and description exist only in the demo data. `DESIGN.md`
plans to load details when a card is opened, but that was never built.
**Fix:** add a details endpoint, called only when the sheet opens.

### B2. Second partner overwrites the budget
Budget belongs to the room, but both partners are asked. If the second picks "Any
price", the first partner's choice is erased.
**Fix:** save a budget per person and combine them, or skip the step for partner two.

### B3. Compatibility score ignores your partner
The score only counts how many cuisines *you* liked, yet says "You two are hungry
for the same things!"
**Fix:** compare both partners' answers, or show "waiting for your partner".

### B4. No sign of whether your partner has joined
The server already reports this, but no screen uses it.
**Fix:** show "Waiting for partner" with a share button.

### B5. "Open now" can be up to a day old
It is cached with search results for 24 hours.
**Fix:** store opening hours and work it out on display, or show it only in the
detail sheet.

### B6. Swiping right again un-marks a visited place
A repeat right-swipe replaces the match record. A2 makes this more likely.
**Fix:** only create a match if one does not exist.

### B7. Failed room join moves on as if it worked
With a wrong code or full room, the app still navigates forward, then bounces back
to the home screen.
**Fix:** stay on the join form and show the error there.

### B8. Restaurant photos are never cached offline
The service worker only saves responses marked `ok`, and browsers never mark
cross-site images that way. Settle A9 first, since photo caching may not be allowed.

### B9. Slow first deck
Up to 6 searches and 20 photo lookups run one after another with a 20-second limit.
**Fix:** run them in parallel.

---

## Suggested new features (after A and B)

1. **Tonight mode**: a short, open-now deck for deciding right now.
2. **Undo last swipe**.
3. **Second chances**: bring back passed places after about 30 days.
4. **Groups of 3+**: matching already supports it; invites and member limits do not.
