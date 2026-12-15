# GramPool

> **Order with your neighbours. Buy as a route. Your money leaves escrow only when the bag is in your hand.**

*Solution for Tech4Bharat 2026 (JanAI Mass Entrepreneurship Challenge), Problem Statement 5.2: "Villages buy everything in small lots with no bargaining power".*

**Status (13 Dec 2026):** the **final build** (v4) adds free outside services that work without keys (weather, road routes, PIN codes, DIGIPIN, bank branches, barcodes, translation, spoken calls), a security hardening pass and UI polish on top of the v3 website; see the section right below. Earlier: the website is rebuilt as **v3**, production-ready, after the v2 prototype was tried by hand. v3 has five separate interfaces (admin, seller, buyer, helper, hub supervisor), each seeing only its own information; houses are grouped dynamically from their live location until a group's orders reach ₹15,000; it works anywhere in India; fresh fruits and vegetables are sold; and keypad phones get an SMS and a missed call instead of a phone menu. The section right below lists every change; Section 17 describes the website as built and Appendix A records the decisions (26 to 36). The concept was frozen on 29 Nov 2026 and corrected on 3 Dec (v2) and 9 Dec 2026 (v3). Shortlisted; Grand Finale on 27 Dec 2026. Every number table in this README is generated and checked by [`tools/verify_numbers.py`](tools/verify_numbers.py).

---

> **Run the website:** `python run.py` starts the API and the screens together; `python run.py --built` serves the production build on one port. [RUNNING.md](RUNNING.md) covers local runs, keys and deployment. No API keys are needed to try it.

## Final build (13 Dec 2026): what's new

Everything from the v3 website below still holds. The final build makes it a complete, deployable product: it uses
free public APIs where they help village households, sellers and the hub, it is hardened for the open internet,
and every step was checked end to end. **Deploy it:** [DEPLOY.md](DEPLOY.md) (Vercel or Render, free). **Security:**
[SECURITY.md](SECURITY.md).

### Review it in 5 minutes

1. Open **[live demo link]** → choose a language → **Admin** → number **[demo admin number]** (the code is shown on
   screen in demo mode).
2. **Integrations → Test all**: every outside service is called live from the server and reports back.
3. **Live map → Add sample houses**: houses join groups as they pay; groups turn green at ₹15,000.
4. **Hubs and trucks → Open hub desk**: today's weather, confirm the truck, goods in, pack and seal, load, start.
   The map shows the real road route and arrival times include a rain allowance when rain is forecast.
5. On a phone, sign in as a **Buyer** with another number: share your location (the DIGIPIN and the PIN code's post
   office appear), shop, pay into escrow (test mode), and follow the truck.

### Free APIs, and where they show up

| Service (all free) | What it does in GramPool | Where you see it | Key |
|---|---|---|---|
| **Open-Meteo** weather | Rain, storm, heat and wind warnings for the delivery day; extra travel time when rain is likely | Hub Today card, admin overview, buyer's truck card, arrival times | none |
| **OSRM** on OpenStreetMap roads | Real road distance and driving time for every truck load; road route drawn on the maps | Hub truck page, admin live map, arrival SMS and calls | none |
| **OpenStreetMap Nominatim** | Village and district names from live location anywhere in India; place search | Sign-up, helper's "add a person", hubs | none |
| **India Post PIN codes** (postalpincode.in) | Post office, block, district and state for a PIN code | Address form | none |
| **India Post DIGIPIN** (open algorithm, offline) | A 10-character code for each door (about 4 m), for houses with no street name; DIGIPINs also work in place search | Address form, buyer and helper home, hub bag labels, admin | none |
| **Razorpay IFSC** (RBI's branch list) | Checks a seller's IFSC and shows bank and branch; refuses an IFSC that is not a real branch | Seller business details, admin seller review | none |
| **Open Food Facts** | Barcode (typed or scanned with the phone camera) → brand, name and pack size for a new product | Seller "Add a product" | none |
| **MyMemory** translation | English for problem reports written in Kannada or Hindi (the original words stay first) | Admin approvals and cases | none |
| **Sarvam AI** | Speak instead of typing, read-aloud and translation in Kannada, Hindi and English | Shop, cart, every read-aloud button | free credits |
| **Twilio** | SMS and phone calls that **speak** the message in the person's language (Google voices for Kannada, Hindi and English), digits read one by one, for keypad phones | Delivery updates for people without smartphones | trial |
| **Google Gemini** | Helps the recovery agent read free-text problem reports (a rule always confirms) | Agents | free tier |
| **Cloudflare Turnstile** | Quiet bot check before a sign-in code is sent (stops SMS fraud) | Sign-in | free |
| **Browser APIs** | Geolocation, camera barcode scanning, speech, an installable app that opens on a weak connection | Everywhere | none |

No outside service is ever needed to place, pay for or deliver an order: each has a time limit, a cache and a
short-circuit, and the screens say plainly when one is not answering. The admin's **Integrations** page shows each
service's calls, failures, last success and a live **Test now**.

### Security

Sessions in an HttpOnly, Secure, SameSite cookie that JavaScript never sees; a forgery check on every change;
a strict Content-Security-Policy, HSTS and other headers; rate limits per network address and per account; body
size limits; GSTIN check characters and IFSC checks for sellers; API docs off in production; error reports without
personal data; pinned and audited dependencies. Details and the tests for each: [SECURITY.md](SECURITY.md).

### Screens

Real maps (Leaflet bundled with the site, OpenStreetMap tiles; a plan view when offline), road routes, weather cards,
icons on the admin's numbers, a services health line on the admin overview, the new Integrations page, barcode scanning
for sellers, DIGIPIN and PIN code checks in every address form, "sign out on every phone", and an installable app
(manifest, icons, a service worker that never caches the API).

### What was checked (13 to 15 Dec 2026)

| Check | Result |
|---|---|
| Backend tests (journey, grouping, money, every outside service from recorded replies, security, message wording, product pictures, serverless hosting) | **73 passed** on SQLite and on PostgreSQL 16 |
| Full browser walkthrough of all five interfaces, three languages, one truck from confirm to delivery | passed (`tools/e2e_walkthrough.py`, with the outside services checked too) |
| The same walkthrough in serverless mode, as on Vercel (14 Dec): two copies of the API on one PostgreSQL database, no worker thread | passed |
| Production mode on PostgreSQL: headers, secure cookie, docs off, sign-in in a real browser | passed |
| TypeScript typecheck and production build | passed |
| `pip-audit` (Python) and `npm audit` (screens) | no known vulnerabilities |
| DIGIPIN against India Post's published examples; browser and server versions compared on 3,000 points | identical |
| Phone check (15 Dec): every screen of all five roles at 360 px wide, in English, Kannada and Hindi (120 screens): axe-core WCAG 2.2 AA, tap sizes, text size, cut-off text, words left in English | 0 accessibility violations, no tap target under 24 px, no text under 12 px, no page that scrolls sideways |
| Speed on a slow phone (CPU slowed 4×): first visit, front page usable | 3.0 s on mobile 4G, 5.7 s on weak rural 3G (251 KB); the shop shows products in 3.3 s on rural 3G once the app is on the phone |
| Phone loses its connection while signed in | says it cannot connect (still signed in) and opens by itself when the connection is back |

### Fixed after the phone check (15 Dec 2026)

- **The language picked at sign-in stays.** Choosing Kannada or Hindi on the front page used to switch back to the
  account's old language on the next screen; now the choice is saved on the account.
- **A delivered bag no longer shows an old arrival time.** The truck card shows only while the bag is still coming,
  and says "your home is the next stop" instead of "about 0 stops before you".
- **Order steps are readable on a phone:** a list down the page at normal text size, ticks on the steps done.
- **One language button in the header on phones** (the phone's own list opens), so names and places are no longer cut to
  two letters. The three buttons stay on wider screens, the front page and the account page.
- **Product facts (Legal Metrology declarations) in Kannada and Hindi**, and every date and time in the chosen language.
- **Phone layouts:** the truck rider's location card, the truck list, the weather card, sellers' products (cards on a
  phone) and the helper's buttons no longer squeeze words to one per line or spill out of their buttons.
- **Signed in but offline:** the app says it cannot connect instead of showing the sign-in page, and opens by itself
  when the connection is back.
- **Admin money book in plain words** (no raw data), message states and agent names in all three languages.
- **Accessibility:** warning text contrast, names for progress bars and lists that scroll, the bell and cart name their
  counts, and every tap target at least 24 px (most 40 px).

### Fixed while recording the demo video (13 Dec 2026)

- **Shop search runs as you type.** Before, it waited for Enter, so a typed word could sit above the full list.
- **A seller's business form keeps what was just saved.** It used to show the old, empty details after Save.
- **Maps without internet switch to the plan view without an error**, and a map is let go when its page closes.
- **Arrival times are said the way each language says them** ("ಬೆಳಿಗ್ಗೆ 11:40", "सुबह 11:40", "11:40 AM") in SMS,
  spoken calls and the truck card; long trips read "2 h 9 min", not "129 min".
- **PIN code checks name the PIN's own post office first** (Nelamangala, not one of its village branch offices).
- **Calls to keypad phones are called phone calls everywhere**, since they now speak the message.
- **Admin screens:** the "Phone calls" filter in SMS and calls works; "1 product", "1 call", "1 house"; decided
  approvals say "Approved"; live-map and "last success" times follow the server's clock, not the device's; group
  names on the plan view no longer sit on top of each other; bank branches from RBI's list read in normal case.
- **No made-up contact address** is sent to OpenStreetMap and Open Food Facts: set `GEO_CONTACT_EMAIL` (the health
  check warns in production when it is missing).
- **The admin's live tests use documented sample inputs:** PIN 560001, IFSC HDFC0CAGSBK (Razorpay's example) and
  barcode 3017620422003 (Open Food Facts' example).

### Product pictures and emojis (14 Dec 2026)

Villagers pick products by what they look like, so every product now has a picture, and its name starts with an
emoji: 🍅 Tomato, 🌻 Sunflower oil, 🫘 Toor dal.

- **A picture for all 76 product types** in the shop list, the product page, the cart, orders, the pay link and the
  price check page. Fruit and vegetables show the produce itself; packed goods show their real pack shape, so a
  1 L pouch, a 5 L jar and a 5 L tin of the same oil look different, and dal, rice and sugar packets show what is
  inside through a window.
- **No brand's logo, name or pack design is copied.** Every brand of a product shares one plain picture; brand names
  stay as text, as before.
- **Emojis that old phones can draw.** The app checks each emoji on the phone once; one the phone is too old for
  falls back to an older emoji (🫘 becomes 🍲) or is left out, so no product shows an empty box. Spoken read-backs
  and SMS stay plain words.
- **Light on data:** each picture is its own small file (about 7 KB, less when compressed), loaded only when the
  product is on screen and then kept by the app for offline use. Hub, seller and admin lists show the emoji too.
- Fruit, vegetable and label art comes from Microsoft's [Fluent Emoji](https://github.com/microsoft/fluentui-emoji)
  (MIT licence, `tools/product_pictures/LICENSE-fluent-emoji.txt`); the packs are drawn by
  `tools/product_pictures/make.py`.

---

## v3 website (9 Dec 2026): what changed

The v2 prototype was tried by hand and 27 faults were found. v3 rebuilds the website around them. Where an older
section below still says *lane*, *lane captain*, *phone menu* or *Village Twin*, read it with this table.

| Earlier design (v1, v2) | v3 website | Why |
|---|---|---|
| A fixed lane of about 10 houses, chosen at sign-up | **Dynamic groups.** Each house is placed from its live location. As houses pay, each joins the nearest group still filling (within the group radius, 1 km by default), and a group is **ready** for door-to-door delivery the moment its orders reach ₹15,000 at today's price. The next houses nearby start the next group, so no group is a fixed size and nobody already in a group is moved by a newcomer. When a truck goes, a filling group right next to a ready one rides along. | A fixed lane of 10 left houses outside any lane and capped what a street could buy |
| Lane captain drop when a lane was below ₹15,000 | No captain. A group below ₹15,000 keeps filling; on day 15 each house chooses to wait or take a refund | Nobody in the village holds other people's bags |
| Places named in the code (one district's villages) | **Live location anywhere in India.** The browser asks permission, the place name comes from the map service, and the admin's hubs decide who is served (each hub serves houses within its radius) | GramPool is for the whole country |
| Seven roles behind one app, a demo-account list on the sign-in page, every account opening on the shop | **Five interfaces**: admin, seller, buyer, helper and hub supervisor. The front page is only the sign-in (language, then role, then phone number and code). Each account opens on its own home and sees only its own information | Clear for each person; no demo shortcuts in a real site |
| Village Twin: a simulated village with demo accounts | **Sample data** only where it helps: a sample catalogue and sample sellers, plus admin tools that add sample houses (marked *sample*, never messaged) to show grouping live | The site runs on real sign-ups |
| Keypad phones ordered through a missed-call phone menu | **Keypad phones get an SMS and a phone call** when their bag is on the way (with the arrival time and their 4-digit code) and when it is delivered; the call speaks the message in their language. A helper, or a family member with a smartphone, orders for them and chooses the delivery address | The phone menu was hard to use and hard to keep honest |
| Shelf-stable goods only | **Fruits and vegetables** are sold, bought fresh for each truck (never stocked at a hub) | Households asked for them first |
| Voice and read-aloud in the browser's voice | Speech-to-text and read-aloud in **Kannada, Hindi and English** through Sarvam AI on the server, with the browser as a fallback only in the same language | The browser read Kannada in an English voice, or only the digits |
| Static address list and a public receipt book | Removed. Addresses come from live location (or a search), with a landmark and house number; receipts are shown to their own household, and the batch checker needs a sign-in | Privacy |
| A simple run board for the hub | A **hub desk** in four steps per truck: goods in, pack and seal (weight check, seal number, QR label), load, deliver (driver's live GPS, directions, call, the house's code) | The hub runs the truck end to end |
| An admin page of counters | A **full admin console**: live map of every house, group and truck (Google Maps, with OpenStreetMap as a fallback), live grouping feed, trucks, orders, money and the tamper-proof record, approvals, seller reviews, people and staff, hubs and trucks, SMS and calls, agents, settings | The admin answers for every rupee and every truck |

---

## 0. TL;DR

- **The problem:** households, small farmers and village businesses buy alone, in small lots, at retail prices, often after a trip to town. Distributors and brands can't see that demand, so they don't serve it.
- **GramPool in one line:** a prepaid, open-book buying engine. **Neighbouring houses are grouped as they pay**, until a group's orders reach ₹15,000. Groups around one hub pool their **15-day orders**, and the truck leaves only when **paid** orders fill it. Each family gets its own sealed bag, and its money is released from escrow only when that family confirms the bag is in its hand.
- **We become the village's middleman, but one with no discretion.** We buy only what has already been paid into escrow, from super-stockists, mills, farmer producer organisations (FPOs) and sellers who join through the seller portal, and sell at supplier cost plus published charges, shown rupee by rupee. One price per pack for everyone.
- **A real shop, not a list of commodities (v2).** About 100 SKUs: one brand, one variant, one pack each (Gold Winner sunflower oil 5 L, Aashirvaad atta 10 kg, Everest turmeric 200 g, Kaveri Mills Sona Masoori 25 kg). Households search by product, brand or pack in Kannada, Hindi or English; when more than one fits, GramPool asks "which one?" and never picks. Everyone signs in with a phone number and a one-time code, and every request is checked against the account's role, so nobody can open or order from anyone else's account.
- **What judges will not see elsewhere** (the full list of 28 features is in Section 3.3):
  1. A **lane account book (bahi-khata)** that opens on *my row* and reads it aloud, next to a **shop with real brands and packs, a cart and an Orders tab**. Neighbours never see each other's orders, yet anyone can check every allocation in the batch.
  2. **Two truthful meters:** a route truck meter that counts only paid kilograms, and a lane meter that shows when the lane has earned door-to-door delivery.
  3. **A solo-dispatch lock:** no order ever travels alone. A 15-day rolling pool, a day-14 corridor merge, and a 6-hour urgent radar that rides on trucks already moving.
  4. **Voice-to-ledger in dialect** with rural units, a green flash on every change and one-tap undo. **SMS and a spoken phone call** for keypad phones. **Helper mode** that keeps payment locked to the elder's own account. **Split a sack 50/50** with a neighbour.
  5. **Bank-locked escrow on every phone:** UPI Reserve Pay on smartphones, UPI 123PAY on keypad phones. Nobody in the village ever holds anyone's cash.
  6. **An agent crew** that tracks every bag, recovers short or damaged goods, and phones a named person before any refund. It can never set a price or move money by itself.
  7. **A trust rollout built on field research:** network-based seeding, neighbours' voices, and a "who told you?" funnel.
  8. **A live map of dynamic grouping:** every house joins the nearest filling group as it pays, and the admin watches groups turn ready and trucks move.
- **Honest numbers** (Section 13): at the truck minimum, a typical basket saves **5.6–7.9%** across our three cases, rising to **about 11%** at Tier 3 in the base case. Oil and atta save 3–5%, soap and detergent 15–17%. For an ordinary household that is about ₹40–₹280 a month, more for farm households and much more for village businesses, plus no trip to town and no risk of paying for goods that never arrive. In the base case, **8 lanes (80 houses) fill one truck**, and the platform covers its fixed costs at about **30 routes**.

---

## 1. The problem

**As the problem statement frames it.** Households, small farmers and village businesses buy consumer goods, inputs and supplies one purchase at a time, from the local shop, the weekly shandy or a trip to town. Today that means retail prices, with the occasional informal group buy organised through an SHG or a trusted local figure. The cost is higher prices, time spent travelling to town, and online deals that never reach the village. Brands and distributors, meanwhile, cannot see rural demand well enough to serve it.

| Fact | Number | Source | Why it matters |
|---|---|---|---|
| Rural monthly spend per person (excluding free items) | ₹4,122 (₹4,247 with free items imputed) | HCES 2023-24 (PIB release) | Baseline household budget |
| Household size | 4.3 | NABARD NAFIS 2021-22, as used in the research brief | Monthly spend per household ≈ ₹17,725 |
| Shelf-stable staples and household goods per household | ₹3,578 a month (20.2%) | Research brief, Table 1 (HCES 2023-24 × 4.3) | The poolable core |
| Cereal intake per household | ≈ 40 kg a month | Research brief, Table 1 (9.35 kg per person) | A sanity check on basket weights |
| Edible oil per household | ₹490 a month | Research brief, Table 1 | Sets how many tins a lane can order |
| Farm outlay of reporting agricultural households (2018-19 nominal) | ₹3,739 crops, ₹3,018 livestock a month | NSO 77th Round SAS, via the brief | Farm inputs are the highest-ticket target |
| Straight-line distance from a village to the nearest town of 10,000+ | ≈ 15.8 km (the brief says 15.4) | Asher, IZA 2016 conference paper, Census 2011 data | The "distance tax". Road distance is longer. |
| Parcels that fail to reach the customer, cash on delivery vs prepaid | ≈ 24% vs ≈ 4% | Meesho RHP, H1 FY26, via ClickPost | Why single-parcel delivery fails. National and Meesho-only: no rural-only rate is published. |
| Kirana share of India's grocery market | ≈ 91% (≈ 86% projected for 2030) | Redseer, CY2025 | The incumbent we must not make an enemy of. National, not rural. |

**Three structural reasons villages overpay**

1. **Small-lot penalty.** Small packs and single purchases carry higher prices per unit (though not always: see the sachet trap in Section 6.6).
2. **Distance tax.** A trip to town costs fare, a meal and half a day of work.
3. **Failed last mile.** Online deals don't reach rural PIN codes, because of surcharges, cash-on-delivery failures and areas couriers don't serve.

---

## 2. Why earlier attempts lost money (and what we do differently)

*As reported by business media and the research brief. Not independently verified (Section 23).*

| Player | What happened (as reported) | What we do differently |
|---|---|---|
| DealShare | Heavy discounting on thin-margin groceries, large losses, B2B arm closed | Our only discount is real cost removed. The trust investment is small, capped and paid back: ₹129 per house, once (Section 13.7). |
| CityMall | ~₹450–500 baskets with zero delivery fee, large net loss | Never a delivery for one household. Door-to-door only when a lane's paid orders cover it; otherwise one stop per lane. |
| ElasticRun | Low-margin commodity resale grew revenue and losses together | We resell, but only goods already paid into escrow, at open-book prices. GramPool never owns unsold stock: a seller may keep stock at the hub on consignment, and it stays the seller's until a paid order takes it (Section 7.6). |
| DeHaat | Input retail alone doesn't cover rural last-mile cost | Farm inputs share the truck with household goods, through licensed partner dealers. |
| FPOs / SHG federations | Capture by leaders, passive members, interference once cash appears | Nobody in the village holds cash. SHGs and panchayats are witnesses, never cash custodians. |

### Design laws (frozen)

1. **Never hold money outside escrow.**
2. **Never buy what hasn't been paid for.**
3. **Never charge a price we can't show the cost of.**
4. **Never deliver an order alone.**
5. **Never show a family's order to its neighbours, and always let everyone check the allocations.**
6. **Never let AI set a price or move money.**

---

## 3. The concept in one view

GramPool splits trust into three **keys**, held by three different parties, so no single party can cheat:

| Key | Held by | Mechanism |
|---|---|---|
| 💰 **Money key** | The household's own bank (a Reserve Pay block), or a licensed payment aggregator's escrow account | Released to GramPool only for the bag that household confirms it received. GramPool never holds the money in its own account before that. |
| 📦 **Goods key** | A tamper-evident, QR-sealed bag for each house | Handed over door to door or by the lane captain, against the household's own confirmation. The label never shows what is inside. |
| 👁 **Information key** | A hash-chained public ledger, witnessed by SHG and panchayat members | Every price, tier, allocation, refund and approval can be checked by every participant, under batch IDs that hide who bought what |

### 3.1 How this answers Problem Statement 5.2

| The problem statement says | GramPool's answer | Section |
|---|---|---|
| Households, small farmers and village businesses buy individually and pay more | A lane mixes all three, and the route batch gives them a truckload's bargaining power | 4, 13 |
| They buy from the local shop, the weekly shandy or a trip to town | Order from home by voice, app or missed call; the bag comes to the lane | 4, 5 |
| Brands and distributors can't see rural demand | Paid 15-day route orders, a 30-day forward demand forecast, standing tier offers, the Village Demand Ledger and a supplier console | 9, 12, 14 |
| Today: retail, one at a time, with occasional informal group buys through an SHG or a trusted local figure | The trusted figure becomes a lane captain who never holds cash, and the informal group buy gets an account book everyone can check | 4.7, 11 |
| Costs: higher prices, travel time, online deals that never reach the village | Open-book prices under a Never-Worse ceiling, delivery to the lane, escrow so nobody pays for goods that don't arrive, and online sellers who list in the seller portal and deliver to the hub | 6, 7, 8, 12 |
| Four other actors: shopkeepers, distributors and brands, SHGs and panchayats, online sellers | Each has a defined role, its own sign-in and a reason to say yes. Brands, mills, FPOs, SHGs and online sellers join through the seller portal (KYC, listings checked against the village price, made to order or stock at the hub) | 7.6, 12 |
| The market design must be fair and resistant to manipulation | Meters that count only paid orders, one price per item, a Never-Worse gate on every item, the Benchmark Truth Engine, property tests and an adversary simulator | 6, 17.8 |
| The demand being forecast has never been recorded | Starting estimates from HCES, 15-day buying cycles, crop and payday calendars, standing orders, and logging of unmet demand | 9 |
| **Boundary: prices and allocations are visible to every participant** | A public batch list under reshuffled IDs, lane totals, receipts, and everything read aloud on request | 5.2, 17.4 |
| **Boundary: each person commits only their own money** | Each household's escrow pays only for its own items. A helper can't pay for anyone. Sack partners each pay their own half. | 4.6, 4.7, 8 |
| Six field questions | Each one sets a design setting | 20 |
| Following the money: a village that can tell a supplier what it will buy next month looks very different from the distributor's chair | The supplier console shows prepaid, predictable route orders, the forward demand letter and the cost of each drop | 7, 9, 12 |

### 3.2 How a fortnight looks

1. Lakshmi's lane has 10 houses. On day 1 she says "one tin of oil, one bag of atta" into the app; her neighbour Shivanna gives a missed call from his keypad phone and orders the same way by voice.
2. Each house pays its own share into escrow. Only paid orders move the route meter.
3. Eight lanes along the route reach 1,500 kg paid on day 9. "Truck confirmed for Friday."
4. The batch freezes, final prices are fixed for everyone, and the difference between what was blocked and the final price is released straight away.
5. We buy exactly what was paid for, kit a sealed bag for each house, and the truck runs the route.
6. Lakshmi's lane hasn't earned door-to-door yet, so the truck leaves the lane's 10 sealed bags with the lane captain. Lakshmi collects hers and presses 1 ("all good"). Only then does her money move.
7. One bag has a leaking tin. The Recovery Agent holds that household's money for the tin, asks "replace or refund?", and books the replacement on the next truck.

### 3.3 Signature features (what other teams won't have)

| # | Feature | What it does | Section |
|---|---|---|---|
| 1 | **Lane account book (bahi-khata)** | My row first, read aloud; lane totals. Next to it, a shop: aisles, search, brands and packs, a cart with − + and Remove, and an Orders tab | 5 |
| 2 | **Dignity with checkability** | Neighbours' rows are hidden, not collapsed. Every allocation is still public under batch IDs that are reshuffled each time. | 5.2 |
| 3 | **Escrow-locked tier meter** | Kilograms count toward a tier only after the money is in escrow, so fake bulk orders can't move prices | 4.4, 6.1 |
| 4 | **Two truthful meters** | Route truck meter (paid kg) and lane doorstep meter (paid ₹). Never says "confirmed" before it is. | 4.4 |
| 5 | **Solo-dispatch lock** | Nothing ships below the truck minimum, and no order ever travels alone | 4.2 |
| 6 | **Day-14 corridor merge** | A route at 70% of the minimum is merged with the next route on the same highway | 4.2 |
| 7 | **6-hour urgent radar** | Urgent needs ride on trucks already moving, or go express only when enough houses need them | 4.3 |
| 8 | **Doorstep milk-run, earned by the lane** | Door to door when the lane's paid orders cover it; otherwise one lane-captain stop | 4.5 |
| 9 | **Sealed QR bags with private labels** | Labels show house and bag number only; money released only on that household's own confirmation | 4.5 |
| 10 | **Split a sack 50/50** | Two farm households share a 50 kg sack, each paying its own half | 4.6 |
| 11 | **Helper mode** | A grandson can fill the row; payment and handover stay locked to the elder's own account | 4.7 |
| 12 | **Voice-to-ledger in dialect** | "Add 5 kg toor dal and split a feed sack with Lakshmi's house": rural units, green flash, one-tap undo | 5.3 |
| 13 | **Missed-call ordering and picture cards** | Keypad phones order, pay and track with no app, no data and no reading | 5.5 |
| 14 | **Bank-locked escrow on three rails** | Reserve Pay, UPI 123PAY and assisted payment. Nobody in the village holds cash. | 8 |
| 15 | **Open-book prices** | Every rupee of the price shown: supplier, truck, bag, fee, reserve | 6.2 |
| 16 | **Never-Worse gate per item** | An item is offered at a tier only if its maximum price is below the verified local price | 6.1, 13.5 |
| 17 | **Benchmark Truth Engine** | A local price nobody can quietly inflate | 6.5 |
| 18 | **Agent crew with phone approvals** | Six agents track, chase, recover and explain, and call a named person before any refund | 10 |
| 19 | **Tipping-point engine** | Nudges only when one more house tips the lane or route, timed to paydays, with small closer rewards | 9.3 |
| 20 | **Research-backed rollout** | Network seeding, neighbours' voices, a "who told you?" funnel and a fairness dashboard by hamlet | 11 |
| 21 | **Hash-chained ledger and receipts** | Any edit to history is visible; any receipt can be checked | 17.4 |
| 22 | **A live map of dynamic grouping** (v3; replaces the Village Twin) | Houses join the nearest filling group as they pay; groups turn ready at ₹15,000; trucks move on the map | 17.6, 17.7 |
| 23 | **Search that never swaps products** (v2) | A query must name the product ("turmeric", "haldi", "ಅರಿಶಿನ") or a brand; "powder" or "oil" alone only narrows, and several fits always mean a question, never a guess | 5.3 |
| 24 | **Real brands, variants and packs** (v2) | About 100 SKUs with brand, variant, net quantity, MRP, maker, origin and best-before, shown as Legal Metrology asks of online sellers | 6.6, 16 |
| 25 | **Accounts with roles** (v2) | Phone number and one-time code, no passwords. Seven roles; every request checked on the server; a new household is confirmed by its lane captain before it can pay | 4.8 |
| 26 | **Language first** (v2) | Chosen before anything else on the app; the first call to the phone menu asks for it, and star changes it at any time | 4.8, 5.5 |
| 27 | **Seller portal with a live open-book check** (v2) | A listing that would make households pay more than the village shop is refused before it is saved, with the most the seller can ask | 7.6 |
| 28 | **Hub stock on consignment** (v2) | Sellers keep stock at the hub; it stays theirs until a paid, cleared order takes it, so GramPool never buys what nobody paid for | 7.6 |

### 3.4 How GramPool differs from a typical entry

Other teams' submissions are not public. The middle column is **our assumption**, based on how existing group-buying and rural-commerce apps are built: smartphone marketplaces, and WhatsApp "team buy" links where the price drops as friends join.

| Question | Typical entry (assumed) | GramPool |
|---|---|---|
| How are orders grouped? | A fixed group deal, or none | Lanes inside route batches, merged until the truck's minimum is met. Never shipped alone. |
| Who can use it? | Smartphone app or website; reading needed | Any phone that can take a call. Voice, picture numbers and read-back. |
| How is payment handled? | Pay the platform up front, or cash on delivery | Escrow from the household's own account, released only for the bag it confirms |
| Who sets the price? | The platform, often funded by discounts | Open-book: supplier price plus published charges, under a Never-Worse ceiling. One price for everyone. |
| What do neighbours see? | Often everyone's orders, or nothing | Their own row, lane totals, and an anonymised batch list anyone can check |
| What happens when goods arrive damaged? | A customer-care form | The Recovery Agent holds the money, offers a replacement or refund, and a named person approves |
| Where is the AI? | A chatbot | A voice-to-ledger parser and six agents with permission tiers and approval by phone. Never price, never money. |
| The kirana? | A competitor, or ignored | Optional member who restocks at route prices and keeps urgent sales |
| The distributor? | Not modelled | Supplier console with forward demand, tier offers and the cost of each drop |
| The demo? | Mock data on the happy path | Judges inject failures into a live simulation and watch the agents recover |

---

## 4. How it works: lanes, routes and trucks

### 4.1 Three levels

| Level | Who | What it does | Threshold |
|---|---|---|---|
| **Group** (called a *lane* in the tables below) | Neighbouring houses, grouped as they pay: each joins the nearest group still filling, within 1 km. Our example mix is 7 households, 2 farm households and 1 micro-business; real groups vary in size. | Trust, the door-to-door sweep and one delivery stop group | Ready for door to door when the group's orders reach ₹15,000; a filling group next to a ready one rides along |
| **Route batch** | All lanes along one truck route. Lanes join automatically from day 1. | Bargaining power and the truck: the route's paid weight sets the tier and decides dispatch | 1,500 kg paid (Tier 1), 3,000 kg (Tier 2), 5,000 kg (Tier 3) |
| **Corridor** | Two route batches on the same highway corridor | Rescue for a route that is close to the minimum | Day-14 merge when a route has at least 1,050 kg paid (70%) |

In the base case a lane orders about 206 kg a fortnight, so **8 lanes** (80 houses) fill a truck (Section 13.2). A single lane never fills one by itself, and the meters say so.

```mermaid
flowchart LR
  H["About 10 houses<br/>each orders its own row"] --> LA["Lane<br/>account book, captain,<br/>one delivery stop"]
  LA --> RB["Route batch<br/>all lanes on one truck route<br/>paid kg vs 1,500 / 3,000 / 5,000"]
  RB -- "1,500 kg paid" --> TR["Truck confirmed<br/>freeze, buy, kit, deliver"]
  RB -- "day 14, at least 70%" --> CO["Corridor merge<br/>two routes, one truck"]
  CO --> TR
  RB -- "day 15, not crossed" --> WR["Each household chooses:<br/>wait 15 more days or refund"]
```

### 4.2 Track A: the 15-day rolling pool

1. **Order.** A household fills its row by voice, by tapping, by missed call, or through a helper (Section 5). Everything is read back before it counts.
2. **Pay into escrow.** The household pays or blocks the **Tier-1 ceiling** for its row: the most it can possibly pay (Section 6.2).
3. **Only paid orders count.** The route truck meter and the lane doorstep meter move only when money is in escrow.
4. **Tipping points.** When one more house would tip the lane or the route, the Tipping-Point Agent calls the households most likely to join (Section 9.3).
5. **Solo-dispatch lock.** Below 1,500 kg paid, nothing ships, ever.
6. **Day 14: corridor merge.** If the route has at least 1,050 kg paid, it is merged with the nearest route batch on the same highway corridor, so one truck serves both.
7. **Day 15: wait or refund.** If the batch still hasn't crossed, each household gets a call: press 1 to wait another 15 days, press 2 for a refund. With no answer, the money is refunded.
8. **Freeze and clear.** Once the minimum is crossed, a 24-hour last call goes out, then the batch freezes. Final open-book prices are fixed for every item, the same for everyone, and the difference between the ceiling and the final price is released at once.
9. **Buy, kit, ship, hand over.** We buy exactly what was paid for, kit sealed bags, and run the route (Section 7). Problems go to the Recovery Agent (Section 10.5). Everything that happened feeds the demand model.

```mermaid
stateDiagram-v2
    [*] --> COLLECTING: first paid order on the route
    COLLECTING --> COLLECTING: paid orders join, meters update
    COLLECTING --> LAST_CALL: 1,500 kg paid crossed
    COLLECTING --> CORRIDOR: day 14, at least 1,050 kg paid
    CORRIDOR --> LAST_CALL: merged route crosses 1,500 kg
    COLLECTING --> EXPIRED: day 15, not crossed
    CORRIDOR --> EXPIRED: day 15, not crossed
    EXPIRED --> COLLECTING: households press 1 to wait
    EXPIRED --> [*]: everyone else refunded
    LAST_CALL --> FROZEN: 24 hours later
    FROZEN --> CLEARED: final open-book prices fixed
    CLEARED --> KITTING: purchase orders, sealed bags
    KITTING --> ON_TRUCK: loaded in route order
    KITTING --> RECOVERY: short or damaged at the bag check
    ON_TRUCK --> HANDED_OVER: households confirm their own bags
    ON_TRUCK --> RECOVERY: problem at handover, or bag not collected
    RECOVERY --> HANDED_OVER: replaced, refunded or re-offered
    HANDED_OVER --> [*]
```

### 4.3 Track B: the 6-hour urgent radar

Some needs can't wait 15 days: a pest outbreak, a sick animal, a family that has run out of a staple. An urgent request opens a **6-hour radar** for that item on that route.

| What the radar finds within 6 hours | What happens |
|---|---|
| A GramPool truck, or a partner dealer's van, already passing the village | The item **rides along** on that trip, priced open-book with its share of the trip |
| 5 or more houses on the route need the same item, and an express run would cost no more than 10% of their orders (₹35,000 of orders for a ₹3,500 run) | An **express run** goes out. This mostly happens during crop emergencies. |
| Neither | Within minutes, the household is told honestly that no truck can reach it in time, and is pointed to the local shop. Nobody is left waiting. |

Licensed goods (pesticides, veterinary medicines) are sold by a licensed partner dealer, who is the seller of record. They travel in a separate sealed crate and **never share a bag or compartment with food**.

### 4.4 The two meters

| Meter | Counts | What it says |
|---|---|---|
| **Route truck meter** | Kilograms whose money is already in escrow, across every lane on the route | "1,320 / 1,500 kg paid · 180 kg to go" → "1,532 / 1,500 kg · Truck confirmed for Friday" → "Tier 2 at 3,000 kg: prices drop again" |
| **Group meter** | This group's paid orders, at today's price | "₹11,653 / ₹15,000 · ₹3,347 more and this group is ready for door-to-door delivery" |

Rules for the meters:

- Only paid orders count. Pledges and unpaid carts never move a meter.
- A meter never says "confirmed" before the threshold is crossed.
- Both meters can be read aloud in the household's language (🔊).

### 4.5 Delivery: door to door

There are **no village-wide drop points** and no lane-captain drops. The truck comes to the door.

| Group | When | How it works |
|---|---|---|
| **Ready** | Its paid orders reach ₹15,000. At ₹150 of extra cost per lane, door to door then costs no more than 1% of its orders. | The truck sweeps the group, stop by stop in route order. Each household confirms its own bag at its own door. |
| **Filling, next to a ready group** | Its centre is within the group radius of a group on the truck | It **rides along**: the truck passes those doors anyway |
| **Filling, elsewhere** | Below ₹15,000 and not next to a ready group | It keeps filling. On day 15 each household chooses to wait 15 more days or take a refund |

For every bag:

1. **Private label.** The label shows the bag number, the household's name and place, the seal number and a QR code for the batch checker. It never shows the contents. The contents and the household's saving are on its receipt, shown only to that household.
2. **Release on its own confirmation.** A household's money is released only when **that household** hands the driver its 4-digit code (sent by SMS and shown in its app) or confirms the bag in its own app. Reporting a problem holds the money and opens a recovery case.
3. **Not at home.** The driver marks the bag "not delivered" with the reason; the bag comes back to the hub and the household chooses a refund or the next truck.

### 4.6 Split a sack 50/50

Fertiliser and cattle-feed sacks come in 45–50 kg, which is more than a small farm household needs or can afford at once.

1. Two households choose "Split 50/50 with a neighbour" and name each other. **Both confirm on their own phones.**
2. Each pays **its own half** into its own escrow. In the example lane, half a cattle-feed sack costs ₹658 (Section 13.6).
3. The sealed sack goes to the house both named. **We never open or divide sacks**: weighing and repacking rules, and fertiliser rules, forbid it, and so does quality.
4. The receiving house confirms the sack. The partner then confirms it got its share, or does nothing for 72 hours, which counts as confirmation (both agreed to this when ordering). Pressing 2 within 72 hours opens a recovery case.

### 4.7 Helpers

1. A younger family member, a neighbour or a volunteer can order for people who cannot use a smartphone. The helper adds each person with **their own name, phone number, language and delivery address**: standing at their house and using the phone's location, or searching for their village, plus a landmark and house number.
2. The person is told by **SMS and a phone call** (or SMS only) when the bag is on the way, with the arrival time and their 4-digit code, and again when it is delivered.
3. The helper can pay with a payment link sent to the person, or pay in test mode in the prototype. Each person's cart, orders and refunds are kept apart; refunds go back to whoever paid.
4. A helper sees only the people they added.

### 4.8 Accounts, roles and sign-in (v3)

1. **Language first.** The front page asks "ಕನ್ನಡ / हिंदी / English" before anything else, and nothing else is on it. The choice is used by every screen, every SMS and read-aloud, and can be changed from the header at any time.
2. **Then the role, then the phone number and a one-time code.** No passwords and no PINs. A 6-digit code is valid for 5 minutes, 5 wrong tries cancel it, and a number can ask for 5 codes per 15 minutes. Codes and session tokens are stored only as hashes. On a test server the code is shown on screen (`GRAMPOOL_DEV_OTP=1`); in production it goes by SMS.
3. **Five roles, checked on every request:**

| Role | Can | Cannot |
|---|---|---|
| Buyer | Its own home, place, shop, cart, payment, orders, truck tracking, bag confirmation and problem reports | Open any other household |
| Helper | Add people it helps (each with their own address and phone), shop, pay or send a payment link for them, follow their orders | See anyone it did not add |
| Seller | Its own business details, products with the live Never-Worse check, purchase orders, hub stock and payouts | See another seller, list above the ceiling |
| Hub supervisor | Its own hub: confirm trucks, check goods in, pack and seal, load, drive and deliver, hub stock | Change prices or money |
| Admin | Everything across every hub: live map, trucks, orders, money, approvals, reviews, people and staff, hubs, messages, agents, settings | Pay for or change any household's cart |

4. **Sign-up.** Buyers, helpers and sellers sign themselves up. Hub supervisors and admins cannot: an admin adds their numbers (admins can also be listed in `GRAMPOOL_ADMIN_PHONES`). One phone number has one role.
5. **Data kept.** Name, phone number, language, place (from live location, with the place name, landmark, house number and PIN code) and notification choice. Nothing else. Section 16 covers deletion; any account can delete itself from its Account page.

---

## 5. The lane account book (bahi-khata)

Households get two views of one account. **The account book** opens on *my row*, reads it aloud and takes voice; it works like the account book a shopkeeper already keeps, except each family sees only its own row. **The shop** (v2) has aisles, search by product, brand or pack, a product page with the open-book price and the pack's declarations, a cart with − + and Remove, and an Orders tab with each order's money stamps (held, returned, released) and where the bag is. v1 had only the book; people who tried it could not find a brand, could not remove an item and had nowhere to start an order. Keypad phones get the same account by missed call (Section 5.5).

### 5.1 One screen, my row first

```
🔊 MY ROW · Lakshmi · Group G4
   Gold Winner sunflower oil 5 L tin      local ₹880  →  now ₹850
   Dhanya Mills chakki atta 10 kg bag     local ₹450  →  now ₹429
   Kisan Mitra FPO toor dal 1 kg packet   local ₹140  →  now ₹129
   🎤 Speak    ↶ Undo    ½ Split a sack    👤 Helper
   In escrow ₹1,438 · you will pay at most ₹1,438 · total "now" ₹1,408
────────────────────────────────────────────────────────────────────
🚚 Route   1,320 / 1,500 kg paid · 180 kg to go
🏠 Group   ₹11,653 / ₹15,000 · ₹3,347 more for door to door
────────────────────────────────────────────────────────────────────
Group totals: 5 oil tins · 4 atta bags · 4 kg dal · 156.5 kg in all
✓ Check the batch      🧾 My receipts      📦 My bag
```

- **"Now"** is the price if the truck left today. The amount in escrow is the Tier-1 ceiling, the most the household can pay. The final price is fixed at the freeze and is never higher than the ceiling.
- **🔊** reads the whole row aloud in the household's language.
- **Group totals** show what the group is buying in bulk, never who is buying what.

### 5.2 Who sees what

| Information | The household | Its sack partner | Lane neighbours | Lane captain | Public batch list | Suppliers |
|---|---|---|---|---|---|---|
| Its own items and amounts | ✓ | Only the shared sack | ✗ | ✗ (bag labels only) | Under a batch ID reshuffled every batch | Totals only |
| Lane totals per item | ✓ | ✓ | ✓ | ✓ | Route totals | Route totals |
| Prices, tiers and their make-up | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Every allocation in the batch | Own, plus the anonymised list | Same | Same | Same | ✓ | Totals |
| Who is in the lane | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |

**Why this satisfies the boundary.** The problem statement requires prices and allocations to be visible to every participant. Every price and every allocation is public, so anyone can check that the rules were applied equally and that nothing was skimmed. The household's receipt carries its batch ID, so it can find itself in the list. Nobody can tap through to see what a particular neighbour bought. **Remaining risk:** an unusual order (a tea stall's 8 packs of tea) could still be guessed from the list. We say so openly.

### 5.3 Voice-to-ledger in dialect

People speak naturally, in their own language and units:

| They say | The row changes to |
|---|---|
| *"Enne ondu tin, atta ondu chila"* (Kannada: one tin of oil, one bag of atta) | + 1 × Gold Winner sunflower oil 5 L tin, + 1 × Kaveri Mills atta 10 kg (both her usual, read back as such) |
| *"Mere ghar mein paanch kilo toor dal jodo, aur ek bori pashu-aahaar Lakshmi ke ghar ke saath aadha-aadha"* (Hindi: add 5 kg toor dal to my house, and split one cattle-feed sack half and half with Lakshmi's house) | + 5 × Tiptur FPO toor dal 1 kg, + ½ × Hasiru cattle feed 50 kg (split request sent to Lakshmi) |
| *"Dal hata do"* (remove the dal) | the dal in the row set to 0 |
| *"Turmeric powder"* with no brand and no usual | a question: "Which turmeric powder? Chamarajanagar FPO 500 g, Everest 200 g or MTR 100 g", never detergent powder |

How the parser behaves:

1. **A known catalogue, searched safely.** The transcript is matched only against the catalogue: product names in three languages and their local words ("arishina", "haldi", "enne"), brands and packs. A clause must contain a word that names the product itself or a brand. Words that only describe a form or a container ("powder", "packet") narrow the search but never choose a product: in v1, "turmeric powder" became detergent because "powder" was a detergent word; that can no longer happen. Small typos are forgiven only on longer words and only to the same word ("termeric").
2. **Rural units:** kilo, ser, pav (a quarter), litre, tin or dabba, bori or chila (a sack), packet, dozen. Each is mapped to a real pack size.
3. **Never guesses.** When more than one brand or pack fits, it narrows the choice only with what the household itself has done: an item already in its row, then the pack it usually buys. If that still leaves more than one, it asks "which one?" with the options, on screen as buttons and on the phone as numbers to press. If a pack size cannot be made from whole packs, it asks ("the 1 kg packet or the 5 kg bag?"). An unusually large quantity, such as three times the household's usual, needs a second confirmation.
4. **Every change flashes green for 5 seconds** with a large one-tap **Undo**, and is read back aloud.
5. **Keypad fallback.** After two misunderstandings, it switches to "press the number on the picture card", so a speech failure never blocks an order.

### 5.4 Large-tap controls and the cart

Tapping a row opens high-contrast buttons: **1, 2, 5, 10, Clear**, plus **Split 50/50 with a neighbour** on sack items. In the shop and the cart every product has a 48-pixel **− qty +** stepper; at one, the minus becomes a bin that removes the line, and every cart line has a **Remove** button. A paid order is locked in escrow: the cart says so and offers **Withdraw** (free until the freeze), after which the same lines open again for changes. Typing is never required: search, voice and picture-card numbers all reach the same products.

### 5.5 Keypad phones: SMS and a phone call

v3 has no phone menu. A person with a keypad phone is added by a helper or a family member, who orders and pays for them and chooses the delivery address. The person's own phone gets:

1. **When the truck starts:** an SMS in their language with the arrival time and their 4-digit delivery code, plus a phone call (if they chose "SMS and a phone call") that says the same in their language, with the code read out twice. For example: *"GramPool: your bag is on the truck. It reaches you about 11:40. Give the driver your code 4827 at the door."*
2. **When the bag is handed over:** an SMS that it is delivered.
3. **If it could not be delivered:** an SMS saying so, and what happens next.

The call is placed by the SMS provider (Twilio in the prototype). By default it speaks the message in Kannada, Hindi or English (`TWILIO_CALL_MODE=say`); `TWILIO_CALL_MODE=missed` makes it a missed call that hangs up at once. Receiving either costs the household nothing. Sending SMS in India needs DLT-registered templates; until they are registered the messages are written to the admin's message log.

### 5.6 Prices on screen

- **Local price** (the verified benchmark, Section 6.5) is shown crossed out, then the price "now", then the next tier's price. We say "local price", never "the kirana's price".
- **Per-item tier unlocks.** An item appears only at a tier where its ceiling is below the local price. For example, *"Sugar opens at Tier 3"*: sugar is heavy and its margins are thin, so the truck's cost wipes out the saving below that tier (Section 13.5).
- **Partner Deal rows.** Collaborating brands may add a clearly labelled "Partner Deal" row to the book, and a Seasonal Partner Card on the meter screen. They must pass the same Never-Worse gate. **No third-party ads, no pop-ups.**

### 5.7 Design rules for low literacy and low-cost phones

1. **Nothing requires reading.** Every step can be done by listening and pressing numbers.
2. **One decision per step**, at most three choices per menu. "9" repeats, "0" reaches help.
3. **Everything is read back** before it counts: the row, the ceiling, the confirmation code.
4. **The household's language, asked first**, including code-mixed speech. The app's first screen and the phone menu's first call ask for it; it can be changed at any time (star on a call). The demo covers Kannada, Hindi and English.
5. **The same conversation on every channel**, so a household can start on the app and finish on a call.
6. **No passwords.** Identity is the phone number, confirmed by a one-time code (by SMS, or read out to the lane captain for a keypad phone) and, on the phone menu, by caller ID (Section 4.8).
7. **Works offline.** The app queues changes when there is no network (a "village dead-zone" mode) and sends them when it returns. Payments on keypad phones need no internet at all.
8. **Light app.** The household app's code loads on its own (about 175 KB compressed in the prototype); the consoles load only when someone opens them. Large buttons with pictures, and audio on every screen.

### 5.8 Help

1. **The phone menu and the agents answer routine questions themselves:** where is my bag, why this price, how far is the truck.
2. **Human help is a scheduled callback**, given by the Gram Saathi or an SHG member, not a 24-hour call centre.
3. **Money problems get a same-day callback** ("my bag is missing", "the amount is wrong"). A household afraid of fraud won't wait three days.

---

## 6. Market design and pricing

### 6.1 Rules

| Rule | What it does | Attack it stops |
|---|---|---|
| **R1 Escrow lock** | A kilogram counts toward a meter or tier only when its money is in escrow | Fake demand to unlock a lower price |
| **R2 One price per item** | Everyone in a batch pays the same final price for the same item, whenever they joined | Holding out until the last minute |
| **R3 Freeze** | After the 24-hour last call, no withdrawals are accepted and the price no longer moves | Commit-then-withdraw to strand other buyers |
| **R4 Never-Worse gate** | An item is offered at a tier only if its ceiling (the most anyone can pay) is at least 1% below the verified local price | Paying more than local retail |
| **R5 Published supplier tiers** | Suppliers post prices per tier; the winner is picked by a published score | Bids that ignore volume, or favouritism |
| **R6 Grade tiers** | Goods with high quality variation are split into certified grades and never mixed | Quality dumping |
| **R7 Pro-rata rationing** | If a supplier ships less than was paid for, everyone gets the same share, and anyone below their minimum gets a full refund for that item | Favouritism in scarcity |
| **R8 Public batch reveal** | After the freeze: every allocation (under reshuffled IDs), every supplier offer and every score | "Why did that supplier win?" disputes |
| **R9 One household, one identity** | Each household has one verified phone, one bank account for escrow and one lane | Many fake accounts behind one payer |

### 6.2 The open-book price

```
route price of an item =
    the supplier's price at the tier reached
  + freight            (truck run cost ÷ paid kg on the route) × the item's weight
  + kitting & last mile (actual cost, shared in proportion to the supplier's price; published ceiling 4%)
  + platform fee        2.75% of the supplier's price
  + Debt-Relief Reserve 0.75% of the supplier's price
```

- **Ceiling (what is blocked or paid into escrow):** the same formula at the tier's minimum weight and the 4% handling ceiling. At Tier 1 the freight ceiling is ₹2.33 per kg (₹3,500 ÷ 1,500 kg).
- **Final price:** the formula with actual costs, worked out at the freeze. The difference is released at once.
- **Why freight by weight and bag costs by price:** a 50 kg sack really does take up truck space, so it pays for it. Bag, seal and doorstep costs are shared in proportion to each item's supplier price, so a small basket isn't penalised.
- Every line of the formula is shown to every household, item by item.

### 6.3 Supplier offers and scoring

Each supplier *s* posts, for each item: a price for each tier `p_s(t)`, a certified quality grade `q_s`, a lead time `l_s` (at most `L`) and a capacity cap `cap_s`. At the tier the route actually reached, `t*`:

```
U_s = w1 · q_s^a  +  w2 · (L − l_s)^b  −  p_s(t*)
subject to  q_s ≥ q_min,  l_s ≤ L,   0 < a, b ≤ 1
```

Weights and exponents are published before a batch opens and are in rupees, so quality and speed are priced in the same unit as the bid. Because GramPool is the merchant of record (Section 8.5), households pay into one escrow whatever supplier wins, so several suppliers can compete for each item from the first pilot.

### 6.4 Clearing algorithm

```
clear(route_batch):
  O  = paid order lines at freeze, each with item, qty_i, min_fill_i, escrow_i
  t* = highest tier whose minimum ≤ paid route weight
  for each item k in the batch:
      Q_k = Σ qty_i for item k
      for each supplier s with a live offer for k at tier t*:
          D_s = min(Q_k, cap_s);  U_s = score(s, t*)            # Section 6.3
      if no supplier: refund every line of k
      s* = argmax U_s   (ties: lower price, then earlier offer)
      repeat:
          alloc_i = qty_i · min(1, cap_s* / Q_k)                # pro-rata, whole units, largest remainder
          refund every i with alloc_i < min_fill_i ;  Q_k = Σ remaining qty
      until no new refund
      final_k = open_book_price(s*, t*, actual freight, actual handling)   # Section 6.2
      assert final_k ≤ ceiling_k ≤ local_k × (1 − ε)            # Never-Worse
  for each household i:
      debit_i = Σ final_k · alloc_ik ;  assert debit_i ≤ escrow_i
      release_i = escrow_i − debit_i                             # released at the freeze
  append CLEARED (tier, suppliers, prices, allocations under batch IDs) to the ledger
```

### 6.5 Benchmark Truth Engine

The Never-Worse gate is only as honest as the local price it compares against.

| Step | Rule |
|---|---|
| Inputs | Weekly shelf-price photos taken by lane captains at local shops and the weekly shandy; receipts households report by voice ("I paid ₹110 for detergent at the shop"); spot checks by the Saathi or an SHG witness |
| Minimum evidence | At least 5 observations from at least 2 independent kinds of source in the last 4 weeks, or the item stays closed |
| Outliers | Observations more than 3 median absolute deviations from the median are dropped, and their source is flagged |
| Benchmark | The median of what remains, for the pack size households actually buy |
| Ceiling | The item's ceiling must be at most the benchmark minus 1% |
| Audit | Every observation, flag and benchmark change is a ledger event |

The thresholds are our starting proposal and will be tuned on field data.

### 6.6 What we sell: catalog gates

**Product types and SKUs (v2).** The catalogue has two levels. A *product type* (refined sunflower oil, turmeric powder, toor dal, cattle feed) carries the gates, the search words in three languages and the picture-card number. A *SKU* is one brand, one variant and one pack (Gold Winner sunflower oil 5 L tin; Everest turmeric powder 200 g): what a household actually receives, with its own MRP, maker, country of origin, net quantity, best-before and village benchmark. Households, the voice parser and the phone menu always end on a SKU. v1 sold 14 generic items ("Edible oil", "Detergent powder") with no brand and no type of oil; people trying it could not find the brands they buy.

A product type enters the catalog only if it passes **all six gates**, every SKU is checked again against G1 with its own price, and the type is then ranked by its Pool-Worthiness Score (PWS).

| Gate | Rule | Example |
|---|---|---|
| **G1 Never-worse** | Its ceiling is at least 1% below the local price at some tier | Oil: Tier 1. Sugar: 1 kg packet at Tier 2, 5 kg bag at Tier 3. |
| **G2 Not a loss-leader** | If the small pack is *cheaper per unit* than the bulk pack (trial sachets), leave it to the shop | ₹1.50 shampoo sachet: excluded |
| **G3 Shelf-stable, or bought fresh** | At least 90 days of shelf life and no cold chain; or a fruit or vegetable bought fresh for each truck and never stocked | Milk: excluded. Tomatoes, onions, bananas: bought fresh for each truck |
| **G4 Low quality spread** | Quality-expenditure elasticity *b* below 0.1: one grade. 0.1–0.3: certified grades. 0.3 or more: not in the pilot. | Sugar *b* ≈ 0.003, mustard oil ≈ 0.004: one grade. Rice ≈ 0.19: grades. Ready-made garments ≈ 0.48: excluded. |
| **G5 Not price-controlled** | If the retail price is fixed by the government, freight would make our price higher than the shop's | Subsidised fertilisers: excluded |
| **G6 Legal channel** | Licensed goods only through a licensed partner dealer; agrochemicals never travel with food | Seeds, pesticides, veterinary products: partner dealer |

The *b* values are from Table 10 of Almås and Kjelsrud, *Rags and Riches*, estimated on NSS data from 1993-94 to 2011-12. The 0.1 and 0.3 cut-offs are our proposal.

```
PWS(item) = expected fortnightly route volume × (local price − final price) × (1 − quality-spread penalty)
```

**Prototype catalogue (v2, 107 SKUs in 46 product types and 11 aisles, all factory-packed; the field survey decides the pilot list):** oils and ghee (sunflower, groundnut including wood-pressed, mustard, rice bran, coconut, palmolein; Nandini and Amul ghee), rice and millets (Sona Masoori in 10 and 25 kg, boiled red rice, basmati, ragi, jowar, poha), atta and flours (chakki atta from a mill and from Aashirvaad and Fortune, ragi flour, besan, rava, rice flour), four dals, sugar, salt and jaggery, spices and masalas (turmeric, Byadgi chilli, coriander, jeera, mustard seeds, sambar, rasam, garam masala, tamarind), tea and coffee, biscuits and snacks, personal care (bath soap, toothpaste, tooth powder, sanitary pads), home care (detergent powder and bars, dishwash bars, phenyl) and farm (cattle feed, mineral mixture, poultry feed; neem pesticide through a licensed dealer). Sugar and salt open at Tier 2 (1 kg packets) or Tier 3 (5 kg sugar, crystal salt). v3 adds a **fruits and vegetables** aisle first in the shop: 20 kinds bought fresh from local growers for each truck. Brand names identify products only: no brand is a GramPool partner unless marked Partner Deal, and every price in the prototype is a sample. Producers marked "(sample)" are fictional. Four types stay out with their reason shown: milk (G3), shampoo sachets (G2), urea (G5) and ready-made garments (G4).

---

## 7. Sourcing and operations

### 7.1 Where the goods come from

| Source | What | Why |
|---|---|---|
| Super-stockists and authorised distributors | Packed branded goods: oil, soap, detergent, tea, biscuits | Skips the layers between them and the village. Prepaid orders mean no credit risk for them. |
| Mills | Packed atta, dal, rice, cold-pressed oil | A shorter chain, and money stays with regional producers |
| FPO depots | Packed pulses, millets, cattle feed | Supports farmer organisations; they hold their own food licences as packers |
| Partner brands | Challenger and regional brands, in Partner Deal rows | Trade-scheme money they already spend can go into lower prices |
| Licensed agri dealers | Seeds, pesticides, veterinary products | They are the seller of record; we coordinate and carry separately |
| **Sellers in the seller portal (v2)** | Brand owners, mills, FPOs, women's self-help groups and online sellers who list their own packs | Anyone who passes KYC and prices below the village shop can reach the route; ops checks each new product (Section 7.6) |
| **Phase 2:** mandi-direct | Whole grains and pulses bought through a licensed partner, cleaned and packed by a registered packer | Bigger savings, once the licences are in place |

**The pilot sells only factory-packed goods.** We never repack loose goods, so every pack keeps its maker's label, weight and date.

### 7.2 The kitting point

A small rented space in the block town, now called **the hub**. Everything bought to order passes through it as a **cross-dock**. Since v2 it also has **shelves for sellers' consigned stock** (Section 7.6), which stays the seller's until a paid, cleared order takes it:

1. **Morning:** suppliers deliver against purchase orders, which were raised only for paid orders. Units already on the hub's shelves are picked first.
2. **Midday:** two packers build each household's sealed bag from the manifest, **weigh it against the expected weight** (the bag check), seal it, and print the QR label (lane, house, bag number; no contents).
3. **Afternoon:** the truck is loaded in route order and leaves.
4. **GramPool owns nothing between batches.** Consigned stock belongs to its seller; unsold units go back to the seller by their return date. The only other leftovers come from short shipments or returns, and each one is a Recovery case.

### 7.3 The truck run

- **Route plan:** suppliers → kitting point → lanes in order, planned on distance and time windows (for example, avoiding school hours on narrow lanes).
- **At each lane:** a doorstep sweep or a captain drop (Section 4.5).
- **Driver app:** works offline, scans each bag's QR at handover, photographs seals at captain drops, and syncs when the network returns.

### 7.4 Working capital

Suppliers are paid when goods are loaded. Escrow is released to us as each household confirms its bag, from the same day up to 7 days later. We will ask suppliers for 7 days' credit. Without it, we need up to one drop's purchase cost per active route: ₹84,235 in the base case (Section 13.7). Sellers in the portal are paid 2 days after the households on a batch confirm (Section 7.6), and consigned stock is the seller's money, not ours, so both lower the working capital we need.

### 7.5 Licences and handling

Summarised here, detailed in Section 16: GST registration; food business registration or licence for trading, storing and transporting packed food (now including storage, for consigned stock); no repacking, so the weighing and packaging rules for packers don't apply to us; farm inputs only through licensed dealers; agrochemicals never with food.

### 7.6 The seller portal and consigned stock at the hub (v2)

Online sellers were in the problem statement but only had a parcel ride-along in v1. v2 gives every kind of seller its own sign-in and portal:

1. **Join with KYC.** Business name and address, GSTIN (or the reason none is needed), FSSAI licence or registration for any food, PAN (only the last four characters are kept) and a bank account checked with a ₹1 test transfer (simulated in the Twin), and the seller agreement. Ops reviews the account before anything can clear.
2. **List a product with a live open-book check.** The seller picks the product type, then an existing SKU or a new brand or pack (with MRP, maker, net quantity, origin and shelf life), and types a Tier-1 price delivered to the hub. Before anything is saved the portal shows, tier by tier, exactly what households would pay (the seller's price, freight, kitting, fee, reserve), the village shop's price, and **the most the seller can ask and still pass Never-Worse**. A price above it cannot be submitted. A listing of an existing SKU by an approved seller goes live at once (its village price is already verified); a new SKU waits until ops has checked its village price against price photos and receipts.
3. **Two ways to deliver.** *Made to order:* the purchase order arrives after the freeze and the seller delivers within its lead time. *Stock at the hub:* the seller announces a shipment, the hub checks it in (good, damaged, short), and the good units sit on the shelves **on consignment**. The clearing counts a seller's stock as extra capacity with no delivery time; units allocated to it are reserved at the freeze and picked when purchase orders are raised. GramPool buys a unit from the shelf only for a paid, cleared order (Law 2).
4. **Published consignment terms.** Storage fee 0.5% of the seller's price for each 15 days on the shelf, deducted from the payout; nothing is picked with less than 60 days of shelf life left; unsold stock goes back to the seller within 90 days. Damaged and short units are never paid.
5. **Payouts.** Held while households confirm their bags, then paid 2 days later, per purchase order, with the storage fee shown as its own line.
6. **The same scoring for everyone.** Approved sellers' live listings enter the clearing exactly like the sample super-stockist, mill and FPO; the best score wins the pack for the batch, and one price holds for every household.

The code keeps two rules here (Section 17.8): stock is conserved lot by lot (units in = on the shelf + reserved + picked + returned) and only allocated units of cleared batches are ever picked; and only approved sellers' live listings ever set a price.

---

## 8. Payments: bank-locked escrow

> **The trust rule: "Your money stays with your bank, not with anyone in the village."**
> No neighbour, no lane captain, no shopkeeper and no SHG leader ever holds anyone's cash.

### 8.1 Three ways to pay

| Way | For | Where the money waits | Limit | Status |
|---|---|---|---|---|
| **A. UPI Reserve Pay (a block)** | Smartphone UPI users, orders up to ₹10,000 | Blocked in the household's own bank account; GramPool debits it when the household confirms its bag | ₹10,000 per block, up to 90 days (OC-228 summary, one PSP's documentation) | Eligibility for our use case is an open risk |
| **B. Pay into escrow** | Keypad phones through UPI 123PAY (phone menu or missed call, no internet); any UPI app for larger orders | The escrow account of an RBI-authorised payment aggregator, recorded against the household's own order | UPI 123PAY: ₹10,000 per transaction (RBI, October 2024) | Needs a payment aggregator partner |
| **C. Assisted** | Households not yet on UPI | The household deposits cash into **its own bank account** at a bank mitra (business correspondent) or a Common Service Centre, then pays by A or B with help | As A or B | Nobody in the village holds the cash |

### 8.2 One escrow entry per household order

```mermaid
stateDiagram-v2
    [*] --> HELD: block approved or payment received, at the Tier-1 ceiling
    HELD --> HELD: freeze releases ceiling minus final price
    HELD --> RELEASED: household confirms its bag
    HELD --> PART_RELEASED: confirms its bag, reports a problem item
    PART_RELEASED --> RELEASED: replacement confirmed
    PART_RELEASED --> CLOSED: problem items refunded, approved
    HELD --> REFUNDED: batch expired or cancelled, or bag not collected in 7 days
    RELEASED --> CLOSED
    REFUNDED --> CLOSED
    CLOSED --> [*]
```

- **Invariant (tested on every build):** held = released + refunded + still held, to the paisa, for every household at every step.
- **Release rule (fixed code):** release = final price × units the household confirmed.
- **Refund rules:** automatic for an expired or cancelled batch and for an uncollected bag. Refunds for problem items go through the Recovery Agent and an approval (Section 10.6).
- **No agent and no person can move escrow money any other way.** Every movement is a ledger event linked to the rule or the approval that caused it.
- **Split sacks:** each partner's half sits in its own entry and is released under the rule in Section 4.6.

### 8.3 Orders above ₹10,000

A village business with a large order (a tea stall's ₹10,250 fortnight, say) pays through way B from any UPI app, where the ordinary UPI limits apply. **We never split a payment to get under a limit.** That could look like dodging the limit, and it isn't needed.

### 8.4 PIN safety

**GramPool never asks for, hears or stores a UPI PIN.** On a keypad phone the call is handed to the bank's own 123PAY flow, and the household enters its PIN on the keypad there. Every payment call says this aloud.

### 8.5 Who is the merchant?

**GramPool is the merchant of record**, because it buys the goods and sells them to households (Section 0). This settles a problem in our earlier design: one Reserve Pay block per customer per merchant works only if the merchant is known when the household pays, and it now always is (GramPool), whichever supplier wins. For way B, GramPool is the payment aggregator's merchant and the money sits in the aggregator's escrow until handover.

### 8.6 Constraints and open risks

| Constraint | Status | Our response |
|---|---|---|
| NPCI circular OC-228 (08 Oct 2025) renamed single-block-multiple-debit "UPI Reserve Pay" | Read through a third-party summary. Confirm against the circular. | — |
| Reserve Pay eligibility: initially verified online merchants with low-ticket, high-frequency transactions | OC-228 summary | Our orders may not qualify at first. Way B does not depend on it. |
| Reserve Pay bank coverage | The one PSP we checked supported only ICICI and Axis savings accounts and expected this to widen | Way B or C for other banks |
| Reserve Pay revocation | OC-228 expects revocation to be easy | The freeze is our rule, not a bank lock. A household that revokes after the freeze has its units re-offered to the waitlist; nobody else's price changes; repeat revokers lose join priority. *Needs a PSP and legal check.* |
| Debit timing | OC-228 says merchants should ensure instant debit before delivery **where applicable** | Target: debit at handover. Fallback: debit at freeze, with automatic refund for any bag not confirmed within 7 days. |
| Escrow settlement timing under RBI's payment aggregator rules | Rules cover marketplaces and escrow accounts; settlement on delivery confirmation not yet confirmed | Confirm with the aggregator and a lawyer before a real pilot |
| UPI 123PAY onboarding | Aadhaar OTP onboarding was mandated from January 2025 (reported) | The Gram Saathi helps first-time users at SHG meetings |

**For the demo:** a clearly disclosed **escrow simulator** implements ways A, B and C with the limits above, including a keypad-phone emulator that plays the 123PAY step with a dummy PIN. The hackathon rules allow simulated integrations if disclosed.

---

## 9. Demand intelligence and tipping points

### 9.1 What we forecast

Orders are prepaid and we own no stock (sellers' consigned stock at a hub stays theirs, Section 7.6), so we don't forecast stock. We forecast:

1. **P(route crosses its truck minimum within 15 days)**, and P(it reaches Tier 2 or 3). This drives corridor merges, nudges and tier planning.
2. **P(lane reaches the door-to-door threshold)**, so a lane knows what it is close to.
3. **Per-item demand on each route**, which sets what to open and how large a supplier's offer should be.
4. **A 30-day forward demand forecast** for suppliers (Supplier Briefer, Section 10.4), with low (P50) and high (P90) estimates.

### 9.2 Pipeline

| Stage | Input | Method | Output |
|---|---|---|---|
| 1. Day-0 starting estimate | HCES state-wise rural spend, household count, farm share, distance to town | Budget shares by expenditure level (Engel curves: the cereal share falls and household goods rise as spending rises) | Expected fortnightly basket per household type |
| 2. Joining and capture | Lane mix, field survey | Beta distributions for joining and capture rates | Expected route volume, with uncertainty |
| 3. Learning each cycle | Paid orders, standing orders, failed batches, voice requests | Gamma-Poisson (negative binomial) updates per item and route | Updated demand per item |
| 4. Rhythm | 15-day cycles, the crop calendar, paydays: harvest sales, milk co-operative payouts, MGNREGA wage payments, PM-KISAN instalment months | Calendar effects on the updated estimates | Which fortnights will fill fast |
| 5. Uncensoring | Near-miss batches, "press 5 if you wanted something we don't stock", unmet urgent requests | Count unmet requests as demand with a discount weight | Removes the "failed batch = no demand" bias |
| 6. Threshold probabilities | Stages 3–5 + tier minimums | P(paid route weight ≥ tier minimum by day 15) | Merges, nudges, supplier briefs |
| 7. Optional, after about 26 cycles | Mature history | A time-series foundation model as a baseline, plus reconciliation across levels | Only once there is enough history |

**Why not a big model on day 0:** at one batch every 15 days, a route produces about 26 data points a year. Stages 1–6 carry the project at first.

**On the source paper:** *Rags and Riches* (Almås and Kjelsrud) was estimated on NSS data from 1993-94 to 2011-12. We use it for **shape** (how budget shares change with spending, quality elasticities, the unit-value method), not as plug-in 2026 numbers.

### 9.3 The tipping-point engine

Nudges are expensive in trust: too many and people stop listening. The Tipping-Point Agent calls only at moments when one more household changes the outcome:

| Tipping point | Who gets called | Message (in their language) |
|---|---|---|
| A lane is at 8 or 9 of its usual 10 houses | Opted-in households in that lane who ordered last fortnight but not this one | "Nine houses on your lane have ordered. If you join, the lane gets door-to-door delivery." |
| The route is within 15% of a tier in the last 5 days of the pool (from day 11) | Opted-in households on lanes along the route, most likely to join first | "180 kg to go. If the truck goes, oil is ₹850 instead of ₹880." |
| A payday is due (harvest sale, milk co-op payout, MGNREGA wages, PM-KISAN month) | Households who usually order after that payday | "Your usual order is ready to confirm. Press 1." |
| The urgent radar is open | Households on the route who usually buy that item | "Others on your route need pesticide today. Do you need it too?" |

- **Closer reward:** the household whose paid order completes a lane's door-to-door threshold or the route's truck minimum gets ₹30, credited against its next order. That is ₹30 per lane per drop in drops 1–3 (Section 13.7).
- **Limits:** quiet hours, an opt-out for every household, a nudge budget per household per fortnight, and **no names** of other households without their consent.
- **Proof it works:** nudges are measured against a randomised control group (Section 10.9).

### 9.4 Evaluation

- **Brier score and a reliability plot** for the threshold probabilities (the key metric).
- **Pinball loss and P90 coverage** for the forward demand ranges.
- **WAPE and bias** against a naive moving average.
- In the prototype the history is **synthetic**, generated from our own starting estimates, so its scores only test the code, and we label them that way.

---

## 10. The AI layer: understanding and acting

**Principle: deterministic core, AI at the edges.** Money, prices, meters, tiers, dispatch locks and escrow are fixed code. AI does two kinds of job: **understanding** messy human input, and **acting** on follow-up work through agents that are not allowed to touch money or prices.

### 10.1 Understanding

| Job | What it does | Guardrail |
|---|---|---|
| **Voice-to-ledger parser** | Turns dialect speech and rural units into row edits (Section 5.3) | Closed catalogue, read-back, green flash with undo, keypad fallback |
| **Complaint classifier** | Turns "the oil tin is leaking" into a recovery case of the right type | A rule confirms the type (for example, a weight shortfall is always "short weight") |
| **Price-observation reader** | Reads a shelf-price photo or a spoken receipt into a benchmark observation | Every observation goes through the Benchmark Truth Engine's outlier test |

**Speech recognition options:** the Bhashini APIs, or AI4Bharat's IndicConformer (600M parameters, MIT licence, 22 languages, gated on Hugging Face and not offered by any hosted inference provider, so it must be self-hosted). AI4Bharat now recommends its newer Indic-Transcribe model. The research brief's "30M-parameter" description is wrong. Published error rates on code-mixed speech are not our measurements; we test on our own recordings.

### 10.2 Acting: autonomy levels

| Level | What an agent may do | Examples | Approval |
|---|---|---|---|
| **A0 Inform** | Read the ledger, send messages | Status calls, truck ETAs, tipping-point nudges | None |
| **A1 Act, reversible** | Book, chase, schedule, re-offer, hold | Chase a late supplier; book a return on the next truck; quarantine a damaged item; re-offer an uncollected bag to the waitlist at the same price; reschedule a lane's drop | None. Logged, and can be undone. |
| **A2 Act with approval** | Anything that moves money or penalises someone | Refund problem items; order a replacement; accept a supplier credit note; apply a supplier penalty; write off goods; switch an item to another supplier's offer | A named person, by phone or console. On timeout, the safe default applies. |
| **A3 Never** | — | Set or change a price; edit ledger history; ask for or store a PIN; skip an approval | Not in any agent's toolset |

### 10.3 How an agent runs

Each agent run has a **goal** ("get Route 7's bags handed over by Friday") and a **playbook**: a graph of steps. At each step the agent:

1. **Observes** the ledger and the latest events.
2. **Decides** the next step. Rules decide first; an LLM is used only to classify messy input and to word messages.
3. **Acts** through the tool gateway, which checks the action's level and sends A2 actions to the approval router.
4. **Verifies** that the action happened (an event appears on the ledger) before moving on.
5. **Checkpoints** the run, so it resumes exactly where it stopped after a crash or restart.

Every step has a timeout, retries with back-off, and an escalation path to a person.

```mermaid
flowchart LR
  E["Ledger event<br/>or timer"] --> G["Agent run<br/>goal + playbook"]
  G --> OB["Observe<br/>ledger state"]
  OB --> DE["Decide next step<br/>rules first, LLM to classify and word"]
  DE --> TG{"Tool gateway<br/>autonomy level?"}
  TG -- "A0 / A1" --> AC["Act<br/>message, book, chase, hold"]
  TG -- A2 --> AR["Approval router<br/>call the named approver"]
  AR -- approved --> AC
  AR -- "denied or timeout" --> SD["Safe default<br/>keep held or refund the household"]
  TG -- A3 --> BL["Blocked and logged"]
  AC --> VF["Verify<br/>event on ledger?"]
  VF -- yes --> CP["Checkpoint<br/>next step"]
  VF -- "no, after retries" --> ES["Escalate to a person"]
  CP --> OB
  AC -. AGENT_ACTION .-> L[("Hash-chained ledger")]
  SD -.-> L
  BL -.-> L
```

### 10.4 The six agents

| Agent | Goal | A multi-step example | Needs approval for |
|---|---|---|---|
| **Tipping-Point Agent** | Get routes and lanes over their thresholds fairly | Day 11: route at 1,320 of 1,500 kg → picks households on lanes 3 and 6 who ordered last time → calls them in their language with the exact numbers → day 13: still short, forecast says it will reach 70% → tells the households about the day-14 corridor merge | Nothing |
| **Fulfilment & Tracking Agent** | Get every paid bag handed over on time | Raises purchase orders at the freeze → a supplier hasn't confirmed in 6 hours → chases → the bag check finds 3 short tins → opens a recovery case → re-times the route → calls each lane with its ETA | Switching an item to another supplier |
| **Lane Captain Assistant** | Help the captain run each drop | Drop arrives → voice checklist: count the bags, check the seals, photograph them → reminds households to collect at 24, 48 and 72 hours → day 7: starts the uncollected-bag rule | Nothing |
| **Recovery Agent** | Recover short, damaged, wrong and uncollected goods | See Section 10.5 | Refunds, replacements, credit notes, write-offs |
| **Support Agent** | Answer households and take complaints | Household presses 0 and says "the dal has stones" → classified as a quality complaint → opens a recovery case with the bag-check record → tells the household what happens next → books a callback if they want a person | Nothing directly |
| **Supplier Briefer** | Make rural demand visible to suppliers | Before each batch: pulls the 30-day forecast → writes a forward demand letter with P50 / P90 for each item → asks the supplier to confirm its tier offer and the demand lock | Nothing |

### 10.5 Recovering rejected goods

**Triggers:** the bag check at the kitting point finds something short or damaged; a household presses 2 at handover; a household complains afterwards; a bag isn't collected within 7 days.

1. **Evidence.** The case collects the bag's weight at kitting, the seal photo, the handover record and the ledger history. The LLM proposes a category; a rule confirms it.
2. **Hold (A1).** The problem items are quarantined, and **that household's money for those items stays held**. Everything else it confirmed is released as normal.
3. **Options, worked out by rule:** a replacement on the next truck at the same price, a refund of those items, or, for good goods nobody collected, a refund by rule and a re-offer to the waitlist at the same price.
4. **Ask.**
   - The household chooses *replace* or *refund* with one keypress on a call. With no answer in 48 hours, the safe default is a refund.
   - A refund for supplier-fault goods, or any refund above a threshold (for example ₹1,000), needs the ops approver.
   - The supplier must accept the return and issue a credit note (recorded by the admin in the demo).
5. **Act (A1, after approval).** Book the return on the next truck, add the replacement to the next manifest, request the credit note, send the approved refund instruction to escrow.
6. **Verify.** Return picked up, credit note received, refund confirmed, replacement confirmed by the household. Anything that keeps failing escalates to a person.
7. **Close and learn.** Update the supplier's quality score and tell the household the outcome.

```mermaid
flowchart TB
  T["Short or damaged at the bag check,<br/>problem reported at handover,<br/>or bag not collected in 7 days"] --> EV["Collect evidence<br/>bag weight, seal photo, ledger"]
  EV --> CL["Classify<br/>LLM proposes, rule confirms"]
  CL --> Q["Quarantine the items (A1)"]
  Q --> H["Keep that household's money<br/>held for those items"]
  H --> OP{"Goods fine but<br/>not collected?"}
  OP -- yes --> RO["Refund by rule,<br/>re-offer the bag to the waitlist<br/>at the same price (A1)"]
  OP -- no --> ASK["Call the household:<br/>1 replace, 2 refund"]
  ASK -- replace --> RP["Add to the next truck,<br/>book the return (A1)"]
  ASK -- "refund, or no answer in 48h" --> AP["Ops approves the refund (A2)"]
  RP --> DN["Supplier accepts the return<br/>and issues a credit note"]
  AP --> DN
  DN --> VF["Verify: return picked up,<br/>credit note, refund or<br/>replacement confirmed"]
  RO --> VF
  VF --> CLOSE["Close the case,<br/>update the supplier's quality score"]
```

**Worked example (simulated):** the bag check finds 3 oil tins dented and leaking. The Recovery Agent quarantines them and keeps ₹2,550 (3 × ₹850) held across the three households. It calls them: two choose a replacement, which goes on the next truck with a return pickup for the damaged tins; one doesn't answer for 48 hours, so a refund of ₹850 is proposed, approved by the ops approver and paid from escrow. The supplier's twin issues a credit note for 3 tins, and its quality score drops.

### 10.6 Approvals that anyone can give

| Decision | Approver | How | If no answer |
|---|---|---|---|
| Replace or refund my own problem items | The household | Call: "press 1 to replace, 2 for your money back" | Refund (after 48 hours) |
| Refund of supplier-fault goods, or any refund above the threshold | Ops approver (a team member in the pilot) | Console, or a call with the case read out | Money stays held; escalate after 24 hours |
| Switch an item to another supplier's offer | Ops approver, with an SHG witness informed | Console | Refund that item to everyone |
| Write off quarantined goods | Ops approver | Console | Goods stay quarantined |
| Supplier penalty | Ops approver | Console | No penalty |
| Accept a return and credit note | The supplier | Seller portal (the admin in the demo) | Escalate to ops |

**Safe defaults never send money to a supplier.** Every request, answer and timeout is a ledger event.

### 10.7 Tracking

Every route batch has one append-only timeline:

`BATCH_OPENED → OFFER_POSTED → ESCROW_HELD → ORDER_FUNDED / WITHDRAWN → TIER_REACHED → CORRIDOR_MERGED → LAST_CALL → FROZEN → CLEARED → ESCROW_PARTLY_RELEASED → PO_RAISED → SUPPLIER_CONFIRMED → GOODS_RECEIVED → BAG_SEALED → TRUCK_LOADED → LANE_REACHED → DOOR_HANDOVER / CAPTAIN_DROP → BAG_CONFIRMED → ESCROW_RELEASED`

Recovery events join the same timeline: `PROBLEM_REPORTED → ITEMS_QUARANTINED → CASE_OPENED → APPROVAL_REQUESTED / GRANTED / DENIED / TIMED_OUT → RETURN_BOOKED → RETURN_PICKED_UP → CREDIT_NOTE_RECEIVED → REPLACEMENT_SCHEDULED / REOFFERED → ESCROW_REFUNDED → CASE_CLOSED`. So do benchmark observations, reserve movements and every `AGENT_ACTION`.

A household hears a five-step status by pressing 3: *Ordered → Truck confirmed → Bag packed → On the truck → In your hand*, or "There is a problem with your oil. We are replacing it."

After handover each household gets a **receipt** by SMS and voice: what it paid into escrow, the final price of each item, its saving against the local price, the tier reached, and the ledger position, hash and batch ID. It can be checked by scanning its QR code (Section 17.4).

### 10.8 Guardrails (non-negotiable)

1. **Permission tiers are enforced in code** by the tool gateway, not by prompts. No agent has a price tool, a ledger-edit tool or a direct escrow tool.
2. **Every agent action is logged** to the ledger as an `AGENT_ACTION` event.
3. **Numbers are injected, never generated.** The output validator rejects any message containing a number that is not in the ledger fields the agent was given.
4. **Free text is data, never instructions.** Supplier messages, household speech and complaint text cannot change an agent's behaviour.
5. **Privacy holds for agents too.** An agent talking to a household can read only that household's rows and the lane totals.
6. **Rate limits, quiet hours and an opt-out** for every household.
7. **Graceful degradation.** If the LLM is unavailable, rules and recorded messages keep every playbook running.

### 10.9 How we judge the agents

| Metric | Target |
|---|---|
| Messages whose numbers all match the ledger | 100%; a failure blocks the message |
| Escrow movements without a rule or an approval behind them | 0 |
| Recovery cases closed or escalated within their time limit | 100% |
| Median time from problem report to replacement or refund | Falling cycle over cycle |
| Nudge conversion against a randomised control group | Positive and measurable in the pilot |
| Complaint classification accuracy on a hand-labelled set | Reported with a confusion matrix |

**Honest scope:** agents earn their place in follow-up, tracking and recovery. We do not claim that an LLM improves pricing or clearing; those are deliberately rules.

---

## 11. Trust: rolling out in a village

The hardest part is not the app. It is getting a village that has been cheated before to try something new. This plan is built on field research; none of the studies is about group buying itself, so we treat them as strong guides to test, not guarantees.

### 11.1 What the research says, and what we do

| Finding | Study | What GramPool does |
|---|---|---|
| Take-up spread further when the first people told were more central in the village's social network, and even people who didn't join passed the news on | Banerjee, Chandrasekhar, Duflo & Jackson, *Science* 2013 (43 villages in South India) | Tell the right households first: the ones people already go to for advice, not just the sarpanch |
| Most farmers needed to hear about a technology from several people before adopting; without targeting, adoption stalled | Beaman, BenYishay, Magruder & Mobarak, *AER* 2021 (200 villages in Malawi) | Seed 3–5 households in every hamlet, so each household hears from several neighbours |
| Small performance rewards raised messengers' effort, and farmers learned more from messengers similar to them | BenYishay & Mobarak, *Review of Economic Studies* 2019 | Lane captains from every community and hamlet; a small closer reward, never paid from neighbours' money |
| Farmers acted more on tips recorded by fellow farmers than by scientists, even though they said they preferred scientists | Patel et al., ICTD 2012 (Gujarat) | The welcome message is a neighbour's voice clip from the last batch, not ours |
| Videos featuring local farmers may help trust; Digital Green says people and social dynamics are what make it work, and it runs through SHG meetings | J-PAL evaluation of Digital Green; Gandhi et al., 2007 | One-minute phone videos of the first handover, shown at SHG meetings and on shandy day |
| Customers didn't trust M-Pesa agents with their money, but trusted the company to keep it safe | Morawczynski & Miscione, 2008 (Kenya) | Nobody has to trust a captain or shopkeeper with money, only their own bank and the escrow |
| ITC's host farmer took a public oath; the programme built on existing social structures, kept farmers free to sell elsewhere, and rolled out step by step | ITC e-Choupal case studies (CEEW, WRI) | Captains and the Saathi pledge publicly at the gram sabha; households can always buy elsewhere; one cluster first |
| People often use technology through someone else ("intermediated use") | Sambasivan et al., CHI 2010 | Helper mode, designed in rather than fought |
| Text screens were unusable for first-time low-literacy users; text-free designs were strongly preferred; consistent help mattered | Medhi et al., 2007 and 2011 | Voice and pictures first; "0 for help" everywhere |
| Fear of fraud and mistakes keeps people off UPI (14% use in one six-village study; up to 64% citing fraud fear in another); male relatives often control women's PINs; hands-on training helped women adopt | MicroSave Consulting 2025; Accion; Yugantar study (reported) | A small first order; never asking for a PIN; hands-on 123PAY sessions for women at SHG meetings |

### 11.2 Rollout plan for one cluster

| When | Step |
|---|---|
| Week 0 | **Enter through existing institutions.** Present at the gram sabha and the SHG federation meeting. Captains and the Saathi take a public pledge. The panchayat agrees to a weekly price board. |
| Week 1 | **Map who people listen to.** The field survey adds two questions: "Who do you ask before buying something new?" and "Who would you borrow from?" Choose 3–5 central households in every hamlet, across every community. Form lanes, name the first captains, start benchmark price logging. |
| Week 2 | **A small trial batch** (oil and atta). Paid into escrow, refunds guaranteed, delivered on shandy day, with the first bags opened and weighed in public. Each house gets a welcome item. |
| Weeks 3–4 | **Neighbours' voices.** Record the first buyers' own words; they become the phone welcome message and are played at SHG meetings. **Hands-on 123PAY sessions** for women at SHG meetings, with the Saathi beside them. |
| Month 2 | More items, helper mode, split sacks for farm households, closer rewards. Agents call under-served lanes first. |
| Month 3 | Review the funnel by hamlet, fix where people drop off, rotate captains. |

### 11.3 Network seeding and "who told you?" (in the app)

- **Seeding module.** The two survey questions build a village network. The module picks seed households with high network centrality in each hamlet (the measure used by Banerjee et al.), several per hamlet (because Beaman et al. found people need several sources). In the Village Twin it runs on a synthetic network, so the demo can show the difference between seeding the sarpanch alone and seeding central households across hamlets.
- **"Who told you?"** On a household's first call: "Who told you about GramPool? Press 1 for a neighbour, 2 for a lane captain, 3 for the SHG, 4 for the panchayat." This shows whether seeding is working.
- **The funnel:** heard → called → ordered → paid → confirmed a bag → ordered again, by hamlet and for women-headed households.

### 11.4 Trust phase and habit phase

| Phase | What we spend | Why |
|---|---|---|
| **Drops 1–3 (trust)** | A welcome item in each house's first bag (₹120 per house, for example 1 kg toor dal or 1 L oil) and a ₹30 closer reward per lane per drop | A visible, physical "it works" in the first bag. ₹129 per house in all, paid back after about 3 drops in the base case (Section 13.7). |
| **Drop 4 onwards (habit)** | 20% of the platform's contribution goes into loyalty items for households that keep ordering | Rewards staying, not just joining |

### 11.5 Dignity and non-discrimination by design

1. **Neighbours never see each other's orders** (Section 5.2), and bag labels never show contents.
2. **We collect no caste or community data.** Nothing in the system can act on it.
3. **Lanes are merged by economics, never by who lives there.** A lane that keeps failing to fill is called first, not dropped.
4. **Every community has captains**, and captains rotate.
5. **No village-wide drop point** in anyone's part of the village: the truck comes to each lane.
6. **A fairness dashboard by hamlet** (joining, paying, dropping off, women-headed households), shown only in aggregate to ops and SHG witnesses, with cells under 10 households hidden.

---

## 12. Actors and incentives

| Actor | Fear | What GramPool gives | Condition for yes |
|---|---|---|---|
| **Households** | Paying more, paying for goods that never come, apps they can't use, neighbours judging them | Never-Worse prices, money in escrow until the bag is in hand, ordering by voice or missed call, a private row | Saving plus the trip avoided beats their travel threshold (field question 6) |
| **Small farmers** | Input prices, fake inputs, a lost day in town, sacks too big to afford | Inputs from licensed dealers on the same truck, split sacks, season orders placed early | Saving on high-ticket seasonal baskets |
| **Village businesses** (tea stalls, bakeries, tailors) | Cost swings, stock-outs | Standing fortnightly orders and the biggest savings: ₹825 a month in the base case | Reliable fortnightly delivery |
| **Local shopkeepers (kirana)** | Losing their cash sales | **Optional membership:** restock at route prices as the lane's micro-business. Urgent needs, perishables and credit stay with him. He can be a lane captain in his own lane. We show "local price", never "the kirana's price". | Measured in the field (question 4): how much of his trade the batch takes, and whether member pricing makes up for it |
| **Super-stockists and distributors** | Bad debt, small drops, invisible demand | Prepaid orders, no credit risk, a 30-day forward demand letter, a demand lock | Tier prices that are still worth it to them |
| **Mills and FPOs** | Reaching village buyers directly | Direct prepaid orders, paid on loading | Food licences and packing standards they already hold |
| **Brands** | No rural reach or data | Partner Deal rows, a Seasonal Partner Card, the anonymised Village Demand Ledger | Their offer passes the Never-Worse gate |
| **SHGs and panchayats** | Being bypassed, or captured by a few | SHG: witnesses (weekly ledger chain head, reserve balance), onboarding, payment sessions for women, the help line. Panchayat: gram sabha launch and the weekly price board. | They never hold cash |
| **Online sellers trying to reach rural PIN codes** | Cash-on-delivery failures, surcharges, areas couriers don't serve | **The seller portal (v2, Section 7.6):** list their own packs with a live open-book check, deliver to order or keep stock at the hub on consignment, get paid 2 days after households confirm. Still available: a **parcel ride-along** for a prepaid parcel to a lane household, handed over with the same confirmation | KYC passed, a price below the village shop, and a per-parcel fee for ride-alongs (not yet priced) |
| **Women's SHGs and small producers as sellers** | No route to buyers beyond the weekly market | The same seller portal; an SHG federation's cotton pads are the Twin's example of a new seller waiting for review | Their product passes the gates and the village price check |
| **Lane captains** | Blame for missing bags, unpaid work | Seal photos and each household's own confirmation; a storage credit; rotation | They never touch money |

---

## 13. Unit economics (per truck run, realistic baskets)

All tables in this section are generated by `tools/verify_numbers.py`. Change an input there and the script prints the new tables.

### 13.1 Inputs

| Input | Value | Kind |
|---|---|---|
| Monthly aggregable basket, non-farm household | ₹3,500 | Research brief, Table 4 |
| Monthly aggregable basket, farm household | ₹6,000 (₹3,500 + ₹2,500 of seeds, fertiliser, feed) | Research brief, Table 4 |
| Lane mix | 7 households, 2 farm households, 1 micro-business | Assumption (real lanes vary) |
| Share of the basket bought through GramPool | 20% / 35% / 100% | Assumption: conservative / base / optimistic |
| Micro-business fortnightly basket | ₹4,000 / ₹6,000 / ₹10,250 | Assumption (the team's own tea-stall estimate is the optimistic one) |
| Goods per kg at local prices | ₹60 | Assumption |
| Gap between local price and our purchase price | 15% blended (9.5% oil to 22% soap and detergent) | Assumption, from the brief's margin ranges |
| Truck run | ₹3,500 / ₹5,500 / ₹7,500 for Tier 1 / 2 / 3 (vehicle, driver, fuel, supplier pickups) | Assumption |
| Extra supplier discount at Tier 2 / Tier 3 | 1.5 / 3 points of the local price | Assumption |
| Kitting | ₹15 per sealed bag (packing, bag, seal, label) | Assumption |
| Last mile | ₹150 per lane door to door, or ₹5 per bag for the captain | Assumption |
| Platform fee / Debt-Relief Reserve | 2.75% / 0.75% of purchase cost | Our published rates |
| Brand partner income / demand-lock fee | 1% of sales / ₹250 per route-drop | Assumption |
| Calls and SMS | ₹4 per house per drop | Assumption |
| Fixed platform cost | ₹1.5 lakh a month | Placeholder |

### 13.2 One lane, one route

<!-- table: lanes -->
| | Conservative | Base | Optimistic |
|---|---|---|---|
| Households buying through GramPool (share of their aggregable basket) | 20% | 35% | 100% |
| 7 households, 15 days | ₹2,450 | ₹4,288 | ₹12,250 |
| 2 farm households, 15 days | ₹1,200 | ₹2,100 | ₹6,000 |
| 1 micro-business, 15 days | ₹4,000 | ₹6,000 | ₹10,250 |
| **One lane, 15 days (at local prices)** | **₹7,650** | **₹12,388** | **₹28,500** |
| Lane weight | 128 kg | 206 kg | 475 kg |
| **Lanes needed to fill the 1,500 kg truck minimum** | **12** | **8** | **4** |
| Houses on the route | 120 | 80 | 40 |
| Route weight | 1,530 kg | 1,652 kg | 1,900 kg |
| Last mile | Lane captain drop | Lane captain drop | Door to door |

**Why the lane is not ₹50,000.** An earlier draft assumed a 10-house lane spends ₹50,000 and 1,250 kg every 15 days. That is ₹10,000 a month per house, 56% of a rural household's *entire* spending of ₹17,725 (milk, vegetables, fuel, medicine and school included), and 250 kg per house a month when a household eats about 40 kg of cereals. Realistic lanes are ₹7,650–₹28,500 a fortnight, so a lane fills a share of a truck, and the route fills the truck.

### 13.3 Where every rupee goes

<!-- table: stack -->
| Per route, per 15-day drop (Tier 1) | Conservative | Base | Optimistic |
|---|---|---|---|
| Route order value at local prices | ₹91,800 | ₹99,100 | ₹1,14,000 |
| Our purchase cost (85% of local price, blended) | ₹78,030 | ₹84,235 | ₹96,900 |
| Truck run | ₹3,500 (₹2.29/kg) | ₹3,500 (₹2.12/kg) | ₹3,500 (₹1.84/kg) |
| Kitting and last mile | ₹2,400 (3.1%) | ₹1,600 (1.9%) | ₹1,200 (1.2%) |
| Platform fee, 2.75% | ₹2,146 | ₹2,316 | ₹2,665 |
| Debt-Relief Reserve, 0.75% | ₹585 | ₹632 | ₹727 |
| **Households pay** | **₹86,661** | **₹92,283** | **₹1,04,992** |
| **Saving against local prices** | **₹5,139 (5.6%)** | **₹6,817 (6.9%)** | **₹9,008 (7.9%)** |
| Saving per household per month | ₹39 | ₹84 | ₹277 |
| Saving per farm household per month | ₹67 | ₹144 | ₹474 |
| Saving per micro-business per month | ₹448 | ₹825 | ₹1,620 |

In the base case the truck costs ₹2.12 per kg and kitting plus last mile 1.9% of purchase cost. Per-household figures apply the route's average saving rate to each kind of basket.

### 13.4 Tiers

<!-- table: tiers -->
| Tier | Route minimum (paid) | Base-case lanes | Route weight | Truck run | Freight per kg | Extra supplier discount | Saving |
|---|---|---|---|---|---|---|---|
| Tier 1 | 1,500 kg | 8 (80 houses) | 1,652 kg | ₹3,500 | ₹2.12 | 0.0 points | **6.9%** |
| Tier 2 | 3,000 kg | 15 (150 houses) | 3,097 kg | ₹5,500 | ₹1.78 | 1.5 points | **9.0%** |
| Tier 3 | 5,000 kg | 25 (250 houses) | 5,161 kg | ₹7,500 | ₹1.45 | 3.0 points | **11.1%** |

Tiers 2 and 3 come from corridor merges and from routes growing over time.

### 13.5 Item by item

Base-case route at Tier 1. Local prices are illustrative and will be replaced by verified benchmarks.

<!-- table: items -->
| Item (illustrative local price) | Local price | Assumed gap | Tier-1 ceiling (blocked) | Final price | Saving | Offered at Tier 1? |
|---|---|---|---|---|---|---|
| Edible oil, 5 L tin | ₹880 | 9.5% | ₹867 | ₹850 | ₹30 (3.4%) | Yes |
| Atta, 10 kg | ₹450 | 14.0% | ₹439 | ₹429 | ₹21 (4.7%) | Yes |
| Rice (non-PDS), 10 kg | ₹550 | 14.0% | ₹532 | ₹520 | ₹30 (5.5%) | Yes |
| Toor dal, 1 kg | ₹140 | 14.0% | ₹132 | ₹129 | ₹11 (7.9%) | Yes |
| Sugar, 5 kg | ₹230 | 10.0% | ₹234 (above the local price) | — | — | No: offered from Tier 3 |
| Tea, 250 g | ₹130 | 15.0% | ₹119 | ₹117 | ₹13 (10.0%) | Yes |
| Biscuits, carton of 60 small packs | ₹300 | 15.0% | ₹281 | ₹275 | ₹25 (8.3%) | Yes |
| Detergent powder, 1 kg | ₹110 | 22.0% | ₹95 | ₹93 | ₹17 (15.5%) | Yes |
| Bath soap, 4-pack | ₹160 | 22.0% | ₹135 | ₹133 | ₹27 (16.9%) | Yes |
| Cattle feed, 50 kg sack | ₹1,400 | 18.0% | ₹1,351 | ₹1,316 | ₹84 (6.0%) | Yes |

**Reading the table:** heavy, thin-margin goods (sugar, salt, atta) save little or nothing once the truck is paid for, and the Never-Worse gate keeps them out until a tier where they genuinely save. Oil brings volume, not savings. The real savings are on household products, packaged foods and farm inputs.

### 13.6 One lane's bill

Each household sees only its own row; this is what the system computes for the whole lane. Freight and handling use the base-case route above.

<!-- table: bill -->
| House | Type | 15-day order | At local prices | Blocked in escrow (Tier-1 ceiling) | Final price | Released at freeze | Saving |
|---|---|---|---|---|---|---|---|
| H-01 | Household | 1 oil, 1 atta, 1 dal | ₹1,470 | ₹1,438 | ₹1,408 | ₹30 | ₹62 (4.2%) |
| H-02 | Household | 1 atta, 1 detergent | ₹560 | ₹534 | ₹522 | ₹12 | ₹38 (6.8%) |
| H-03 | Household | 1 oil, 1 tea | ₹1,010 | ₹986 | ₹967 | ₹19 | ₹43 (4.3%) |
| H-04 | Household | 1 rice, 2 dal | ₹830 | ₹796 | ₹778 | ₹18 | ₹52 (6.3%) |
| H-05 | Household | 1 atta, 1 soap | ₹610 | ₹574 | ₹562 | ₹12 | ₹48 (7.9%) |
| H-06 | Household | 1 tea, 1 detergent, 1 soap | ₹400 | ₹349 | ₹343 | ₹6 | ₹57 (14.2%) |
| H-07 | Household | 1 oil | ₹880 | ₹867 | ₹850 | ₹17 | ₹30 (3.4%) |
| H-08 | Farm household | ½ feed sack (split with H-09), 1 atta | ₹1,150 | ₹1,114.50 | ₹1,087 | ₹27.50 | ₹63 (5.5%) |
| H-09 | Farm household | ½ feed sack (split with H-08), 1 rice, 1 dal | ₹1,390 | ₹1,339.50 | ₹1,307 | ₹32.50 | ₹83 (6.0%) |
| H-10 | Tea stall | 8 tea, 4 biscuit cartons, 2 oil, 1 detergent | ₹4,110 | ₹3,905 | ₹3,829 | ₹76 | ₹281 (6.8%) |
| **Lane** | | | **₹12,410** | **₹11,903** | **₹11,653** | **₹250** | **₹757 (6.1%)** |

- Unit prices are whole rupees and identical for every household in the batch (rule R2), so each bill is unit price × quantity. Half a feed sack can therefore end in 50 paise; escrow settles to the paisa.
- The lane weighs 156.5 kg and pays ₹11,653, which is ₹3,347 short of the ₹15,000 door-to-door threshold. So this fortnight its bags go to the lane captain, and the lane doorstep meter says so.
- Half a cattle-feed sack costs each farm household ₹658.
- Each house's money was blocked at its ceiling and the difference was released at the freeze. Each house's final price is released to GramPool only when that house confirms its bag.

### 13.7 Platform economics

<!-- table: platform -->
| Per route, per drop | Conservative | Base | Optimistic |
|---|---|---|---|
| Platform fee | ₹2,146 | ₹2,316 | ₹2,665 |
| Brand partner income (1% of sales) | ₹867 | ₹923 | ₹1,050 |
| Supplier demand-lock fee | ₹250 | ₹250 | ₹250 |
| Calls and SMS (₹4 per house) | −₹480 | −₹320 | −₹160 |
| **Contribution per drop** | **₹2,783** | **₹3,169** | **₹3,805** |
| Trust investment over drops 1–3 (welcome item ₹120 per house, closer reward ₹30 per lane per drop) | ₹15,480 (₹129 per house) | ₹10,320 (₹129 per house) | ₹5,160 (₹129 per house) |
| Trust investment paid back after | 5.6 drops | 3.3 drops | 1.4 drops |
| From drop 4: net per drop after 20% loyalty reinvestment | ₹2,226 | ₹2,535 | ₹3,044 |
| Net per route per month (2 drops) | ₹4,452 | ₹5,070 | ₹6,088 |
| **Routes to cover ₹1.5 lakh a month of fixed cost** | **34** | **30** | **25** |
| Houses at break-even | 4,080 | 2,400 | 1,000 |
| Debt-Relief Reserve built per route per month | ₹1,170 | ₹1,264 | ₹1,454 |
| Working capital per route if suppliers give no credit | ₹78,030 | ₹84,235 | ₹96,900 |

### 13.8 What the numbers tell us

1. **The saving is real but modest:** 5.6–7.9% at Tier 1 and about 11% at Tier 3 in the base case, versus 18–22% in an earlier draft. For an ordinary household that is ₹39–₹277 a month. The pitch must add **no trip to town**, **no risk of paying for goods that never arrive**, and checked goods.
2. **Savings concentrate where margins are fat:** household products, packaged foods and farm inputs. Village businesses and farm households gain the most, which is why every lane should include them.
3. **A lane is a share of a truck, not a truck.** The base case needs 8 lanes; the conservative case 12. The route and the corridor merge are what make dispatch possible.
4. **Door-to-door is earned, not free.** In the base case, lanes get a captain drop; bigger lanes (with farms and businesses ordering fully) earn the doorstep milk-run.
5. **The business needs scale:** about 30 routes (2,400 houses) to cover ₹1.5 lakh a month of fixed cost in the base case, and 34 routes in the conservative case. The welcome investment of ₹129 per house is paid back within about 3 drops in the base case.
6. **The biggest unknowns** are the price gap and the truck cost. One real supplier quote and one real truck hire rate are the most valuable evidence we can collect before the finale.

---

## 14. Revenue and reinvestment

### 14.1 Revenue lines

| Line | Who pays | Size | Status |
|---|---|---|---|
| **Open-book platform fee** | Built into each item's price, shown to every household | 2.75% of purchase cost, published and capped | Core |
| **Brand partner income** | Collaborating brands, for Partner Deal rows and the Seasonal Partner Card | Assumed 1% of sales | Hypothesis. No third-party ads, ever. |
| **Supplier demand-lock fee** | Suppliers, for the 30-day forward demand forecast and the reserved volume | Assumed ₹250 per route-drop | Hypothesis |
| **Village Demand Ledger** | Brands and distributors | Aggregated, anonymised demand and price data, released only for cells of at least 10 households | Hypothesis; needs a paying pilot customer |
| **Online-seller parcel fee** | Online sellers, per parcel that rides along | Not yet priced | Later |
| **Not in the pilot: credit referral fees** | — | — | Removed: earning from lenders while running a debt-relief reserve would be a conflict of interest, and arranging loans brings in RBI's digital lending rules |

### 14.2 Two-phase reinvestment

- **Drops 1–3 (trust):** a ₹120 welcome item in each house's first bag, and a ₹30 closer reward per lane per drop. ₹129 per house in all.
- **Drop 4 onwards (habit):** 20% of the platform's contribution goes into loyalty items for households that keep ordering.
- Both appear in the unit-economics drawer of the ops console as "Drop 1 (trust mode)" and "Drop 4+ (habit mode)".

### 14.3 Debt-Relief Reserve

- **0.75% of purchase cost on every order** goes into a separate reserve: ₹1,264 per route per month in the base case.
- The balance and every movement are on the public ledger, and SHG witnesses check it.
- **Phase 2 use:** with a regulated bank or NBFC partner, the reserve pays down the interest on small emergency credit for member households, so they can stop borrowing from high-interest lenders. The partner makes every credit decision.
- **We never lend, never take referral fees, and never decide who gets credit.** In the prototype the reserve builds up in the ledger and the lending partner is simulated.

---

## 15. Market, go-to-market and jobs

### 15.1 Who we serve first

Context from the research brief (not independently verified): 640,867 villages in the 2011 Census, 90.9 lakh SHGs, and 7.71 crore unincorporated non-farm establishments, 86.5% run solely by working owners. We don't turn this into a headline market size. The unit we count is the **route**: about 80 houses in the base case.

| Segment | Why it matters | Evidence needed |
|---|---|---|
| Village businesses | Repeat bulk buyers with the biggest savings (₹825 a month in the base case) | Field question 1: include tea stalls, bakeries and tailors in the sample |
| Small farmers | High-ticket seasonal baskets with 10–20% input margins | Field questions 1 and 2 |
| Households | The widest base, but small savings each | Field questions 1 and 6 |

### 15.2 Phases

| Phase | Scope | Exit test |
|---|---|---|
| 1. Pilot | One cluster of 3–4 villages, 1–2 routes, 40–60 packed SKUs chosen with the field survey, 2–3 suppliers plus sellers onboarded through the portal, a payment aggregator partner, a cloud-telephony number and an SMS gateway for sign-in codes | A route clears a real paid batch and every household confirms its own bag |
| 2. Densify | 5–10 routes in one block, sharing one kitting point and one corridor | Truck cost per kg and support cost per route fall; Tier 2 reached |
| 3. Widen | Farm-input seasons, business baskets, mandi-direct through a licensed partner, online parcels | A paying brand or distributor; Tier 3 on busy corridors |
| 4. Expand | Block to district; village ownership (an SHG federation or FPO taking a stake) | Repeatable playbook |

### 15.3 Jobs and livelihoods (per kitting point and route)

| Role | Count | Income |
|---|---|---|
| Packers at the kitting point | 2 per kitting point, shared by its routes | Wages, inside the ₹15 per bag kitting cost |
| Driver and helper | 1 + 1 per truck run | Inside the truck-run cost |
| Lane captains | 1 per lane, rotating | ₹5 storage credit per bag held |
| Gram Saathi (part-time, usually an SHG member) | 1 per cluster | Stipend from the platform's fixed costs |
| SHG witnesses | A few | Unpaid in the pilot; their role is trust, not income |

We don't claim a large workforce: the model supports local part-time roles.

---

## 16. Compliance and data protection

None of these has been checked with a professional. Each needs a chartered accountant, a lawyer or the payment partner before a real pilot.

| Area | Our position and open questions |
|---|---|
| **Payments** | GramPool is the merchant of record. Way A: Reserve Pay eligibility for our use case. Way B: escrow with an RBI-authorised payment aggregator, and settlement timing on delivery confirmation. We never hold buyers' money in our own account before handover. |
| **GST** | We invoice households as the seller. GST registration and correct rates per item. Each SKU carries its HSN code and a rate; after the September 2025 rate changes most packed staples and personal-care goods in the catalogue are at 5% and detergents at 18%, but the prototype's rates are samples to be confirmed per HSN code by a chartered accountant. Sellers give their GSTIN (or the reason they need none). |
| **Food safety** | Food business registration or licence for trading, storing (the hub, including consigned stock) and transporting packed food. Every food seller gives its FSSAI licence or registration number at sign-up. |
| **Weights and packaging** | We never repack. Every pack keeps its maker's label; the sealed bag is only a delivery bag. Sacks are never opened or divided. |
| **Farm inputs** | Seeds, pesticides and fertilisers are sold only by licensed dealers, who are the seller of record. Agrochemicals never share a bag or compartment with food. |
| **Price-controlled goods** | Excluded (gate G5) |
| **Veterinary products** | Only through licensed sellers |
| **E-commerce consumer rules** | As an online seller: clear prices, seller details, returns and a grievance officer |
| **Legal Metrology declarations online** | Rule 6(10) of the Legal Metrology (Packaged Commodities) Rules, 2011 asks an e-commerce entity to show the label's mandatory declarations except the month of packing. Every product page shows them: common name, brand, net quantity, MRP (incl. of all taxes), unit sale price, maker or packer, country of origin, consumer care, best before, veg or non-veg. Rule 6(10A), notified in February 2026, asks for searchable and sortable country-of-origin filters for imported products; every SKU stores its country of origin and the shop filters by it. Sellers vouch for their declarations in the seller agreement. |
| **Seller KYC** | GSTIN or exemption reason, FSSAI for food, PAN (only the last four characters kept), a verified bank account, the seller agreement; ops review before anything can clear. Open question: what a marketplace must check of a seller under the e-commerce rules if GramPool also lists third parties. |
| **Accounts** | Phone number and one-time code; codes and session tokens stored as hashes; no passwords or PINs. Open question: SIM-swap risk, handled for money by the bank's own UPI authentication, never by our sign-in. |
| **Telecom** | Commercial SMS and calls need registration of senders and message templates under TRAI's rules, plus respect for do-not-disturb choices. Opt-in and quiet hours are built in. |
| **UPI PIN** | Never asked for, heard or stored. Authentication happens in the bank's or PSP's own flow. |
| **Lending (Phase 2 reserve)** | We don't lend or take referral fees. A regulated partner makes credit decisions, under RBI's digital lending rules. |
| **Data protection (DPDP Act 2023)** | Explicit consent at the first call or at sign-up for voice and purchase data (and a separate choice for calls about the meter); an account keeps only name, phone number, lane, language and consent; a person can ask for deletion at any time; transcripts kept rather than audio where possible; audio deleted after confirmation; pseudonymous IDs on the public ledger; the Village Demand Ledger only in aggregates of at least 10 households |
| **Consumer grievance** | A visible complaint path with a human decision (Section 10) |

---

## 17. System architecture (v3 website, as built)

### 17.1 Overview

One FastAPI service serves the API, the live event stream and the built screens, so the whole site deploys as a
single web service with one PostgreSQL database. A background worker inside the same service (one worker at a time,
held by a database lease) sends messages, runs the agents and moves estimated truck positions.

```mermaid
flowchart LR
  subgraph Phones and laptops
    B["Buyer"] --- HL["Helper"] --- SL["Seller"] --- HB["Hub supervisor"] --- AD["Admin"]
  end
  B & HL & SL & HB & AD -- "HTTPS JSON + live events (SSE)" --> API["FastAPI\nrole checks on every request"]
  API --> CORE["Groups · runs · open-book pricing\nescrow · hash-chained record"]
  API --> DB[("PostgreSQL\n(SQLite on a laptop)")]
  W["Worker\nmessages · agents · truck positions"] --> DB
  API -. optional .-> G["Google Maps / OpenStreetMap"]
  API -. optional .-> SV["Sarvam AI\nspeech in kn / hi / en"]
  W -. optional .-> TW["Twilio\nSMS + missed calls"]
  API -. optional .-> GM["Gemini\nreads problem reports"]
```

Every outside service is optional: without keys, maps fall back to OpenStreetMap (or a plan view offline), place
names to coordinates, voice to the browser's own engine in the same language, and SMS to the admin's message log.

### 17.2 Backend modules

| Module | What it does |
|---|---|
| `api/` | Routes by audience: `common` (sign-in, profile, places, voice, live stream, batch check, payment links), `shop` (households, cart, pay, orders, tracking, problems), `seller`, `hub`, `admin`. Every route checks the role and that the record belongs to the caller. |
| `services/groups.py` | Dynamic grouping (Section 17.6): allocation in the order houses paid, ready at the threshold, merges, stable labels, live "house moved" events |
| `services/runs.py` | The truck: plan, confirm (freeze prices, refunds, purchase orders, delivery codes), goods in, pack and seal with a weight check, load, start, position (GPS or estimated along the route), deliver by code, not delivered |
| `services/orders.py`, `escrow.py` | Carts, payment into escrow, withdrawal, confirmation, problem reports, the wait-or-refund choice. Escrow keeps held = released + refunded + still held for every order |
| `pricing/openbook.py`, `catalog/` | The open-book formula and the Never-Worse ceiling; 130 SKUs in 76 product types and 12 aisles (fruits and vegetables first); safe search and the voice parser for Kannada, Hindi and English |
| `services/sellers.py` | Seller sign-up checks (GSTIN or a reason, FSSAI, PAN and bank kept as last four digits), listings with the live price check, purchase orders, hub stock on consignment, payouts |
| `services/agents.py` | Four agents with autonomy levels A0 to A3: grouping nudges, the day-15 wait-or-refund question, purchase-order follow-up (cancelling needs approval), and recovery of reported problems (refunds above ₹1,000 or for a seller's fault need an admin's approval) |
| `services/notify.py` | The message outbox: SMS and phone calls (spoken, or missed) through Twilio, or the server log; templates in three languages; sample houses are never messaged |
| `services/geo.py` | Places: reverse geocoding (Google, else OpenStreetMap), search within India, the nearest hub within its radius |
| `services/sarvam.py` | Speech-to-text and text-to-speech in Kannada, Hindi and English |
| `ledger/chain.py` | The hash-chained record of every money and stock event, with a verify check |
| `worker.py` | One worker per database (lease): sends messages, runs the agents, pays queued sample houses, publishes estimated truck positions |

### 17.3 The five interfaces

| Interface | Opens on | What it has |
|---|---|---|
| **Buyer** (phone first) | Home: its place, current order and truck | Shop with aisles and search (voice too), cart, test payment into escrow, orders with the truck on a map, the arrival time and the 4-digit code, confirm the bag or report a problem, account (place, SMS and missed-call choices, delete) |
| **Helper** (phone first) | People I help | Add a person with their own phone, language, notification choice and delivery address (stand at their house and use the phone's location, or search); shop, pay or send a payment link, follow each person's orders |
| **Seller** | Overview: review status, checklist, demand | Products with the live Never-Worse check, purchase orders to confirm, stock at a hub, payouts, business details |
| **Hub supervisor** | Today: the next truck, trucks in progress, groups | Confirm a truck; for each truck four steps: goods in, pack and seal (weight, seal number, printed QR labels), load (last stop first), deliver (share the phone's GPS, directions, call, the house's code, not delivered); stock; area map |
| **Admin** | Overview | Live map with every house coloured by its group, group circles, trucks and routes, and a live grouping feed; trucks (each opens the hub desk); orders; money (escrow audit, payouts, the tamper-proof record); approvals and household problems; seller reviews; people and staff; hubs and trucks; SMS and calls; agents; settings (grouping and truck rules, connections, demo tools) |

The front page is only the sign-in: a small truck drives across while it loads, then language, role, phone number
and code. Every screen and message is in Kannada, Hindi or English.

### 17.4 The record, receipts and the batch checker

Every payment, release, refund, price freeze, purchase order, receipt of goods, seal and handover is appended to a
hash-chained record; the admin's Money page verifies the chain. A household sees its own receipt; anyone signed in
can open the batch checker for a truck, which lists every allocation under fresh anonymous batch IDs with one price
per item, so nobody can be charged differently and nobody's order is exposed.

### 17.5 Data model (main tables)

`users`, `otp_codes`, `auth_sessions`, `invites` · `hubs`, `trucks` · `households` (owner, kind self or helped,
place, landmark, house, PIN code, hub, notification choice) · `product_types`, `skus`, `sellers`, `listings` ·
`orders`, `order_lines`, `escrow_entries`, `escrow_moves` · `runs`, `purchase_orders`, `bags`, `shipments`,
`stock_lots`, `payouts` · `cases`, `approvals`, `agent_runs`, `agent_steps` · `notifications` · `ledger_events` ·
`settings`, `geo_cache`, `counters`, `leases`.

### 17.6 Dynamic grouping, step by step

1. When an order is paid, withdrawn or put on a truck, the hub's waiting houses are taken **in the order they paid**.
2. Each house joins the nearest group still filling whose centre is within the group radius (1 km by default) and that stays within the radius with it; otherwise it starts a new group.
3. A group whose paid orders, at today's price, reach the threshold (₹15,000) is **ready** and takes no more houses. Groups still filling merge with a near group that is also filling when the result stays within the radius.
4. Labels (G1, G2…) stay with the same houses from one regrouping to the next, and every change is sent live to the admin's map as "house joined G3" or "G3 is ready for a truck".
5. The truck plan takes ready groups nearest the hub first while the truck has room, adds filling groups right next to them, and goes when the paid weight reaches the truck minimum (1,500 kg).

All five numbers (radius, threshold, most houses in a group, truck minimum, days before the wait-or-refund question) are admin settings.

### 17.7 Sample data and demo tools

The sample catalogue and two sample sellers (marked *sample*) let the shop work on day one. With
`GRAMPOOL_DEMO_TOOLS=1` the admin can add sample houses around a hub, paying one by one so grouping can be watched
live, fast-forward a truck, and remove all sample data. Sample houses never get SMS or calls. Production switches
the tools off.

### 17.8 Checked on every build

- **21 server tests** on SQLite and on PostgreSQL: sign-in rules and rate limits, roles and ownership, the full journey (shop, pay, group, truck, goods in, pack, deliver with a code, a problem, recovery, payouts), grouping (fills to the threshold, no fixed size, far villages never mixed, labels stay, determinism, ride-along), open-book prices and the money invariants.
- **A browser walkthrough** (`tools/e2e_walkthrough.py`) of every interface in a real browser: the language question first, typing the number by hand, Kannada and Hindi screens, a buyer by live location buying fruits and vegetables, a helper adding a person with her own address, a seller's price check and review, the admin's live map as houses join groups, and the hub taking a truck from confirm to delivery with a wrong code rejected.
- Type checks and a production build of the screens.

### 17.9 Tech stack

Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL 16 (SQLite on a laptop), httpx · React 19, TypeScript, Vite 6,
Tailwind CSS 4, Radix UI, Anek fonts for Kannada, Devanagari and Latin · Google Maps JavaScript API or Leaflet with
OpenStreetMap · Sarvam AI (Saaras, Bulbul) · Twilio (SMS, spoken calls) · Gemini (optional) · Docker, Render.

### 17.10 What is real and what is simulated at the finale

| Real | Simulated or sample |
|---|---|
| Sign-in with a phone number and code (shown on screen in demo mode), the five interfaces, live location and place names, dynamic grouping, open-book prices, escrow accounting and the hash-chained record, the truck plan, purchase orders, packing with weight checks, live GPS from the driver's phone, delivery codes, agents, SMS and missed calls (with a Twilio account) | **Payments** run in test mode: clearly labelled, no bank branding and a dummy step only. GramPool never asks for, hears or stores a PIN, and a payment is never split to get under a limit. **Sample houses, sellers and prices** are marked *sample*. A truck's position is estimated along its route when no phone shares GPS |

### 17.11 Repository layout

```
grampool/
├── run.py                  one command on Windows, macOS and Linux (see RUNNING.md)
├── Dockerfile              builds the screens, then serves them with the API
├── render.yaml             one web service and one PostgreSQL database on Render
├── vercel.json             the live demo on Vercel: screens on the CDN, the API as one Python function
├── docker-compose.yml      the site and PostgreSQL on one machine
├── backend/
│   ├── app/
│   │   ├── main.py         FastAPI app: lifespan, security headers, routers, serves the built screens
│   │   ├── config.py db.py models.py seed.py worker.py
│   │   ├── api/            common, shop, seller, hub, admin
│   │   ├── services/       groups, runs, orders, escrow, sellers, agents, notify, geo, sarvam, auth, live, ...
│   │   ├── catalog/        data (SKUs), items, search, voice parser
│   │   ├── pricing/        open-book formula
│   │   └── ledger/         hash chain
│   └── tests/              21 tests (SQLite or PostgreSQL)
├── frontend/
│   └── src/
│       ├── pages/          SignIn, Setup, buyer, helper, seller, hub, admin, Check, PayLink, shop
│       ├── components/     MapView, LocationPicker, Shell, common, kit, ui
│       └── lib/            i18n (three languages), api, auth, live, voice, geo
├── tools/                  e2e_walkthrough.py, verify_numbers.py
└── docs/
```

### 17.12 Demo script (about 10 minutes)

1. **Front page.** The truck drives across; the first question is the language. Choose ಕನ್ನಡ: the role cards, the phone step and every later screen are in Kannada. Switch to हिंदी mid-way: the number typed stays.
2. **Admin.** Sign in (the code shows on screen in demo mode). "Start here": create a hub from this laptop's location. On the **live map**, add 40 sample houses: they pay one by one, each joins the nearest group, and the feed says so; a circle turns green when its group reaches ₹15,000.
3. **Buyer, on a phone.** Allow location: the place name appears. Shop: fruits and vegetables first; say "ಎಣ್ಣೆ ಒಂದು ಟಿನ್" to the microphone; tap 🔊 to hear the item in Kannada. Pay in test mode: the money is held in escrow.
4. **Helper.** Add Kamalamma with her own number, Kannada, SMS and a phone call, and her address (stand at her house, use the phone's location, add a landmark). Order for her.
5. **Seller.** Add a product: the price check shows what households would pay at each tier and refuses a price above the village shop. Send for review; the admin approves.
6. **Hub supervisor.** "A truck can go now": confirm it (prices freeze, the difference goes back at once). Check goods in, seal a bag (a wrong weight is caught), print the QR labels, load last stop first, start the trip and share the phone's GPS.
7. **Delivery.** The buyer's order shows the truck moving, the arrival time and the 4-digit code. A wrong code is refused; the right one releases her money. The admin's money book balances and the record verifies.

### 17.13 How the website was checked (9 Dec 2026)

The server tests pass on SQLite and PostgreSQL 16; the browser walkthrough passes against both; the screens
type-check and build. Open items: SMS templates need DLT registration before codes and delivery messages can go to
real phones in India; payments stay in test mode until a payment partner is connected; field data must replace the
sample prices and village benchmarks.

---

## 18. Build list (v3)

| # | Part | What it includes | Status |
|---|---|---|---|
| 1 | Sign-in and accounts | Language first, five roles, phone number and code, rate limits, hashed codes and sessions, staff by invite, delete account | Built |
| 2 | Places | Live location with permission, place names, search within India, landmarks, hubs with a radius | Built |
| 3 | Dynamic grouping | Allocation as houses pay, ready at ₹15,000, ride-along, live map and feed | Built |
| 4 | Shop | 130 SKUs in 12 aisles with fruits and vegetables, safe search, voice search, read-aloud in three languages, cart, test payments, payment links | Built |
| 5 | Money | Open-book prices, Never-Worse, escrow with the conservation check, refunds, payouts, the hash-chained record, the batch checker | Built |
| 6 | Hub desk | Truck plan and confirm, goods in, pack and seal with weight checks, QR labels, load, driver GPS, delivery codes, not delivered, stock | Built |
| 7 | Seller portal | Business checks, listings with the live price check, purchase orders, consignment stock, payouts | Built |
| 8 | Admin console | Live map, trucks, orders, money, approvals, reviews, people and staff, hubs and trucks, messages, agents, settings, demo tools | Built |
| 9 | Messages | SMS and phone calls in three languages through Twilio, or the message log | Built; DLT registration open |
| 10 | Agents | Grouping nudges, wait-or-refund, purchase-order follow-up, recovery with approvals | Built |
| 11 | Deployment | Docker, Render or Vercel with PostgreSQL, CI | Built |

---

## 19. Success metrics

| Area | Metric | Target |
|---|---|---|
| Fairness | Never-Worse violations; different prices for the same item in one batch | **0**; **0** |
| Fairness (prototype) | Property-test and adversary-simulator violations | **0** |
| Privacy | Responses that leak another household's order | **0** |
| Market | Calibration of the threshold probabilities (Brier score, reliability plot) | Better than a naive baseline |
| Market | Share of route batches that cross the minimum within 15 days | Tracked per route |
| Households | Net saving per household against the travel threshold | Above it for the median participant |
| Households | Repeat ordering after the trust phase | The real sign of trust; tracked per lane |
| Operations | Bags confirmed on the day of delivery; uncollected-bag rate; problem rate | Rising; falling; falling |
| Agents | Number-match rate; escrow movements without a rule or approval; recovery cases closed or escalated in time | 100%; 0; 100% |
| Recovery | Median time from problem report to replacement or refund | Falling cycle over cycle |
| Access | First-time keypad-phone users who complete an order without help (usability test) | Most of them; measured, not assumed |
| Access | Calls where speech falls back to keypad | Tracked per language |
| Trust | "Who told you?" answers; seeded vs unseeded hamlets | Seeding outperforms |
| Inclusion | Joining and paying rates by hamlet and for women-headed households | No hamlet left behind |
| Suppliers | Cost per drop as a share of the order; days to cash | Better than their current small drops |
| Business | Routes active; contribution per route-drop | Towards 30 routes |

---

## 20. Field playbook

| Question | What we measure | Design setting it decides |
|---|---|---|
| 1. What does a household buy regularly, and where? | 30-day recall across 20–30 households of mixed types, including farmers and village businesses; local vs town prices, leaving out loss-leader sachets | Day-1 catalog, benchmark seed prices, lane baskets |
| 2. Has the village ever pooled purchases, and what happened? | Past group buys and exactly why they failed (late payers, short weight, exclusion, missing cash) | Which informal group buy to bring onto GramPool first, and what to avoid |
| 3. Whom would people trust to hold money or goods for the group? | Willingness to use a UPI block vs hand cash to a group; bank accounts held; who people would trust to hold sealed bags | Our design means **nobody holds money**. The answer chooses the lane captains. |
| 4. How would local shopkeepers react? | Pitch to 3–5 shops: **"Would you restock your own shop through the batch?"** How much of their trade the batch would take. | Kirana membership terms |
| 5. What reaches the village online today, and what does not? | Live checkout on major sites for the village PIN across 5 basket types; cash-on-delivery blocks, fees and workarounds | Which online sellers to bring onto the parcel ride-along |
| 6. How far do people travel for a cheaper price? | The smallest saving (₹100 / ₹250 / ₹500) that would make a household skip a trip | How strongly to sell "no trip" alongside the saving |

**Extra measurements before the finale**

- **One real supplier quote** (a super-stockist or mill) and **one real truck hire rate**: the two biggest unknowns in Section 13.
- **Network questions** for seeding: "Who do you ask before buying something new?" and "Who would you borrow from?"
- **Paydays:** when harvest money, milk co-op payouts, MGNREGA wages and PM-KISAN instalments arrive.
- **Channels:** which households have keypad phones, smartphones or none, and which they actually read or answer.
- **Usability test:** 5–10 people who rarely use smartphones place an order on the emulator without help, in their own language. We record where they hesitate and fix those steps.

**Two rules for field work:** never treat "the village" as one buyer group (visit every hamlet and women-headed households), and separate households who live on shop credit from those who pay cash. A prepaid order is hard for a household on 30-day credit, and we need to know how many there are.

---

## 21. Risks and pre-mortem

| Risk | Likelihood | Mitigation |
|---|---|---|
| Households buy through us far less than assumed | High | Report the conservative case first; lead with businesses and farm inputs; standing orders |
| The price gap is smaller than 15% for our basket | Medium | Per-item Never-Worse gate; one real supplier quote before the finale; focus on high-margin categories |
| The truck costs more than assumed | Medium | Real hire quote; corridor merges; larger tiers |
| Households can't spare cash for up to 15 days | High | Small first orders, payday timing, standing orders; the household can choose a refund on day 15 |
| Reserve Pay not available for our use case | Medium–High | Way B (pay into a payment aggregator's escrow) does not depend on it |
| Payment aggregator settlement rules don't allow release at handover | Medium | Confirm first; fallback of debit at freeze with automatic refund for unconfirmed bags |
| Kirana backlash | Medium | Optional membership, urgent sales and credit stay with him, "local price" not "kirana price" |
| Lane captains blamed for missing bags | Medium | Seal photos, per-household confirmation, deputy captains, rotation |
| Neighbours guess each other's orders | Low–Medium | Rows hidden, contents never on labels, fresh batch IDs; the residual risk is stated openly |
| Benchmark manipulated to make savings look bigger | Medium | Independent sources, outlier flags, every observation on the ledger |
| Supplier short-ships or sends poor goods | Medium | Bag check at kitting, the Recovery Agent, supplier quality scores, return terms |
| Agrochemicals contaminate food | Low, serious | Never in the same bag or compartment; licensed dealer is the seller |
| An agent takes a wrong reversible action | Medium | A1 actions are logged and can be undone; anything touching money needs approval |
| Approvals are slow | Medium | Small household-choice cases stay automatic; timeouts apply safe defaults; escalation after 24 hours |
| Speech fails on dialects | Medium | Closed catalogue, read-back, keypad fallback after two misses |
| Calls mistaken for fraud | Medium | One fixed number, introduced in person by captains and the SHG; "we never ask for your PIN" on every payment call |
| Free callbacks cost too much | Medium | Short scripted calls, recorded prompts, SMS for confirmations; ₹4 per house per drop budgeted |
| Licences delay the pilot | Medium | Packed goods only in the pilot; farm inputs through licensed dealers |
| LLM downtime | Low–Medium | The core runs without agents; recorded messages take over |
| A fake or careless seller lists a product (v2) | Medium | KYC with GSTIN or reason, FSSAI and a verified bank account; ops review of every new seller and every new SKU against village price photos; the live open-book check refuses prices above Never-Worse; payouts only for units households confirm |
| Consigned stock expires or is never sold (v2) | Medium | It stays the seller's; nothing is picked with less than 60 days of life; unsold stock goes back within 90 days; a storage fee pays for the shelf |
| Someone signs in as another person (v2) | Low–Medium | One-time codes with tries and send limits; new households confirmed by the lane captain; money still needs the household's own UPI authentication in its bank's flow, which our sign-in never replaces |
| Real brand names in a prototype (v2) | Low | Names identify products only, no logos; every price is labelled a sample; no brand is shown as a partner unless it is a Partner Deal |

---

## 22. Roadmap to 27 December

| When | Engine | Front end | Intelligence | Field & ops |
|---|---|---|---|---|
| **30 Nov – 6 Dec** | Ledger, escrow simulator with conservation tests, lanes, route batches, dispatch lock, open-book pricing | Lane account book (my row, controls, meters), keypad-phone emulator (keypad only), picture cards | Starting demand estimates from HCES; voice parser prototype | Village Twin households and lanes; field questionnaire; corrected deck |
| **7 – 13 Dec** | Tier offers and scoring, Never-Worse gate, corridor merge, day-15 rule, property tests | Helper mode, split sack, voice with green flash and undo, my bag tracker | Agent runtime, gateway, approvals, validator; Tipping-Point and Fulfilment agents | Fulfilment: kitting manifest, labels, route plan, handover; supplier and truck Twin; **field visits: 10–20 households, 1–2 shops, 1 supplier quote, 1 truck rate** |
| **14 – 20 Dec** | Urgent radar, Benchmark Truth Engine, reserve ledger, adversary simulator | Ops console, supplier console, public batch checker | Recovery, Support, Lane Captain and Supplier Briefer agents; forecasts and tipping points; seeding module | Fault injector; unit-economics drawer; next-round deck with screenshots |
| **21 – 26 Dec** | Tests at scale, replay, seeded demo runs | Polish, Kannada and Hindi strings, offline mode, Partner Deal rows | Speech tests on our own recordings; demo hardening | **Usability test** with 5–10 people; online parcel ride-along; rehearsals; demo script |
| **Done 3–4 Dec (v2, from hands-on review of v1; checks in Section 17.13)** | Accounts, roles and access checks; branded catalogue; safe search; seller portal; consigned hub stock in the clearing; 2 new properties | Design system (DESIGN.md); sign-in with language first; household shop, cart, orders, account; seller portal; hub; captain's households | Parser narrowing by the household's own history; phone-menu language menu and numbered pack choices | Seller onboarding and hub inbound in the Twin |
| **27 Dec 2026** | **Grand Finale, Bangalore Palace** | | | |
| After the finale | Pilot: one 3–4 village cluster, 1–2 routes, 40–60 packed SKUs chosen with the field survey, 2–3 suppliers plus sellers onboarded through the portal, a payment aggregator partner, a cloud-telephony number and an SMS gateway for sign-in codes | | | |

The deadline for the next shortlisting round has not been announced on the hackathon timeline page, so the deck comes first.

---

## 23. Assumptions registry: what we have and haven't checked

| Item | Status |
|---|---|
| Every number table in this README | ✅ Generated and checked by `tools/verify_numbers.py` |
| HCES 2023-24 rural MPCE ₹4,122 (₹4,247 with free items) | ✅ PIB release |
| ₹3,578 core basket, ₹490 edible oil, 9.35 kg cereals per person | ⚠️ From the brief's Table 1 (HCES × 4.3) |
| ₹3,500 / ₹6,000 aggregable baskets | ⚠️ The brief's Table 4 assumptions, built on HCES and SAS |
| Lane mix, share bought through us, micro-business baskets, ₹60 per kg | ❌ Our assumptions. Field question 1. |
| 15% blended price gap and the per-item gaps | ❌ Our assumptions from the brief's margin ranges. Needs a real supplier quote. |
| Truck, kitting, last-mile and phone costs | ❌ Our assumptions. Needs a real truck hire rate. |
| Platform fee 2.75%, reserve 0.75% | Our published rates |
| Brand partner income, demand-lock fee | ❌ Hypotheses |
| Fixed cost ₹1.5 lakh a month | ❌ Placeholder |
| Kirana share 91% (CY2025) | ✅ Redseer, national. ❌ No rural split in the source. |
| Village-to-town distance | ✅ 15.79 km straight-line (Asher). The brief's 15.4 km is not supported by the source we found. |
| Cash-on-delivery failure | ✅ ≈24% vs ≈4% (Meesho, H1 FY26, national, via ClickPost). ❌ No rural rate published. |
| Quality elasticities (*b*) | ✅ Table 10 of *Rags and Riches* (1993–2012 NSS data) |
| NPCI OC-228 content | ⚠️ Read through a third-party summary |
| Reserve Pay limits and bank coverage | ⚠️ OC-228 summary and one PSP's documentation |
| UPI 123PAY: IVR, missed-call and other modes, no internet needed | ✅ NPCI product pages |
| UPI 123PAY limit ₹10,000 per transaction | ✅ RBI, October 2024 (reported) |
| Payment aggregator escrow can release on delivery confirmation | ⚠️ Not confirmed |
| WhatsApp ended KaiOS support in July 2024 | ✅ Reported by a KaiOS developer site |
| IndicConformer details | ✅ Model card: 600M parameters, MIT, gated. The brief's "30M" is wrong. |
| Trust and adoption findings (Section 11) | ✅ Peer-reviewed or published studies; none about group buying itself |
| Startup histories (DealShare, CityMall, ElasticRun, DeHaat) | ⚠️ Business media, not verified |
| Other teams' approaches (Section 3.4) | ❌ Assumed; no entries are public |
| Agent guardrails and metrics, keypad usability | ❌ Being built; not yet tested |
| Compliance items in Section 16 | ❌ Not checked with a professional |
| Legal Metrology rule 6(10) (declarations online, month of packing excepted) and rule 6(10A) (country-of-origin filter for imported goods, Feb 2026) | ⚠️ Read through law-firm and ONDC summaries, not the gazette |
| GST rates per SKU after the September 2025 changes | ⚠️ Sample rates from news and tax-software summaries; to be confirmed per HSN code |
| Brand, maker and MRP of the prototype's SKUs | ❌ Maker names from public knowledge; MRPs and village prices are samples, not checked against packs |

---

## 24. Team

Four members, as the hackathon rules require.

| Name | Role in the build |
|---|---|
| *(add)* | **Engine:** ledger, escrow, lanes and batching, pricing and market, property tests, adversary simulator |
| *(add)* | **Front end:** lane account book, keypad-phone emulator, captain and driver app, consoles, batch checker |
| *(add)* | **Intelligence:** voice-to-ledger parser, demand and tipping points, agent crew, seeding |
| *(add)* | **Field & ops:** Village Twin, fulfilment, unit-economics drawer, field visits and quotes, deck and demo script |

---

## 25. References

**Research and data**

- Research brief for Problem Statement 5.2 (provided to the team), Tables 1 and 4.
- Almås, I. and Kjelsrud, A. *Rags and Riches: Why consumption patterns matter for inequality.* QUAIDS demand system, unit-value method, quality-expenditure elasticities (Table 10).
- MoSPI, Household Consumption Expenditure Survey 2023-24: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2088390
- NSO 77th Round Situation Assessment Survey 2018-19; NABARD NAFIS 2021-22 (via the brief).
- Asher, IZA 2016 conference paper on village-to-town distance: https://conference.iza.org/conference_files/GLMLICNetwork_2016/asher_s10281.pdf
- Redseer, *Why India's mass grocery still leans on kirana stores*: https://redseer.com/reports/why-indias-mass-grocery-still-leans-on-kirana-stores/
- ClickPost, *Cash on delivery statistics India* (citing Meesho's RHP): https://www.clickpost.ai/blog/cash-on-delivery-statistics-india
- IISc, COMPASS 2022, procurement auctions for farmer collectives: https://eprints.iisc.ac.in/75003/1/ACM%20SIGCAS-SIGCHI_COMPASS%202022_F180472_696-700_2022.pdf

**Trust and technology adoption**

- Banerjee, Chandrasekhar, Duflo and Jackson, *The Diffusion of Microfinance*, Science 341 (2013): https://www.nber.org/papers/w17743
- Beaman, BenYishay, Magruder and Mobarak, *Can Network Theory-Based Targeting Increase Technology Adoption?*, American Economic Review 111(6) (2021): https://www.aeaweb.org/doi/10.1257/aer.20200295
- BenYishay and Mobarak, *Social Learning and Incentives for Experimentation and Communication*, Review of Economic Studies 86(3) (2019): https://ideas.repec.org/a/oup/restud/v86y2019i3p976-1009..html
- Patel, Savani, Dave, Shah and Klemmer, *Power to the Peers: Authority of Source Effects for a Voice-based Agricultural Information Service in Rural India*, ICTD 2012: https://cs.stanford.edu/~neilp/pubs/ictd2012_patel.pdf
- Patel, Chittamuru, Jain, Dave and Parikh, *Avaaj Otalo: A Field Study of an Interactive Voice Forum for Small Farmers in Rural India*, CHI 2010: https://hci.stanford.edu/publications/paper.php?id=144
- J-PAL, *An Evaluation of Digital Green's Agricultural Extension Program in India*: https://www.povertyactionlab.org/evaluation/evaluation-digital-greens-agricultural-extension-program-india
- Gandhi et al., *Digital Green* (ICTD 2007): https://courses.cs.washington.edu/courses/cse477/07au/papers/digitalgreen.pdf
- Morawczynski and Miscione, *Examining Trust in Mobile Banking Transactions: The Case of M-PESA in Kenya* (2008): https://dl.ifip.org/index.html/db/conf/hcc/hcc2008/MorawczynskiM08.pdf
- CEEW, *E-Choupal case study*: https://www.ceew.in/sites/default/files/e-choupal-case-study.pdf
- WRI, *What Works: ITC's E-Choupal and Profitable Rural Transformation*: https://www.wri.org/research/what-works-itcs-e-choupal-and-profitable-rural-transformation
- Sambasivan, Cutrell, Toyama and Nardi, *Intermediated Technology Use in Developing Communities*, CHI 2010: https://www.microsoft.com/en-us/research/?p=159423
- Medhi, Sagar and Toyama, *Text-Free User Interfaces for Illiterate and Semiliterate Users*, ITID 4(1) (2007): https://www.microsoft.com/en-us/research/?p=160568
- Medhi et al., *Designing Mobile Interfaces for Novice and Low-Literacy Users*, ACM ToCHI (2011): https://www.microsoft.com/en-us/research/?p=161317
- MicroSave Consulting, *Building LMI communities' confidence in digital financial services* (2025): https://www.microsave.net/2025/03/20/building-lmi-communities-confidence-in-digital-financial-services-a-behavioral-science-approach/
- Accion, *Building digital bridges for rural women*: https://www.accion.org/article/building-digital-bridges-for-rural-women/
- Yugantar study on women's UPI adoption, as reported by Deccan Chronicle: https://www.deccanchronicle.com/amp/southern-states/telangana/study-finds-barriers-to-womens-upi-adoption-1980274

**Payments**

- NPCI circular OC-228 (UPI Reserve Pay), summarised by Complinity: https://complinity.com/legal-update/npci-issues-enhancements-in-upi-single-block-multiple-debits-upi-reserve-pay--20722/
- Pine Labs, UPI Reserve Pay documentation: https://www.pinelabs.com/docs/online-payments/upi-reserve-pay
- NPCI, UPI 123PAY product overview and FAQs: https://www.npci.org.in/what-we-do/upi-123pay/product-overview, https://www.npci.org.in/what-we-do/upi-123pay/faqs
- Paytm, *Is the UPI 123PAY limit increased?* (RBI raised it to ₹10,000 on 9 October 2024): https://paytm.com/faqs/upi/is-upi-123-limit-increased
- RBI, Master Direction on Regulation of Payment Aggregators (escrow accounts, marketplaces): https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12896&Mode=0

**Speech and low-cost phones**

- AI4Bharat IndicConformer 600M: https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual
- Bhashini (Government of India language platform).
- KaiOS developer write-up noting the end of WhatsApp support on KaiOS (July 2024): https://kaios.dev/2025/01/an-in-depth-look-at-kaios-smart-touch/

**Hackathon**

- Tech4Bharat 2026 rules and timeline: https://thegavshackathon.com/rules, https://thegavshackathon.com/timeline

---

## Appendix A. Design decisions (1–15 frozen 29 Nov 2026; 16–25 added 3 Dec 2026 after the v1 review; 26–36 added 9 Dec 2026 for the v3 website)

| # | Decision | Why | Replaces |
|---|---|---|---|
| 1 | **A 10-house lane is the trust and account-book group; the route batch fills the truck** | A realistic lane orders ₹7,650–₹28,500 and 128–475 kg a fortnight, not ₹50,000 and 1,250 kg | A lane filling a truck by itself |
| 2 | **No village-wide drop points.** Door to door when a lane's paid orders reach ₹15,000; otherwise a lane-captain drop inside the lane | Door to door costs ₹150 per lane, which is only worth it when it stays under 1% of the lane's orders | Kirana drop hubs; door to door for every lane |
| 3 | **GramPool is a prepaid, open-book reseller and the merchant of record** | Villagers deal with one accountable party, every rupee is shown, and payments always have a known merchant | A coordinator model with the distributor as merchant |
| 4 | **Packed goods only in the pilot**, from super-stockists, mills and FPOs; mandi-direct in Phase 2 through a licensed partner | No repacking, no packer registration, no leftover stock | Mandi-direct loose grain in the pilot |
| 5 | **Neighbours' rows hidden; every allocation public under fresh batch IDs** | Dignity, while meeting the boundary that allocations are visible to every participant | Everyone seeing all 10 rows |
| 6 | **Two meters, counting only paid orders, never saying "confirmed" early** | Truthful about when the truck goes and when door-to-door is earned | An "8/10 houses" counter |
| 7 | **Savings stated per item and per tier: 5.6–7.9% at Tier 1, about 11% at Tier 3 (base case)** | Our own cost model; judges trust realistic numbers | 18–22%, or a flat 10–15% |
| 8 | **Kirana optional, never an enemy**: member pricing for his restock, urgent sales stay with him, "local price" on screen | The problem statement names shopkeepers as an actor | Kirana-free |
| 9 | **Urgent radar rides on trucks already moving**; express only for 5+ houses when it costs ≤ 10% of their orders; licensed goods via licensed dealers, never with food | A 6-hour truck for a few houses would cost more than the goods | Express dispatch at 5+ houses |
| 10 | **The agent crew stays**: tracking, recovery of rejected goods, phone approvals | Recovery and approvals are what make the AI more than a chatbot | A single "lean AI" layer without agents |
| 11 | **Payments:** PIN on the keypad in the bank's own flow; no splitting to dodge limits; big orders by ordinary UPI; cash only into the household's own bank account at a bank mitra | Safety and compliance | Voice PIN; split ₹10,250 payments; cash at a hub |
| 12 | **Money released per household on its own confirmation; seal photos at captain drops; refund for bags not collected in 7 days** | Nobody, including the captain, can be blamed or cheated | Release at drop |
| 13 | **Debt-Relief Reserve builds now; used in Phase 2 with a regulated lender; no referral fees** | Avoids a conflict of interest and lending rules | Credit referral fees in the pilot |
| 14 | **Trust investment of ₹129 per house** (welcome item in drop 1, closer rewards in drops 1–3), then 20% loyalty reinvestment | Paid back within about 3 drops in the base case | Large free packs in drops 1–3 |
| 15 | **Missed-call phone line kept; human help as a scheduled callback, same day for money problems** | Keypad phones and low literacy; lean costs | Smartphone-only, zero human help |
| 16 | **Everyone signs in with a phone number and a one-time code; seven roles (household, helper, captain, seller, hub, driver, ops); the server checks every request against the role and the household** | In v1 anyone who opened the website could see and order from any household's book | Open demo links with no accounts |
| 17 | **Language comes first**: the first screen of sign-in, a switch on every household screen, and the first phone call, whose menu says each language in that language; `*` brings the menu back | A keypad phone's typing language often cannot be changed, so the app must not depend on it | One default language with the switch inside settings |
| 18 | **Branded packs, not generic items**: product types (cooking oil, rice, dal…) hold SKUs with brand, variant, pack, MRP, maker, origin, HSN and GST, and the label's declarations | People buy "Gold Winner sunflower 5 L", not "edible oil"; Legal Metrology rule 6(10) asks for the label's declarations online | 14 generic items with no brand or type |
| 19 | **Safe search**: a product word or a brand is needed to match; words like "powder", "masala" or "1 kg" only narrow; spelling help only for words of 5+ letters with the same first letter; when unsure, it asks | "turmeric powder" once added detergent powder | Loose fuzzy matching on any word |
| 20 | **Shop, cart and orders are separate**: browse aisles or search to build an order from scratch; change, remove, clear or undo lines until payment; past and current orders in their own tab | v1 had no way to remove an item and no place to start an order | One voice row with add only |
| 21 | **A seller portal**: sign-up with GSTIN (or a reason), FSSAI, PAN and bank checks; listings checked live against Never-Worse before they are sent; ops review of sellers and new SKUs; payouts 2 days after handover | Sellers need their own way in, and households need sellers that have been checked | Suppliers added by hand |
| 22 | **Hub consignment**: approved sellers can send stock to our hub; it stays theirs, is used first when a batch clears, pays 0.5% per 15 days for storage, needs 60 days of shelf life left and goes back after 90 days | Faster drops and more choice without GramPool owning stock or taking spoilage risk | Made-to-order purchase orders only |
| 23 | **A new household joins a lane only when that lane's captain confirms it**; the captain can sign up a keypad-phone household with them in person | Stops strangers joining a lane to game the meters; helps people without a smartphone | Self-sign-up with no check |
| 24 | **Demo accounts sign in for one browser tab only, and the demo code is shown on screen only when `GRAMPOOL_DEMO_OTP=1`** | Judges can open several roles side by side; a real deployment sends codes by SMS | Demo links that opened any role anywhere |
| 25 | **One written design system (DESIGN.md)**: Anek type for Kannada, Devanagari and Latin; a railway-board yellow for the village board; a violet stamp for checked facts; blue for actions | One consistent look across ten screens that reads well in all three scripts | Styling decided screen by screen |
| 26 | **Dynamic groups instead of fixed lanes**: each house joins the nearest group still filling as it pays, and a group is ready at ₹15,000; filling groups next to a ready one ride along | Fixed 10-house lanes left houses out and capped streets | Lanes of about 10 houses; lane-captain drops |
| 27 | **Live location anywhere in India**, with permission; no place names in the code | GramPool is for the whole country | One district's villages built in |
| 28 | **Five separate interfaces** (admin, seller, buyer, helper, hub supervisor); each opens on its own home and sees only its own information | Each person sees what they need and nothing else | Seven roles in one app, all opening on the shop |
| 29 | **The front page is only the sign-in**: language, role, phone number and code; no demo accounts | A real site; the language question must come first | A demo-account list on the sign-in page |
| 30 | **Keypad phones get an SMS and a phone call** when the bag is on the way (with the time and the code) and when it is delivered; a helper orders for them | Simpler and honest | The missed-call phone menu |
| 31 | **Helpers choose each person's delivery address** (stand at the house, or search) | The helper is not where the person lives | The helper's own address |
| 32 | **Fruits and vegetables**, bought fresh for each truck and never stocked | Households asked for them first | Shelf-stable goods only |
| 33 | **Speech in Kannada, Hindi and English on the server** (Sarvam), with the browser only as a same-language fallback | Read-aloud must be in the household's language and read words, not only digits | The browser's voice |
| 34 | **A hub desk in four steps per truck** and an **admin console with a live map** of houses, groups and trucks (Google Maps, OpenStreetMap fallback) | The hub and the admin run real trucks | A run board and a page of counters |
| 35 | **Sample data instead of a Village Twin**: sample catalogue and sellers, and admin tools that add sample houses (never messaged); off in production | The site runs on real sign-ups | The Village Twin |
| 36 | **One web service with PostgreSQL**; the same tests run on SQLite and PostgreSQL | Simple to deploy and to keep honest | An in-memory world |
