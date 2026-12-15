/** The seller's own console: only this seller's business, products, orders, stock and money. */
import { Banknote, Building2, Camera, Check, ClipboardList, LayoutDashboard, Package, Plus, ScanBarcode, Truck, Warehouse, X } from "lucide-react";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Field, Notice, Spinner } from "@/components/common";
import { ConsoleShell, PageTitle, Panel, Stat } from "@/components/Shell";
import { EmptyState, ProductEmoji } from "@/components/kit";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Table, TBody, TD, TH, THead, TR } from "@/components/ui/misc";
import { get, patch, post } from "@/lib/api";
import { explain, useAuth } from "@/lib/auth";
import { inr, plainCase, when } from "@/lib/format";
import { C, dict, useLang, useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { withEmoji } from "@/lib/productEmoji";
import { cn } from "@/lib/utils";

const W = dict({
  overview: ["Overview", "ಸಾರಾಂಶ", "सारांश"],
  products: ["Products", "ಉತ್ಪನ್ನಗಳು", "उत्पाद"],
  orders: ["Purchase orders", "ಖರೀದಿ ಆದೇಶಗಳು", "खरीद आदेश"],
  stock: ["Stock at the hub", "ಹಬ್‌ನಲ್ಲಿನ ದಾಸ್ತಾನು", "हब पर स्टॉक"],
  payouts: ["Payouts", "ಪಾವತಿಗಳು", "भुगतान"],
  business: ["Business details", "ವ್ಯಾಪಾರ ವಿವರಗಳು", "व्यवसाय विवरण"],
  st_draft: ["Not yet sent for review", "ಇನ್ನೂ ಪರಿಶೀಲನೆಗೆ ಕಳುಹಿಸಿಲ್ಲ", "अभी समीक्षा के लिए नहीं भेजा"],
  st_submitted: ["Waiting for GramPool's review", "GramPool ಪರಿಶೀಲನೆಗೆ ಕಾಯುತ್ತಿದೆ", "GramPool की समीक्षा का इंतज़ार"],
  st_approved: ["Approved: your live products can be ordered", "ಅನುಮೋದಿತ: ನಿಮ್ಮ ಲೈವ್ ಉತ್ಪನ್ನಗಳನ್ನು ಆರ್ಡರ್ ಮಾಡಬಹುದು",
    "स्वीकृत: आपके लाइव उत्पाद ऑर्डर हो सकते हैं"],
  st_rejected: ["Not approved: fix the details and send again", "ಅನುಮೋದನೆ ಇಲ್ಲ: ವಿವರ ಸರಿಪಡಿಸಿ ಮತ್ತೆ ಕಳುಹಿಸಿ",
    "स्वीकृत नहीं: विवरण ठीक करके फिर भेजें"],
  ck_business: ["Business name, contact and address", "ವ್ಯಾಪಾರದ ಹೆಸರು, ಸಂಪರ್ಕ ಮತ್ತು ವಿಳಾಸ", "व्यवसाय का नाम, संपर्क और पता"],
  ck_gst: ["GSTIN, or why you do not need one", "GSTIN, ಅಥವಾ ಏಕೆ ಬೇಡ", "GSTIN, या क्यों ज़रूरी नहीं"],
  ck_fssai: ["FSSAI licence (for food)", "FSSAI ಪರವಾನಗಿ (ಆಹಾರಕ್ಕೆ)", "FSSAI लाइसेंस (खाने के लिए)"],
  ck_bank: ["Bank account for payouts", "ಪಾವತಿಗೆ ಬ್ಯಾಂಕ್ ಖಾತೆ", "भुगतान के लिए बैंक खाता"],
  ck_agreement: ["Seller agreement accepted", "ಮಾರಾಟಗಾರ ಒಪ್ಪಂದ ಒಪ್ಪಲಾಗಿದೆ", "विक्रेता समझौता स्वीकार"],
  ck_listing: ["At least one product listed", "ಕನಿಷ್ಠ ಒಂದು ಉತ್ಪನ್ನ ಪಟ್ಟಿ", "कम से कम एक उत्पाद"],
  submit: ["Send for review", "ಪರಿಶೀಲನೆಗೆ ಕಳುಹಿಸಿ", "समीक्षा के लिए भेजें"],
  listings: ["Products listed", "ಪಟ್ಟಿ ಮಾಡಿದ ಉತ್ಪನ್ನ", "सूचीबद्ध उत्पाद"],
  openOrders: ["Orders to deliver", "ತಲುಪಿಸಬೇಕಾದ ಆದೇಶ", "देने वाले आदेश"],
  due: ["Payout due", "ಬಾಕಿ ಪಾವತಿ", "बकाया भुगतान"],
  paid: ["Paid so far", "ಇಲ್ಲಿಯವರೆಗೆ ಪಾವತಿ", "अब तक भुगतान"],
  demand: ["Paid orders waiting for your products", "ನಿಮ್ಮ ಉತ್ಪನ್ನಗಳಿಗೆ ಕಾಯುತ್ತಿರುವ ಪಾವತಿಯಾದ ಆರ್ಡರ್",
    "आपके उत्पादों के लिए भुगतान किए ऑर्डर इंतज़ार में"],
  noDemand: ["No paid orders waiting yet", "ಇನ್ನೂ ಕಾಯುತ್ತಿರುವ ಆರ್ಡರ್ ಇಲ್ಲ", "अभी कोई ऑर्डर इंतज़ार में नहीं"],
  units: ["Packs", "ಪ್ಯಾಕ್", "पैक"],
  hub: ["Hub", "ಹಬ್", "हब"],
  addProduct: ["Add a product", "ಉತ್ಪನ್ನ ಸೇರಿಸಿ", "उत्पाद जोड़ें"],
  existing: ["A pack already in the shop", "ಅಂಗಡಿಯಲ್ಲಿ ಈಗಿರುವ ಪ್ಯಾಕ್", "दुकान में पहले से मौजूद पैक"],
  newPack: ["A new pack", "ಹೊಸ ಪ್ಯಾಕ್", "नया पैक"],
  findPack: ["Find the pack", "ಪ್ಯಾಕ್ ಹುಡುಕಿ", "पैक खोजें"],
  kindOf: ["Kind of product", "ಉತ್ಪನ್ನದ ಪ್ರಕಾರ", "उत्पाद का प्रकार"],
  brand: ["Brand", "ಬ್ರ್ಯಾಂಡ್", "ब्रांड"],
  variant: ["Variant", "ವಿಧ", "किस्म"],
  pack: ["Pack, like 1 kg packet", "ಪ್ಯಾಕ್, ಉದಾ: 1 ಕೆಜಿ ಪ್ಯಾಕೆಟ್", "पैक, जैसे 1 किलो पैकेट"],
  grams: ["Shipping weight (grams)", "ಸಾಗಣೆ ತೂಕ (ಗ್ರಾಂ)", "भेजने का वज़न (ग्राम)"],
  mrp: ["MRP (₹)", "ಎಂಆರ್‌ಪಿ (₹)", "एमआरपी (₹)"],
  local: ["Price at the village shop (₹)", "ಊರ ಅಂಗಡಿ ಬೆಲೆ (₹)", "गाँव की दुकान की कीमत (₹)"],
  localHint: ["GramPool checks this against photos and receipts before your new pack goes live.",
    "ನಿಮ್ಮ ಹೊಸ ಪ್ಯಾಕ್ ಲೈವ್ ಆಗುವ ಮೊದಲು GramPool ಇದನ್ನು ಫೋಟೋ ಮತ್ತು ರಸೀದಿಗಳೊಂದಿಗೆ ಪರಿಶೀಲಿಸುತ್ತದೆ.",
    "आपका नया पैक लाइव होने से पहले GramPool इसे फ़ोटो और रसीदों से जाँचता है."],
  maker: ["Maker or packer", "ತಯಾರಕರು ಅಥವಾ ಪ್ಯಾಕರ್", "निर्माता या पैकर"],
  shelf: ["Shelf life (days)", "ಬಾಳಿಕೆ (ದಿನಗಳು)", "शेल्फ़ लाइफ़ (दिन)"],
  price1: ["Your price per pack, delivered to the hub (Tier 1) ₹", "ಹಬ್‌ಗೆ ತಲುಪಿಸಿದ ಪ್ರತಿ ಪ್ಯಾಕ್ ಬೆಲೆ (ಹಂತ 1) ₹",
    "हब तक पहुँचाकर प्रति पैक कीमत (स्तर 1) ₹"],
  price2: ["Bigger truck (Tier 2) ₹, optional", "ದೊಡ್ಡ ಲಾರಿ (ಹಂತ 2) ₹, ಐಚ್ಛಿಕ", "बड़ा ट्रक (स्तर 2) ₹, वैकल्पिक"],
  price3: ["Largest truck (Tier 3) ₹, optional", "ಅತಿ ದೊಡ್ಡ ಲಾರಿ (ಹಂತ 3) ₹, ಐಚ್ಛಿಕ", "सबसे बड़ा ट्रक (स्तर 3) ₹, वैकल्पिक"],
  tierRule: ["Prices for bigger trucks must be the same as Tier 1 or lower.", "ದೊಡ್ಡ ಲಾರಿಯ ಬೆಲೆ ಹಂತ 1 ರಷ್ಟೇ ಅಥವಾ ಕಡಿಮೆ ಇರಬೇಕು.",
    "बड़े ट्रक की कीमत स्तर 1 जितनी या कम होनी चाहिए."],
  check: ["What households would pay", "ಮನೆಗಳು ಕೊಡುವುದು", "घर कितना देंगे"],
  tier: ["Tier {n}", "ಹಂತ {n}", "स्तर {n}"],
  atMost: ["At most", "ಹೆಚ್ಚೆಂದರೆ", "ज़्यादा से ज़्यादा"],
  passes: ["Below the village shop", "ಊರ ಅಂಗಡಿಗಿಂತ ಕಡಿಮೆ", "गाँव की दुकान से कम"],
  fails: ["Too high", "ತುಂಬಾ ಹೆಚ್ಚು", "बहुत ज़्यादा"],
  maxAsk: ["You can ask at most {max} at Tier 1.", "ಹಂತ 1 ರಲ್ಲಿ ಹೆಚ್ಚೆಂದರೆ {max} ಕೇಳಬಹುದು.", "स्तर 1 पर ज़्यादा से ज़्यादा {max} माँग सकते हैं."],
  cap: ["Most packs per truck", "ಪ್ರತಿ ಲಾರಿಗೆ ಹೆಚ್ಚೆಂದರೆ ಪ್ಯಾಕ್", "प्रति ट्रक ज़्यादा से ज़्यादा पैक"],
  lead: ["Days you need to deliver to the hub", "ಹಬ್‌ಗೆ ತಲುಪಿಸಲು ಬೇಕಾದ ದಿನ", "हब तक पहुँचाने के दिन"],
  howDeliver: ["How you deliver", "ಹೇಗೆ ತಲುಪಿಸುತ್ತೀರಿ", "कैसे पहुँचाएँगे"],
  toOrder: ["Made to order: after each truck is confirmed", "ಆರ್ಡರ್ ಪ್ರಕಾರ: ಪ್ರತಿ ಲಾರಿ ಖಚಿತವಾದ ನಂತರ", "ऑर्डर पर: हर ट्रक पक्का होने के बाद"],
  hubStock: ["Stock at the hub (consignment)", "ಹಬ್‌ನಲ್ಲಿ ದಾಸ್ತಾನು (ಕನ್ಸೈನ್‌ಮೆಂಟ್)", "हब पर स्टॉक (कंसाइनमेंट)"],
  hubStockHint: ["Your stock stays yours until a paid order takes it. Storage 0.5% per 15 days; unsold stock comes back after 90 days.",
    "ಪಾವತಿಯಾದ ಆರ್ಡರ್ ತೆಗೆದುಕೊಳ್ಳುವವರೆಗೆ ದಾಸ್ತಾನು ನಿಮ್ಮದೇ. ಸಂಗ್ರಹ 15 ದಿನಕ್ಕೆ 0.5%; ಮಾರಾಟವಾಗದ್ದು 90 ದಿನದ ನಂತರ ವಾಪಸ್.",
    "पैसे वाले ऑर्डर तक स्टॉक आपका रहता है. भंडारण 15 दिन पर 0.5%; बिना बिका स्टॉक 90 दिन बाद वापस."],
  saveListing: ["Save product", "ಉತ್ಪನ್ನ ಉಳಿಸಿ", "उत्पाद सहेजें"],
  status_live: ["Live", "ಲೈವ್", "लाइव"],
  status_review: ["In review", "ಪರಿಶೀಲನೆಯಲ್ಲಿ", "समीक्षा में"],
  status_paused: ["Paused", "ವಿರಾಮ", "रुका"],
  status_rejected: ["Not approved", "ಅನುಮೋದನೆ ಇಲ್ಲ", "स्वीकृत नहीं"],
  pause: ["Pause", "ವಿರಾಮ", "रोकें"],
  resume: ["Resume", "ಮುಂದುವರಿಸಿ", "फिर शुरू करें"],
  noListings: ["No products yet", "ಇನ್ನೂ ಉತ್ಪನ್ನ ಇಲ್ಲ", "अभी कोई उत्पाद नहीं"],
  confirm: ["Confirm", "ದೃಢೀಕರಿಸಿ", "पुष्टि करें"],
  po_sent: ["New: please confirm", "ಹೊಸದು: ದೃಢೀಕರಿಸಿ", "नया: पुष्टि करें"],
  po_confirmed: ["Confirmed: deliver to the hub", "ದೃಢೀಕರಿಸಲಾಗಿದೆ: ಹಬ್‌ಗೆ ತಲುಪಿಸಿ", "पुष्टि हुई: हब तक पहुँचाएँ"],
  po_received: ["Received at the hub", "ಹಬ್‌ನಲ್ಲಿ ಸ್ವೀಕರಿಸಲಾಗಿದೆ", "हब पर मिला"],
  truckRun: ["Truck {n}", "ಲಾರಿ {n}", "ट्रक {n}"],
  noOrders: ["No purchase orders yet", "ಇನ್ನೂ ಖರೀದಿ ಆದೇಶ ಇಲ್ಲ", "अभी कोई खरीद आदेश नहीं"],
  sendStock: ["Send stock to a hub", "ಹಬ್‌ಗೆ ದಾಸ್ತಾನು ಕಳುಹಿಸಿ", "हब को स्टॉक भेजें"],
  chooseHub: ["Hub", "ಹಬ್", "हब"],
  bestBefore: ["Best before", "ಇದಕ್ಕೂ ಮೊದಲು ಬಳಸಿ", "इससे पहले इस्तेमाल करें"],
  arrivesIn: ["Arrives in (hours)", "ತಲುಪುವ ಸಮಯ (ಗಂಟೆ)", "पहुँचने में (घंटे)"],
  vehicle: ["Vehicle number", "ವಾಹನ ಸಂಖ್ಯೆ", "गाड़ी नंबर"],
  send: ["Send", "ಕಳುಹಿಸಿ", "भेजें"],
  onShelf: ["On shelf", "ಶೆಲ್ಫ್‌ನಲ್ಲಿ", "शेल्फ़ पर"],
  reserved: ["Reserved", "ಕಾಯ್ದಿರಿಸಿದ", "आरक्षित"],
  picked: ["Sold", "ಮಾರಾಟ", "बिका"],
  returnBy: ["Back by", "ವಾಪಸ್ ದಿನ", "वापसी तक"],
  noStock: ["No stock at a hub", "ಹಬ್‌ನಲ್ಲಿ ದಾಸ್ತಾನು ಇಲ್ಲ", "हब पर कोई स्टॉक नहीं"],
  needHubListing: ["To send stock, set a live product to “Stock at the hub”.", "ದಾಸ್ತಾನು ಕಳುಹಿಸಲು, ಲೈವ್ ಉತ್ಪನ್ನವನ್ನು “ಹಬ್‌ನಲ್ಲಿ ದಾಸ್ತಾನು” ಮಾಡಿ.",
    "स्टॉक भेजने के लिए किसी लाइव उत्पाद को “हब पर स्टॉक” करें."],
  gross: ["Goods", "ಸಾಮಾನು", "सामान"],
  storage: ["Storage fee", "ಸಂಗ್ರಹ ಶುಲ್ಕ", "भंडारण शुल्क"],
  net: ["You get", "ನಿಮಗೆ", "आपको मिलेगा"],
  pay_due: ["Due", "ಬಾಕಿ", "बकाया"],
  pay_paid: ["Paid", "ಪಾವತಿಯಾಗಿದೆ", "भुगतान हुआ"],
  noPayouts: ["No payouts yet", "ಇನ್ನೂ ಪಾವತಿ ಇಲ್ಲ", "अभी कोई भुगतान नहीं"],
  payoutNote: ["Paid two days after the households on a truck confirm their bags.", "ಲಾರಿಯ ಮನೆಗಳು ಚೀಲ ದೃಢೀಕರಿಸಿದ ಎರಡು ದಿನಗಳ ನಂತರ ಪಾವತಿ.",
    "ट्रक के घर थैले की पुष्टि करें, उसके दो दिन बाद भुगतान."],
  legalName: ["Legal name", "ಕಾನೂನು ಹೆಸರು", "कानूनी नाम"],
  contact: ["Contact person", "ಸಂಪರ್ಕ ವ್ಯಕ್ತಿ", "संपर्क व्यक्ति"],
  address: ["Address", "ವಿಳಾಸ", "पता"],
  gstin: ["GSTIN", "ಜಿಎಸ್‌ಟಿಐಎನ್", "जीएसटीआईएन"],
  gstNote: ["No GSTIN? Say why", "GSTIN ಇಲ್ಲವೇ? ಏಕೆ ಎಂದು ಹೇಳಿ", "GSTIN नहीं? कारण बताएँ"],
  fssai: ["FSSAI number (14 digits)", "FSSAI ಸಂಖ್ಯೆ (14 ಅಂಕಿ)", "FSSAI नंबर (14 अंक)"],
  pan: ["PAN (only the last 4 are kept)", "ಪ್ಯಾನ್ (ಕೊನೆಯ 4 ಮಾತ್ರ ಉಳಿಸಲಾಗುತ್ತದೆ)", "पैन (केवल आखिरी 4 रखे जाते हैं)"],
  bank: ["Bank account number", "ಬ್ಯಾಂಕ್ ಖಾತೆ ಸಂಖ್ಯೆ", "बैंक खाता नंबर"],
  ifsc: ["IFSC", "ಐಎಫ್‌ಎಸ್‌ಸಿ", "आईएफ़एससी"],
  ifscOk: ["{bank} · {branch} branch, {place}", "{bank} · {branch} ಶಾಖೆ, {place}", "{bank} · {branch} शाखा, {place}"],
  ifscUnknown: ["This IFSC is not in RBI's list of bank branches", "ಈ IFSC ಆರ್‌ಬಿಐ ಶಾಖೆಗಳ ಪಟ್ಟಿಯಲ್ಲಿ ಇಲ್ಲ", "यह IFSC आरबीआई की शाखा सूची में नहीं है"],
  ifscLater: ["Bank check is not available right now; it is checked again when you save.", "ಬ್ಯಾಂಕ್ ಪರಿಶೀಲನೆ ಈಗ ಲಭ್ಯವಿಲ್ಲ; ಉಳಿಸಿದಾಗ ಮತ್ತೆ ಪರಿಶೀಲಿಸಲಾಗುತ್ತದೆ.",
    "बैंक जाँच अभी उपलब्ध नहीं; सेव करने पर फिर जाँची जाएगी."],
  ifscSource: ["Bank branch from RBI's list (Razorpay IFSC)", "ಆರ್‌ಬಿಐ ಪಟ್ಟಿಯಿಂದ ಬ್ಯಾಂಕ್ ಶಾಖೆ (Razorpay IFSC)", "आरबीआई सूची से बैंक शाखा (Razorpay IFSC)"],
  barcode: ["Barcode on the pack (optional)", "ಪ್ಯಾಕ್ ಮೇಲಿನ ಬಾರ್‌ಕೋಡ್ (ಐಚ್ಛಿಕ)", "पैक पर बारकोड (वैकल्पिक)"],
  barcodeHint: ["The 13 digits under the stripes. We fill in what we can find.", "ಗೆರೆಗಳ ಕೆಳಗಿನ 13 ಅಂಕಿಗಳು. ಸಿಕ್ಕಿದ್ದನ್ನು ತುಂಬುತ್ತೇವೆ.",
    "धारियों के नीचे के 13 अंक. जो मिलेगा वह भर देंगे."],
  lookUp: ["Look up", "ಹುಡುಕಿ", "खोजें"],
  scan: ["Scan", "ಸ್ಕ್ಯಾನ್", "स्कैन"],
  scanTitle: ["Point the camera at the barcode", "ಕ್ಯಾಮೆರಾವನ್ನು ಬಾರ್‌ಕೋಡ್ ಕಡೆ ಹಿಡಿಯಿರಿ", "कैमरा बारकोड की ओर करें"],
  noCamera: ["The camera could not be opened. Type the number instead.", "ಕ್ಯಾಮೆರಾ ತೆರೆಯಲಿಲ್ಲ. ಸಂಖ್ಯೆಯನ್ನು ಟೈಪ್ ಮಾಡಿ.", "कैमरा नहीं खुला. नंबर टाइप करें."],
  bcFound: ["Found: {name}", "ಸಿಕ್ಕಿತು: {name}", "मिला: {name}"],
  bcFilled: ["Brand, name and pack size were filled in. Check them before saving.", "ಬ್ರ್ಯಾಂಡ್, ಹೆಸರು, ಪ್ಯಾಕ್ ತುಂಬಲಾಗಿದೆ. ಉಳಿಸುವ ಮೊದಲು ಪರಿಶೀಲಿಸಿ.",
    "ब्रांड, नाम और पैक भर दिए गए. सेव करने से पहले जाँचें."],
  bcNotFound: ["This barcode is not in Open Food Facts yet. Fill in the details by hand.", "ಈ ಬಾರ್‌ಕೋಡ್ Open Food Facts ನಲ್ಲಿ ಇನ್ನೂ ಇಲ್ಲ. ವಿವರ ಕೈಯಾರೆ ತುಂಬಿ.",
    "यह बारकोड अभी Open Food Facts में नहीं है. विवरण खुद भरें."],
  bcBad: ["That is not a valid barcode number. Check the digits.", "ಇದು ಸರಿಯಾದ ಬಾರ್‌ಕೋಡ್ ಸಂಖ್ಯೆ ಅಲ್ಲ. ಅಂಕಿಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.", "यह सही बारकोड नंबर नहीं है. अंक जाँचें."],
  bcDown: ["The product lookup is not available right now.", "ಉತ್ಪನ್ನ ಹುಡುಕಾಟ ಈಗ ಲಭ್ಯವಿಲ್ಲ.", "उत्पाद खोज अभी उपलब्ध नहीं है."],
  bcSource: ["Product data: Open Food Facts (ODbL)", "ಉತ್ಪನ್ನ ಮಾಹಿತಿ: Open Food Facts (ODbL)", "उत्पाद जानकारी: Open Food Facts (ODbL)"],
  agree: ["I accept the GramPool seller agreement: my prices are delivered to the hub, my pack labels are true, and payouts are only for goods households confirm.",
    "GramPool ಮಾರಾಟಗಾರ ಒಪ್ಪಂದ ಒಪ್ಪುತ್ತೇನೆ: ನನ್ನ ಬೆಲೆ ಹಬ್‌ವರೆಗೆ, ಪ್ಯಾಕ್ ಮಾಹಿತಿ ಸತ್ಯ, ಮನೆಗಳು ದೃಢೀಕರಿಸಿದ ಸಾಮಾನಿಗೆ ಮಾತ್ರ ಪಾವತಿ.",
    "मैं GramPool विक्रेता समझौता स्वीकार करता/करती हूँ: मेरी कीमत हब तक, पैक की जानकारी सच, भुगतान केवल पुष्टि किए सामान का."],
  onFile: ["on file: …{x}", "ದಾಖಲೆಯಲ್ಲಿ: …{x}", "रिकॉर्ड में: …{x}"],
  name: ["Product", "ಉತ್ಪನ್ನ", "उत्पाद"],
  status: ["Status", "ಸ್ಥಿತಿ", "स्थिति"],
  prices: ["Prices (T1/T2/T3)", "ಬೆಲೆ (ಹಂ1/2/3)", "कीमत (स्त1/2/3)"],
});

export default function SellerApp() {
  const t = useT(W);
  const { me } = useAuth();
  const nav = [
    { to: "/seller", label: t("overview"), icon: LayoutDashboard, end: true },
    { to: "/seller/products", label: t("products"), icon: Package },
    { to: "/seller/orders", label: t("orders"), icon: ClipboardList },
    { to: "/seller/stock", label: t("stock"), icon: Warehouse },
    { to: "/seller/payouts", label: t("payouts"), icon: Banknote },
    { to: "/seller/business", label: t("business"), icon: Building2 },
  ];
  return (
    <ConsoleShell nav={nav} title={me?.seller?.name ?? "GramPool"} sub={me?.name}>
      <Routes>
        <Route index element={<Overview />} />
        <Route path="products" element={<Products />} />
        <Route path="products/new" element={<NewListing />} />
        <Route path="orders" element={<Orders />} />
        <Route path="stock" element={<Stock />} />
        <Route path="payouts" element={<Payouts />} />
        <Route path="business" element={<Business />} />
        <Route path="*" element={<Navigate to="/seller" replace />} />
      </Routes>
    </ConsoleShell>
  );
}

function useSeller() {
  const { lang } = useLang();
  const [s, setS] = useState<any>(null);
  const load = useCallback(() => get("/api/seller/me").then(setS).catch(() => {}), []);
  usePoll(load, 30000, [lang]);
  useLive(() => load());
  return { s, load };
}

function StateBadge({ state }: { state: string }) {
  const t = useT(W);
  const tone = { approved: "bg-success-soft text-success", submitted: "bg-primary-soft text-primary", rejected: "bg-danger-soft text-destructive",
    draft: "bg-warning-soft text-warning" }[state] ?? "bg-surface";
  return <span className={cn("rounded px-2 py-1 font-semibold", tone)}>{t(`st_${state}` as keyof typeof W)}</span>;
}

function Overview() {
  const t = useT(W);
  const { lang } = useLang();
  const { s, load } = useSeller();
  const nav = useNavigate();
  if (!s) return <Spinner />;
  const ready = s.checklist.every((c: any) => c.done);
  return (
    <div className="space-y-4">
      <PageTitle action={<Button onClick={() => nav("/seller/products/new")}><Plus className="h-4 w-4" />{t("addProduct")}</Button>}>{s.name}</PageTitle>
      <div className="flex flex-wrap items-center gap-3"><StateBadge state={s.state} />{s.review_note ? <span className="text-muted-foreground">{s.review_note}</span> : null}</div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={t("listings")} value={s.counts.listings} />
        <Stat label={t("openOrders")} value={s.counts.open_orders} tone={s.counts.open_orders ? "warn" : undefined} />
        <Stat label={t("due")} value={inr(s.counts.due_rs)} />
        <Stat label={t("paid")} value={inr(s.counts.paid_rs)} tone="ok" />
      </div>
      {s.state !== "approved" ? (
        <Panel title={t("submit")}>
          <ul className="mb-3 space-y-1.5">
            {s.checklist.map((c: any) => (
              <li key={c.key} className="flex items-center gap-2">
                <span className={cn("grid h-5 w-5 shrink-0 place-items-center rounded-full text-[12px] font-bold text-white", c.done ? "bg-success" : "bg-input")} aria-hidden>{c.done ? "✓" : ""}</span>
                {t(`ck_${c.key}` as keyof typeof W)}
              </li>
            ))}
          </ul>
          <Button disabled={!ready || s.state === "submitted"} onClick={async () => {
            try { await post("/api/seller/submit"); load(); } catch (e) { toast.error(explain(e, lang)); }
          }}>{t("submit")}</Button>
        </Panel>
      ) : null}
      <Panel title={t("demand")}>
        {s.demand.length ? (
          <Table><THead><TR><TH>{t("name")}</TH><TH>{t("hub")}</TH><TH className="text-right">{t("units")}</TH></TR></THead>
            <TBody>{s.demand.map((d: any) => <TR key={d.sku_id + d.hub}><TD><ProductEmoji type={d.type_id} />{d.name}</TD><TD>{d.hub}</TD><TD className="text-right num">{d.units_waiting}</TD></TR>)}</TBody>
          </Table>
        ) : <p className="text-muted-foreground">{t("noDemand")}</p>}
      </Panel>
    </div>
  );
}

function Products() {
  const t = useT(W);
  const { lang } = useLang();
  const nav = useNavigate();
  const [rows, setRows] = useState<any[] | null>(null);
  const load = useCallback(() => get("/api/seller/listings").then((r) => setRows(r.listings)).catch(() => {}), []);
  usePoll(load, 30000, [lang]);
  const toggle = async (r: any) => {
    try {
      await patch(`/api/seller/listings/${r.id}`, { pause: r.status !== "paused" });
      load();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  return (
    <div className="space-y-4">
      <PageTitle action={<Button onClick={() => nav("/seller/products/new")}><Plus className="h-4 w-4" />{t("addProduct")}</Button>}>{t("products")}</PageTitle>
      {!rows ? <Spinner /> : !rows.length ? <EmptyState title={t("noListings")} /> : (<>
        <ul className="space-y-2 md:hidden">
          {rows.map((r) => (
            <li key={r.id} className="rounded-md border bg-white p-3">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="font-semibold"><ProductEmoji type={r.type_id} />{r.name}</div>
                  <div className="text-small text-muted-foreground">{r.pack} · {r.delivery === "hub_stock" ? t("hubStock") : t("toOrder")}</div>
                </div>
                <Badge className="shrink-0">{t(`status_${r.status}` as keyof typeof W)}</Badge>
              </div>
              <dl className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1.5 text-small">
                <div className="col-span-2"><dt className="text-muted-foreground">{t("prices")}</dt>
                  <dd className="font-semibold num">{r.prices_rs.map((p: number) => inr(p, { paise: true })).join(" / ")}</dd></div>
                <div><dt className="text-muted-foreground">{t("atMost")}</dt><dd className="font-semibold num">{inr(r.ceiling_rs)}</dd></div>
                <div><dt className="text-muted-foreground">{t("local")}</dt><dd className="font-semibold num">{inr(r.local_rs)}</dd></div>
              </dl>
              {["live", "paused"].includes(r.status) ? (
                <Button variant="outline" className="mt-3 w-full" onClick={() => toggle(r)}>{r.status === "paused" ? t("resume") : t("pause")}</Button>
              ) : null}
            </li>
          ))}
        </ul>
        <div className="hidden overflow-x-auto rounded-md border bg-white md:block">
          <Table>
            <THead><TR><TH>{t("name")}</TH><TH>{t("status")}</TH><TH className="text-right">{t("prices")}</TH><TH className="text-right">{t("atMost")}</TH>
              <TH className="text-right">{t("local")}</TH><TH>{t("howDeliver")}</TH><TH /></TR></THead>
            <TBody>
              {rows.map((r) => (
                <TR key={r.id}>
                  <TD><div className="font-semibold"><ProductEmoji type={r.type_id} />{r.name}</div><div className="text-small text-muted-foreground">{r.pack}</div></TD>
                  <TD><Badge>{t(`status_${r.status}` as keyof typeof W)}</Badge></TD>
                  <TD className="text-right num">{r.prices_rs.map((p: number) => inr(p, { paise: true })).join(" / ")}</TD>
                  <TD className="text-right num">{inr(r.ceiling_rs)}</TD>
                  <TD className="text-right num">{inr(r.local_rs)}</TD>
                  <TD className="text-small">{r.delivery === "hub_stock" ? t("hubStock") : t("toOrder")}</TD>
                  <TD>{["live", "paused"].includes(r.status) ? <Button size="sm" variant="outline" onClick={() => toggle(r)}>{r.status === "paused" ? t("resume") : t("pause")}</Button> : null}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      </>)}
    </div>
  );
}

/** Grams from a pack size such as "5 kg", "500 g" or "1 L" (litres counted as about 1 kg). */
function gramsOf(q: string): number | null {
  const m = (q || "").toLowerCase().replace(",", ".").match(/([\d.]+)\s*(kg|kgs|g|gm|gms|grams?|l|ltr|litres?|liters?|ml)\b/);
  if (!m) return null;
  const n = parseFloat(m[1]);
  const k: Record<string, number> = { kg: 1000, kgs: 1000, g: 1, gm: 1, gms: 1, gram: 1, grams: 1, l: 1000, ltr: 1000, litre: 1000,
    litres: 1000, liter: 1000, liters: 1000, ml: 1 };
  return Number.isFinite(n) ? Math.round(n * (k[m[2]] ?? 0)) || null : null;
}

/** Look up a pack by its barcode in Open Food Facts (typed, or scanned with the phone camera where supported). */
function BarcodeLookup({ onFound }: { onFound: (p: any) => void }) {
  const t = useT(W);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [scan, setScan] = useState(false);
  const inputId = useId();
  const canScan = typeof window !== "undefined" && "BarcodeDetector" in window && !!navigator.mediaDevices?.getUserMedia;
  const lookup = async (c: string) => {
    if (c.length < 8) return;
    setBusy(true);
    try {
      const r = await get(`/api/seller/barcode/${c}`);
      setRes(r);
      if (r.found) onFound(r);
    } catch {
      setRes({ found: null });
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-2 rounded-md bg-surface p-3">
      <Field label={t("barcode")} hint={t("barcodeHint")} htmlFor={inputId}>
        <div className="flex gap-2">
          <Input id={inputId} value={code} inputMode="numeric" maxLength={14} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                 onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); lookup(code); } }} />
          <Button type="button" variant="secondary" disabled={busy || code.length < 8} onClick={() => lookup(code)}>
            {busy ? <Spinner /> : <ScanBarcode className="h-4 w-4" />} {t("lookUp")}
          </Button>
          {canScan ? <Button type="button" variant="outline" onClick={() => setScan(true)}><Camera className="h-4 w-4" />{t("scan")}</Button> : null}
        </div>
      </Field>
      {res?.found === true ? (
        <div className="flex items-center gap-3">
          {res.image ? <img src={res.image} alt="" className="h-14 w-14 rounded border bg-white object-contain" loading="lazy" referrerPolicy="no-referrer" /> : null}
          <div className="text-small">
            <div className="font-semibold text-success"><Check className="mr-1 inline h-4 w-4" />{t("bcFound", { name: [res.brand, res.name].filter(Boolean).join(" ") })}</div>
            <div>{t("bcFilled")}</div>
            <a href={res.url} target="_blank" rel="noreferrer" className="text-muted-foreground underline">{t("bcSource")}</a>
          </div>
        </div>
      ) : res?.found === false ? <Notice tone="warn">{res.reason === "format" ? t("bcBad") : t("bcNotFound")}</Notice>
        : res?.found === null ? <Notice tone="info">{t("bcDown")}</Notice> : null}
      {scan ? <Scanner onClose={() => setScan(false)} onCode={(c) => { setScan(false); setCode(c); lookup(c); }} /> : null}
    </div>
  );
}

function Scanner({ onClose, onCode }: { onClose: () => void; onCode: (c: string) => void }) {
  const t = useT(W);
  const video = useRef<HTMLVideoElement>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    let stream: MediaStream | null = null;
    let raf = 0;
    let dead = false;
    (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
        if (dead || !video.current) return;
        video.current.srcObject = stream;
        await video.current.play();
        const Detector = (window as any).BarcodeDetector;
        const det = new Detector({ formats: ["ean_13", "ean_8", "upc_a", "upc_e"] });
        const tick = async () => {
          if (dead || !video.current) return;
          try {
            const found = await det.detect(video.current);
            const v = found?.[0]?.rawValue?.replace(/\D/g, "");
            if (v && v.length >= 8) { onCode(v); return; }
          } catch { /* keep looking */ }
          raf = requestAnimationFrame(tick);
        };
        tick();
      } catch {
        setErr(true);
      }
    })();
    return () => {
      dead = true;
      cancelAnimationFrame(raf);
      stream?.getTracks().forEach((tr) => tr.stop());
    };
  }, [onCode]);
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-4" role="dialog" aria-modal="true" aria-label={t("scanTitle")}>
      <div className="w-full max-w-md space-y-3 rounded-md bg-white p-4">
        <div className="flex items-center justify-between font-semibold">{t("scanTitle")}
          <button onClick={onClose} aria-label="Close" className="rounded p-1 hover:bg-surface"><X className="h-5 w-5" /></button></div>
        {err ? <Notice tone="warn">{t("noCamera")}</Notice> : <video ref={video} className="aspect-video w-full rounded bg-black object-cover" muted playsInline />}
      </div>
    </div>
  );
}

function NewListing() {
  const t = useT(W);
  const tc = useT(C);
  const { lang } = useLang();
  const nav = useNavigate();
  const [cat, setCat] = useState<any>(null);
  const [mode, setMode] = useState<"existing" | "new">("existing");
  const [q, setQ] = useState("");
  const [d, setD] = useState<any>({ cap_units: 200, lead_days: 2, delivery: "to_order", case_units: 1 });
  const [check, setCheck] = useState<any>(null);
  const [checkErr, setCheckErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { get("/api/seller/catalog").then(setCat).catch(() => {}); }, [lang]);
  const set = (k: string, v: any) => setD((x: any) => ({ ...x, [k]: v }));
  const body = useMemo(() => {
    const b: any = { ...d };
    if (mode === "existing") for (const k of ["type_id", "brand", "variant", "pack", "grams", "mrp_rs", "local_rs", "maker", "shelf_days"]) delete b[k];
    else delete b.sku_id;
    for (const k of ["price_rs", "price2_rs", "price3_rs", "grams", "mrp_rs", "local_rs", "shelf_days", "cap_units", "lead_days", "case_units"])
      if (b[k] === "" || b[k] === undefined) delete b[k]; else b[k] = Number(b[k]);
    return b;
  }, [d, mode]);
  useEffect(() => {
    if (!body.price_rs || (mode === "existing" && !body.sku_id) || (mode === "new" && (!body.type_id || !body.grams))) { setCheck(null); return; }
    const id = setTimeout(() => {
      post("/api/seller/listings/check", body).then((r) => { setCheck(r); setCheckErr(""); }).catch((e) => { setCheck(null); setCheckErr(explain(e, lang)); });
    }, 400);
    return () => clearTimeout(id);
  }, [body, mode, lang]);
  const chosen = cat?.skus.find((s: any) => s.id === d.sku_id);
  const fresh = mode === "existing" ? chosen?.fresh : cat?.types.find((x: any) => x.id === d.type_id)?.fresh;
  const list = (cat?.skus ?? []).filter((s: any) => !q || `${s.name} ${s.pack}`.toLowerCase().includes(q.toLowerCase())).slice(0, 40);
  const save = async () => {
    setBusy(true);
    try {
      await post("/api/seller/listings", body);
      toast.success(tc("saved"));
      nav("/seller/products");
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="max-w-3xl space-y-4">
      <PageTitle>{t("addProduct")}</PageTitle>
      <div className="inline-flex rounded-md border bg-white p-0.5">
        {(["existing", "new"] as const).map((m) => (
          <button key={m} onClick={() => setMode(m)} className={cn("rounded px-3 py-2 font-semibold", mode === m && "bg-ink text-white")}>
            {m === "existing" ? t("existing") : t("newPack")}
          </button>
        ))}
      </div>
      <Panel>
        {mode === "existing" ? (
          <div className="space-y-2">
            <BarcodeLookup onFound={(p) => setQ(p.brand || p.name || "")} />
            <Field label={t("findPack")}><Input value={q} onChange={(e) => setQ(e.target.value)} /></Field>
            <div className="max-h-64 divide-y overflow-y-auto rounded-md border">
              {list.map((s: any) => (
                <button key={s.id} onClick={() => set("sku_id", s.id)}
                        className={cn("flex w-full justify-between gap-2 px-3 py-2 text-left hover:bg-surface", d.sku_id === s.id && "bg-primary-soft")}>
                  <span><b><ProductEmoji type={s.type_id} />{s.name}</b> <span className="text-muted-foreground">· {s.pack}</span></span>
                  <span className="text-small text-muted-foreground num">{t("local")}: {inr(s.local_rs)}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <BarcodeLookup onFound={(p) => setD((x: any) => ({ ...x, brand: p.brand || x.brand, variant: p.name || x.variant,
                pack: p.quantity || x.pack, grams: gramsOf(p.quantity) ?? x.grams, barcode: p.barcode }))} />
            </div>
            <Field label={t("kindOf")}>
              <select className="h-11 w-full rounded-md border border-input bg-surface px-3" value={d.type_id ?? ""} onChange={(e) => set("type_id", e.target.value)}>
                <option value="" />
                {(cat?.types ?? []).map((x: any) => <option key={x.id} value={x.id}>{withEmoji(x.name, x.id)}</option>)}
              </select>
            </Field>
            <Field label={t("brand")}><Input value={d.brand ?? ""} onChange={(e) => set("brand", e.target.value)} /></Field>
            <Field label={t("variant")}><Input value={d.variant ?? ""} onChange={(e) => set("variant", e.target.value)} /></Field>
            <Field label={t("pack")}><Input value={d.pack ?? ""} onChange={(e) => set("pack", e.target.value)} /></Field>
            <Field label={t("grams")}><Input inputMode="numeric" value={d.grams ?? ""} onChange={(e) => set("grams", e.target.value.replace(/\D/g, ""))} /></Field>
            {!fresh ? <Field label={t("mrp")}><Input inputMode="decimal" value={d.mrp_rs ?? ""} onChange={(e) => set("mrp_rs", e.target.value)} /></Field> : null}
            <Field label={t("local")} hint={t("localHint")}><Input inputMode="decimal" value={d.local_rs ?? ""} onChange={(e) => set("local_rs", e.target.value)} /></Field>
            <Field label={t("maker")}><Input value={d.maker ?? ""} onChange={(e) => set("maker", e.target.value)} /></Field>
            <Field label={t("shelf")}><Input inputMode="numeric" value={d.shelf_days ?? ""} onChange={(e) => set("shelf_days", e.target.value.replace(/\D/g, ""))} /></Field>
          </div>
        )}
      </Panel>
      <Panel>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field label={t("price1")}><Input inputMode="decimal" value={d.price_rs ?? ""} onChange={(e) => set("price_rs", e.target.value)} className="text-h3 font-bold num" /></Field>
          <Field label={t("price2")}><Input inputMode="decimal" value={d.price2_rs ?? ""} onChange={(e) => set("price2_rs", e.target.value)} /></Field>
          <Field label={t("price3")}><Input inputMode="decimal" value={d.price3_rs ?? ""} onChange={(e) => set("price3_rs", e.target.value)} /></Field>
        </div>
        <p className="mt-2 text-small text-muted-foreground">{t("tierRule")}</p>
        {checkErr ? <Notice tone="error" className="mt-3">{checkErr}</Notice> : null}
        {check ? (
          <div className="mt-3 space-y-2">
            <h3 className="font-bold">{t("check")}</h3>
            <div className="grid gap-2 sm:grid-cols-3">
              {check.tiers.map((r: any) => (
                <div key={r.tier} className={cn("rounded-md border p-3", r.passes ? "border-success bg-success-soft" : "border-destructive bg-danger-soft")}>
                  <div className="text-small font-semibold">{t("tier", { n: r.tier })}</div>
                  <div className="text-h3 font-bold num">{t("atMost")} {inr(r.ceiling_rs)}</div>
                  <div className="text-small num">{t("local")}: {inr(r.local_rs)}</div>
                  <div className={cn("text-small font-semibold", r.passes ? "text-success" : "text-destructive")}>{r.passes ? t("passes") : t("fails")}</div>
                </div>
              ))}
            </div>
            {!check.passes || !check.tiers[0].passes ? <Notice tone="warn">{t("maxAsk", { max: inr(check.max_tier1_rs, { paise: true }) })}</Notice> : null}
          </div>
        ) : null}
      </Panel>
      <Panel>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t("cap")}><Input inputMode="numeric" value={d.cap_units} onChange={(e) => set("cap_units", e.target.value.replace(/\D/g, ""))} /></Field>
          <Field label={t("lead")}><Input inputMode="numeric" value={d.lead_days} onChange={(e) => set("lead_days", e.target.value.replace(/\D/g, ""))} /></Field>
        </div>
        <fieldset className="mt-3 space-y-2">
          <legend className="mb-1 font-semibold">{t("howDeliver")}</legend>
          {(["to_order", "hub_stock"] as const).map((m) => (
            <label key={m} className={cn("flex cursor-pointer items-start gap-2 rounded-md border p-3", d.delivery === m && "border-primary bg-primary-soft",
              m === "hub_stock" && fresh && "pointer-events-none opacity-50")}>
              <input type="radio" checked={d.delivery === m} onChange={() => set("delivery", m)} className="mt-1 accent-[#0b5cad]" disabled={m === "hub_stock" && !!fresh} />
              <span><b>{m === "to_order" ? t("toOrder") : t("hubStock")}</b>{m === "hub_stock" ? <span className="block text-small text-muted-foreground">{t("hubStockHint")}</span> : null}</span>
            </label>
          ))}
        </fieldset>
      </Panel>
      <div className="flex gap-2">
        <Button size="lg" disabled={busy || !check?.passes} onClick={save}>{t("saveListing")}</Button>
        <Button size="lg" variant="ghost" onClick={() => nav("/seller/products")}>{tc("cancel")}</Button>
      </div>
    </div>
  );
}

function Orders() {
  const t = useT(W);
  const { lang } = useLang();
  const [rows, setRows] = useState<any[] | null>(null);
  const load = useCallback(() => get("/api/seller/orders").then((r) => setRows(r.orders)).catch(() => {}), []);
  usePoll(load, 20000, [lang]);
  useLive(() => load());
  return (
    <div className="space-y-4">
      <PageTitle>{t("orders")}</PageTitle>
      {!rows ? <Spinner /> : !rows.length ? <EmptyState title={t("noOrders")} /> : rows.map((po) => (
        <Panel key={po.id} title={<span className="flex items-center gap-2"><Truck className="h-5 w-5" />{t("truckRun", { n: po.run })} · {po.hub}</span>}
               action={po.state === "sent" ? <Button size="sm" onClick={async () => {
                 try { await post(`/api/seller/orders/${po.id}/confirm`); load(); } catch (e) { toast.error(explain(e, lang)); }
               }}>{t("confirm")}</Button> : <Badge>{t(`po_${po.state}` as keyof typeof W)}</Badge>}>
          <p className="mb-2 text-small text-muted-foreground">{po.hub_place} · {when(po.created_at)}</p>
          <Table><TBody>{po.lines.map((l: any) => (
            <TR key={l.sku_id}><TD><ProductEmoji type={l.type_id} />{l.name}</TD><TD className="text-right num">{l.units} × {inr(l.unit_paise / 100, { paise: true })}</TD>
              <TD className="text-right num">{inr(l.rs, { paise: true })}</TD></TR>
          ))}</TBody></Table>
          <div className="mt-2 text-right font-bold num">{inr(po.total_rs, { paise: true })}</div>
        </Panel>
      ))}
    </div>
  );
}

function Stock() {
  const t = useT(W);
  const { lang } = useLang();
  const [data, setData] = useState<any>(null);
  const [hubs, setHubs] = useState<any[]>([]);
  const [listings, setListings] = useState<any[]>([]);
  const [form, setForm] = useState<any>({ hub_id: "", sku_id: "", units: "", best_before: "", eta_hours: 24, vehicle: "" });
  const load = useCallback(() => get("/api/seller/stock").then(setData).catch(() => {}), []);
  usePoll(load, 30000, [lang]);
  useEffect(() => {
    get("/api/hubs/public").then((r) => setHubs(r.hubs)).catch(() => {});
    get("/api/seller/listings").then((r) => setListings(r.listings.filter((x: any) => x.delivery === "hub_stock" && x.status === "live"))).catch(() => {});
  }, [lang]);
  const send = async () => {
    try {
      await post("/api/seller/shipments", { hub_id: form.hub_id, eta_hours: Number(form.eta_hours) || 24, vehicle: form.vehicle,
        lines: [{ sku_id: form.sku_id, units: Number(form.units), best_before: form.best_before || null }] });
      toast.success(t("send"));
      setForm({ ...form, units: "", best_before: "" });
      load();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  return (
    <div className="space-y-4">
      <PageTitle>{t("stock")}</PageTitle>
      <Panel title={t("sendStock")}>
        {!listings.length ? <Notice tone="info">{t("needHubListing")}</Notice> : (
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label={t("chooseHub")}>
              <select className="h-11 w-full rounded-md border border-input bg-surface px-3" value={form.hub_id} onChange={(e) => setForm({ ...form, hub_id: e.target.value })}>
                <option value="" />{hubs.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
              </select>
            </Field>
            <Field label={t("name")}>
              <select className="h-11 w-full rounded-md border border-input bg-surface px-3" value={form.sku_id} onChange={(e) => setForm({ ...form, sku_id: e.target.value })}>
                <option value="" />{listings.map((l) => <option key={l.sku_id} value={l.sku_id}>{withEmoji(l.name, l.type_id)} · {l.pack}</option>)}
              </select>
            </Field>
            <Field label={t("units")}><Input inputMode="numeric" value={form.units} onChange={(e) => setForm({ ...form, units: e.target.value.replace(/\D/g, "") })} /></Field>
            <Field label={t("bestBefore")}><Input type="date" value={form.best_before} onChange={(e) => setForm({ ...form, best_before: e.target.value })} /></Field>
            <Field label={t("arrivesIn")}><Input inputMode="numeric" value={form.eta_hours} onChange={(e) => setForm({ ...form, eta_hours: e.target.value.replace(/\D/g, "") })} /></Field>
            <Field label={t("vehicle")}><Input value={form.vehicle} onChange={(e) => setForm({ ...form, vehicle: e.target.value })} /></Field>
            <Button className="sm:col-span-3" disabled={!form.hub_id || !form.sku_id || !form.units} onClick={send}>{t("send")}</Button>
          </div>
        )}
      </Panel>
      {!data ? <Spinner /> : !data.lots.length ? <EmptyState title={t("noStock")} /> : (
        <div className="overflow-x-auto rounded-md border bg-white">
          <Table>
            <THead><TR><TH>{t("name")}</TH><TH className="text-right">{t("onShelf")}</TH><TH className="text-right">{t("reserved")}</TH>
              <TH className="text-right">{t("picked")}</TH><TH>{t("returnBy")}</TH></TR></THead>
            <TBody>{data.lots.map((l: any) => (
              <TR key={l.id}><TD><ProductEmoji type={l.type_id} />{l.name} <span className="text-small text-muted-foreground">{l.pack}</span></TD><TD className="text-right num">{l.on_shelf}</TD>
                <TD className="text-right num">{l.reserved}</TD><TD className="text-right num">{l.picked}</TD><TD className="text-small">{when(l.return_by)}</TD></TR>
            ))}</TBody>
          </Table>
        </div>
      )}
    </div>
  );
}

function Payouts() {
  const t = useT(W);
  const { lang } = useLang();
  const [data, setData] = useState<any>(null);
  usePoll(() => get("/api/seller/payouts").then(setData).catch(() => {}), 30000, [lang]);
  return (
    <div className="space-y-4">
      <PageTitle sub={t("payoutNote")}>{t("payouts")}</PageTitle>
      {!data ? <Spinner /> : (
        <>
          <div className="grid grid-cols-2 gap-3"><Stat label={t("due")} value={inr(data.due_rs)} /><Stat label={t("paid")} value={inr(data.paid_rs)} tone="ok" /></div>
          {!data.rows.length ? <EmptyState title={t("noPayouts")} /> : (
            <div className="overflow-x-auto rounded-md border bg-white">
              <Table>
                <THead><TR><TH>{t("status")}</TH><TH className="text-right">{t("gross")}</TH><TH className="text-right">{t("storage")}</TH><TH className="text-right">{t("net")}</TH><TH /></TR></THead>
                <TBody>{data.rows.map((p: any) => (
                  <TR key={p.id}><TD><Badge>{t(`pay_${p.state}` as keyof typeof W)}</Badge></TD><TD className="text-right num">{inr(p.gross_rs, { paise: true })}</TD>
                    <TD className="text-right num">{inr(p.storage_rs, { paise: true })}</TD><TD className="text-right font-bold num">{inr(p.net_rs, { paise: true })}</TD>
                    <TD className="text-small">{when(p.paid_at || p.due_at)}</TD></TR>
                ))}</TBody>
              </Table>
            </div>
          )}
        </>
      )}
    </div>
  );
}

/** The bank and branch for an IFSC, from RBI's list through Razorpay's free IFSC service. */
function IfscInfo({ code, saved }: { code: string; saved?: any }) {
  const t = useT(W);
  const [r, setR] = useState<any>(saved && !saved.unchecked ? { found: true, ...saved } : null);
  useEffect(() => {
    if (!/^[A-Z]{4}0[A-Z0-9]{6}$/.test(code)) { setR(null); return; }
    if (saved && !saved.unchecked) { setR({ found: true, ...saved }); return; }
    let dead = false;
    const id = window.setTimeout(() => get(`/api/kyc/ifsc/${code}`).then((x) => { if (!dead) setR(x); }).catch(() => {}), 350);
    return () => { dead = true; window.clearTimeout(id); };
  }, [code, saved]);
  if (!r) return null;
  if (r.found === true) return (
    <p className="mt-1 text-small text-success" title={t("ifscSource")}><Check className="mr-1 inline h-4 w-4" />
      {t("ifscOk", { bank: r.bank, branch: plainCase(r.branch), place: [r.city, r.state].filter(Boolean).map(plainCase).join(", ") })}</p>
  );
  if (r.found === false && r.reason === "unknown") return <p className="mt-1 text-small text-destructive">{t("ifscUnknown")}</p>;
  if (r.found === null) return <p className="mt-1 text-small text-muted-foreground">{t("ifscLater")}</p>;
  return null;
}

function Business() {
  const t = useT(W);
  const tc = useT(C);
  const { lang } = useLang();
  const { s, load } = useSeller();
  const [f, setF] = useState<any>(null);
  useEffect(() => {
    if (s && !f) setF({ ...s.profile, delivery: s.delivery, accept_agreement: s.agreement, pan: "", bank_account: "" });
  }, [s, f]);
  if (!s || !f) return <Spinner />;
  const set = (k: string, v: any) => setF({ ...f, [k]: v });
  const save = async () => {
    try {
      const body: any = { legal_name: f.legal_name, contact: f.contact, address: f.address, gstin: f.gstin, gst_note: f.gst_note, fssai: f.fssai,
        ifsc: f.ifsc, delivery: f.delivery, accept_agreement: f.accept_agreement };
      if (f.pan) body.pan = f.pan;
      if (f.bank_account) body.bank_account = f.bank_account;
      await patch("/api/seller/me", body);
      toast.success(tc("saved"));
      await load();   // the saved profile first: rebuilding the form from the old one blanked what was just typed
      setF(null);
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  const text = (k: string, label: keyof typeof W, extra?: any) => (
    <Field label={t(label)}><Input value={f[k] ?? ""} onChange={(e) => set(k, e.target.value)} {...extra} /></Field>
  );
  return (
    <div className="max-w-3xl space-y-4">
      <PageTitle>{t("business")}</PageTitle>
      <div className="flex items-center gap-3"><StateBadge state={s.state} /></div>
      <Panel>
        <div className="grid gap-3 sm:grid-cols-2">
          {text("legal_name", "legalName")}
          {text("contact", "contact")}
          <div className="sm:col-span-2">{text("address", "address")}</div>
          {text("gstin", "gstin", { maxLength: 15 })}
          {text("gst_note", "gstNote")}
          {text("fssai", "fssai", { inputMode: "numeric", maxLength: 14 })}
          <Field label={t("pan")} hint={s.profile.pan_last4 ? t("onFile", { x: s.profile.pan_last4 }) : undefined}>
            <Input value={f.pan} onChange={(e) => set("pan", e.target.value.toUpperCase())} maxLength={10} />
          </Field>
          <Field label={t("bank")} hint={s.profile.bank_last4 ? t("onFile", { x: s.profile.bank_last4 }) : undefined}>
            <Input value={f.bank_account} inputMode="numeric" onChange={(e) => set("bank_account", e.target.value.replace(/\D/g, ""))} maxLength={18} />
          </Field>
          <div>
            <Field label={t("ifsc")}>
              <Input value={f.ifsc ?? ""} maxLength={11} onChange={(e) => set("ifsc", e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))} />
            </Field>
            <IfscInfo code={f.ifsc ?? ""} saved={s.profile.ifsc === f.ifsc ? s.profile.ifsc_bank : null} />
          </div>
        </div>
        <fieldset className="mt-4 space-y-2">
          <legend className="mb-1 font-semibold">{t("howDeliver")}</legend>
          {(["to_order", "hub_stock"] as const).map((m) => (
            <label key={m} className="flex min-h-10 items-center gap-2.5">
              <input type="checkbox" className="h-5 w-5 shrink-0 accent-[#0b5cad]" checked={(f.delivery ?? []).includes(m)}
                     onChange={(e) => set("delivery", e.target.checked ? [...(f.delivery ?? []), m] : (f.delivery ?? []).filter((x: string) => x !== m))} />
              {m === "to_order" ? t("toOrder") : t("hubStock")}
            </label>
          ))}
        </fieldset>
        <label className="mt-4 flex min-h-10 items-start gap-2.5 py-1">
          <input type="checkbox" className="mt-0.5 h-5 w-5 shrink-0 accent-[#0b5cad]" checked={!!f.accept_agreement} onChange={(e) => set("accept_agreement", e.target.checked)} />
          <span>{t("agree")}</span>
        </label>
        <Button className="mt-4" onClick={save}>{tc("save")}</Button>
      </Panel>
    </div>
  );
}
