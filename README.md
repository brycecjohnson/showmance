# Hungerly 🍴

**Swipe together. Eat together.**

A couples restaurant-matching PWA. Swipe on cuisines, then on real nearby
restaurants — when you both swipe right, it's a match. No more "I don't know,
where do YOU want to eat?"

Eating alone? "Just Me" skips all that: pick a cuisine and get a list of nearby places
to sort and save.

- [`DESIGN.md`](DESIGN.md): the product and how it is built
- [`docs/specs/`](docs/specs): one spec per piece of work, written before the code
- [`docs/decisions.md`](docs/decisions.md): what was decided, why, and what it cost
- [`docs/build-log.md`](docs/build-log.md): how the app was built with AI, step by step
- [`REVIEW.md`](REVIEW.md): the to-do list

## Local development

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
npm test
```

With no `VITE_API_URL` set, the app runs on built-in demo restaurants, so it needs
no backend or API keys. `npm run build:demo` builds that version. A plain
`npm run build` stops if `VITE_API_URL` is missing, so that a broken deploy can't
ship the demo by accident.

Backend tests, which never contact AWS or Google:

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install pytest moto boto3
.venv/bin/python -m pytest tests
```

## Deploying

The app is live at <https://d3u2pjovpqhjh0.cloudfront.net>. The first deploy, on 2026-12-30, ran SAM
by hand; the GitHub workflow below has not been run yet. To use it, set these up once.

1. **Google key.** Create a Google Cloud project, enable **Places API (New)** and
   **Geocoding API**, and create an API key restricted to those two.
2. **Google daily quotas (if your account allows it).** On the Quotas page of each
   API, set a limit per day. Some accounts, such as free trials, show every limit as
   not adjustable; then the backend's own limit is the cover.
   Google suggests the monthly free allowance divided by 31: 32 a day for nearby
   search, place details and photos, and 322 for geocoding. The backend also stops
   itself just under the monthly allowance (`MONTHLY_LIMITS` in
   `backend/layers/shared/shared/places.py`). A $5 budget alert is a useful third
   check, but it only sends an email.
3. **Store the key** in AWS Systems Manager Parameter Store as
   `/forkd/google-api-key`, type **String** (the template can't read SecureString).
   After changing it, deploy the backend again. (`forkd` is the app's earlier name.)
4. **AWS access.** Create an IAM user with the policy in
   [`docs/deploy-policy.json`](docs/deploy-policy.json). It covers only Hungerly's own
   resources, except CloudFront, and it can create IAM roles whose names start with
   `hungerly-`, so guard its keys like an admin's. The policy hasn't been tried in a
   real deploy yet.
5. **GitHub secrets.** Add `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and
   `AWS_REGION` to the repository.
6. **Run it:** Actions, **Deploy Hungerly**, **Run workflow**, `both`. This works from
   the GitHub mobile app. It tests, builds and deploys the backend and then the
   frontend, and prints the public address.

## History

Hungerly began in March 2026 as Showmance, which matched couples on movies and shows.
It became a restaurant app called Forkd in July, and took its current name just before
its first deploy in December. The first part of the Git history is the old
product.
