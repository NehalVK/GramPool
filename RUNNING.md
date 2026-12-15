# Running and deploying GramPool

GramPool is one FastAPI service that serves the API, the live updates and the built screens, with SQLite on a
laptop and PostgreSQL in production. This page covers your own computer, the keys, and putting it on the internet.

## 1. On your own computer

You need **Python 3.12** (3.11 to 3.13 work) and **Node 20 or newer** (22 recommended).

```bash
python run.py            # Windows: py -3.12 run.py   ·   macOS/Linux: python3 run.py
```

The first run creates `backend/.venv`, installs the Python and npm packages (a few minutes), starts the API on
port 8000 and the screens on port 5173, and opens **http://localhost:5173**. Stop with Ctrl+C.

To try the production build instead (the screens built once and served by the API on one port):

```bash
python run.py --built    # then open http://localhost:8000
```

Other options: `--api-only`, `--web-only`, `--no-install`, `--port 8001`, `--reload`, `--no-browser`.

### Signing in on a laptop

On a laptop the site runs in development mode: **the sign-in code is shown on screen**, so no SMS is needed.

| Role | Number | Notes |
|---|---|---|
| Admin | `9000000001` | Create the first hub here: Hubs and trucks → Create a hub (uses this computer's location) |
| Hub supervisor | `9000000002` | Works at the hub the admin created (the admin can add more on the People page) |
| Buyer, helper, seller | any 10-digit number | They sign themselves up |

A good first tour, each role in its own browser window (or a private window, since one browser keeps one sign-in):

1. **Admin**: create a hub. On the **Live map**, pick the hub and add 40 sample houses: they pay one by one and you
   watch each join a group; a group turns green when its orders reach ₹15,000.
2. **Buyer**: allow location (your place name appears), shop (fruits and vegetables are the first aisle), pay in
   test mode, then follow the order.
3. **Helper**: add a person with their own phone number and address, and order for them.
4. **Seller**: fill in the business details, add a product (the price check shows what households would pay) and
   send it for review; approve it as the admin under Seller reviews.
5. **Hub supervisor**: when "A truck can go now" shows, confirm the truck, check the goods in, seal the bags, load,
   start the trip and deliver with each house's 4-digit code (shown in the buyer's order).

Location and the microphone need permission, and browsers only allow them on `https://` or on `localhost`. To use a
phone, open the deployed site (Section 3) or put the laptop behind an HTTPS tunnel; `http://192.168.x.x` will not
get location or microphone access.

### Running the parts by hand

```bash
cd backend
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000 --reload

cd frontend                                          # second terminal
npm install
npm run dev                                          # http://localhost:5173 (forwards /api to port 8000)
```

## 2. Keys and settings

Copy `backend/.env.example` to `backend/.env`. Every key is optional; this is what each one turns on.

| Setting | What it does | Without it |
|---|---|---|
| `GOOGLE_MAPS_API_KEY` | Google Maps on every map, and Google place names. Enable **Maps JavaScript API** and **Geocoding API**; restrict the key to your site's address | OpenStreetMap maps and place names (or a plain plan view offline) |
| `SARVAM_API_KEY` | Speech-to-text for the microphone and read-aloud (🔊) in Kannada, Hindi and English, on the server | The browser's own speech engine, only when it has a voice in the same language; otherwise the screen says so |
| `SMS_PROVIDER=twilio`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` | Sign-in codes by SMS; delivery SMS and missed calls for people on keypad phones | Messages go to the admin's **SMS and calls** page and the server log |
| `GEMINI_API_KEY` | Helps the agents read free-text problem reports (rules always confirm) | Rules only |
| `DATABASE_URL` | PostgreSQL, e.g. `postgresql://user:pass@host:5432/grampool` | SQLite in `backend/grampool.db` |
| `GRAMPOOL_ADMIN_PHONES` | Numbers that may sign in as admin (comma-separated) | `9000000001` on a laptop; **nobody** in production |
| `GRAMPOOL_DEV_OTP` | `1` shows the sign-in code on screen | On on a laptop, off in production |
| `GRAMPOOL_DEMO_TOOLS` | Admin tools that add and remove sample houses | On on a laptop, off in production |
| `PUBLIC_URL` | The site's address, used in payment links | `http://localhost:5173` |

**Free outside services (no keys).** Weather (Open-Meteo), road routes (OSRM), PIN codes (India Post), bank branches
by IFSC (Razorpay's open RBI data), barcodes (Open Food Facts) and translation (MyMemory) work without any key.
`GRAMPOOL_EXTERNAL_APIS=0` switches them all off; each has its own `*_URL` setting so it can point at your own server.
DIGIPIN codes are worked out offline. Optional keys add Cloudflare Turnstile (`TURNSTILE_SITE_KEY`,
`TURNSTILE_SECRET_KEY`) and Sentry error reports (`SENTRY_DSN`). The admin's **Integrations** page shows every service
and has a live **Test now** for each. `backend/.env.example` lists every setting.

SMS to Indian numbers needs a **DLT-registered** sender ID and templates (TRAI rules). Until they are approved, keep
`SMS_PROVIDER=console` and, for a demo, `GRAMPOOL_DEV_OTP=1`.

Grouping and truck rules (group radius, the ₹15,000 threshold, most houses in a group, the truck minimum, the
wait before the wait-or-refund question, truck speed and minutes per house) are changed by the admin under
**Settings**, not in files.

## 3. Putting it on the internet

### Vercel (the live demo)

`vercel.json` deploys the folder as one Vercel project: the screens on Vercel's CDN and the API as one Python
function, on one address, with a free Neon PostgreSQL database. On Vercel the API runs its background work inside
requests instead of a thread (serverless mode, switched on by itself). Steps and settings: [DEPLOY.md](DEPLOY.md),
section 1.

### Render (one click)

`render.yaml` creates one web service from the `Dockerfile` (screens and API together) and one PostgreSQL database.

1. Push this folder to a GitHub repository.
2. Render dashboard → **New → Blueprint** → choose the repository → **Apply**.
3. Fill in the values it asks for: `GRAMPOOL_ADMIN_PHONES` (your number), `PUBLIC_URL` (the address Render gives,
   e.g. `https://grampool.onrender.com`) and any keys from Section 2. `SECRET_KEY` is generated for you.
4. Open the address, sign in as admin with your number and create the first hub where your trucks leave from.

The blueprint starts as a **demo**: codes on screen and demo tools on, because SMS is not set up yet. For real
users set `GRAMPOOL_DEV_OTP=0`, `GRAMPOOL_DEMO_TOOLS=0` and `SMS_PROVIDER=twilio` with the Twilio keys. The admin's
Overview lists anything still to fix before going live.

Free plans sleep when nobody uses the site (the background worker sleeps too) and Render's free database expires
after 30 days: choose paid plans for a pilot.

### Any server with Docker

```bash
docker compose up --build          # the site and PostgreSQL on one machine: http://localhost:8000
```

or build and run the image yourself and put HTTPS in front of it (Caddy, nginx, a cloud load balancer):

```bash
docker build -t grampool .
docker run -p 8000:8000 -e DATABASE_URL=postgresql://... -e SECRET_KEY=... \
  -e GRAMPOOL_ADMIN_PHONES=98XXXXXXXX -e PUBLIC_URL=https://your.domain grampool
```

The image runs as a non-root user, reads `PORT` if the platform sets it, and trusts `X-Forwarded-For` from the
proxy so the sign-in limits see each person's real address.

### Without Docker

```bash
cd frontend && npm ci && npm run build
cd ../backend && pip install -r requirements.txt
APP_ENV=production SECRET_KEY=... DATABASE_URL=postgresql://... GRAMPOOL_ADMIN_PHONES=98XXXXXXXX \
  uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'
```

Run **one** process per database: the background worker takes a database lease, so a second process simply waits,
but there is no benefit in running more.

### Screens and API on different hosts (optional)

The screens can also be hosted apart from the API: set `VITE_API_BASE` to the API's address when building the
screens and add the screens' address to `CORS_ORIGINS` on the API. One address is simpler and is what the Vercel
project and the Render blueprint do.

### Before real users

- `APP_ENV=production`, a long random `SECRET_KEY`, PostgreSQL, HTTPS.
- `GRAMPOOL_DEV_OTP=0`, `GRAMPOOL_DEMO_TOOLS=0`, `SMS_PROVIDER=twilio` with DLT-approved templates.
- Your admin numbers in `GRAMPOOL_ADMIN_PHONES`; hub supervisors added by the admin.
- The Google key restricted to your domain; database backups on.
- Payments stay in **test mode** until a payment partner is connected: the pay step is clearly labelled, uses no
  bank's branding and never asks for a PIN.
- Optional: Cloudflare Turnstile keys (bot check before sign-in codes) and `SENTRY_DSN` (error reports).
- After each deploy: admin → **Integrations** → **Test all**. [SECURITY.md](SECURITY.md) lists every protection.

## 4. Tests

```bash
cd backend && pip install -r requirements.lock -r requirements-dev.txt
pytest                                                           # 73 tests on SQLite
TEST_DATABASE_URL=postgresql://user@localhost:5432/grampool_test pytest     # the same tests on PostgreSQL
pip install pip-audit && pip-audit -r requirements.lock          # known vulnerabilities in the pinned packages

cd frontend && npm ci && npm audit && npm run typecheck && npm run build

# every interface in a real browser (start a fresh site on port 8780 first, see the file's header)
python -m playwright install chromium
E2E_BASE_URL=http://127.0.0.1:8780 E2E_DB_URL=sqlite:////tmp/e2e.db python tools/e2e_walkthrough.py
python tools/verify_numbers.py                                   # the README's number tables
```

The 73 backend tests cover the whole journey, grouping, money, every outside service (answered from recorded
replies in each provider's format, so no network is needed), and security: the session cookie, the app-header check,
rate and size limits, headers, and that no account can see another's data. They also check that every product type
has a picture and an emoji, and the serverless mode used on Vercel: background work inside requests, signed live
tickets, live updates passed between copies of the API, and weather shared through the database.

The browser walkthrough also runs against the serverless mode: start the site with `GRAMPOOL_SERVERLESS=1` and
`--workers 2` on PostgreSQL (two copies of the API, as on Vercel with more than one instance).

**Product pictures.** `python tools/product_pictures/make.py` redraws them into `frontend/src/assets/products/`
(add a drawing there when the catalogue gets a new product type; the emoji goes in `emoji.json` beside them).

**Offline machines.** `python tools/fake_outside_services.py 8799` answers in each provider's format; point the
`*_URL` settings at it and run the walkthrough with `E2E_FAKE_SERVICES=1` to check weather, road routes, PIN codes,
DIGIPIN, IFSC, barcodes and translations in the browser too (the CI workflow does exactly this).

The GitHub workflow in `.github/workflows/ci.yml` runs all of these on every push.

## 5. When something goes wrong

| What you see | What to do |
|---|---|
| "The GramPool API is not running" | Start the backend (`python run.py` starts both) |
| Port 8000 or 5173 is taken | `python run.py --port 8001`, or close the other program |
| The location or microphone button says it is blocked | Allow it for the site in the browser's address bar, and use `https://` or `localhost` |
| "This number has not been added as Admin" | Add the number to `GRAMPOOL_ADMIN_PHONES` (production) or use `9000000001` (laptop) |
| "Your account is not linked to a hub yet" | The admin creates a hub, or adds the number as a hub supervisor of a hub on the People page |
| Read-aloud says no voice for the language | Set `SARVAM_API_KEY`, or install the language's voice on the device |
| The map is a grey plan view | The device cannot reach the map tiles (OpenStreetMap or Google); the plan view still shows every house and the truck |
| Integrations page shows a service as "Last call failed" | Press **Test now**; the error shown is the service's own answer. The site keeps working without it |
| Signed out after every refresh on `http://` | Production uses an HTTPS-only cookie: use HTTPS, or `SESSION_COOKIE_SECURE=0` on your own computer |
| On Windows, `python` opens the Store | Use `py -3.12 run.py` |
