#!/usr/bin/env python3
"""
Fetch the current top-20 trending OBJECT topics per category and region
from Google News RSS and write them to data/trends.json.

Object Crusher edition: every category is an object vertical (machines,
cars, gadgets, appliances…) so list items are physically crushable things —
not politics/world news.

Stdlib only — no dependencies. Run manually with:
    python scripts/fetch_trends.py

Runs automatically every 6 hours via .github/workflows/update-trends.yml
so the static site always serves fresh trending objects with zero CORS issues.
"""

import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    )
}
BASE = "https://news.google.com/rss"
TOP_N = 20

REGIONS = {
    "us": {"label": "Global / US", "hl": "en-US", "gl": "US", "ceid": "US:en"},
    "lk": {"label": "Sri Lanka", "hl": "en-LK", "gl": "LK", "ceid": "LK:en"},
    "sg": {"label": "Singapore", "hl": "en-SG", "gl": "SG", "ceid": "SG:en"},
    "in": {"label": "India", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
}

# (key, label, Google News search query) — object verticals only
CATEGORIES = [
    ("gadgets",    "Gadgets & Phones",        "smartphone OR gadget OR iphone OR \"pixel phone\""),
    ("supercars",  "Cars & Supercars",        "supercar OR \"sports car\" OR \"electric car\" OR hypercar"),
    ("trucks",     "Trucks & Heavy Machinery", "\"heavy machinery\" OR excavator OR bulldozer OR JCB OR dump truck"),
    ("bikes",      "Motorcycles & Bikes",     "motorcycle OR superbike OR \"electric bike\" OR scooter"),
    ("drones",     "Drones & Cameras",        "drone OR \"mirrorless camera\" OR gimbal OR action camera"),
    ("appliances", "Home Appliances",         "refrigerator OR \"washing machine\" OR microwave OR \"home appliance\""),
    ("gaming",     "Gaming & Consoles",       "PlayStation OR Xbox OR \"gaming console\" OR \"gaming pc\""),
    ("watches",    "Smartwatches & Wearables", "smartwatch OR \"fitness tracker\" OR wearable OR \"smart glasses\""),
]


def feed_url(region: dict, query: str) -> str:
    ceid = f"hl={region['hl']}&gl={region['gl']}&ceid={region['ceid']}"
    return f"{BASE}/search?q={urllib.parse.quote(query)}&{ceid}"


def clean_title(title: str) -> str:
    """Google News titles look like 'Headline text - Source Name'."""
    head, sep, _ = title.rpartition(" - ")
    return head.strip() if sep and len(head.strip()) > 8 else title.strip()


def fetch_titles(url: str, n: int = TOP_N) -> list:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as resp:
        root = ET.fromstring(resp.read())
    titles, seen = [], set()
    for item in root.iter("item"):
        title = clean_title(item.findtext("title") or "")
        if title and title.lower() not in seen:
            seen.add(title.lower())
            titles.append(title)
        if len(titles) >= n:
            break
    return titles


def main() -> None:
    out = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "Google News RSS",
        "regions": {},
    }

    for rkey, region in REGIONS.items():
        cats = {}
        for ckey, clabel, query in CATEGORIES:
            try:
                titles = fetch_titles(feed_url(region, query))
            except Exception as exc:  # keep going; backfill later
                print(f"  ! {rkey}/{ckey}: {exc}", file=sys.stderr)
                titles = []
            cats[ckey] = {"label": clabel, "topics": titles}
            time.sleep(0.3)  # be polite
        out["regions"][rkey] = {"label": region["label"], "categories": cats}
        print(f"{rkey}: " + ", ".join(f"{k}={len(v['topics'])}" for k, v in cats.items()))

    # Backfill any short/empty category lists from the Global/US edition.
    us_cats = out["regions"].get("us", {}).get("categories", {})
    for robj in out["regions"].values():
        for ckey, cobj in robj.get("categories", {}).items():
            if len(cobj["topics"]) < TOP_N:
                fill = [t for t in us_cats.get(ckey, {}).get("topics", [])
                        if t not in cobj["topics"]]
                cobj["topics"] += fill[: TOP_N - len(cobj["topics"])]

    path = Path(__file__).resolve().parent.parent / "data" / "trends.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
