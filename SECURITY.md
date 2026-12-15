# Security in GramPool

GramPool holds other people's money in escrow and knows where village households live. This page lists what
protects them, where it is in the code, and how it is tested. Every item below has a test in
`backend/tests/test_security.py` or `backend/tests/test_integrations.py` unless marked otherwise.

## Accounts and sign-in

| Protection | Where |
|---|---|
| Phone number and a 6-digit one-time code; no passwords, no PINs. GramPool never asks for, hears or stores a bank PIN | `services/auth.py` |
| Codes and session tokens are stored only as salted SHA-256 hashes; compared in constant time | `services/auth.py` |
| A code works once, for 5 minutes, with a few tries; a number gets a limited number of codes per 15 minutes, and so does a network address (`GRAMPOOL_OTP_PER_IP_15MIN`) | `services/auth.py`, `core/rules.py` |
| Wrong codes are also limited per number across fresh codes (12 per 15 minutes) | `api/common.py` |
| Optional Cloudflare Turnstile check before a code is sent, against SMS-pumping fraud (`TURNSTILE_*`) | `integrations/turnstile.py` |
| Admin and hub supervisor accounts cannot be self-created: only numbers in `GRAMPOOL_ADMIN_PHONES` or invited by an admin | `services/auth.py` |
| "Sign out on every phone" ends every session of an account; deleting an account ends them too | `api/common.py` |

## Sessions

- The website keeps the session in an **HttpOnly, Secure (in production), SameSite=Lax cookie scoped to `/api`**.
  JavaScript never sees the token, so a script injected into a page cannot steal it. The verify response does not
  even contain the token for the website.
- **Cross-site request forgery:** any request that changes something with the cookie must carry the app's own
  `X-GramPool-Client` header. A page on another site cannot add it (browsers would need a CORS preflight, which is
  refused). Combined with SameSite=Lax this blocks forged requests.
- API clients (tests, scripts) use `Authorization: Bearer` instead; that path ignores cookies entirely.
- Live updates (server-sent events) use a one-minute, single-use ticket, never the session token in a URL.

## Who may see what

Every route checks the role and, for households and orders, the owner (`api/deps.py`, `services/orders.py`). A buyer
cannot read or change another household's cart, home, orders or tracking; buyers cannot open staff pages; a hub
supervisor only ever sees their own hub, whatever `?hub=` says. Sample households made by the demo tools are never
sent messages. Phone numbers are masked in server logs and sign-in codes are never logged.

## Requests

| Protection | Setting |
|---|---|
| Rate limit per network address for the whole API, tighter for sign-in, payment links, the batch checker and speech | `GRAMPOOL_RATE_LIMIT_PER_MIN`, `GRAMPOOL_AUTH_LIMIT_PER_MIN` |
| Per-account limits on lookups (weather, PIN codes, IFSC, barcodes, places), so GramPool cannot be used as a free proxy | `api/integrations.py` |
| Bodies: 1 MB for JSON, `GRAMPOOL_MAX_BODY_MB` for voice clips; chunked uploads refused | `security.py` |
| Every input validated by Pydantic models with lengths and patterns; SQL only through SQLAlchemy (no string SQL) | `api/*.py` |
| Errors never show a stack trace to the user; they are logged (and sent to Sentry when `SENTRY_DSN` is set, without personal data) | `api/errors.py` |
| `/api/docs` is off in production unless `GRAMPOOL_API_DOCS=1` | `main.py` |

## Headers (every response)

- **Content-Security-Policy**: only this site's own scripts; no inline scripts; no plugins; no framing. Google Maps
  and Cloudflare are allowed only when their keys are set. In production over HTTPS: `upgrade-insecure-requests`.
- **Strict-Transport-Security** (one year) in production over HTTPS.
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`,
  `Cross-Origin-Opener-Policy: same-origin`, a tight `Permissions-Policy` (location, microphone and camera for this
  site only; no payment or USB APIs).
- `Cache-Control: no-store` on every API answer, so personal data is not kept by browsers or proxies.

## Money and records

- Escrow per order: money is released per household only with that household's 4-digit code (or their own "I got
  it"), and refunds that are a seller's fault wait for a person's approval. The ledger is a SHA-256 hash chain; the
  admin's Money page shows "records checked: none changed".
- Payments are **test mode**, clearly labelled, with no real bank branding and a dummy PIN only.
- A payment is never split to get under a limit.

## Sellers' details (KYC)

- GSTIN: format, state code and GSTN's check character (a typo is caught before saving).
- IFSC: format, then RBI's branch list through Razorpay's free IFSC service; an IFSC that is not a real branch is
  refused. Only the last four digits of a bank account and PAN are kept.

## Outside services

- Every call has a time limit and an identifying User-Agent; after three failures in a row a service is skipped for a
  while, so a broken service never slows a page. No outside service is ever needed to place, pay for or deliver an
  order. Keys live only in environment variables, never in the code or the browser (except the Maps browser key,
  which must be restricted to your domain, and the Turnstile site key, which is public by design).

## Dependencies

- Python packages are pinned in `backend/requirements.lock` (the versions the tests passed with) and checked with
  `pip-audit`; frontend packages with `npm audit`. On 13 Dec 2026 both reported **no known vulnerabilities**.
  The CI workflow runs both on every push.
- Leaflet is bundled with the site (no script from a CDN), so the Content-Security-Policy can stay strict.

## Running it safely

- Production: `APP_ENV=production`, a long random `SECRET_KEY` (the site refuses to start without one), PostgreSQL,
  HTTPS. The admin overview lists anything left in demo mode ("Check before go-live").
- Demo deployments for judges keep `GRAMPOOL_DEV_OTP=1` and `GRAMPOOL_DEMO_TOOLS=1` on purpose; switch both off
  before real users.

## Reporting a problem

Please write to the team (see the README's Team section) rather than opening a public issue. We answer within two days.
