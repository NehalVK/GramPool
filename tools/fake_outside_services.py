"""Stand-ins for GramPool's free outside services, for browser tests and demos on a machine without internet.

NOT used by the real site. It answers in each provider's documented JSON format so the screens can be checked end to
end offline: Nominatim (/reverse, /search), Open-Meteo (/v1/forecast), OSRM (/route/v1/driving/...), India Post
(/pincode/{pin}), Razorpay IFSC (/{IFSC}), Open Food Facts (/api/v2/product/{code}.json) and MyMemory (/get).

    python tools/fake_outside_services.py 8799
    # then start the API with every *_URL pointing at it, see tools/e2e_walkthrough.py or RUNNING.md
"""
from __future__ import annotations

import json
import math
import re
import sys
import urllib.parse
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VILLAGE = (13.2779064, 77.2584755)          # Heggunda, Nelamangala taluk, Bangalore Rural (Wikipedia coordinates)
NAMES = {"en": ("Heggunda", "Nelamangala", "Bangalore Rural", "Karnataka"),
         "kn": ("ಹೆಗ್ಗುಂದ", "ನೆಲಮಂಗಲ", "ಬೆಂಗಳೂರು ಗ್ರಾಮಾಂತರ", "ಕರ್ನಾಟಕ"),
         "hi": ("हेग्गुंदा", "नेलमंगला", "बेंगलुरु ग्रामीण", "कर्नाटक")}


def metres(a, b):
    r = 6371000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def nominatim(path: str, q: dict):
    village, taluk, district, state = NAMES.get((q.get("accept-language") or "en")[:2], NAMES["en"])
    if path.endswith("/reverse"):
        lat, lon = float(q.get("lat", 0)), float(q.get("lon", 0))
        addr = {"county": taluk, "state_district": district, "state": state, "postcode": "562123", "country_code": "in"}
        if metres((lat, lon), VILLAGE) <= 2500:
            addr["village"] = village
        return {"lat": str(lat), "lon": str(lon), "address": addr,
                "display_name": ", ".join(x for x in (addr.get("village"), taluk, district, state) if x)}
    if "hegg" in (q.get("q") or "").lower():
        return [{"lat": str(VILLAGE[0]), "lon": str(VILLAGE[1]), "display_name": f"{village}, {taluk}",
                 "address": {"village": village, "county": taluk, "state_district": district, "state": state,
                             "postcode": "562123"}}]
    return []


def forecast():
    d0 = date.today()
    return {"latitude": VILLAGE[0], "longitude": VILLAGE[1], "timezone": "Asia/Kolkata",
            "current": {"time": f"{d0}T10:00", "interval": 900, "temperature_2m": 24.8, "weather_code": 61,
                        "precipitation": 0.6, "wind_speed_10m": 11.0},
            "daily": {"time": [str(d0 + timedelta(days=i)) for i in range(3)], "weather_code": [61, 2, 3],
                      "temperature_2m_max": [27.4, 29.1, 28.0], "temperature_2m_min": [17.2, 16.8, 17.5],
                      "precipitation_sum": [4.2, 0.0, 0.3], "precipitation_probability_max": [70, 10, 20],
                      "wind_speed_10m_max": [16.0, 12.0, 14.0]}}


def osrm(path: str):
    coords = [tuple(map(float, c.split(","))) for c in path.split("/route/v1/driving/")[1].split(";")]
    legs, geom = [], []
    for (lo1, la1), (lo2, la2) in zip(coords, coords[1:]):
        m = metres((la1, lo1), (la2, lo2)) * 1.25
        legs.append({"distance": round(m, 1), "duration": round(m / (22 / 3.6), 1), "steps": [], "summary": "", "weight": 0})
        mid = (lo1 + (lo2 - lo1) * 0.5 + (la2 - la1) * 0.15, la1 + (la2 - la1) * 0.5 - (lo2 - lo1) * 0.15)
        geom += [[lo1, la1], list(mid)]
    geom.append(list(coords[-1]))
    return {"code": "Ok", "routes": [{"distance": sum(x["distance"] for x in legs), "duration": sum(x["duration"] for x in legs),
                                      "legs": legs, "geometry": {"type": "LineString", "coordinates": geom}}], "waypoints": []}


def pincode(pin: str):
    # Real offices of PIN 562123 (Nelamangala sub post office and some of its branch offices), checked 13 Dec 2026.
    if pin == "562123":
        offices = [("Arasinakunte", "Branch Post Office"), ("Budihal", "Branch Post Office"), ("Gollahalli", "Branch Post Office"),
                   ("Honnasandra", "Branch Post Office"), ("Jakkanahalli", "Branch Post Office"), ("Nelamangala", "Sub Post Office")]
        return [{"Message": f"Number of pincode(s) found:{len(offices)}", "Status": "Success", "PostOffice": [
            {"Name": n, "Description": None, "BranchType": kind, "DeliveryStatus": "Delivery", "Circle": "Karnataka",
             "District": "Bangalore Rural", "Division": "Channapatna", "Region": "Bangalore HQ", "Block": "Nelamangala",
             "State": "Karnataka", "Country": "India", "Pincode": "562123"} for n, kind in offices]}]
    if pin == "560001":                      # the admin page's live test: Bengaluru's GPO and offices under it
        offices = [("Bangalore Bazaar", "Sub Post Office", "Non-Delivery"), ("Bangalore G.P.O.", "Head Post Office", "Delivery"),
                   ("Mahatma Gandhi Road", "Sub Post Office", "Non-Delivery"), ("Vidhana Soudha", "Sub Post Office", "Non-Delivery")]
        return [{"Message": f"Number of pincode(s) found:{len(offices)}", "Status": "Success", "PostOffice": [
            {"Name": n, "Description": None, "BranchType": kind, "DeliveryStatus": d, "Circle": "Karnataka",
             "District": "Bangalore", "Division": "Bangalore East", "Region": "Bangalore HQ", "Block": "Bangalore North",
             "State": "Karnataka", "Country": "India", "Pincode": "560001"} for n, kind, d in offices]}]
    return [{"Message": "No records found", "Status": "Error", "PostOffice": None}]


# Real records, checked 13 Dec 2026: SBI's Nelamangala branch (RBI's IFSC list) and Aashirvaad Shudh Chakki Atta 5 kg
# (Open Food Facts product 8901725121129).
IFSC = {"SBIN0013284": {"BANK": "State Bank of India", "IFSC": "SBIN0013284", "BRANCH": "NELAMANGALA", "CENTRE": "NELAMANGALA",
                        "DISTRICT": "NELAMANGALA", "STATE": "KARNATAKA",
                        "ADDRESS": "CHENNAPPA LAYOUT,B H ROAD,NELAMANGALA,DISTBANGALORE RURAL562123", "CITY": "BANGALORE RURAL",
                        "UPI": True, "NEFT": True, "IMPS": True, "RTGS": True, "MICR": "560002160"},
        # the admin page's live test: the example in Razorpay's IFSC documentation
        "HDFC0CAGSBK": {"BANK": "HDFC Bank", "IFSC": "HDFC0CAGSBK", "BRANCH": "THE AGS EMPLOYEES COOP BANK LTD",
                        "CENTRE": "BANGALORE URBAN", "DISTRICT": "BANGALORE URBAN", "STATE": "KARNATAKA", "CITY": "BANGALORE",
                        "UPI": True, "NEFT": True, "IMPS": True, "RTGS": True, "MICR": "560226263", "SWIFT": "HDFCINBB"}}
PRODUCTS = {"8901725121129": {"product_name": "Shudh Chakki Atta", "brands": "Aashirvaad,ITC", "quantity": "5 kg",
                              "countries_tags": ["en:india"]},
            # the admin page's live test: the example in Open Food Facts' API documentation
            "3017620422003": {"product_name": "Nutella", "brands": "Ferrero,Nutella", "countries_tags": ["en:france"]}}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status: int, body):
        data = (json.dumps(body, ensure_ascii=False) if not isinstance(body, str) else body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)          # not urlparse: it would cut the path at the first ";"
        q = dict(urllib.parse.parse_qsl(u.query))
        p = u.path
        if p.endswith("/reverse") or p.endswith("/search"):
            return self._send(200, nominatim(p, q))
        if p == "/v1/forecast":
            return self._send(200, forecast())
        if p.startswith("/route/v1/driving/"):
            return self._send(200, osrm(p))
        if p.startswith("/pincode/"):
            return self._send(200, pincode(p.rsplit("/", 1)[1]))
        m = re.fullmatch(r"/api/v2/product/(\d+)\.json", p)
        if m:
            prod = PRODUCTS.get(m.group(1))
            return self._send(200, {"code": m.group(1), "status": 1, "product": prod}) if prod else \
                self._send(404, {"code": m.group(1), "status": 0, "status_verbose": "product not found"})
        if p == "/get":
            return self._send(200, {"responseData": {"translatedText": "The packet is torn", "match": 0.9}, "responseStatus": 200})
        m = re.fullmatch(r"/([A-Z]{4}0[A-Z0-9]{6})", p)
        if m:
            return self._send(200, IFSC[m.group(1)]) if m.group(1) in IFSC else self._send(404, '"Not Found"')
        self._send(404, {"detail": "not faked"})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8799
    print(f"fake outside services on http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
