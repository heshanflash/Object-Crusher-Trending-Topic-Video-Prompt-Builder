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

Robustness rules (so a bad run can never break the site):
  1. Every feed is retried up to RETRIES times with backoff.
  2. If a category comes back empty, it is backfilled from the Global/US
     edition, then from the PREVIOUS snapshot (data/trends.json) so the
     published file never loses coverage.
  3. If literally nothing could be fetched AND there is no previous data,
     the old file is left untouched and the script exits 1 (the workflow
     then fails loudly instead of committing an empty snapshot).
"""

import json
import shutil
import sys
import time
import urllib.error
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
RETRIES = 3          # attempts per feed
RETRY_WAIT = 2       # seconds before the 2nd/3rd attempt
CONNECT_TIMEOUT = 20

REGIONS = {
    "us": {"label": "Global / US", "hl": "en-US", "gl": "US", "ceid": "US:en"},
    "lk": {"label": "Sri Lanka", "hl": "en-LK", "gl": "LK", "ceid": "LK:en"},
    "sg": {"label": "Singapore", "hl": "en-SG", "gl": "SG", "ceid": "SG:en"},
    "in": {"label": "India", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"},
}

# (key, label, Google News search query) — object verticals only
CATEGORIES = [
    ("gadgets",    "Gadgets & Phones",         "smartphone OR gadget OR iphone OR \"pixel phone\""),
    ("supercars",  "Cars & Supercars",         "supercar OR \"sports car\" OR \"electric car\" OR hypercar"),
    ("trucks",     "Trucks & Heavy Machinery", "\"heavy machinery\" OR excavator OR bulldozer OR JCB OR dump truck"),
    ("bikes",      "Motorcycles & Bikes",      "motorcycle OR superbike OR \"electric bike\" OR scooter"),
    ("drones",     "Drones & Cameras",         "drone OR \"mirrorless camera\" OR gimbal OR action camera"),
    ("appliances", "Home Appliances",          "refrigerator OR \"washing machine\" OR microwave OR \"home appliance\""),
    ("gaming",     "Gaming & Consoles",        "PlayStation OR Xbox OR \"gaming console\" OR \"gaming pc\""),
    ("watches",    "Smartwatches & Wearables", "smartwatch OR \"fitness tracker\" OR wearable OR \"smart glasses\""),
]

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "trends.json"


def feed_url(region: dict, query: str) -> str:
    ceid = f"hl={region['hl']}&gl={region['gl']}&ceid={region['ceid']}"
    return f"{BASE}/search?q={urllib.parse.quote(query)}&{ceid}"


def clean_title(title: str) -> str:
    """Google News titles look like 'Headline text - Source Name'."""
    head, sep, _ = title.rpartition(" - ")
    return head.strip() if sep and len(head.strip()) > 8 else title.strip()


def parse_titles(raw: bytes, n: int = TOP_N) -> list:
    root = ET.fromstring(raw)
    titles, seen = [], set()
    for item in root.iter("item"):
        title = clean_title(item.findtext("title") or "")
        if title and title.lower() not in seen:
            seen.add(title.lower())
            titles.append(title)
        if len(titles) >= n:
            break
    return titles


def fetch_titles(url: str, n: int = TOP_N) -> list:
    """Fetch one feed with retries + backoff. Raises on the last failure."""
    last_exc = None
    for attempt in range(1, RETRIES + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=CONNECT_TIMEOUT) as resp:
                return parse_titles(resp.read(), n)
        except Exception as exc:
            last_exc = exc
            if attempt < RETRIES:
                time.sleep(RETRY_WAIT * attempt)
    raise last_exc  # type: ignore[misc]


def load_previous() -> dict | None:
    """Previous snapshot (if readable + non-empty) so coverage never shrinks."""
    try:
        prev = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        if isinstance(prev, dict) and prev.get("regions"):
            return prev
    except Exception:
        pass
    return None


def main() -> int:
    prev = load_previous()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if prev is None:
        out = {"generatedAt": now, "source": "Google News RSS", "regions": {}}
    else:
        # start from the previous snapshot; every successful fetch overwrites
        # generatedAt only when at least one fetch succeeds (see below)
        out = prev

    fresh = {"generatedAt": now, "source": "Google News RSS", "regions": {}}
    ok_feeds = 0

    for rkey, region in REGIONS.items():
        cats = {}
        for ckey, clabel, query in CATEGORIES:
            titles = []
            try:
                titles = fetch_titles(feed_url(region, query))
                ok_feeds += 1
            except Exception as exc:
                print(f"  ! {rkey}/{ckey}: {exc}", file=sys.stderr)
            cats[ckey] = {"label": clabel, "topics": titles}
            time.sleep(0.3)  # be polite
        fresh["regions"][rkey] = {"label": region["label"], "categories": cats}
        print(f"{rkey}: " + ", ".join(f"{k}={len(v['topics'])}" for k, v in cats.items()))

    if ok_feeds == 0 and prev is None:
        # Nothing fetched and nothing to fall back on — do NOT wipe the data.
        print("FATAL: all feeds failed and no previous trends.json exists; keeping the old file.", file=sys.stderr)
        return 1
    if ok_feeds == 0:
        print("WARNING: all feeds failed; keeping the previous snapshot unchanged.", file=sys.stderr)
        return 0  # leave out == prev: the Action simply commits nothing new

    # ---- backfill pass 1: short/empty categories ← Global/US edition ----
    us_cats = fresh["regions"]["us"]["categories"]
    for robj in fresh["regions"].values():
        for ckey, cobj in robj["categories"].items():
            if len(cobj["topics"]) < TOP_N:
                fill = [t for t in us_cats.get(ckey, {}).get("topics", [])
                        if t not in cobj["topics"]]
                cobj["topics"] += fill[: TOP_N - len(cobj["topics"])]

    # ---- backfill pass 2: still empty ← previous snapshot ----
    if prev is not None:
        prev_regions = prev.get("regions", {})
        for rkey, robj in fresh["regions"].items():
            prev_cats = prev_regions.get(rkey, {}).get("categories", {})
            for ckey, cobj in robj["categories"].items():
                if len(cobj["topics"]) < TOP_N:
                    fill = [t for t in prev_cats.get(ckey, {}).get("topics", [])
                            if t not in cobj["topics"]]
                    cobj["topics"] += fill[: TOP_N - len(cobj["topics"])]

    # ---- sanity: never publish an all-empty snapshot ----
    total = sum(len(c["topics"]) for r in fresh["regions"].values() for c in r["categories"].values())
    if total == 0:
        print("FATAL: every category is empty; refusing to write an empty snapshot.", file=sys.stderr)
        return 1

    # atomic-ish write: temp file + rename so a crash can't leave a torn file
    tmp = DATA_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(fresh, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.move(str(tmp), DATA_PATH)
    print(f"wrote {DATA_PATH} ({ok_feeds}/{len(REGIONS) * len(CATEGORIES)} feeds fresh)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
