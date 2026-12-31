# Hungerly

Couples restaurant-matching PWA. Tinder-style swiping: a quick cuisine round to
calibrate tastes, then real nearby restaurants from Google Places. Partners
swipe independently; mutual right-swipes land in a shared "Places to Try" list.

Solo mode ("Just Me") is a list, not a deck: pick a cuisine, sort nearby places, save
some. Screens check `isSolo` and must not mention rooms, matches or partners there.
See `docs/specs/solo-mode.md`.

The repo began as Showmance (movie/TV matching) and was then called Forkd. The name is
Hungerly everywhere now. The old names remain only as history in the docs, and in the
Google key's parameter name, `/forkd/google-api-key`.

## Key Documents

- `DESIGN.md` — Full product spec, data-source design (Google Places + caching),
  DynamoDB schema, API endpoints, and the staged implementation plan.

- `docs/specs/` — One spec per piece of work. Write it before the code, and commit
  it first.
- `docs/decisions.md` — Add an entry when a choice changes the design.
- `REVIEW.md` — Prioritized to-do list.

Read `DESIGN.md` and the current spec before making any architectural decisions.

## Pivot Status

- **Stage 1 (done)**: frontend domain swap on mock data + rebrand
- **Stage 2 (done)**: location capture + settings screens
- **Stage 3 (done, deployed 2026-12-30)**: backend on Google Places, reworked by
  `docs/specs/first-deploy.md`. Live at https://d3u2pjovpqhjh0.cloudfront.net (stack `hungerly`,
  us-east-1). Setup steps are in `README.md`.
- **Stage 4 (next)**: production polish + real-device shakedown

## Tech Stack Decisions (Finalized)

| Layer | Choice | Notes |
|-------|--------|-------|
| Frontend | React + Vite + TypeScript | PWA, installable on home screen |
| Swipe gestures | framer-motion (custom) | NOT react-tinder-card (stale). Use drag="x", useMotionValue, useTransform |
| Routing | react-router-dom | Protected routes check localStorage for room code |
| State mgmt | React Context + custom hooks | RoomContext. No Redux/Zustand |
| CSS | Vanilla CSS with custom properties | Dark theme. No Tailwind, no CSS-in-JS |
| Backend | Python 3.12 Lambda functions | AWS SAM for IaC |
| Database | DynamoDB single-table | PK/SK + 1 GSI. See DESIGN.md for schema |
| API | API Gateway HTTP API | CORS enabled, routes to Lambda |
| Content | Google Places API (New) + Geocoding | Called live, never cached; monthly call limits in code |
| Hosting | S3 + CloudFront | Static PWA files |
| Notifications | On-next-open only | No WebSocket, no push notifications for MVP |
| iOS | Capacitor wrap (Stage 5) | PWA first; native shell only for App Store submission |

## Design System

- Dark theme: bg `#0f0f14`, surface `#1a1a24`, accent coral `#ff6b4a`, text `#f0f0f0`
- Bold restaurant photography as focal point
- Minimal chrome, maximum content
- Min 44px touch targets
- Mobile-first, desktop fallback (arrow keys + buttons for swiping)

## DynamoDB Schema (Single Table: `hungerly`)

Keys: PK (String), SK (String). GSI1: GSI1PK, GSI1SK. TTL attribute: `ttl`.
The old `{media_type}` key slot became the domain slot (`restaurant`).

| Entity | PK | SK |
|--------|----|----|
| Room | `ROOM#{code}` | `METADATA` |
| Preferences | `ROOM#{code}` | `PREFS#{member_id}` |
| Swipe | `ROOM#{code}` | `SWIPE#restaurant#{place_id}#{member_id}` |
| Swiped Set | `ROOM#{code}` | `SWIPED#restaurant#{member_id}` |
| Match | `ROOM#{code}` | `MATCH#restaurant#{place_id}` |
| Seen places | `ROOM#{code}` | `SEEN#{settings hash}` (place IDs per cuisine, 24h TTL) |
| Google call counters | `USAGE#GOOGLE` | `YYYY-MM` |

GSI1 is for sorted match queries: `GSI1PK=ROOM#{code}#MATCHES#restaurant`,
`GSI1SK=matched_at`.

## Conventions

- Room codes follow pattern: `EATS-XXXXXX` (6 characters, no 0/O/1/I)
- Member identity is a UUID stored in localStorage (no auth system); rooms are
  couples-first but the data model is group-ready (`members` map, match =
  all members swiped right)
- Each Lambda function lives in `backend/functions/{name}/app.py` with a `handler(event, context)` entry point
- Shared code goes in the SAM Lambda Layer at `backend/layers/shared/shared/`
- All Lambda responses use the shared `response.py` helper (standardized JSON + CORS headers)
- **Never store Google data except `place_id`**: not in DynamoDB, localStorage or
  the service worker, and not in logs. `tests/test_google_rules.py` checks the table
- Screens showing Google data must render `<Attribution>`
- Every Google call goes through `shared/places.py`, which counts it against
  `MONTHLY_LIMITS` first
- Frontend API calls go through typed wrappers in `frontend/src/api/`; the mock
  layer (`frontend/src/api/mock.ts`) is active whenever `VITE_API_URL` is unset
- Restaurant photos load from full URLs on the card (`photo_url`) — no image
  host is hardcoded in components

## Testing

- Frontend: `cd frontend && npx vitest run`
- Backend: `cd backend && python -m pytest tests/` — needs `pytest`, `moto`,
  and `boto3` installed (venv recommended). Tests run against moto's DynamoDB
  and stub all Google HTTP via `shared.places._http_json`; no keys needed.

## Build Order

Follow the stages in DESIGN.md sequentially. Each stage has clear exit
criteria. Do not skip ahead — later stages depend on earlier infrastructure.

## Cost Target

Under $1/month total. AWS free tier (Lambda, DynamoDB, API Gateway) plus
pennies for S3/CloudFront. Google calls stop in code just under each free monthly
allowance.
