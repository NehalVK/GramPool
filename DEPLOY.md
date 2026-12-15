# Deploying GramPool so anyone with the link can use it

The live demo runs on **Vercel's free plan** with a free **Neon PostgreSQL** database (section 1). The same folder also
runs as **one Docker service** plus **one PostgreSQL database** on Render's free plan, from the `render.yaml` blueprint
(sections 2 and 3), or on any server with Docker. Total cost either way: ₹0.

## 1. Vercel (the live demo)

`vercel.json` deploys the folder as one Vercel project in two parts (Vercel Services, in beta): the screens
(`frontend/`, built by Vite and served from Vercel's CDN) and the API (`backend/`, one Python function running
FastAPI). Addresses starting `/api/` go to the API and everything else to the screens, on one address, so the
sign-in cookie stays first-party. Vercel installs the API's packages from `backend/pyproject.toml` at the exact
versions in `backend/uv.lock` (the tested ones), on Python 3.12 (`backend/.python-version`); the screens build on
Node 22.

1. **Deploy.** Zip this folder without `node_modules`, `dist`, `.venv` and databases. On vercel.com/drop, drop the
   zip, name the project (for example `grampool`) and press **Deploy**. With the Vercel CLI instead:
   `vercel deploy --prod` from this folder (`.vercelignore` leaves the same things out).
2. **Database.** In the project: **Storage → Create Database → Neon** (free plan), region **Singapore**, and connect
   it to the project. Neon adds `DATABASE_URL`. The API's region is Singapore too (`regions` in `vercel.json`):
   if the database is elsewhere, change it to the matching Vercel region.
3. **Settings → Environment Variables** (Production):

   | Setting | Value |
   |---|---|
   | `APP_ENV` | `production` |
   | `SECRET_KEY` | a long random string: `python -c "import secrets; print(secrets.token_hex(32))"` |
   | `PUBLIC_URL` | the project's address, e.g. `https://grampool.vercel.app` |
   | `GRAMPOOL_ADMIN_PHONES` | the 10-digit numbers that may sign in as admin |
   | `GRAMPOOL_HUB_PHONES` | hub supervisor numbers (optional; more under **People → Add staff**) |
   | `GRAMPOOL_DEV_OTP`, `GRAMPOOL_DEMO_TOOLS` | `1` for the demo (codes on screen, sample houses); `0` for real users |
   | `GRAMPOOL_EXTERNAL_APIS` | `1` (weather, road routes, PIN codes, IFSC, barcodes, translation) |
   | `SMS_PROVIDER` | `console` until Twilio is set up |
   | `GEO_CONTACT_EMAIL` | a team email (optional; OpenStreetMap asks for one) |

   Then **Deployments → ⋯ → Redeploy**, and continue with section 4.

**How it runs without a server that is always on.** On Vercel nothing runs between requests, so the API switches to
its serverless mode by itself (`GRAMPOOL_SERVERLESS`, on whenever Vercel's `VERCEL` variable is set):

- There is no worker thread. The background round (messages, agents, sample houses, trucks, weather) runs inside
  requests: every few seconds while a screen has its live stream open, and after a screen refreshes when nothing
  has run for 12 seconds. The database lease still lets only one copy of the API do it at a time.
- A live stream closes itself after 4 minutes (a function may run for 5) and the browser reconnects at once.
  Live-update tickets are signed, so the stream may open on another copy of the API.
- Each live update is also saved beside the data for 5 minutes, so every running copy passes it on to its own
  screens. Weather is saved in the database too, so every copy shows the forecast.
- Screens pause their live stream while the tab is hidden, and a screen nobody has touched for 20 minutes stops
  asking until it is touched again, so a forgotten tab does not keep the free database awake.
- The visitor's address for the sign-in limits comes from Vercel's `X-Forwarded-For` (`GRAMPOOL_TRUST_PROXY`).

## 2. Render: put the folder on GitHub

```bash
cd grampool-finalbuild
git init && git add . && git commit -m "GramPool final build"
# create an empty repository on github.com, then:
git remote add origin https://github.com/<you>/grampool.git
git branch -M main && git push -u origin main
```

`.gitignore` already leaves out `node_modules`, `dist`, databases and `.env` files. Never commit a `.env` with keys.

## 3. Render: create the site (about 10 minutes)

1. Sign in at render.com with GitHub → **New → Blueprint** → choose the repository → **Apply**.
2. Render asks for the values marked `sync: false`. Fill in at least:
   - `GRAMPOOL_ADMIN_PHONES`: your 10-digit mobile number (only these numbers can sign in as admin).
   - `PUBLIC_URL`: the address Render shows for the service, e.g. `https://grampool.onrender.com`.
   - `GEO_CONTACT_EMAIL`: a team email (OpenStreetMap, OSRM and Open Food Facts ask for one).
   Leave the optional keys empty for now; you can add them later under **Environment**.
3. Wait for the first build (5 to 8 minutes). `SECRET_KEY` is generated for you.
4. Open the address. The front page asks for a language, then who you are.

## 4. First five minutes on the live site

1. Sign in as **Admin** with your number. The code is shown on screen (demo mode, because SMS is not set up).
2. **Hubs and trucks → Create a hub** where trucks leave from (use your location or search a village).
3. **Integrations → Test all.** Every free service should say *Test passed* within a few seconds: Open-Meteo,
   OSRM, Nominatim, India Post, DIGIPIN, Razorpay IFSC, Open Food Facts, MyMemory and the map tiles.
4. **Live map → Add sample houses** to watch houses join groups, then open the hub desk to send a truck.
5. Sign in as a **Buyer** on a phone (another number) to see the buyer side.

For judges, add a hub supervisor number under **People → Add staff**, and write the demo numbers in the README.

## 5. Optional free keys (each switches on one more feature)

| Feature | Where to get it free | Setting(s) |
|---|---|---|
| Speak instead of typing, read-aloud and translation in Kannada, Hindi and English | sarvam.ai → dashboard → API key (free credits on sign-up) | `SARVAM_API_KEY` |
| Real SMS and spoken calls in the person's language | twilio.com → trial account (calls and SMS only to numbers you verify in the trial; Indian SMS also needs DLT templates) | `SMS_PROVIDER=twilio`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` |
| Smarter reading of problem reports | aistudio.google.com → Get API key (free tier) | `GEMINI_API_KEY` |
| Bot check before sign-in codes | dash.cloudflare.com → Turnstile → Add widget (free) with your site's address | `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` |
| Error reports | sentry.io → free plan → new project (Python) → DSN | `SENTRY_DSN` |
| More free translations a day | any email address | `MYMEMORY_EMAIL` |

After adding keys, redeploy on Vercel (Render restarts the service by itself); run **Integrations → Test all** again.
On Vercel, a Google Maps key or Turnstile also needs its addresses added to the `Content-Security-Policy` in
`vercel.json` (the screens' header; the API builds its own).

## 6. Things to know about the free plans

- **Vercel:** the API starts on the first visit after a quiet spell (a second or two), and Neon's free database
  sleeps after a few idle minutes and wakes on the next request. Function time and database hours on the free plans
  are limited per month, which is why idle screens stop asking. Vercel keeps every deployment: **Deployments →
  Promote** brings an earlier one back.
- **Render:** the service **sleeps after 15 minutes** without visitors; the first visit after that takes about a
  minute. Before a demo, open the site once and keep a tab open. (A free uptime checker such as UptimeRobot pinging
  `/api/health` every 10 minutes keeps it awake.) Render's free PostgreSQL **expires after 30 days** (well after
  27 December); for longer, use a free Neon or Supabase database: paste its connection string into `DATABASE_URL`.
  One instance only: the background worker (messages, agents, truck positions, weather, road routes) runs inside it.

## 7. Other hosts

- **Any server with Docker:** `docker compose up --build` runs the site and PostgreSQL together on port 8000. Put
  HTTPS in front (Caddy or nginx). See RUNNING.md.
- **Railway / Koyeb / Fly.io:** create a service from this repository's `Dockerfile`, add a PostgreSQL database,
  and set the same variables as in `render.yaml`. The image reads `PORT` if the platform sets it.
- **Screens and API on different hosts** is possible (`VITE_API_BASE` when building the screens, `CORS_ORIGINS` and
  `SESSION_COOKIE_SAMESITE=none` on the API), but one address, as on Vercel or Render above, is simpler and safer.

## 8. Before real users (after the competition)

`GRAMPOOL_DEV_OTP=0`, `GRAMPOOL_DEMO_TOOLS=0`, `SMS_PROVIDER=twilio` with DLT-approved templates, paid plans,
database backups, your own OSRM server (`OSRM_URL`) for heavy routing, and a payment partner in place of test mode.
[SECURITY.md](SECURITY.md) lists every protection already in place.
