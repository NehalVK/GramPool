# GramPool design system (v3)

This file is the source of truth for how every GramPool screen looks. The same values live in
`frontend/src/index.css` as CSS variables and Tailwind theme tokens. Pages use the token names, never raw values.

**How the direction was chosen.** UXKIN (the design-system library) was not connected in this session, so this
direction is **not** based on a comparison of real websites. It comes from the brief (villages anywhere in India,
three languages to start, smartphone users ordering for themselves and for neighbours on keypad phones, money held in
escrow) and from objects every household already knows: the yellow railway station board, the bank passbook, and
the rubber stamp. v3 keeps the look (village users asked for simplicity) and refines it for five interfaces.

## Principles

1. **Read it from across the room.** Household screens use 17 px body text, 48 px tap targets and one action per row.
2. **Three scripts, one voice.** Kannada, Devanagari and Latin are set in one type family (Anek) so that a
   word in any script has the same weight and height on the line.
3. **Spend boldness in one place.** The yellow board is the only loud element. It marks places and the shared
   truck: the village, the group meter and the truck. Everything else is quiet: white, ink, one blue.
4. **Money gets a stamp.** Every state of a household's money (Held, Released, Returned) is shown as a violet
   stamp, the way a bank or post office stamps a passbook. Violet is used for nothing else.
5. **Rows, not cards.** Products, orders and stock are lists of rows with clear columns. Boxes are only for
   things that are really separate (a sheet, a dialog, a board).
6. **Say what happens.** Buttons name the result ("Pay ₹1,212 into escrow", "Remove", "Send for review").
   No arrows in button text, no all-caps labels, no emoji.

## Color

| Token | Value | Role |
|---|---|---|
| `--ink` | `#14213D` | Body text and headings; text on the board |
| `--muted` | `#5B6573` | Secondary text, meta lines, placeholders (5.9:1 on white) |
| `--background` | `#FFFFFF` | Page background |
| `--surface` | `#F2F4F7` | Sunken areas: the app rail, table headers, input wells |
| `--border` | `#D9DEE5` | Hairlines between rows, input borders |
| `--primary` | `#0B5CAD` | Buttons, links, selected tabs, focus ring (6.7:1 on white) |
| `--primary-soft` | `#E7F0FA` | Selected row, active filter chip |
| `--board` | `#FFCB05` | Railway-board yellow: the place board, the truck meter fill, hub markers on maps, the truck. Always with `--ink` text (10.5:1) |
| `--board-soft` | `#FFF4CC` | Board tint for "this is the shared truck" panels |
| `--stamp` | `#5B2E91` | Money-state stamps only (Held, Released, Returned, Refunded) |
| `--success` | `#11795A` | Saving vs the village shop, "fine", confirmed |
| `--warning` | `#B45309` | Needs a decision, closes soon, low stock |
| `--danger` | `#C0392B` | Errors, failed checks, damaged goods |

No dark mode: the household app is used outdoors in daylight on low-end phones.

## Typography

Family: **Anek** (Ek Type), variable weight. `Anek Latin` for Latin, `Anek Kannada` and `Anek Devanagari` for the
two Indian scripts, self-hosted from `@fontsource-variable`, with Noto Sans as a fallback.
Numbers use tabular figures (`font-variant-numeric: tabular-nums`) wherever amounts line up.

| Step | Size / line height | Weight | Use |
|---|---|---|---|
| `display` | 38 / 44 | 700 | The board name, the amount you pay |
| `h1` | 30 / 36 | 700 | Page title |
| `h2` | 24 / 30 | 650 | Section title |
| `h3` | 20 / 26 | 600 | Row title, sheet title |
| `body-lg` | 17 / 26 | 450 | Household body text |
| `body` | 15 / 22 | 450 | Console body text |
| `small` | 13 / 18 | 500 | Meta lines, table captions |

Lines stay under 72 characters. Sentence case everywhere.

## Spacing and layout

4 px base: 4, 8, 12, 16, 20, 24, 32, 40, 56. Sections are 32 px apart; rows have 12–16 px vertical padding.

- **Household app**: mobile first, content column up to 560 px. Bottom tab bar on phones
  (Home, Shop, Cart, Orders, Account); a left rail from 1024 px. The cart is always one tap away.
- **Helper app**: the same phone layout as the household app, with a People tab; each person opens their own
  shop, cart and orders.
- **Seller portal, hub desk and admin console**: desktop first, left navigation (the hub desk is also used on a
  phone in the truck), content up to 1280 px; tables collapse to stacked rows below 768 px.
- Text and numbers are left aligned; amounts are right aligned in their column.

## Shape and depth

Radius: 6 px for controls (buttons, inputs, chips), 12 px for sheets and dialogs, 4 px for the board.
One shadow, for things that float (sheets, the cart bar, menus): `0 8px 24px rgba(20,33,61,.12)`.
Rows and panels have no shadow; a 1 px `--border` separates them.

## Components

- **Board**: yellow plate, ink text, 4 px radius, a 2 px ink inner rule 3 px from the edge. Shows a place in
  up to three scripts stacked (Kannada, Hindi, English), like a station name board.
- **Stamp**: violet text and double violet border, 4 px radius, rotated −3°, sentence case: "Held in escrow",
  "Released", "Returned ₹250".
- **Buttons**: primary (blue fill, white text), secondary (white, blue border and text), quiet (blue text only),
  danger (red text, used for Remove and Withdraw). States: hover darkens 8%, focus shows a 3 px blue ring with
  2 px offset, disabled is 45% opacity with no pointer.
- **Quantity stepper**: − value + in one 48 px tall control; at 1 the minus becomes a bin icon that removes the line.
- **Product row**: pack glyph, brand in bold, product and variant, pack size and specs on one meta line,
  price block on the right (pool price now, at most, village shop), then the stepper.
- **Search**: one field, results grouped by product type; when more than one brand or pack fits, the app
  asks "Which one?" and never picks for the household.
- **Tabs**: underline style, blue 2 px underline for the active tab.
- **Inputs**: 44 px tall, 6 px radius, `--surface` fill, label above, help text below, error in `--danger`.

## Imagery and icons

One icon set: lucide, 1.75 px stroke. No product photos or brand logos: brand names appear as text only. Products
show a picture on a tinted square: the fruit or vegetable itself, or a plain drawing of its pack (pouch, tin, jar,
bottle, bag, sack, packet, box) with what is inside showing through a window, shared by every brand of that product
(`tools/product_pictures/make.py`; the lucide glyph stays as the fallback). Sizes: 48 px in the cart and orders,
64 px in shop lists, 112 px on the product page. Product names start with the product's emoji (🍅 Tomato), drawn
only where the name is shown, never in speech or SMS; emoji too new for the phone fall back or are left out.
Category tiles use an icon and the name in the household's language.

## Maps and motion (v3)

- **Maps**: Google Maps when a key is set, else OpenStreetMap through Leaflet, else a plain plan view (offline).
  Houses are small dots, one colour per group from a 12-colour set that stays the same for a group label; grey for a
  house with no paid order; ink for a house whose bag is on a truck. Group circles are green when ready and amber while
  filling. Hubs are yellow board markers; trucks are the truck glyph. A house that just joined a group pulses for a
  few seconds.
- **Motion**: one moment only, the small truck that drives left to right while the site loads (it stands still when
  the person asks for reduced motion). Everything else changes without animation, except a house's pulse on the map.
- **Steps**: the hub desk shows each truck's four steps (goods arrive, pack and seal, load, deliver) as numbered
  tiles, because they really are a sequence; done steps turn green, the current one is ink.
