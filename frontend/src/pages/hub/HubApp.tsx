/** The hub supervisor's desk: send a truck when groups are ready, check goods in, pack and seal each bag, load,
 *  drive and hand over with the household's code. The same desk opens for an admin on any hub. */
import { AlertTriangle, CheckCircle2, ChevronRight, FastForward, LayoutDashboard, LocateFixed, Map as MapIcon,
  Navigation, Package, PackageCheck, Phone, Play, Printer, Search, Truck, Warehouse } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, Navigate, NavLink, Route, Routes, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { Field, Notice, Spinner } from "@/components/common";
import { EmptyState, ProductEmoji } from "@/components/kit";
import { WeatherCard } from "@/components/Weather";
import { MapView, type MapMarker } from "@/components/MapView";
import { ConsoleShell, PageTitle, Panel, Stat, type NavItem } from "@/components/Shell";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input, Table, TBody, TD, TH, THead, TR } from "@/components/ui/misc";
import { Progress } from "@/components/ui/progress";
import { ApiError, get, post } from "@/lib/api";
import { explain, useAuth } from "@/lib/auth";
import { clockSeconds, duration, inr, kg, when } from "@/lib/format";
import { directionsLink } from "@/lib/geo";
import { C, dict, useLang, useT } from "@/lib/i18n";
import { useLive, usePoll } from "@/lib/live";
import { cn } from "@/lib/utils";

export const HW = dict({
  today: ["Today", "ಇಂದು", "आज"],
  goods: ["Goods in", "ಸರಕು ಒಳಗೆ", "माल आया"],
  trucks: ["Trucks", "ಲಾರಿಗಳು", "ट्रक"],
  stock: ["Stock", "ದಾಸ್ತಾನು", "स्टॉक"],
  area: ["Area map", "ಪ್ರದೇಶದ ನಕ್ಷೆ", "इलाके का नक्शा"],
  nextTruck: ["Next truck", "ಮುಂದಿನ ಲಾರಿ", "अगला ट्रक"],
  canGo: ["A truck can go now", "ಈಗ ಲಾರಿ ಹೊರಡಬಹುದು", "अब ट्रक जा सकता है"],
  houses: ["Houses", "ಮನೆಗಳು", "घर"],
  weight: ["Paid weight", "ಪಾವತಿಯಾದ ತೂಕ", "भुगतान वाला वज़न"],
  value: ["Goods value", "ಸರಕಿನ ಮೌಲ್ಯ", "माल की कीमत"],
  road: ["Road trip", "ರಸ್ತೆ ಪ್ರಯಾಣ", "सड़क यात्रा"],
  roadVal: ["{km} km · about {time}", "{km} ಕಿಮೀ · ಸುಮಾರು {time}", "{km} किमी · लगभग {time}"],
  ofCap: ["of {cap} truck", "{cap} ಲಾರಿಯಲ್ಲಿ", "{cap} ट्रक में से"],
  chooseTruck: ["Truck", "ಲಾರಿ", "ट्रक"],
  confirmTruck: ["Confirm this truck", "ಈ ಲಾರಿ ಖಚಿತಪಡಿಸಿ", "यह ट्रक पक्का करें"],
  confirmTitle: ["Confirm the truck?", "ಲಾರಿ ಖಚಿತಪಡಿಸುವುದೇ?", "ट्रक पक्का करें?"],
  confirmNote: ["Prices freeze now. Every house on this truck pays the same price for each item, and anything paid above it goes back at once. Sellers get their purchase orders, and each house gets a 4-digit delivery code.",
    "ಈಗ ಬೆಲೆ ಸ್ಥಿರವಾಗುತ್ತದೆ. ಈ ಲಾರಿಯ ಪ್ರತಿ ಮನೆಯೂ ಪ್ರತಿ ಸಾಮಾನಿಗೆ ಒಂದೇ ಬೆಲೆ ಕೊಡುತ್ತದೆ; ಹೆಚ್ಚು ಕೊಟ್ಟದ್ದು ತಕ್ಷಣ ವಾಪಸ್. ಮಾರಾಟಗಾರರಿಗೆ ಖರೀದಿ ಆದೇಶ ಹೋಗುತ್ತದೆ, ಪ್ರತಿ ಮನೆಗೆ 4 ಅಂಕಿಯ ಡೆಲಿವರಿ ಕೋಡ್ ಸಿಗುತ್ತದೆ.",
    "अब कीमतें तय हो जाएँगी. इस ट्रक का हर घर हर चीज़ की एक ही कीमत देगा, ज़्यादा दिया पैसा तुरंत वापस. विक्रेताओं को खरीद आदेश जाएँगे और हर घर को 4 अंकों का डिलीवरी कोड मिलेगा."],
  confirm: ["Confirm", "ಖಚಿತಪಡಿಸಿ", "पक्का करें"],
  r_no_truck: ["This hub has no free truck. Ask your admin to add one.", "ಈ ಹಬ್‌ನಲ್ಲಿ ಖಾಲಿ ಲಾರಿ ಇಲ್ಲ. ನಿರ್ವಾಹಕರಿಗೆ ಸೇರಿಸಲು ಹೇಳಿ.",
    "इस हब पर कोई खाली ट्रक नहीं. एडमिन से जोड़ने को कहें."],
  r_no_ready_group: ["No group of houses has reached {rs} yet. Groups fill as nearby houses pay.",
    "ಯಾವ ಮನೆಗಳ ಗುಂಪೂ ಇನ್ನೂ {rs} ತಲುಪಿಲ್ಲ. ಹತ್ತಿರದ ಮನೆಗಳು ಪಾವತಿಸಿದಂತೆ ಗುಂಪು ತುಂಬುತ್ತದೆ.",
    "अभी कोई समूह {rs} तक नहीं पहुँचा. पास के घर भुगतान करते हैं तो समूह भरता है."],
  r_below_minimum: ["Ready groups have {kg} paid. A truck leaves at {min}.", "ಸಿದ್ಧ ಗುಂಪುಗಳಲ್ಲಿ {kg} ಪಾವತಿಯಾಗಿದೆ. ಲಾರಿ {min} ಆದಾಗ ಹೊರಡುತ್ತದೆ.",
    "तैयार समूहों में {kg} का भुगतान हुआ है. ट्रक {min} पर निकलता है."],
  waitingAll: ["Paid and waiting at this hub: {kg}", "ಈ ಹಬ್‌ನಲ್ಲಿ ಪಾವತಿಯಾಗಿ ಕಾಯುತ್ತಿರುವುದು: {kg}", "इस हब पर भुगतान होकर इंतज़ार में: {kg}"],
  groupsTitle: ["Groups of nearby houses", "ಹತ್ತಿರದ ಮನೆಗಳ ಗುಂಪುಗಳು", "पास के घरों के समूह"],
  groupsHint: ["Houses close to each other are grouped until their paid orders reach {rs}. Then the group is ready for a truck.",
    "ಹತ್ತಿರದ ಮನೆಗಳ ಪಾವತಿಯಾದ ಆರ್ಡರ್ {rs} ತಲುಪುವವರೆಗೆ ಅವುಗಳನ್ನು ಒಂದು ಗುಂಪು ಮಾಡಲಾಗುತ್ತದೆ. ನಂತರ ಗುಂಪು ಲಾರಿಗೆ ಸಿದ್ಧ.",
    "पास-पास के घर तब तक एक समूह में रहते हैं जब तक उनके ऑर्डर {rs} तक न पहुँचें. फिर समूह ट्रक के लिए तैयार."],
  ready: ["Ready", "ಸಿದ್ಧ", "तैयार"],
  more: ["{rs} more", "ಇನ್ನೂ {rs}", "{rs} और"],
  rideAlong: ["Goes with the next truck", "ಮುಂದಿನ ಲಾರಿಯೊಂದಿಗೆ ಹೋಗುತ್ತದೆ", "अगले ट्रक के साथ जाएगा"],
  housesN: ["{n} houses", "{n} ಮನೆಗಳು", "{n} घर"],
  housesN_one: ["1 house", "1 ಮನೆ", "1 घर"],
  noGroups: ["No paid orders waiting", "ಪಾವತಿಯಾಗಿ ಕಾಯುತ್ತಿರುವ ಆರ್ಡರ್ ಇಲ್ಲ", "भुगतान वाले ऑर्डर इंतज़ार में नहीं"],
  activeTrucks: ["Trucks in progress", "ನಡೆಯುತ್ತಿರುವ ಲಾರಿಗಳು", "चल रहे ट्रक"],
  noActive: ["No truck in progress", "ಯಾವ ಲಾರಿಯೂ ನಡೆಯುತ್ತಿಲ್ಲ", "कोई ट्रक नहीं चल रहा"],
  open: ["Open", "ತೆರೆಯಿರಿ", "खोलें"],
  alertGoods: ["Goods are on the way for a truck: check them in when they arrive", "ಲಾರಿಗಾಗಿ ಸರಕು ಬರುತ್ತಿದೆ: ಬಂದಾಗ ಪರಿಶೀಲಿಸಿ",
    "ट्रक के लिए माल आ रहा है: आने पर जाँचें"],
  alertShip: ["{n} stock deliveries from sellers are on the way", "ಮಾರಾಟಗಾರರಿಂದ {n} ದಾಸ್ತಾನು ಬರುತ್ತಿದೆ", "विक्रेताओं से {n} स्टॉक आ रहा है"],
  alertReturns: ["{n} stock lots are due back to their sellers", "{n} ದಾಸ್ತಾನು ಮಾರಾಟಗಾರರಿಗೆ ವಾಪಸ್ ಹೋಗಬೇಕು", "{n} स्टॉक विक्रेताओं को वापस जाना है"],
  run: ["Truck {n}", "ಲಾರಿ {n}", "ट्रक {n}"],
  st_confirmed: ["Waiting for goods", "ಸರಕಿಗೆ ಕಾಯುತ್ತಿದೆ", "माल का इंतज़ार"],
  st_packing: ["Packing", "ಪ್ಯಾಕಿಂಗ್", "पैकिंग"],
  st_loaded: ["Loaded", "ಲೋಡ್ ಆಗಿದೆ", "लोड हो गया"],
  st_on_route: ["On the road", "ರಸ್ತೆಯಲ್ಲಿದೆ", "रास्ते में"],
  st_done: ["Done", "ಮುಗಿದಿದೆ", "पूरा"],
  st_cancelled: ["Cancelled", "ರದ್ದು", "रद्द"],
  s_goods: ["Goods arrive", "ಸರಕು ಬರುವುದು", "माल आना"],
  s_pack: ["Pack and seal", "ಪ್ಯಾಕ್ ಮತ್ತು ಸೀಲ್", "पैक और सील"],
  s_load: ["Load", "ಲೋಡ್", "लोड"],
  s_deliver: ["Deliver", "ತಲುಪಿಸಿ", "पहुँचाएँ"],
  nOfM: ["{n} of {m}", "{m} ರಲ್ಲಿ {n}", "{m} में से {n}"],
  bags: ["Bags", "ಚೀಲಗಳು", "थैले"],
  distance: ["Distance", "ದೂರ", "दूरी"],
  checkPrices: ["Price check page", "ಬೆಲೆ ಪರಿಶೀಲನೆ ಪುಟ", "कीमत जाँच पेज"],
  doneSummary: ["This truck is done: {d} delivered, {r} not delivered.", "ಈ ಲಾರಿ ಮುಗಿದಿದೆ: {d} ತಲುಪಿದೆ, {r} ತಲುಪಿಲ್ಲ.",
    "यह ट्रक पूरा: {d} पहुँचे, {r} नहीं पहुँचे."],
  // goods
  goodsSub: ["Count what arrived. Damaged packs are not paid for and households are refunded for them.",
    "ಬಂದದ್ದನ್ನು ಎಣಿಸಿ. ಹಾಳಾದ ಪ್ಯಾಕ್‌ಗಳಿಗೆ ಹಣ ಕೊಡುವುದಿಲ್ಲ, ಮನೆಗಳಿಗೆ ಹಣ ವಾಪಸ್.",
    "जो आया उसे गिनें. खराब पैक का भुगतान नहीं होता और घरों को पैसा वापस मिलता है."],
  noGoods: ["Nothing to check in right now", "ಈಗ ಪರಿಶೀಲಿಸಲು ಏನೂ ಇಲ್ಲ", "अभी जाँचने को कुछ नहीं"],
  forTruck: ["For truck {n}", "ಲಾರಿ {n} ಗಾಗಿ", "ट्रक {n} के लिए"],
  po_sent: ["Seller has not confirmed yet", "ಮಾರಾಟಗಾರ ಇನ್ನೂ ದೃಢೀಕರಿಸಿಲ್ಲ", "विक्रेता ने अभी पुष्टि नहीं की"],
  po_confirmed: ["Seller confirmed: on the way", "ಮಾರಾಟಗಾರ ದೃಢೀಕರಿಸಿದ್ದಾರೆ: ಬರುತ್ತಿದೆ", "विक्रेता ने पुष्टि की: रास्ते में"],
  po_received: ["Checked in", "ಪರಿಶೀಲಿಸಲಾಗಿದೆ", "जाँच हो गई"],
  fromStock: ["Taken from hub stock", "ಹಬ್ ದಾಸ್ತಾನಿನಿಂದ", "हब स्टॉक से लिया"],
  item: ["Item", "ಸಾಮಾನು", "चीज़"],
  sent: ["Sent", "ಕಳುಹಿಸಿದ್ದು", "भेजा"],
  good: ["Good", "ಸರಿ", "ठीक"],
  damaged: ["Damaged", "ಹಾಳು", "खराब"],
  short: ["Missing", "ಕಾಣೆ", "कम"],
  checkIn: ["Check in", "ಪರಿಶೀಲಿಸಿ ಒಳಗೆ", "जाँचकर रखें"],
  checkedIn: ["Checked in", "ಪರಿಶೀಲಿಸಲಾಗಿದೆ", "जाँच हो गई"],
  tooMany: ["Good and damaged together cannot be more than were sent", "ಸರಿ ಮತ್ತು ಹಾಳು ಸೇರಿ ಕಳುಹಿಸಿದ್ದಕ್ಕಿಂತ ಹೆಚ್ಚಾಗಬಾರದು",
    "ठीक और खराब मिलाकर भेजे गए से ज़्यादा नहीं हो सकते"],
  shipments: ["Stock deliveries from sellers", "ಮಾರಾಟಗಾರರಿಂದ ದಾಸ್ತಾನು", "विक्रेताओं से स्टॉक"],
  expected: ["Expected", "ನಿರೀಕ್ಷಿತ", "अपेक्षित"],
  vehicle: ["Vehicle", "ವಾಹನ", "गाड़ी"],
  // packing
  waitGoods: ["Packing starts when every seller's goods are checked in.", "ಎಲ್ಲಾ ಮಾರಾಟಗಾರರ ಸರಕು ಪರಿಶೀಲನೆಯಾದ ನಂತರ ಪ್ಯಾಕಿಂಗ್.",
    "हर विक्रेता का माल जाँचने के बाद पैकिंग शुरू होती है."],
  f_to_pack: ["To pack", "ಪ್ಯಾಕ್ ಮಾಡಬೇಕು", "पैक करना है"],
  f_sealed: ["Sealed", "ಸೀಲ್ ಆಗಿದೆ", "सील हुआ"],
  f_all: ["All", "ಎಲ್ಲಾ", "सभी"],
  find: ["Find a bag or house", "ಚೀಲ ಅಥವಾ ಮನೆ ಹುಡುಕಿ", "थैला या घर खोजें"],
  expWeight: ["Expected weight", "ನಿರೀಕ್ಷಿತ ತೂಕ", "अपेक्षित वज़न"],
  scale: ["Weight on the scale (grams)", "ತಕ್ಕಡಿಯ ತೂಕ (ಗ್ರಾಂ)", "तराज़ू पर वज़न (ग्राम)"],
  seal: ["Seal number", "ಸೀಲ್ ಸಂಖ್ಯೆ", "सील नंबर"],
  sealBag: ["Seal bag", "ಚೀಲ ಸೀಲ್ ಮಾಡಿ", "थैला सील करें"],
  sealedOk: ["{label} sealed", "{label} ಸೀಲ್ ಆಯಿತು", "{label} सील हुआ"],
  packAnyway: ["Pack anyway", "ಹಾಗೆಯೇ ಪ್ಯಾಕ್ ಮಾಡಿ", "फिर भी पैक करें"],
  checkAgain: ["Check the bag again", "ಚೀಲ ಮತ್ತೆ ಪರಿಶೀಲಿಸಿ", "थैला फिर जाँचें"],
  printLabel: ["Print label", "ಲೇಬಲ್ ಮುದ್ರಿಸಿ", "लेबल छापें"],
  printAll: ["Print all sealed labels", "ಸೀಲ್ ಆದ ಎಲ್ಲಾ ಲೇಬಲ್ ಮುದ್ರಿಸಿ", "सील हुए सभी लेबल छापें"],
  change: ["Change", "ಬದಲಿಸಿ", "बदलें"],
  sealInfo: ["Seal {seal} · {w}", "ಸೀಲ್ {seal} · {w}", "सील {seal} · {w}"],
  notWeighed: ["not weighed", "ತೂಕ ಮಾಡಿಲ್ಲ", "तौला नहीं"],
  fresh: ["Fresh", "ತಾಜಾ", "ताज़ा"],
  noBags: ["No bags here", "ಇಲ್ಲಿ ಚೀಲಗಳಿಲ್ಲ", "यहाँ कोई थैला नहीं"],
  showMore: ["Show more ({n} left)", "ಇನ್ನಷ್ಟು ತೋರಿಸಿ ({n} ಉಳಿದಿವೆ)", "और दिखाएँ ({n} बाकी)"],
  scanToCheck: ["Scan to check: everyone on this truck pays the same price", "ಸ್ಕ್ಯಾನ್ ಮಾಡಿ: ಈ ಲಾರಿಯಲ್ಲಿ ಎಲ್ಲರಿಗೂ ಒಂದೇ ಬೆಲೆ",
    "स्कैन करें: इस ट्रक पर सबके लिए एक ही कीमत"],
  // loading
  stillToPack: ["{n} bags are still to pack.", "ಇನ್ನೂ {n} ಚೀಲಗಳನ್ನು ಪ್ಯಾಕ್ ಮಾಡಬೇಕು.", "अभी {n} थैले पैक करने हैं."],
  loadOrder: ["Load the last stop first, so the first stop's bags are at the door.", "ಕೊನೆಯ ನಿಲ್ದಾಣದ್ದನ್ನು ಮೊದಲು ಲೋಡ್ ಮಾಡಿ, ಮೊದಲ ನಿಲ್ದಾಣದ ಚೀಲ ಬಾಗಿಲ ಬಳಿ ಇರಲಿ.",
    "आखिरी स्टॉप का माल पहले लोड करें, ताकि पहले स्टॉप के थैले दरवाज़े पर रहें."],
  load: ["Load", "ಲೋಡ್", "लोड करें"],
  loadAll: ["Load all {n} sealed bags", "ಸೀಲ್ ಆದ ಎಲ್ಲಾ {n} ಚೀಲ ಲೋಡ್ ಮಾಡಿ", "सील हुए सभी {n} थैले लोड करें"],
  onTruck: ["{n} bags on the truck", "ಲಾರಿಯಲ್ಲಿ {n} ಚೀಲಗಳು", "ट्रक पर {n} थैले"],
  allLoaded: ["Every bag is on the truck", "ಎಲ್ಲಾ ಚೀಲಗಳು ಲಾರಿಯಲ್ಲಿವೆ", "हर थैला ट्रक पर है"],
  startTrip: ["Start the trip", "ಪ್ರಯಾಣ ಆರಂಭಿಸಿ", "यात्रा शुरू करें"],
  startNote: ["Each house gets an SMS (and a phone call if they chose it) with the arrival time and their 4-digit code.",
    "ಪ್ರತಿ ಮನೆಗೆ ಬರುವ ಸಮಯ ಮತ್ತು 4 ಅಂಕಿಯ ಕೋಡ್ ಇರುವ SMS (ಆರಿಸಿದ್ದರೆ ಫೋನ್ ಕರೆ) ಹೋಗುತ್ತದೆ.",
    "हर घर को आने का समय और 4 अंकों के कोड वाला SMS (चुना हो तो फ़ोन कॉल) जाता है."],
  // delivering
  shareGps: ["Share this phone's location", "ಈ ಫೋನಿನ ಸ್ಥಳ ಹಂಚಿಕೊಳ್ಳಿ", "इस फ़ोन की लोकेशन भेजें"],
  stopGps: ["Stop sharing", "ಹಂಚಿಕೆ ನಿಲ್ಲಿಸಿ", "भेजना बंद करें"],
  gpsHint: ["Use the phone that rides in the truck. Households and the admin see the truck move.",
    "ಲಾರಿಯಲ್ಲಿರುವ ಫೋನ್ ಬಳಸಿ. ಮನೆಯವರು ಮತ್ತು ನಿರ್ವಾಹಕರು ಲಾರಿ ಚಲಿಸುವುದನ್ನು ನೋಡುತ್ತಾರೆ.",
    "ट्रक में रखे फ़ोन से चलाएँ. घर वाले और एडमिन ट्रक को चलते देखते हैं."],
  gpsOn: ["Sending location · last sent {t}", "ಸ್ಥಳ ಕಳುಹಿಸುತ್ತಿದೆ · ಕೊನೆಯದಾಗಿ {t}", "लोकेशन जा रही है · आखिरी बार {t}"],
  gpsWaiting: ["Finding this phone's location…", "ಫೋನಿನ ಸ್ಥಳ ಹುಡುಕುತ್ತಿದೆ…", "फ़ोन की लोकेशन ढूँढ रहे हैं…"],
  gpsDenied: ["Location is blocked. Allow location for this site in the browser, then try again.",
    "ಸ್ಥಳ ನಿರ್ಬಂಧಿಸಲಾಗಿದೆ. ಬ್ರೌಸರ್‌ನಲ್ಲಿ ಈ ಸೈಟ್‌ಗೆ ಸ್ಥಳ ಅನುಮತಿಸಿ, ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    "लोकेशन बंद है. ब्राउज़र में इस साइट को लोकेशन की अनुमति दें, फिर कोशिश करें."],
  gpsInsecure: ["Location needs a secure (https) address.", "ಸ್ಥಳಕ್ಕೆ ಸುರಕ್ಷಿತ (https) ವಿಳಾಸ ಬೇಕು.", "लोकेशन के लिए सुरक्षित (https) पता चाहिए."],
  gpsError: ["Could not read this phone's location. Move to open sky and try again.", "ಫೋನಿನ ಸ್ಥಳ ಸಿಗಲಿಲ್ಲ. ಬಯಲಿಗೆ ಹೋಗಿ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
    "फ़ोन की लोकेशन नहीं मिली. खुले में जाकर फिर कोशिश करें."],
  posGps: ["Live GPS", "ಲೈವ್ ಜಿಪಿಎಸ್", "लाइव जीपीएस"],
  posEst: ["Estimated from the route", "ಮಾರ್ಗದಿಂದ ಅಂದಾಜು", "रास्ते से अनुमान"],
  byRoad: ["by road (OSRM)", "ರಸ್ತೆ ದೂರ (OSRM)", "सड़क से (OSRM)"],
  estimate: ["estimated", "ಅಂದಾಜು", "अनुमान"],
  roadRoute: ["Road route {km} km · {time} driving (OSRM)", "ರಸ್ತೆ ಮಾರ್ಗ {km} ಕಿಮೀ · {time} ಚಾಲನೆ (OSRM)", "सड़क मार्ग {km} किमी · {time} ड्राइव (OSRM)"],
  handled: ["{n} of {m} houses done", "{m} ರಲ್ಲಿ {n} ಮನೆ ಮುಗಿದಿದೆ", "{m} में से {n} घर पूरे"],
  nextStop: ["Next stop", "ಮುಂದಿನ ನಿಲ್ದಾಣ", "अगला स्टॉप"],
  landmark: ["Landmark", "ಗುರುತು", "पहचान"],
  directions: ["Directions", "ದಾರಿ", "रास्ता"],
  call: ["Call", "ಕರೆ", "कॉल"],
  code: ["House's 4-digit code", "ಮನೆಯ 4 ಅಂಕಿಯ ಕೋಡ್", "घर का 4 अंकों का कोड"],
  delivered: ["Delivered", "ತಲುಪಿಸಲಾಗಿದೆ", "पहुँचा दिया"],
  deliveredOk: ["{label} delivered", "{label} ತಲುಪಿಸಲಾಗಿದೆ", "{label} पहुँचा"],
  notHome: ["Not delivered", "ತಲುಪಿಸಲಾಗಲಿಲ್ಲ", "नहीं पहुँचा"],
  notHomeTitle: ["Why could the bag not be delivered?", "ಚೀಲ ಏಕೆ ತಲುಪಿಸಲಾಗಲಿಲ್ಲ?", "थैला क्यों नहीं पहुँचा?"],
  notHomeNote: ["The bag comes back to the hub and the house is refunded or offered the next truck.",
    "ಚೀಲ ಹಬ್‌ಗೆ ವಾಪಸ್ ಬರುತ್ತದೆ; ಮನೆಗೆ ಹಣ ವಾಪಸ್ ಅಥವಾ ಮುಂದಿನ ಲಾರಿ.", "थैला हब पर लौटेगा; घर को पैसा वापस या अगला ट्रक."],
  rs_nobody: ["Nobody at home", "ಮನೆಯಲ್ಲಿ ಯಾರೂ ಇಲ್ಲ", "घर पर कोई नहीं"],
  rs_notfound: ["Could not find the house", "ಮನೆ ಸಿಗಲಿಲ್ಲ", "घर नहीं मिला"],
  rs_refused: ["The house refused the bag", "ಮನೆಯವರು ಚೀಲ ಬೇಡ ಎಂದರು", "घर वालों ने थैला नहीं लिया"],
  other: ["Something else", "ಬೇರೆ ಕಾರಣ", "कुछ और"],
  save: ["Save", "ಉಳಿಸಿ", "सहेजें"],
  allHandled: ["Every house is done. Drive back to the hub.", "ಎಲ್ಲಾ ಮನೆಗಳು ಮುಗಿದಿವೆ. ಹಬ್‌ಗೆ ಹಿಂತಿರುಗಿ.", "सब घर पूरे. हब लौटें."],
  ff: ["Fast-forward 15 min (demo)", "15 ನಿಮಿಷ ಮುಂದೆ (ಡೆಮೊ)", "15 मिनट आगे (डेमो)"],
  b_to_pack: ["To pack", "ಪ್ಯಾಕ್ ಮಾಡಬೇಕು", "पैक करना है"],
  b_sealed: ["Sealed", "ಸೀಲ್ ಆಗಿದೆ", "सील हुआ"],
  b_loaded: ["On the truck", "ಲಾರಿಯಲ್ಲಿದೆ", "ट्रक पर"],
  b_out: ["Out for delivery", "ಡೆಲಿವರಿಗೆ ಹೊರಟಿದೆ", "डिलीवरी पर"],
  b_delivered: ["Delivered", "ತಲುಪಿಸಲಾಗಿದೆ", "पहुँचा दिया"],
  b_returned: ["Not delivered", "ತಲುಪಿಸಲಾಗಲಿಲ್ಲ", "नहीं पहुँचा"],
  // stock
  stockSub: ["Sellers' consignment stock. It stays theirs until a paid order takes it; unsold stock goes back.",
    "ಮಾರಾಟಗಾರರ ಕನ್ಸೈನ್‌ಮೆಂಟ್ ದಾಸ್ತಾನು. ಪಾವತಿಯಾದ ಆರ್ಡರ್ ತೆಗೆದುಕೊಳ್ಳುವವರೆಗೆ ಅವರದೇ; ಮಾರಾಟವಾಗದ್ದು ವಾಪಸ್.",
    "विक्रेताओं का कंसाइनमेंट स्टॉक. पैसे वाले ऑर्डर तक उनका रहता है; बिना बिका वापस जाता है."],
  seller: ["Seller", "ಮಾರಾಟಗಾರ", "विक्रेता"],
  onShelf: ["On shelf", "ಶೆಲ್ಫ್‌ನಲ್ಲಿ", "शेल्फ़ पर"],
  reserved: ["Reserved", "ಕಾಯ್ದಿರಿಸಿದ", "आरक्षित"],
  bestBefore: ["Best before", "ಇದಕ್ಕೂ ಮೊದಲು ಬಳಸಿ", "इससे पहले"],
  returnBy: ["Back by", "ವಾಪಸ್ ದಿನ", "वापसी तक"],
  dueBack: ["Due back", "ವಾಪಸ್ ಕಳುಹಿಸಬೇಕು", "वापस भेजना है"],
  sendBack: ["Send back", "ವಾಪಸ್ ಕಳುಹಿಸಿ", "वापस भेजें"],
  noStock: ["No seller stock at this hub", "ಈ ಹಬ್‌ನಲ್ಲಿ ಮಾರಾಟಗಾರರ ದಾಸ್ತಾನು ಇಲ್ಲ", "इस हब पर विक्रेता का स्टॉक नहीं"],
  // map and history
  legendReady: ["Ready for a truck", "ಲಾರಿಗೆ ಸಿದ್ಧ", "ट्रक के लिए तैयार"],
  legendFilling: ["Still filling", "ಇನ್ನೂ ತುಂಬುತ್ತಿದೆ", "अभी भर रहा है"],
  hub: ["Hub", "ಹಬ್", "हब"],
  allTrucks: ["All trucks from this hub", "ಈ ಹಬ್‌ನ ಎಲ್ಲಾ ಲಾರಿಗಳು", "इस हब के सभी ट्रक"],
  noRuns: ["No truck has been sent yet", "ಇನ್ನೂ ಯಾವ ಲಾರಿಯೂ ಹೋಗಿಲ್ಲ", "अभी कोई ट्रक नहीं गया"],
  started: ["Started", "ಆರಂಭ", "शुरू"],
  back: ["All trucks", "ಎಲ್ಲಾ ಲಾರಿಗಳು", "सभी ट्रक"],
});
type HK = keyof typeof HW;

/* ------------------------------------------------------------------------------------------------ desk context */
type Desk = { hubId?: string; base: string };
const DeskCtx = createContext<Desk>({ base: "/hub" });

function useDesk() {
  const d = useContext(DeskCtx);
  const url = useCallback((path: string) => (d.hubId ? `${path}${path.includes("?") ? "&" : "?"}hub=${encodeURIComponent(d.hubId)}` : path),
    [d.hubId]);
  return { ...d, url };
}

/** Coalesce bursts of live events into one reload. */
export function useSoon(fn: () => void, ms = 700) {
  const f = useRef(fn);
  f.current = fn;
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  return useCallback(() => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => f.current(), ms);
  }, [ms]);
}

export function hubNav(t: (k: HK) => string, base: string): NavItem[] {
  return [
    { to: base, label: t("today"), icon: LayoutDashboard, end: true },
    { to: `${base}/goods`, label: t("goods"), icon: PackageCheck },
    { to: `${base}/runs`, label: t("trucks"), icon: Truck },
    { to: `${base}/stock`, label: t("stock"), icon: Warehouse },
    { to: `${base}/map`, label: t("area"), icon: MapIcon },
  ];
}

export default function HubApp() {
  const t = useT(HW);
  const { me } = useAuth();
  return (
    <ConsoleShell nav={hubNav(t, "/hub")} title={me?.hub?.name ?? t("hub")} sub={me?.hub?.place_name}>
      <HubDesk base="/hub" />
    </ConsoleShell>
  );
}

/** The desk's pages. In the admin console it is shown for one hub with its own row of tabs. */
export function HubDesk({ hubId, base, tabs = false }: { hubId?: string; base: string; tabs?: boolean }) {
  const t = useT(HW);
  return (
    <DeskCtx.Provider value={{ hubId, base }}>
      {tabs ? (
        <nav className="mb-4 flex gap-1 overflow-x-auto rounded-md border bg-white p-1" aria-label="Hub">
          {hubNav(t, base).map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => cn("flex shrink-0 items-center gap-1.5 rounded px-3 py-1.5 font-semibold",
              isActive ? "bg-ink text-white" : "hover:bg-surface")}>
              <Icon className="h-4 w-4" />{label}
            </NavLink>
          ))}
        </nav>
      ) : null}
      <Routes>
        <Route index element={<Today />} />
        <Route path="goods" element={<Goods />} />
        <Route path="runs" element={<Runs />} />
        <Route path="runs/:id" element={<RunPage />} />
        <Route path="stock" element={<Stock />} />
        <Route path="map" element={<Area />} />
        <Route path="*" element={<Navigate to={base} replace />} />
      </Routes>
    </DeskCtx.Provider>
  );
}

/* ------------------------------------------------------------------------------------------------ shared bits */
function stepOf(run: any): number {
  switch (run.state) {
    case "confirmed": return 0;
    case "packing": return run.bag_states?.to_pack ? 1 : 2;
    case "loaded": return 2;
    case "on_route": return 3;
    default: return 4;
  }
}

function RunState({ state }: { state: string }) {
  const t = useT(HW);
  const tone = { confirmed: "bg-warning-soft text-warning", packing: "bg-primary-soft text-primary", loaded: "bg-primary-soft text-primary",
    on_route: "bg-board-soft text-ink", done: "bg-success-soft text-success", cancelled: "bg-surface text-muted-foreground" }[state] ?? "bg-surface";
  return <span className={cn("whitespace-nowrap rounded px-2 py-0.5 text-small font-semibold", tone)}>{t(`st_${state}` as HK)}</span>;
}

function BagState({ state }: { state: string }) {
  const t = useT(HW);
  const tone = { to_pack: "bg-warning-soft text-warning", sealed: "bg-primary-soft text-primary", loaded: "bg-primary-soft text-primary",
    out: "bg-board-soft text-ink", delivered: "bg-success-soft text-success", returned: "bg-danger-soft text-destructive" }[state] ?? "bg-surface";
  return <span className={cn("shrink-0 rounded px-2 py-0.5 text-small font-semibold", tone)}>{t(`b_${state}` as HK)}</span>;
}

function stepCounts(run: any) {
  const s = run.bag_states ?? {};
  const n = (k: string) => s[k] ?? 0;
  return {
    goods: [run.pos_received, run.pos_total],
    pack: [run.bags - n("to_pack"), run.bags],
    load: [n("loaded") + n("out") + n("delivered") + n("returned"), run.bags],
    deliver: [n("delivered") + n("returned"), run.bags],
  } as Record<string, [number, number]>;
}

function MiniSteps({ run, className }: { run: any; className?: string }) {
  const cur = stepOf(run);
  return (
    <div className={cn("flex items-center gap-1", className)} aria-hidden>
      {[0, 1, 2, 3].map((i) => (
        <span key={i} className={cn("h-2 w-8 rounded-full", i < cur ? "bg-success" : i === cur ? "bg-primary" : "bg-input")} />
      ))}
    </div>
  );
}

function RunRow({ run }: { run: any }) {
  const t = useT(HW);
  const { base } = useDesk();
  return (
    <Link to={`${base}/runs/${run.id}`} className="flex items-center gap-3 rounded-md border bg-white p-3 hover:border-primary">
      <Truck className="h-6 w-6 shrink-0 text-primary" />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="font-bold">{t("run", { n: run.number })}</span>
          <span className="text-muted-foreground">{run.truck?.name}</span>
          <RunState state={run.state} />
        </div>
        <div className="text-small text-muted-foreground num">
          {run.bags} {t("bags").toLowerCase()} · {kg(run.kg)} · {inr(run.value_rs)} · {when(run.created_at)}
        </div>
        {run.state !== "done" && run.state !== "cancelled" ? <MiniSteps run={run} className="mt-2 sm:hidden" /> : null}
      </div>
      {run.state !== "done" && run.state !== "cancelled" ? <MiniSteps run={run} className="hidden sm:flex" /> : null}
      <ChevronRight className="h-5 w-5 shrink-0 text-muted-foreground" />
    </Link>
  );
}

function GroupRow({ g, rides = false }: { g: any; rides?: boolean }) {
  const t = useT(HW);
  return (
    <div className="flex items-center gap-3 py-2">
      <span className={cn("grid h-9 w-9 shrink-0 place-items-center rounded-full text-small font-bold",
        g.ready ? "bg-success text-white" : "bg-warning-soft text-warning")}>{g.id}</span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline justify-between gap-x-3">
          <span className="font-semibold">{t("housesN", { n: g.houses })} · {kg(g.kg)}</span>
          <span className="text-small num">{inr(g.value_rs)} / {inr(g.threshold_rs)}</span>
        </div>
        <Progress value={g.pct} className="mt-1 h-2" indicatorClassName={g.ready ? "bg-success" : "bg-warning"} />
      </div>
      <span className={cn("w-28 shrink-0 text-right text-small font-semibold", g.ready || rides ? "text-success" : "text-muted-foreground")}>
        {g.ready ? t("ready") : rides ? t("rideAlong") : t("more", { rs: inr(g.missing_rs) })}
      </span>
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ today */
function Today() {
  const t = useT(HW);
  const tc = useT(C);
  const { lang } = useLang();
  const { url, base } = useDesk();
  const go = useNavigate();
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  const [truck, setTruck] = useState("");
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => get(url("/api/hub/today")).then((r) => { setD(r); setErr(""); }).catch((e) => setErr(explain(e, lang))),
    [url, lang]);
  usePoll(load, 20000, [load]);
  const soon = useSoon(load);
  useLive((e) => { if (["runs", "groups", "orders", "hub"].includes(e.topic)) soon(); });
  if (err && !d) return <Notice tone="warn">{err}</Notice>;
  if (!d) return <Spinner />;
  const p = d.plan;
  const idle = d.trucks.filter((x: any) => x.status === "idle");
  const chosenTruck = truck || p.truck?.id || idle[0]?.id || "";
  const threshold = p.threshold_rs;
  const best = [...d.groups].sort((a: any, b: any) => b.pct - a.pct)[0];
  const confirm = async () => {
    setBusy(true);
    try {
      const run = await post(url("/api/hub/runs"), { truck_id: chosenTruck || null });
      setAsk(false);
      go(`${base}/runs/${run.id}`);
    } catch (e) {
      toast.error(explain(e, lang));
      load();
    } finally {
      setBusy(false);
    }
  };
  const groups = [...d.groups].sort((a: any, b: any) => Number(b.ready) - Number(a.ready) || b.pct - a.pct);
  return (
    <div className="space-y-4">
      <PageTitle sub={d.hub.place_name}>{d.hub.name}</PageTitle>
      <WeatherCard forecast={d.weather} />
      {d.inbound_waiting || d.shipments_waiting || d.returns_due ? (
        <div className="space-y-2">
          {d.inbound_waiting ? <AlertLink to={`${base}/goods`}>{t("alertGoods")}</AlertLink> : null}
          {d.shipments_waiting ? <AlertLink to={`${base}/goods`}>{t("alertShip", { n: d.shipments_waiting })}</AlertLink> : null}
          {d.returns_due ? <AlertLink to={`${base}/stock`}>{t("alertReturns", { n: d.returns_due })}</AlertLink> : null}
        </div>
      ) : null}

      <Panel title={t("nextTruck")} className={cn(p.ok && "border-success")}>
        {p.ok ? (
          <div className="space-y-3">
            <p className="flex items-center gap-2 text-body-lg font-bold text-success"><CheckCircle2 className="h-5 w-5" />{t("canGo")}</p>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Stat label={t("houses")} value={p.houses} />
              <Stat label={t("weight")} value={<span>{kg(p.kg)} <span className="text-small font-normal text-muted-foreground">{t("ofCap", { cap: kg(p.capacity_kg) })}</span></span>} />
              <Stat label={t("value")} value={inr(p.value_rs)} />
              <Stat label={t("road")} value={<span className="text-body-lg">{t("roadVal", { km: p.distance_km, time: duration(p.minutes, lang) })}</span>} />
            </div>
            <div className="flex flex-wrap items-end gap-3">
              {idle.length > 1 ? (
                <Field label={t("chooseTruck")}>
                  <select className="h-11 rounded-md border border-input bg-surface px-3" value={chosenTruck} onChange={(e) => setTruck(e.target.value)}>
                    {idle.map((x: any) => <option key={x.id} value={x.id}>{x.name} · {kg(x.capacity_kg)}</option>)}
                  </select>
                </Field>
              ) : null}
              <Button size="lg" onClick={() => setAsk(true)}><Truck className="h-5 w-5" />{t("confirmTruck")}</Button>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <p className="text-body-lg">
              {p.reason === "no_truck" ? t("r_no_truck")
                : p.reason === "below_minimum" ? t("r_below_minimum", { kg: kg(p.kg), min: kg(p.min_kg) })
                : t("r_no_ready_group", { rs: inr(threshold ?? 15000) })}
            </p>
            {p.reason === "below_minimum" ? (
              <Progress value={Math.min(100, (100 * p.kg) / Math.max(1, p.min_kg))} className="h-3" indicatorClassName="bg-primary" />
            ) : p.reason === "no_ready_group" && best ? <GroupRow g={best} /> : null}
            <p className="text-small text-muted-foreground">{t("waitingAll", { kg: kg(p.waiting_kg) })}</p>
          </div>
        )}
      </Panel>

      <Panel title={t("activeTrucks")}>
        {d.runs.length ? <div className="space-y-2">{d.runs.map((r: any) => <RunRow key={r.id} run={r} />)}</div>
          : <p className="text-muted-foreground">{t("noActive")}</p>}
      </Panel>

      <Panel title={t("groupsTitle")} action={<Link className="inline-flex min-h-10 items-center text-small font-semibold text-primary underline" to={`${base}/map`}>{t("area")}</Link>}>
        <p className="mb-2 text-small text-muted-foreground">{t("groupsHint", { rs: inr(threshold ?? 15000) })}</p>
        {groups.length ? <div className="divide-y">{groups.map((g: any) => <GroupRow key={g.id} g={g} rides={(p.ride_along ?? []).includes(g.id)} />)}</div>
          : <p className="text-muted-foreground">{t("noGroups")}</p>}
      </Panel>

      <Dialog open={ask} onOpenChange={setAsk}>
        <DialogContent className="max-w-md">
          <DialogTitle>{t("confirmTitle")}</DialogTitle>
          <DialogDescription>{t("confirmNote")}</DialogDescription>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-md bg-surface p-2"><div className="text-small text-muted-foreground">{t("houses")}</div><div className="font-bold num">{p.houses}</div></div>
            <div className="rounded-md bg-surface p-2"><div className="text-small text-muted-foreground">{t("weight")}</div><div className="font-bold num">{kg(p.kg)}</div></div>
            <div className="rounded-md bg-surface p-2"><div className="text-small text-muted-foreground">{t("value")}</div><div className="font-bold num">{inr(p.value_rs)}</div></div>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setAsk(false)}>{tc("cancel")}</Button>
            <Button disabled={busy} onClick={confirm}>{busy ? <Spinner className="text-white" /> : null}{t("confirm")}</Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function AlertLink({ to, children }: { to: string; children: React.ReactNode }) {
  return (
    <Link to={to} className="flex items-center gap-2 rounded-md bg-warning-soft px-4 py-3 font-semibold text-[#7a3d06] hover:underline">
      <AlertTriangle className="h-5 w-5 shrink-0" /><span className="flex-1">{children}</span><ChevronRight className="h-5 w-5" />
    </Link>
  );
}

/* ------------------------------------------------------------------------------------------------ goods in */
function Goods() {
  const t = useT(HW);
  const { lang } = useLang();
  const { url } = useDesk();
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => get(url("/api/hub/inbound")).then((r) => { setD(r); setErr(""); }).catch((e) => setErr(explain(e, lang))),
    [url, lang]);
  usePoll(load, 20000, [load]);
  const soon = useSoon(load);
  useLive((e) => { if (["runs", "hub"].includes(e.topic)) soon(); });
  if (err && !d) return <Notice tone="warn">{err}</Notice>;
  if (!d) return <Spinner />;
  return (
    <div className="max-w-4xl space-y-4">
      <PageTitle sub={t("goodsSub")}>{t("goods")}</PageTitle>
      {!d.purchase_orders.length && !d.shipments.length ? <EmptyState title={t("noGoods")} /> : null}
      {d.purchase_orders.map((po: any) => <Receive key={po.id} kind="po" item={po} onDone={load} />)}
      {d.shipments.length ? <h2 className="pt-2 text-h3 font-bold">{t("shipments")}</h2> : null}
      {d.shipments.map((sh: any) => <Receive key={sh.id} kind="shipment" item={sh} onDone={load} />)}
    </div>
  );
}

function Receive({ kind, item, onDone }: { kind: "po" | "shipment"; item: any; onDone: () => void }) {
  const t = useT(HW);
  const { lang } = useLang();
  const { url } = useDesk();
  const received = item.state === "received";
  const [counts, setCounts] = useState<Record<string, { good: string; damaged: string }>>(() =>
    Object.fromEntries(item.lines.map((l: any) => [l.sku_id, { good: String(l.units), damaged: "0" }])));
  const [busy, setBusy] = useState(false);
  const over = item.lines.some((l: any) => (Number(counts[l.sku_id]?.good) || 0) + (Number(counts[l.sku_id]?.damaged) || 0) > l.units);
  const set = (sku: string, k: "good" | "damaged", v: string) => setCounts((c) => ({ ...c, [sku]: { ...c[sku], [k]: v.replace(/\D/g, "").slice(0, 6) } }));
  const submit = async () => {
    setBusy(true);
    try {
      const body = { counts: Object.fromEntries(Object.entries(counts).map(([k, v]) => [k, { good: Number(v.good) || 0, damaged: Number(v.damaged) || 0 }])) };
      await post(url(kind === "po" ? `/api/hub/pos/${item.id}/receive` : `/api/hub/shipments/${item.id}/receive`), body);
      toast.success(t("checkedIn"));
      onDone();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  const status = kind === "shipment" ? null : item.source === "hub_stock" ? t("fromStock") : t(`po_${item.state}` as HK);
  return (
    <Panel title={<span className="flex flex-wrap items-center gap-2">{item.seller}
      {kind === "po" && item.run ? <span className="text-small font-normal text-muted-foreground">· {t("forTruck", { n: item.run })}</span> : null}</span>}
           action={status ? <span className={cn("rounded px-2 py-0.5 text-small font-semibold", received ? "bg-success-soft text-success"
             : item.state === "sent" ? "bg-warning-soft text-warning" : "bg-primary-soft text-primary")}>{status}</span> : null}>
      {kind === "shipment" ? (
        <p className="mb-2 text-small text-muted-foreground">{t("expected")}: {when(item.eta)}{item.vehicle ? ` · ${t("vehicle")}: ${item.vehicle}` : ""}</p>
      ) : null}
      <div className="overflow-x-auto">
        <Table>
          <THead><TR><TH>{t("item")}</TH><TH className="text-right">{t("sent")}</TH>
            <TH className="text-right">{t("good")}</TH><TH className="text-right">{t("damaged")}</TH>{received ? <TH className="text-right">{t("short")}</TH> : null}</TR></THead>
          <TBody>
            {item.lines.map((l: any) => {
              const r = item.received?.[l.sku_id];
              return (
                <TR key={l.sku_id}>
                  <TD><span className="font-semibold"><ProductEmoji type={l.type_id} />{l.name}</span>{l.pack ? <span className="text-small text-muted-foreground"> · {l.pack}</span> : null}</TD>
                  <TD className="text-right num">{l.units}</TD>
                  {received ? (
                    <>
                      <TD className="text-right num">{r?.good ?? 0}</TD><TD className="text-right num">{r?.damaged ?? 0}</TD>
                      <TD className={cn("text-right num", r?.short ? "font-bold text-destructive" : "")}>{r?.short ?? 0}</TD>
                    </>
                  ) : (
                    <>
                      <TD className="text-right"><Input aria-label={`${t("good")} ${l.name}`} inputMode="numeric" className="ml-auto h-10 w-20 text-right num"
                                                       value={counts[l.sku_id]?.good ?? ""} onChange={(e) => set(l.sku_id, "good", e.target.value)} /></TD>
                      <TD className="text-right"><Input aria-label={`${t("damaged")} ${l.name}`} inputMode="numeric" className="ml-auto h-10 w-20 text-right num"
                                                       value={counts[l.sku_id]?.damaged ?? ""} onChange={(e) => set(l.sku_id, "damaged", e.target.value)} /></TD>
                    </>
                  )}
                </TR>
              );
            })}
          </TBody>
        </Table>
      </div>
      {!received ? (
        <div className="mt-3 flex flex-wrap items-center justify-end gap-3">
          {over ? <span className="text-small font-semibold text-destructive">{t("tooMany")}</span> : null}
          <Button disabled={busy || over} onClick={submit}><PackageCheck className="h-4 w-4" />{t("checkIn")}</Button>
        </div>
      ) : null}
    </Panel>
  );
}

/* ------------------------------------------------------------------------------------------------ trucks */
function Runs() {
  const t = useT(HW);
  const { lang } = useLang();
  const { url } = useDesk();
  const [rows, setRows] = useState<any[] | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => get(url("/api/hub/runs")).then((r) => { setRows(r.runs); setErr(""); }).catch((e) => setErr(explain(e, lang))),
    [url, lang]);
  usePoll(load, 30000, [load]);
  if (err && !rows) return <Notice tone="warn">{err}</Notice>;
  return (
    <div className="max-w-4xl space-y-4">
      <PageTitle>{t("allTrucks")}</PageTitle>
      {!rows ? <Spinner /> : !rows.length ? <EmptyState title={t("noRuns")} /> : (
        <div className="space-y-2">{rows.map((r) => <RunRow key={r.id} run={r} />)}</div>
      )}
    </div>
  );
}

const STEPS = ["s_goods", "s_pack", "s_load", "s_deliver"] as const;
const STEP_KEYS = ["goods", "pack", "load", "deliver"] as const;

function RunPage() {
  const t = useT(HW);
  const { lang } = useLang();
  const { url, base } = useDesk();
  const { id = "" } = useParams();
  const [run, setRun] = useState<any>(null);
  const [err, setErr] = useState("");
  const [view, setView] = useState<number | null>(null);
  const load = useCallback(() => get(url(`/api/hub/runs/${id}`)).then((r) => { setRun(r); setErr(""); }).catch((e) => setErr(explain(e, lang))),
    [url, id, lang]);
  usePoll(load, 15000, [load]);
  const soon = useSoon(load, 500);
  useLive((e) => {
    if (e.topic === "truck" && e.data?.run === id) {
      setRun((r: any) => (r ? { ...r, position: { lat: e.data.lat, lng: e.data.lng, source: e.data.source,
        at: new Date(typeof e.ts === "number" ? e.ts * 1000 : Date.now()).toISOString() } } : r));
    } else if (e.topic === "runs" && (!e.data?.run || e.data.run === id)) soon();
    else if (e.topic === "orders" && e.data?.run_id === id) soon();
  });
  const current = run ? stepOf(run) : 0;
  useEffect(() => setView(null), [current]);
  if (err && !run) return <Notice tone="warn">{err}</Notice>;
  if (!run) return <Spinner />;
  const step = view ?? Math.min(current, 3);
  const counts = stepCounts(run);
  const s = run.bag_states ?? {};
  return (
    <div className="space-y-4">
      <Link to={`${base}/runs`} className="inline-flex min-h-10 items-center text-small font-semibold text-primary underline">← {t("back")}</Link>
      <PageTitle sub={<span className="flex flex-wrap items-center gap-2">{run.truck?.name}<RunState state={run.state} /></span>}
                 action={<Link className={buttonVariants({ variant: "outline", size: "sm" })} to={`/check/${run.id}`}>{t("checkPrices")}</Link>}>
        {t("run", { n: run.number })}
      </PageTitle>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={t("bags")} value={run.bags} />
        <Stat label={t("weight")} value={kg(run.kg)} />
        <Stat label={t("value")} value={inr(run.value_rs)} />
        <Stat label={t("distance")} value={`${run.road?.distance_km ?? run.distance_km ?? 0} km`}
              hint={run.road ? t("byRoad") : t("estimate")} />
      </div>
      {run.state === "done" ? <Notice tone="ok">{t("doneSummary", { d: s.delivered ?? 0, r: s.returned ?? 0 })}</Notice> : null}
      <ol className="grid grid-cols-2 gap-2 md:grid-cols-4">
        {STEPS.map((k, i) => {
          const [n, m] = counts[STEP_KEYS[i]];
          const done = i < current;
          const now = i === current;
          return (
            <li key={k}>
              <button onClick={() => setView(i)} aria-current={step === i ? "step" : undefined}
                      className={cn("w-full rounded-md border bg-white px-3 py-2 text-left", done && "border-success bg-success-soft",
                        now && "border-ink bg-ink text-white", step === i && "ring-[3px] ring-primary/40")}>
                <span className="flex items-center gap-1.5 font-bold">
                  {done ? <CheckCircle2 className="h-4 w-4 text-success" /> : <span className="num">{i + 1}.</span>}{t(k)}
                </span>
                <span className={cn("block text-small num", now ? "text-white/80" : "text-muted-foreground")}>{t("nOfM", { n, m })}</span>
              </button>
            </li>
          );
        })}
      </ol>
      {step === 0 ? <GoodsStep run={run} reload={load} /> : step === 1 ? <PackStep run={run} reload={load} />
        : step === 2 ? <LoadStep run={run} reload={load} /> : <DeliverStep run={run} reload={load} />}
    </div>
  );
}

function GoodsStep({ run, reload }: { run: any; reload: () => void }) {
  const t = useT(HW);
  if (!run.purchase_orders?.length) return <EmptyState title={t("noGoods")} />;
  return <div className="space-y-3">{run.purchase_orders.map((po: any) => <Receive key={po.id} kind="po" item={{ ...po, run: run.number }} onDone={reload} />)}</div>;
}

function PackStep({ run, reload }: { run: any; reload: () => void }) {
  const t = useT(HW);
  const [filter, setFilter] = useState<"to_pack" | "sealed" | "all">("to_pack");
  const [q, setQ] = useState("");
  const [printing, setPrinting] = useState<any[] | null>(null);
  const [limit, setLimit] = useState(24);
  useEffect(() => setLimit(24), [filter, q]);
  const canPack = ["packing", "loaded"].includes(run.state);
  const all: any[] = run.bag_list ?? [];
  const n = { to_pack: all.filter((b) => b.state === "to_pack").length, sealed: all.filter((b) => b.state === "sealed").length, all: all.length };
  const shown = all.filter((b) => (filter === "all" || b.state === filter) &&
    (!q || `${b.label} ${b.household} ${b.place}`.toLowerCase().includes(q.toLowerCase())));
  return (
    <div className="space-y-3">
      {!canPack && run.state === "confirmed" ? <Notice tone="warn">{t("waitGoods")}</Notice> : null}
      <div className="flex flex-wrap items-center gap-2">
        {(["to_pack", "sealed", "all"] as const).map((f) => (
          <button key={f} onClick={() => setFilter(f)} className={cn("rounded-full border px-3 py-1.5 font-semibold",
            filter === f ? "border-ink bg-ink text-white" : "bg-white")}>{t(`f_${f}` as HK)} <span className="num">{n[f]}</span></button>
        ))}
        <div className="relative ml-auto w-full sm:w-64">
          <Search className="pointer-events-none absolute left-3 top-3 h-5 w-5 text-muted-foreground" />
          <Input aria-label={t("find")} placeholder={t("find")} className="pl-10" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        {n.sealed ? (
          <Button variant="outline" onClick={() => setPrinting(all.filter((b) => b.state === "sealed"))}><Printer className="h-4 w-4" />{t("printAll")}</Button>
        ) : null}
      </div>
      {!shown.length ? <EmptyState title={t("noBags")} /> : (
        <>
          <div className="grid gap-3 xl:grid-cols-2">
            {shown.slice(0, limit).map((b) => <BagCard key={b.id} bag={b} run={run} canPack={canPack} onDone={reload} onPrint={() => setPrinting([b])} />)}
          </div>
          {shown.length > limit ? (
            <Button variant="outline" className="w-full" onClick={() => setLimit(limit + 24)}>{t("showMore", { n: shown.length - limit })}</Button>
          ) : null}
        </>
      )}
      {printing ? <LabelSheet bags={printing} run={run} onDone={() => setPrinting(null)} /> : null}
    </div>
  );
}

function BagLines({ bag }: { bag: any }) {
  const t = useT(HW);
  return (
    <ul className="mt-2 space-y-1">
      {bag.lines.map((l: any) => (
        <li key={l.sku_id} className="flex gap-2">
          <span className="w-9 shrink-0 text-right font-bold num">{l.qty}×</span>
          <span><ProductEmoji type={l.type_id} />{l.name} <span className="text-muted-foreground">{l.pack}</span>
            {l.fresh ? <Badge className="ml-1 bg-success-soft text-success">{t("fresh")}</Badge> : null}</span>
        </li>
      ))}
    </ul>
  );
}

function BagCard({ bag, run, canPack, onDone, onPrint }: { bag: any; run: any; canPack: boolean; onDone: () => void; onPrint: () => void }) {
  const t = useT(HW);
  const tc = useT(C);
  const { lang } = useLang();
  const { url } = useDesk();
  const [grams, setGrams] = useState(bag.checked_g ? String(bag.checked_g) : "");
  const [seal, setSeal] = useState(bag.seal_no || "");
  const [editing, setEditing] = useState(false);
  const [warn, setWarn] = useState("");
  const [busy, setBusy] = useState(false);
  const form = canPack && (bag.state === "to_pack" || (bag.state === "sealed" && editing));
  const pack = async (force = false) => {
    setBusy(true);
    try {
      await post(url(`/api/hub/bags/${bag.id}/pack`), { grams: grams ? Number(grams) : null, seal: seal.trim(), force });
      setWarn("");
      setEditing(false);
      toast.success(t("sealedOk", { label: bag.label }));
      onDone();
    } catch (e) {
      if (e instanceof ApiError && e.status === 422) setWarn(explain(e, lang));
      else toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  const loadBag = async () => {
    setBusy(true);
    try {
      await post(url(`/api/hub/bags/${bag.id}/load`));
      onDone();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="rounded-md border bg-white p-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="text-h3 font-bold num">{bag.label}</div>
          <div className="font-semibold">{bag.household}</div>
          <div className="text-small text-muted-foreground">{bag.place}{bag.landmark ? ` · ${bag.landmark}` : ""}</div>
        </div>
        <BagState state={bag.state} />
      </div>
      <BagLines bag={bag} />
      <div className="mt-2 text-small text-muted-foreground">{t("expWeight")}: <b className="num">{kg(bag.expected_g / 1000)}</b></div>
      {form ? (
        <div className="mt-3 space-y-2">
          <div className="grid grid-cols-2 gap-2">
            <Field label={t("scale")}><Input inputMode="numeric" className="num" value={grams} onChange={(e) => { setWarn(""); setGrams(e.target.value.replace(/\D/g, "").slice(0, 6)); }} /></Field>
            <Field label={t("seal")}><Input value={seal} maxLength={20} onChange={(e) => setSeal(e.target.value.toUpperCase())} /></Field>
          </div>
          {warn ? (
            <Notice tone="warn">
              <p>{warn}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <Button size="sm" variant="outline" onClick={() => setWarn("")}>{t("checkAgain")}</Button>
                <Button size="sm" disabled={busy} onClick={() => pack(true)}>{t("packAnyway")}</Button>
              </div>
            </Notice>
          ) : (
            <div className="flex gap-2">
              <Button disabled={busy || !seal.trim()} onClick={() => pack(false)}><Package className="h-4 w-4" />{t("sealBag")}</Button>
              {editing ? <Button variant="ghost" onClick={() => setEditing(false)}>{tc("cancel")}</Button> : null}
            </div>
          )}
        </div>
      ) : bag.state !== "to_pack" ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="text-small font-semibold">{t("sealInfo", { seal: bag.seal_no || "—", w: bag.checked_g ? kg(bag.checked_g / 1000) : t("notWeighed") })}</span>
          <span className="flex-1" />
          <Button size="sm" variant="outline" onClick={onPrint}><Printer className="h-4 w-4" />{t("printLabel")}</Button>
          {bag.state === "sealed" && canPack ? (
            <>
              <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>{t("change")}</Button>
              <Button size="sm" disabled={busy} onClick={loadBag}><Truck className="h-4 w-4" />{t("load")}</Button>
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

/** A sheet of bag labels, printed on its own (the rest of the page is hidden while printing). */
function LabelSheet({ bags, run, onDone }: { bags: any[]; run: any; onDone: () => void }) {
  const t = useT(HW);
  const done = useRef(onDone);
  done.current = onDone;
  useEffect(() => {
    document.body.classList.add("gp-printing");
    const after = () => {
      document.body.classList.remove("gp-printing");
      done.current();
    };
    window.addEventListener("afterprint", after);
    const id = window.setTimeout(() => window.print(), 150);
    return () => {
      window.clearTimeout(id);
      window.removeEventListener("afterprint", after);
      document.body.classList.remove("gp-printing");
    };
  }, []);
  const link = `${window.location.origin}/check/${run.id}`;
  return createPortal(
    <div className="gp-print p-4">
      <div className="grid grid-cols-2 gap-3">
        {bags.map((b) => (
          <div key={b.id} className="gp-label flex gap-3 rounded border-2 border-black p-3 text-black">
            <QRCodeSVG value={link} size={92} level="M" />
            <div className="min-w-0 flex-1">
              <div className="text-[28px] font-bold leading-none">{b.label}</div>
              <div className="mt-1 text-[15px] font-bold">{b.household}</div>
              <div className="text-[12px]">{b.place}{b.landmark ? ` · ${b.landmark}` : ""}</div>
              {b.digipin ? <div className="text-[12px] font-semibold">DIGIPIN {b.digipin}</div> : null}
              <div className="mt-1 text-[12px]">{t("seal")}: <b>{b.seal_no || "—"}</b> · {b.lines.length} · {kg((b.checked_g || b.expected_g) / 1000)}</div>
              <div className="text-[11px]">{t("run", { n: run.number })} · GramPool</div>
              <div className="mt-1 text-[10px] leading-tight">{t("scanToCheck")}</div>
            </div>
          </div>
        ))}
      </div>
    </div>,
    document.body,
  );
}

function LoadStep({ run, reload }: { run: any; reload: () => void }) {
  const t = useT(HW);
  const { lang } = useLang();
  const { url } = useDesk();
  const [busy, setBusy] = useState(false);
  const all: any[] = run.bag_list ?? [];
  const sealed = all.filter((b) => b.state === "sealed").sort((a, b) => b.seq - a.seq);
  const toPack = all.filter((b) => b.state === "to_pack").length;
  const onTruck = all.filter((b) => b.state === "loaded").length;
  const loadOne = async (b: any) => post(url(`/api/hub/bags/${b.id}/load`));
  const loadAll = async () => {
    setBusy(true);
    try {
      for (const b of sealed) await loadOne(b);
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
      reload();
    }
  };
  const start = async () => {
    setBusy(true);
    try {
      await post(url(`/api/hub/runs/${run.id}/start`));
      reload();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  if (["on_route", "done"].includes(run.state)) return <Notice tone="ok">{t("allLoaded")}</Notice>;
  return (
    <div className="space-y-3">
      {run.state === "loaded" ? (
        <Panel className="border-success">
          <p className="flex items-center gap-2 text-body-lg font-bold text-success"><CheckCircle2 className="h-5 w-5" />{t("allLoaded")}</p>
          <p className="mt-1 text-muted-foreground">{t("startNote")}</p>
          <Button size="lg" className="mt-3" disabled={busy} onClick={start}><Play className="h-5 w-5" />{t("startTrip")}</Button>
        </Panel>
      ) : null}
      {toPack ? <Notice tone="warn">{t("stillToPack", { n: toPack })}</Notice> : null}
      {run.state === "confirmed" ? <Notice tone="warn">{t("waitGoods")}</Notice> : null}
      {sealed.length ? (
        <Panel title={t("loadAll", { n: sealed.length })} action={<Button disabled={busy} onClick={loadAll}><Truck className="h-4 w-4" />{t("load")}</Button>}>
          <p className="mb-2 text-small text-muted-foreground">{t("loadOrder")}</p>
          <div className="divide-y">
            {sealed.map((b) => (
              <div key={b.id} className="flex items-center gap-3 py-2">
                <span className="w-24 shrink-0 font-bold num">{b.label}</span>
                <span className="min-w-0 flex-1 truncate">{b.household} <span className="text-muted-foreground">· {b.place}</span></span>
                <Button size="sm" variant="outline" disabled={busy} onClick={async () => {
                  setBusy(true);
                  try { await loadOne(b); } catch (e) { toast.error(explain(e, lang)); } finally { setBusy(false); reload(); }
                }}>{t("load")}</Button>
              </div>
            ))}
          </div>
        </Panel>
      ) : null}
      {onTruck ? <p className="text-muted-foreground">{t("onTruck", { n: onTruck })}</p> : null}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ delivering */
function GpsShare({ truckId }: { truckId: string }) {
  const t = useT(HW);
  const { lang } = useLang();
  const { url } = useDesk();
  const [on, setOn] = useState(false);
  const [status, setStatus] = useState<"" | "waiting" | "on" | "denied" | "insecure" | "error">("");
  const [sent, setSent] = useState<Date | null>(null);
  const [err, setErr] = useState("");
  const last = useRef(0);
  useEffect(() => {
    if (!on) return;
    if (!window.isSecureContext) { setStatus("insecure"); setOn(false); return; }
    if (!navigator.geolocation) { setStatus("error"); setOn(false); return; }
    setStatus("waiting");
    const id = navigator.geolocation.watchPosition((p) => {
      setStatus("on");
      const nowMs = Date.now();
      if (nowMs - last.current < 10000) return;
      last.current = nowMs;
      const speed = p.coords.speed != null && p.coords.speed >= 0 ? Math.min(200, Math.round(p.coords.speed * 3.6)) : null;
      post(url(`/api/hub/trucks/${truckId}/gps`), { lat: p.coords.latitude, lng: p.coords.longitude, speed_kmh: speed })
        .then(() => { setSent(new Date()); setErr(""); })
        .catch((e) => setErr(explain(e, lang)));
    }, (e) => {
      setStatus(e.code === e.PERMISSION_DENIED ? "denied" : "error");
      if (e.code === e.PERMISSION_DENIED) setOn(false);
    }, { enableHighAccuracy: true, maximumAge: 5000, timeout: 30000 });
    let lock: any = null;
    (navigator as any).wakeLock?.request?.("screen").then((l: any) => { lock = l; }).catch(() => {});
    return () => {
      navigator.geolocation.clearWatch(id);
      lock?.release?.().catch?.(() => {});
    };
  }, [on, truckId, url, lang]);
  return (
    <div className="rounded-md border bg-white p-3">
      <div className="flex flex-wrap items-center gap-3">
        <LocateFixed className={cn("h-6 w-6 shrink-0", status === "on" ? "text-success" : "text-muted-foreground")} />
        <div className="min-w-[12rem] flex-1">
          <div className="font-semibold">{t("shareGps")}</div>
          <div className="text-small text-muted-foreground">
            {status === "on" && sent ? t("gpsOn", { t: clockSeconds(sent) })
              : status === "waiting" || (status === "on" && !sent) ? t("gpsWaiting")
              : status === "denied" ? t("gpsDenied") : status === "insecure" ? t("gpsInsecure") : status === "error" ? t("gpsError") : t("gpsHint")}
          </div>
          {err ? <div className="text-small font-semibold text-destructive">{err}</div> : null}
        </div>
        <Button variant={on ? "outline" : "default"} className="w-full sm:w-auto" onClick={() => { setErr(""); setOn(!on); if (on) setStatus(""); }}>
          {on ? t("stopGps") : t("shareGps")}
        </Button>
      </div>
    </div>
  );
}

function DeliverStep({ run, reload }: { run: any; reload: () => void }) {
  const t = useT(HW);
  const { lang } = useLang();
  const { url } = useDesk();
  const { me, config } = useAuth();
  const [limit, setLimit] = useState(12);
  const bags: any[] = useMemo(() => [...(run.bag_list ?? [])].sort((a, b) => a.seq - b.seq), [run.bag_list]);
  const out = bags.filter((b) => b.state === "out");
  const done = bags.filter((b) => b.state !== "out");
  const handled = bags.filter((b) => b.state === "delivered" || b.state === "returned").length;
  const next = out[0];
  const hubPoint = run.path?.[0];
  const markers: MapMarker[] = useMemo(() => {
    const m: MapMarker[] = bags.filter((b) => b.lat != null).map((b) => ({
      id: b.id, lat: b.lat, lng: b.lng, kind: "house" as const, title: `${b.label} · ${b.household}`,
      color: b.state === "delivered" ? "#11795a" : b.state === "returned" ? "#c0392b" : b.id === next?.id ? "#ffcb05" : "#0b5cad",
    }));
    if (hubPoint) m.push({ id: "hub", lat: hubPoint[0], lng: hubPoint[1], kind: "hub", color: "#ffffff", title: t("hub") });
    if (run.position) m.push({ id: "truck", lat: run.position.lat, lng: run.position.lng, kind: "truck", title: run.truck?.name });
    return m;
  }, [bags, next?.id, hubPoint, run.position, run.truck?.name, t]);
  const lines = useMemo(() => {
    const road = run.road?.geometry as [number, number][] | undefined;
    if (road?.length) return [{ id: "route", path: road, color: "#0b5cad", dashed: false }];
    return run.path?.length ? [{ id: "route", path: run.path as [number, number][], color: "#0b5cad", dashed: true }] : [];
  }, [run.path, run.road]);
  if (run.state !== "on_route" && run.state !== "done") return <Notice tone="info">{t("startNote")}</Notice>;
  return (
    <div className="space-y-3">
      {run.state === "on_route" && run.truck ? <GpsShare truckId={run.truck.id} /> : null}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-body-lg font-bold">{t("handled", { n: handled, m: bags.length })}</span>
        <span className="flex items-center gap-2 text-small text-muted-foreground">
          {run.road ? <span>{t("roadRoute", { km: run.road.distance_km, time: duration(run.road.drive_min, lang) })}</span> : null}
          {run.position ? (run.position.source === "gps" ? t("posGps") : t("posEst")) : null}
          {me?.role === "admin" && config?.demo_tools && run.state === "on_route" ? (
            <Button size="sm" variant="outline" onClick={() => post("/api/admin/demo/fast-forward", { run_id: run.id, minutes: 15 }).then(reload)
              .catch((e) => toast.error(explain(e, lang)))}><FastForward className="h-4 w-4" />{t("ff")}</Button>
          ) : null}
        </span>
      </div>
      <Progress value={bags.length ? (100 * handled) / bags.length : 0} className="h-3" indicatorClassName="bg-success" />
      <MapView markers={markers} lines={lines} height={360} fitKey={run.id} />
      {run.state === "done" || !out.length ? <Notice tone="ok">{t("allHandled")}</Notice> : null}
      <div className="space-y-2">
        {out.slice(0, limit).map((b) => <Stop key={b.id} bag={b} isNext={b.id === next?.id} onDone={reload} url={url} />)}
        {out.length > limit ? (
          <Button variant="outline" className="w-full" onClick={() => setLimit(limit + 12)}>{t("showMore", { n: out.length - limit })}</Button>
        ) : null}
      </div>
      {done.length ? (
        <details className="rounded-md border bg-white p-3" open={!out.length}>
          <summary className="cursor-pointer font-semibold">{t("handled", { n: handled, m: bags.length })}</summary>
          <div className="mt-2 space-y-1.5">{done.map((b) => <Stop key={b.id} bag={b} isNext={false} onDone={reload} url={url} />)}</div>
        </details>
      ) : null}
    </div>
  );
}

function Stop({ bag, isNext, onDone, url }: { bag: any; isNext: boolean; onDone: () => void; url: (p: string) => string }) {
  const t = useT(HW);
  const tc = useT(C);
  const { lang } = useLang();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [ask, setAsk] = useState(false);
  const [reason, setReason] = useState("rs_nobody");
  const [other, setOther] = useState("");
  const out = bag.state === "out";
  const deliver = async () => {
    setBusy(true);
    try {
      await post(url(`/api/hub/bags/${bag.id}/deliver`), { code });
      toast.success(t("deliveredOk", { label: bag.label }));
      setCode("");
      onDone();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  const notDelivered = async () => {
    setBusy(true);
    try {
      const text = reason === "other" ? other.trim() : t(reason as HK);
      await post(url(`/api/hub/bags/${bag.id}/not-delivered`), { reason: text });
      setAsk(false);
      onDone();
    } catch (e) {
      toast.error(explain(e, lang));
    } finally {
      setBusy(false);
    }
  };
  if (!out) {
    return (
      <div className="flex items-center gap-3 rounded-md border bg-white px-3 py-2">
        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-surface text-small font-bold num">{bag.seq + 1}</span>
        <span className="min-w-0 flex-1 truncate">{bag.household} <span className="text-muted-foreground">· {bag.label}</span></span>
        {bag.note && bag.state === "returned" ? <span className="hidden text-small text-muted-foreground sm:inline">{bag.note}</span> : null}
        <BagState state={bag.state} />
      </div>
    );
  }
  const tel = bag.phone ? `tel:${bag.phone}` : "";
  return (
    <div className={cn("rounded-md border bg-white p-3", isNext && "border-primary ring-[3px] ring-primary/25")}>
      {isNext ? <div className="mb-1 text-small font-bold text-primary">{t("nextStop")}</div> : null}
      <div className="flex items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-ink font-bold text-white num">{bag.seq + 1}</span>
        <div className="min-w-0 flex-1">
          <div className="text-body-lg font-bold">{bag.household} <span className="text-body font-normal text-muted-foreground">· {bag.label}</span></div>
          <div>{bag.place}</div>
          {bag.landmark ? <div className="text-small">{t("landmark")}: {bag.landmark}</div> : null}
          {bag.digipin ? <div className="text-small">DIGIPIN: <span className="num font-semibold tracking-wider">{bag.digipin}</span></div> : null}
          {bag.address ? <div className="text-small text-muted-foreground">{bag.address}</div> : null}
          <div className="mt-2 flex flex-wrap gap-2">
            {bag.lat != null ? (
              <a className={buttonVariants({ variant: "outline", size: "sm" })} href={directionsLink(bag.lat, bag.lng)} target="_blank" rel="noreferrer">
                <Navigation className="h-4 w-4" />{t("directions")}
              </a>
            ) : null}
            {tel ? <a className={buttonVariants({ variant: "outline", size: "sm" })} href={tel}><Phone className="h-4 w-4" />{t("call")}</a> : null}
          </div>
        </div>
      </div>
      <details className="mt-2 text-small">
        <summary className="cursor-pointer font-semibold">{bag.lines.length} · {kg((bag.checked_g || bag.expected_g) / 1000)}</summary>
        <BagLines bag={bag} />
      </details>
      <div className="mt-3 flex flex-wrap items-end gap-2">
        <Field label={t("code")}>
          <Input inputMode="numeric" autoComplete="one-time-code" maxLength={4} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 4))}
                 className="w-32 text-center text-h3 font-bold tracking-[0.3em] num" />
        </Field>
        <Button size="lg" disabled={busy || code.length !== 4} onClick={deliver}><CheckCircle2 className="h-5 w-5" />{t("delivered")}</Button>
        <Button size="lg" variant="outline" disabled={busy} onClick={() => setAsk(true)}>{t("notHome")}</Button>
      </div>
      <Dialog open={ask} onOpenChange={setAsk}>
        <DialogContent className="max-w-md">
          <DialogTitle>{t("notHomeTitle")}</DialogTitle>
          <DialogDescription>{t("notHomeNote")}</DialogDescription>
          <div className="space-y-2">
            {(["rs_nobody", "rs_notfound", "rs_refused", "other"] as const).map((r) => (
              <label key={r} className={cn("flex cursor-pointer items-center gap-2 rounded-md border p-3", reason === r && "border-primary bg-primary-soft")}>
                <input type="radio" name={`why-${bag.id}`} checked={reason === r} onChange={() => setReason(r)} className="accent-[#0b5cad]" />
                {t(r)}
              </label>
            ))}
            {reason === "other" ? <Input autoFocus maxLength={200} value={other} onChange={(e) => setOther(e.target.value)} /> : null}
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setAsk(false)}>{tc("cancel")}</Button>
            <Button disabled={busy || (reason === "other" && !other.trim())} onClick={notDelivered}>{t("save")}</Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ stock */
function Stock() {
  const t = useT(HW);
  const { lang } = useLang();
  const { url } = useDesk();
  const [rows, setRows] = useState<any[] | null>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => get(url("/api/hub/stock")).then((r) => { setRows(r.lots); setErr(""); }).catch((e) => setErr(explain(e, lang))),
    [url, lang]);
  usePoll(load, 30000, [load]);
  const back = async (id: string) => {
    try {
      await post(url(`/api/hub/stock/${id}/return`));
      load();
    } catch (e) {
      toast.error(explain(e, lang));
    }
  };
  if (err && !rows) return <Notice tone="warn">{err}</Notice>;
  return (
    <div className="space-y-4">
      <PageTitle sub={t("stockSub")}>{t("stock")}</PageTitle>
      {!rows ? <Spinner /> : !rows.length ? <EmptyState title={t("noStock")} /> : (
        <div className="overflow-x-auto rounded-md border bg-white">
          <Table>
            <THead><TR><TH>{t("item")}</TH><TH>{t("seller")}</TH><TH className="text-right">{t("onShelf")}</TH><TH className="text-right">{t("reserved")}</TH>
              <TH>{t("bestBefore")}</TH><TH>{t("returnBy")}</TH><TH /></TR></THead>
            <TBody>
              {rows.map((l) => (
                <TR key={l.id} className={cn(l.return_due && "bg-warning-soft")}>
                  <TD><span className="font-semibold"><ProductEmoji type={l.type_id} />{l.name}</span> <span className="text-small text-muted-foreground">{l.pack}</span></TD>
                  <TD>{l.seller}</TD>
                  <TD className="text-right num">{l.on_shelf}</TD>
                  <TD className="text-right num">{l.reserved}</TD>
                  <TD className="text-small">{l.best_before ? new Date(l.best_before).toLocaleDateString("en-IN") : "—"}</TD>
                  <TD className="text-small">{l.return_due ? <b className="text-warning">{t("dueBack")}</b> : new Date(l.return_by).toLocaleDateString("en-IN")}</TD>
                  <TD>{l.on_shelf - l.reserved > 0 ? <Button size="sm" variant="outline" onClick={() => back(l.id)}>{t("sendBack")}</Button> : null}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------------------------------------ area map */
function Area() {
  const t = useT(HW);
  const { lang } = useLang();
  const { url } = useDesk();
  const [d, setD] = useState<any>(null);
  const [today, setToday] = useState<any>(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => {
    get(url("/api/hub/groups")).then((r) => { setD(r); setErr(""); }).catch((e) => setErr(explain(e, lang)));
    get(url("/api/hub/today")).then(setToday).catch(() => {});
  }, [url, lang]);
  usePoll(load, 20000, [load]);
  const soon = useSoon(load);
  useLive((e) => { if (e.topic === "groups" || e.topic === "runs") soon(); });
  const circles = useMemo(() => (d?.groups ?? []).map((g: any) => ({ id: g.id, lat: g.lat, lng: g.lng, radius: Math.max(g.radius_m, 120),
    color: g.ready ? "#11795a" : "#b45309", title: `${g.id} · ${inr(g.value_rs)}` })), [d]);
  const markers = useMemo(() => {
    const m: MapMarker[] = [];
    if (today?.hub) m.push({ id: "hub", lat: today.hub.lat, lng: today.hub.lng, kind: "hub", color: "#ffffff", title: today.hub.name });
    for (const r of today?.runs ?? []) if (r.position) m.push({ id: `t-${r.id}`, lat: r.position.lat, lng: r.position.lng, kind: "truck", title: t("run", { n: r.number }) });
    return m;
  }, [today, t]);
  if (err && !d) return <Notice tone="warn">{err}</Notice>;
  if (!d) return <Spinner />;
  const groups = [...d.groups].sort((a: any, b: any) => Number(b.ready) - Number(a.ready) || b.pct - a.pct);
  return (
    <div className="space-y-4">
      <PageTitle sub={t("waitingAll", { kg: kg(d.kg) })}>{t("area")}</PageTitle>
      <div className="flex flex-wrap gap-4 text-small">
        <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full bg-success" />{t("legendReady")}</span>
        <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full bg-warning" />{t("legendFilling")}</span>
        <span className="flex items-center gap-1.5"><span className="h-3 w-3 rounded-full border-2 border-ink bg-white" />{t("hub")}</span>
      </div>
      <MapView circles={circles} markers={markers} height={460} fitKey={`${d.groups.length}-${today?.hub?.id ?? ""}`} />
      <Panel title={t("groupsTitle")}>
        {groups.length ? <div className="divide-y">{groups.map((g: any) => <GroupRow key={g.id} g={g} />)}</div>
          : <p className="text-muted-foreground">{t("noGroups")}</p>}
      </Panel>
    </div>
  );
}
