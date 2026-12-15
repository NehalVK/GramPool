# GramPool: deck audit, corrected numbers and prototype v2 plan

*Audit of `Tech4Bharathfinalppt.pptx` (7 slides, the version that got shortlisted). Prepared 25 Nov 2026 for the next round and the Grand Finale on 27 Dec 2026, Bangalore Palace.*

Every number below is reproduced by `tools/verify_deck_v1.py` (30 checks, all pass). Run it again after any change to an assumption.

---

## 0. Bottom line

The deck's **arithmetic is sound**: the scenario table, the price stack total, break-even adoption and N* all reproduce exactly. What is wrong is **what the numbers are attached to**:

1. Two headline statistics on slide 2 are mislabelled (they are national, not rural).
2. The worked example on slide 3 has a supplier who loses money, a pack-size premium that double-counts, a ceiling that is never shown, and a top slab the village cannot reach.
3. The payment story overclaims what UPI Reserve Pay locks.
4. Slide 5 and slide 6 each have one label or input that contradicts the table next to it.
5. The deck drops two things the problem statement names: **online sellers** among the four actors on the solution slide, and **farmers and village businesses** among the people who live with the problem.

None of these needs a new idea. Each is a wording or input fix, listed with replacement text in section 1. A judge who checks one statistic with a single search would catch items A1 and A2, so fix those first.

The judging lens published on the hackathon timeline page is **"technical strength and entrepreneurial potential"**, and finalists must show a **working prototype** (sandboxed or simulated integrations are allowed **if disclosed**). Section 5 is the prototype plan.

---

## 1. Mistakes, ranked, with exact fixes

### A. Wrong or misleading. Fix before anything else.

| # | Slide | What the deck says | What is true | Replacement text |
|---|---|---|---|---|
| A1 | 2 | "~91% Kirana share of rural grocery" | Redseer's 91% is **India's whole grocery market, CY2025** (projected ~86% by CY2030). Neither Redseer nor the Tribune write-up gives a rural split. | **"91%** of India's grocery sales go through kiranas (Redseer, CY2025). The incumbent we work with, never against." |
| A2 | 2 | "22–50% Reported rural cash-on-delivery failure rate" | The only primary-source figures I could verify are **national, Meesho only**: about **24% of COD shipments vs about 4% of prepaid** did not reach the customer in H1 FY26 (Meesho RHP, via ClickPost). The brief's 22–50% range is a vendor benchmark; ClickPost gives **no tier-3 or rural PIN breakdown**. I could not confirm the 22.30% / 2.72% pair the research brief implies. | **"≈24% vs ≈4%** of Meesho's COD vs prepaid parcels fail to reach the customer (H1 FY26). Rural-only rates are not published, so we test them in the field (Q5)." |
| A3 | 2 | "15.4 km, average distance of a village to the nearest 10k+ town" | The only primary source I could open (Asher, IZA 2016, Census 2011 data) gives **15.79 km, straight-line** (SD 10.9), not road distance. The brief's 15.4 does not match it. | **"≈16 km** average straight-line distance to the nearest town of 10,000+ (Census 2011). Road distance is longer." |
| A4 | 3 | Worked example: ₹880 benchmark, ₹795 clearing price, "₹55 released" | See detail in A4 below. Four separate problems. | See replacement worked example below. |
| A5 | 3 | "Pay only when it's in your hand." | UPI Reserve Pay blocks funds **in the household's own account**, which is a real strength, but the **freeze point is our platform rule**, not a bank-rail lock: customers can revoke a block, and NPCI OC-228 says merchants must ensure **instant debit before delivery where applicable**. Today only ICICI and Axis savings accounts are supported at the PSP I checked, with one block per merchant per customer, ₹10,000 cap, 90 days. | **"Your money stays in your own bank account. Blocked, not handed over."** Plus the fallback line in A5 below. |
| A6 | 5 | "Break-even for ₹2.5L drop ≈ 52% / 30% / 10%" | Correct only as **break-even adoption for a fortnightly ₹2.5 L drop**. The word "adoption" is missing, so it reads like a saving. At the table's own 25% adoption, only the optimistic case clears a fortnightly drop. | Row label: **"Adoption needed for a ₹2.5L fortnightly drop"** and add a row **"Monthly drop at 25% adoption: ₹2.43L / ₹4.24L / ₹12.1L"** (conservative reaches 97% of ₹2.5L; base clears it). |

**A4 detail: the worked example**

1. **Ceiling never shown.** "₹55 released" is ₹850 (tier-1 ceiling) minus ₹795, but ₹850 appears nowhere on the slide, so the number looks arbitrary.
2. **The supplier loses ₹14 a tin.** At ₹795 the stack leaves the supplier +₹1.95 only because it includes a **₹16 pack-size premium**. Remove that and the supplier is at **−₹14.0**. No supplier bids into that.
3. **The ₹16 premium double-counts.** The ₹880 benchmark is already the price of a **5 L tin**. A premium for "moving from 1 L pouches to a 5 L tin" only exists if the household currently buys pouches, in which case the benchmark should be five pouches, not a tin. We cannot claim both. The safe choice is to **drop the premium**.
4. **110 tins is out of reach.** Edible oil is ₹490 per household per month in the brief's Table 1, which is **0.557 tins (2.78 L)** at ₹880 a tin. Reaching 110 tins needs **198 households routing all their oil** through the pool. A 1,000-household cluster at 25% adoption (250 active households) gives about **28 / 49 / 139 tins** a month in the conservative / base / optimistic cases. So the base case lands in **tier 2**, not tier 3.

**Replacement worked example for slide 3 (use these numbers; they are consistent with section 3):**

> **5 L edible-oil tin. Verified village benchmark ₹880. Tier-1 ceiling ₹850.**
> Slab 1: 20+ tins ₹850 · Slab 2: 40+ tins ₹830 · Slab 3: 80+ tins ₹810
> Every household blocks **₹850**. The pool closes with **49 funded tins**, about what a base-case cluster produces, so all 49 pay **₹830**.
> **₹20 per tin is released** immediately (₹980 in total). Each household saves **₹50 a tin (5.7%)** against ₹880.
> *Thirty-one more tins would take everyone to ₹810.* That is why every household is asked to recruit a neighbour.

**A5 detail: payment wording**

- Say "block", never "lock". Say the freeze point is "**our rule: no withdrawal after the window closes**".
- Fallback line to add on slide 7 (open questions): *"If a bank or PSP will not allow debit at pickup, we debit at freeze and refund automatically if the goods are not ready within 7 days."* This keeps the promise that money returns if the pool or the delivery fails.
- Merchant eligibility is a real risk: OC-228 says Reserve Pay should initially be enabled only for **verified online merchants with low-ticket, high-frequency transactions**. A village pooled order is neither. Put it on slide 7 as an open question, not as a settled capability.
- For the demo, a **disclosed sandbox simulator** is explicitly allowed by the hackathon rules. Say so on the slide: *"Payments shown on a sandbox PSP simulator."*

### B. Inconsistent with the deck's own numbers. Fix next.

| # | Slide | Issue | Fix |
|---|---|---|---|
| B1 | 6 | N* = F/(r−c) uses **c = ₹3,000 (one helper)**, but the jobs table on the same slide says **1–2 helpers**. With two helpers (c = ₹6,000) the conservative case **never breaks even** (r = ₹4,850 < c) and the base case goes from 27 to **60** clusters. | Change the jobs row to **"1 per cluster at pilot"** *or* show both. Replacement table below. |
| B2 | 6 | The 2% platform fee has no stated GST treatment. If the 2% is **GST-inclusive**, revenue is 2%/1.18, and the conservative N* rises from 81 to **135**. | Add a footnote: **"2% fee quoted excluding GST; supplier pays GST on top and can claim it as input credit."** |
| B3 | 5 | The scenarios use a **₹4,850** basket, but slide 2 introduces **₹3,578**. The audience will ask why. ₹4,850 is the brief's blend: 46% non-agricultural households at ₹3,500 and 54% agricultural households at ₹6,000 (the extra ₹2,500 is seeds, fertiliser and feed). I checked: 0.46 × 3,500 + 0.54 × 6,000 = **₹4,850**. | Add under the table: *"Basket ₹4,850 = ₹3,500 non-farm and ₹6,000 farm households, blended 46/54. Farm households add ₹2,500 of inputs."* |
| B4 | 6 | **Hub income "₹2.5–4.2K each"** is the **base case**, before the kirana's displaced margin. Conservative is **₹1.5–2.4K**. | Write **"≈ ₹2.5–4.2K a month each (base case, before displaced margin). Conservative: ₹1.5–2.4K."** |
| B5 | 6 | Title "**Who earns what**, and what we prove next" promises a split of the surplus but the table shows roles and income effects. | Retitle: **"Who earns from a cluster, and what we prove next."** |
| B6 | 3 | The four actors listed are households, kirana, distributors, SHG/panchayat. The problem statement's four are **local shopkeepers, distributors and brands, SHGs and panchayats, online sellers**. **Online sellers are missing from the solution slide** (they appear only on slide 2). | Replace the actor row with the problem's four, and say what each gets. For online sellers: *"One prepaid master carton to the hub instead of a failed COD parcel (later phase)."* Households are shown as the buyer in the flow. |
| B7 | 2, 3 | **Farmers and village businesses** appear nowhere in the slide text, yet the problem statement names them first and the ₹4,850 basket depends on them. | Add one line to slide 2: *"Households, small farmers and village businesses buy alone, so they pay more and brands cannot see them."* |
| B8 | 7 | "Design stage. Not a working prototype." This will be false by the finale and is a bad note for round two. | Delete once the prototype runs. Replace with *"Working prototype: sandbox PSP, simulated ledger events. Demo at the finale."* |
| B9 | 3 | Slide 3's Never-Worse line, "tier-1 ceiling ≤ verified local benchmark", needs the benchmark source. | Add: *"Benchmark = median of weekly hub price logs plus spot-check receipts."* (see section 5, Benchmark Truth Engine). |

**Replacement for the slide-6 break-even box (one helper per cluster, stated GST treatment):**

| Scenario | r (platform fee, ₹/cluster/month) | N* with one helper (c = ₹3,000) | N* with two helpers (c = ₹6,000) | N* if the 2% were GST-inclusive |
|---|---|---|---|---|
| Conservative | 4,850 | **81** | never | 135 |
| Base | 8,488 | **27** | 60 | 36 |
| Optimistic | 24,250 | **7** | 8 | 9 |

*Placeholders: F = ₹1.5 lakh/month fixed platform and support cost; c = helper stipend. Grocery fees alone need many clusters, which is why brand-discovery fees and the Village Demand Ledger matter.*

### C. Presentation and layout (from the render review of the 7 slides)

| # | Where | Issue | Fix |
|---|---|---|---|
| C1 | 4 | **G1–G5 and PWS** (catalog gates, Pool-Worthiness Score) are used but never defined. | One line: *"G1–G5 = five checks a SKU must pass (G1 never-worse price, G2 not a loss-leader sachet, G3 shelf-stable, G4 low quality dispersion, G5 not price-controlled). PWS ranks SKUs by how reliably they will pool."* |
| C2 | 4 | The **AI layer** (forecasting, voice, agents) is one thin line, but the problem statement says demand "has never been recorded" and the hackathon is mostly **Agentic AI**. | Add an **AI slide** (section 4 gives the content). |
| C3 | 4 | The dark Mermaid architecture image clashes with the light deck and is hard to read at slide size. | Redraw in the deck's palette with four lanes: household, hub, distributor, ledger. |
| C4 | 6, 7 | Text boxes overlap. The slide-6 table runs off the bottom. | Reflow. Cap each slide at one table or one diagram. |
| C5 | 4 | Module table touches the right edge. Some titles may clip. | Add margins. Shorten titles. |
| C6 | all | No **team names**, no **sources**, no **speaker notes**. | Add a footer source line to each slide and notes with the section 6 answers. |
| C7 | voice / AI | The **research brief's claim that IndicConformer is a "30M-parameter" model is wrong.** The real model, `ai4bharat/indic-conformer-600m-multilingual`, is **600M parameters**, MIT-licensed, **gated** on Hugging Face and **not hosted by any inference provider**. | Do not repeat 30M. Say *"Indic ASR (IndicConformer 600M, self-hosted, or Bhashini API)"*. The newer Indic-Transcribe model is recommended on its page. |

---

## 2. Verified correct (no change needed)

| Item | Result |
|---|---|
| Rural household monthly spend | ₹4,122 × 4.3 = **₹17,725**. Core basket ₹3,577.6 = **20.2%** of it. (₹4,122 is rural MPCE without free items; ₹4,247 with them. PIB PRID 2088390.) |
| Scenario table (pooled basket, saving per household, GMV, fortnightly drop) | All 12 values reproduce. The optimistic monthly GMV is ₹12.12 L, which the README rounds to ₹12.1 L. |
| Break-even adoption (fortnightly ₹2.5 L drop) | 51.6% / 29.5% / 10.3%, shown as ≈52% / ≈30% / ≈10%. |
| Price-stack total | +61.6 − 23.8 + 36.8 + 12.3 + 16.0 − 15.9 = **₹86.95**, shown as ≈ ₹87. |
| Distributor-side share | 36.8 + 12.3 = **₹49.1**. |
| Sensitivity | 1 percentage point of drop cost = ₹8.18 a tin. |
| 9.7% saving | 85 / 880 = 9.66%. Correct for ₹795, but see A4. |
| N* under its stated inputs | 81 / 27 / 7. |
| Hub income range | Base: ₹2,546 to ₹4,244 per hub for 5 or 3 hubs. |
| Make-Whole top-up | 2 percentage points × ₹795 = ₹15.9 per tin. |

---

## 3. Corrected numbers sheet

### 3.1 Price stack, one 5 L tin, benchmark ₹880, **no pack-size premium**

Distributor invoice base = ₹880 × (1 − 7%) = **₹818.4**.

| Final price | Buyer saves (₹ / % of ₹880) | Total saving in system | Supplier keeps | Released from ₹850 block |
|---|---|---|---|---|
| ₹850 | ₹30 / 3.4% | ₹68.2 | **+₹38.2** | ₹0 |
| ₹840 | ₹40 / 4.5% | ₹68.7 | +₹28.7 | ₹10 |
| **₹830 (slab 2)** | **₹50 / 5.7%** | **₹69.2** | **+₹19.2** | **₹20** |
| ₹820 | ₹60 / 6.8% | ₹69.7 | +₹9.7 | ₹30 |
| **₹810 (slab 3)** | **₹70 / 8.0%** | **₹70.2** | **+₹0.2** | **₹40** |
| ₹800 | ₹80 / 9.1% | ₹70.7 | −₹9.3 | ₹50 |
| ₹795 (old slide) | ₹85 / 9.7% | ₹71.0 | **−₹14.0** | ₹55 |

Waterfall at ₹830: kirana margin removed **+61.6**, hub fee **−24.9**, drop and beat cost **+36.8**, credit cost **+12.3**, platform fee **−16.6**, total **₹69.2**. The distributor side (36.8 + 12.3 = ₹49.1) is **71%** of the total, up from 56% in the old stack, so **one real distributor quote is even more the make-or-break evidence**.

**Honest reading of slab 3:** at ₹810 the supplier is at break-even per tin. They are paid back in **prepaid certainty, one manifested drop and no credit cycle**, not in margin. That is the design intent (the README says the buyers get nearly all the surplus at high volume), but say it on the slide so nobody thinks it is hidden.

All inputs (7% retail margin, 6% → 1.5% drop cost, 1.5% credit cost, the ₹880 benchmark) are **assumptions**, not field data. Mark them *illustrative, replaced by pilot quotes*.

### 3.2 Is each slab reachable?

Oil spend ₹490 per household per month ÷ ₹880 = **0.557 tins** per household per month.

| Scenario (250 active households) | Capture | Tins a month | Slab reached (20 / 40 / 80) |
|---|---|---|---|
| Conservative | 20% | 27.8 | Slab 1 (₹850, saves ₹30) |
| Base | 35% | 48.7 | Slab 2 (₹830, saves ₹50) |
| Optimistic | 100% | 139.2 | Slab 3 (₹810, saves ₹70) |

Set final breakpoints from the demand model's P50 and P90 once it runs on real data. Until then 20 / 40 / 80 maps the three scenarios onto the three slabs.

### 3.3 Scenario table with the drop length made explicit (1,000 households, 25% adoption)

| | Conservative | Base | Optimistic |
|---|---|---|---|
| Pooled basket per household | ₹970 | ₹1,698 | ₹4,850 |
| Saving per household per month | ₹58 | ₹136 | ₹485 |
| Monthly pooled GMV | ₹2.43 L | ₹4.24 L | ₹12.1 L |
| Fortnightly drop | ₹1.21 L | ₹2.12 L | ₹6.06 L |
| Clears a **fortnightly** ₹2.5 L drop? | No | No | **Yes** |
| Clears a **monthly** ₹2.5 L drop? | No (97%) | **Yes** | **Yes** |
| Adoption needed, fortnightly drop | 51.6% | 29.5% | 10.3% |
| Adoption needed, **monthly** drop | 25.8% | 14.7% | 5.2% |

Saving per household (₹58 to ₹136) is below the ₹100–₹500 travel-indifference range in field question 6, so lead with **time and fare saved** and with **agri inputs**, where baskets are larger.

### 3.4 Kirana Make-Whole, worked

Displaced margin = s × m, where s is the share of pooled volume the kirana would have sold and m is his retail margin. The hub fee is 3%.

| s | m | Displaced margin | vs 3% hub fee | Result |
|---|---|---|---|---|
| 0.3 | 7% | 2.1% | −0.9 pts | Fee covers it |
| 0.5 | 7% | 3.5% | +0.5 pts | Top-up needed (about ₹4 a tin at ₹830, within the 5% ceiling) |
| 0.7 | 10% | 7.0% | +4.0 pts | **Exceeds the 5% ceiling**: rule cannot make him whole |
| 1.0 | 10% | 10.0% | +7.0 pts | **Exceeds the 5% ceiling** |

`s` is unknown until measured in the field (question 4). Say so.

---

## 4. Fit to the problem statement, line by line

| Problem statement says | Where the deck answers it | Verdict |
|---|---|---|
| Households, farmers and village businesses buy individually and pay more | Slide 2 shows households only | **Gap** (B7). Add farmers and village businesses. |
| Brands and distributors cannot see rural demand | Slide 6 mentions the Village Demand Ledger; slide 4 has forecasting in one line | **Gap** (C2). Needs the AI slide. |
| Informal SHG group buying today | Slide 2 cycle diagram | OK |
| Costs: higher prices, travel time, online deals that never arrive | ₹, km and COD cards | OK after A1–A3 |
| Four actors: shopkeepers, distributors and brands, SHGs and panchayats, online sellers | Slide 2 lists all four. Slide 3 drops online sellers. | **Gap** (B6) |
| Market design fair and manipulation-resistant | Funded-commitment gate, uniform price, freeze, Never-Worse | Strong. Add the **simulation evidence** from the prototype (section 5). |
| The demand being forecast has never been recorded | Day-0 priors, Bayesian updates, target = P(pool reaches slab) | In the README, thin in the deck. Add to the AI slide. |
| Boundary: prices and allocations visible to every participant | Public append-only ledger | **State it in the problem's own words** on slide 3. |
| Boundary: each person commits only their own money | Per-household UPI block | **State it in the problem's own words**, and see A5. |
| Six field questions | Slide 7 | OK |
| Following the money: a village that can say what it will buy next month looks different from the distributor's chair | ₹49 distributor-side saving on slide 5 | **Thin.** Add a distributor-view panel: a forward-demand letter and a manifest. |

**Boundary line to add to slide 3, verbatim:**

> **Boundary 1: every price and allocation is on the public ledger, visible to every participant. Boundary 2: each household commits only its own money, in its own bank.**

---

## 5. Prototype v2: what to build, what to fake, and how to prove fairness

Rules to design for: the finale needs a **working prototype**, mostly judged on **technical strength and entrepreneurial potential**, and sandboxed or simulated integrations are fine **if disclosed**.

**Principle: deterministic core, agentic edge.** Money and price logic is plain tested code. Agents read ledger events and write messages and proposals. They never touch payments or prices, and an output validator rejects any number that is not in the ledger.

### 5.1 New ideas worth building (each ties to a line of the problem statement)

| Idea | Problem-statement line it answers | What the judges see |
|---|---|---|
| **Hash-chained public ledger with verifiable receipts** | "Prices and allocations visible to every participant" | Anyone scans a QR on a receipt and gets a "this entry is in the chain, nothing was altered" page. Tamper a row live and the chain breaks. |
| **Benchmark Truth Engine**: verified local benchmark = trimmed median of weekly hub price logs, receipts and spot checks, with an outlier test | "Fair and resistant to manipulation" (Never-Worse needs a benchmark nobody can inflate) | A hub tries to log an inflated price and is flagged. The ceiling moves only with the trimmed median. |
| **Slab breakpoints from pool-hit probability**, not guesses | "Demand has never been recorded" | The distributor sees P(pool reaches slab k) before bidding. |
| **Fairness property tests and an adversary simulator** (shill, holdout, whale, sybil, bid collusion) | "Fair and resistant to manipulation" | A results table: *N* random pools, 0 violations*. |
| **Four role views**: household, kirana hub, distributor, SHG read-only ledger | Four actors | One flow, four screens, one source of truth. |
| **Distributor console** with a forward-demand letter and a drop P&L | "Following the money" | The distributor's chair: a prepaid, pre-manifested drop, with before and after drop cost. |
| **Voice ordering** (closed list of about 20 products, spoken read-back) plus **SMS or IVR fallback** | Households with low literacy, feature phones | Speak in Hindi or Kannada, hear the order read back, confirm. |
| **Pool windows aligned to income events** (harvest, PM-KISAN instalment months; verify the dates) | Prepaying is hard on irregular income | The agent suggests when to open a pool. |
| **Forecast evaluation panel**: WAPE, bias, pinball loss and Brier score on a labelled **synthetic** backtest | "Demand never recorded" | Honest error bars, not a demo of "AI". |

### 5.2 Fairness properties to test (property-based, thousands of random pools)

1. Clearing price ≤ tier-1 ceiling ≤ verified local benchmark (Never-Worse).
2. One uniform price for every funded buyer in the pool.
3. Debit ≤ block, for every household.
4. Rationed units ≤ supplier cap, with pro-rata rationing and no negative allocation.
5. **Conservation of money**: debits = supplier payout + hub fee + platform fee + refunds, to the paisa.
6. After the freeze point, no withdrawal changes the clearing price.
7. A shill who commits unfunded units does not move the tier meter (funded-commitment gate).
8. Ledger replay: rebuilding state from events gives the same balances and the same hash head.

### 5.3 What is real and what is simulated (say this on the slide)

| Component | Status at the finale |
|---|---|
| Pool engine, clearing, rationing, ceilings | **Real code**, tested |
| Hash-chained ledger and receipt verification | **Real** |
| UPI Reserve Pay | **Sandbox PSP simulator** (block, partial debit, release, revoke). Disclosed. |
| Voice | Real ASR via a hosted Indic API or a small local model, closed-list matching. Disclosed. |
| Agents | Real, behind the validator. A rule-based fallback runs if the LLM API is unavailable. |
| Demand model | Real model, trained on **synthetic** history seeded from HCES priors. Disclosed as synthetic. |
| Distributor quote, field answers | **Not available yet.** Show the questionnaire and the plan. |

### 5.4 Plan to 27 December (32 days from today)

The hackathon rules say teams are four students; I assume four, split into engine, front end, intelligence and field and deck. Adjust if your team differs. **Check your end-semester exam dates against this plan.**

| Window | Engine and ledger | Front end | Intelligence | Deck, field and docs |
|---|---|---|---|---|
| **26 Nov – 2 Dec** | Pool engine, slab clearing, rationing, ledger, **property tests** | Household and hub screens (skeleton) | Demand priors from HCES, Gamma-Poisson updates | **Deck v2** (this audit applied), README fixes |
| **3 – 9 Dec** | Sandbox PSP simulator, OTP pickup, no-show settlement | Distributor console, SHG ledger view | Pool-hit probability, evaluation panel | Field plan: questions, consent, 20-household sample; ask for one distributor quote |
| **10 – 16 Dec** | Benchmark Truth Engine, adversary simulator | Voice flow and read-back | Agents and the output validator | Next-round deck with prototype screenshots |
| **17 – 23 Dec** | Hardening, replay, seed data | Polish, Kannada and Hindi strings | Backtests, error bars | Demo script, 3-minute and 7-minute versions |
| **24 – 26 Dec** | Feature freeze, offline demo mode | Dry runs | Dry runs | Q&A drill from section 6 |
| **27 Dec** | **Grand Finale, Bangalore Palace** | | | |

Deadline for the next shortlisting round is **not announced** on the hackathon timeline page. Do the deck first, because it is the only piece that can be due soon.

---

## 6. Questions judges are likely to ask, with answers

1. **Why would a household trust you with money?** The money never leaves their own bank account. Reserve Pay blocks it there and only the actual price is debited. If the pool misses its first slab, nothing is debited. *Payment-rail eligibility is an open question we list ourselves.*
2. **What stops someone faking demand to push the price down?** Only **funded** commitments count toward the meter. A shill who withdraws before the freeze lowers a public meter and everyone sees it. After the freeze, nobody can withdraw.
3. **Who decides the "village benchmark" that Never-Worse depends on?** Not us and not a supplier. It is the trimmed median of weekly hub price logs and receipts, with spot checks, and outliers are flagged.
4. **Why would a supplier bid?** One prepaid, pre-manifested drop and no credit cycle. We model drop cost falling from about 6% to 1.5% of invoice. *That is the assumption we most need a real distributor quote to confirm.*
5. **Why would the kirana cooperate?** The Make-Whole Rule: a 3% hub fee, topped up to a 5% ceiling if displaced margin is higher. If it still cannot make him whole, we keep his best sellers out of the pool.
6. **Is ₹58 to ₹136 a month enough to change behaviour?** Not by itself, and we say so. The pitch is time and fare saved, plus farm inputs where baskets are larger. Field question 6 measures the real threshold.
7. **Why not Meesho or Amazon?** About 24% of COD parcels fail against about 4% prepaid (Meesho, H1 FY26), and rural PINs often carry delivery surcharges. We replace many small COD parcels with one prepaid master carton to a hub. Rural-only failure rates are not published, so we test them.
8. **Where is the AI?** Pool-hit forecasting, Indic voice ordering and five ops agents. The agents read the ledger and write messages and proposals. They never touch payments or prices.
9. **What if the forecast is wrong?** The forecast sets expectations and slab breakpoints. It never moves money. We publish WAPE, bias, pinball loss and Brier score, and we do not claim a foundation-model baseline before about 26 cycles of data.
10. **How do you make money?** A 2% supplier-side fee (excluding GST), brand-discovery fees and the anonymised Village Demand Ledger (shared only where at least 10 households contribute). On grocery fees alone the conservative case needs about 81 clusters (one helper each), so we say it plainly.
11. **Has group buying worked before?** The only quantitative support I found is **simulated**: a 2022 IISc paper on farmer-collective procurement auctions finds about 6.2% (volume discounts) to 8.3% (combinatorial, 10% package discount) lower cost, with no field-measured savings. It matches our 6–10% range but is not proof. Field question 2 asks the villages themselves.
12. **What is regulated here?** Payments (is the supplier the merchant, or are we?), GST on invoices, food safety and legal metrology at the hub, agri-input licences (the hub only hands over), fertiliser price control (no discount on urea) and the DPDP Act 2023 for voice and purchase data. These are on slide 7 as open questions.

---

## 7. What I could not verify

| Item | Status |
|---|---|
| NPCI OC-228 | Read through a third-party summary (Complinity), not the circular. Dated 08-Oct-2025. Confirm against npci.org.in. |
| Reserve Pay limits (₹10,000, 90 days, ICICI and Axis only) | From one PSP's documentation (Pine Labs), which says the limits are expected to ease. |
| Meesho COD figures | Via ClickPost, citing Meesho's RHP. The research brief's 22.30% / 2.72% pair was not on the page I checked. |
| Rural-specific COD failure | **No published figure found.** |
| Kirana 91% | Redseer's own estimate, not audited. Page does not give a rural split. |
| Distance | Asher's 502,117 observations vs "over 600,000" villages in the same paper: the paper does not fully reconcile. |
| Every price, margin, cost and fee in section 3 | **Assumptions** (7% retail margin, 6% → 1.5% drop cost, 1.5% credit cost, ₹880 benchmark, ₹3,000 stipend, F = ₹1.5 L). Replace with pilot quotes. |
| The research brief itself | Contains at least one wrong claim (IndicConformer "30M"). Treat its other figures as unverified until checked. |

---

## 8. Sources

- Redseer, *Why India's mass grocery still leans on kirana stores*: https://redseer.com/reports/why-indias-mass-grocery-still-leans-on-kirana-stores/
- Tribune India coverage of the same report: https://www.tribuneindia.com/news/business/indias-mass-grocery-continues-to-rely-on-kiranas-report/
- ClickPost, *Cash on delivery statistics India* (cites Meesho RHP): https://www.clickpost.ai/blog/cash-on-delivery-statistics-india
- Asher, IZA 2016 conference paper (village-to-town distance): https://conference.iza.org/conference_files/GLMLICNetwork_2016/asher_s10281.pdf
- PIB, HCES 2023-24 release (MPCE): https://www.pib.gov.in/PressReleasePage.aspx?PRID=2088390
- Pine Labs, UPI Reserve Pay documentation: https://www.pinelabs.com/docs/online-payments/upi-reserve-pay
- Complinity summary of NPCI OC-228: https://complinity.com/legal-update/npci-issues-enhancements-in-upi-single-block-multiple-debits-upi-reserve-pay--20722/
- AI4Bharat IndicConformer 600M: https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual
- Hackathon rules and timeline: https://thegavshackathon.com/rules and https://thegavshackathon.com/timeline
- IISc, COMPASS 2022, procurement auctions for farmer collectives: https://eprints.iisc.ac.in/75003/1/ACM%20SIGCAS-SIGCHI_COMPASS%202022_F180472_696-700_2022.pdf
- Project documents: the research brief (`5.2PSresearchpaper.pdf`, Table 1 and Table 4) and `15RagsAndRiches.pdf`.
