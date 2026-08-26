#!/usr/bin/env python3
"""
Fetch the current top-10 trending topics per category and region
from Google News RSS and write them to data/trends.json.

Stdlib only — no dependencies. Run manually with:
    python scripts/fetch_trends.py

Runs automatically every 6 hours via .github/workflows/update-trends.yml
so the static site always serves fresh trending topics with zero CORS issues.
"""

import json
import sys
import time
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

CATEGORIES = [
    ("trending", "Trending Now", None),  # None = overall top stories feed
    ("world", "World", "WORLD"),
    ("business", "Business", "BUSINESS"),
    ("technology", "Technology", "TECHNOLOGY"),
    ("entertainment", "Entertainment", "ENTERTAINMENT"),
    ("sports", "Sports", "SPORTS"),
    ("science", "Science", "SCIENCE"),
    ("health", "Health", "HEALTH"),
]


def feed_url(region: dict, topic: str | None) -> str:
    q = f"hl={region['hl']}&gl={region['gl']}&ceid={region['ceid']}"
    if topic is None:
        return f"{BASE}?{q}"
    return f"{BASE}/headlines/section/topic/{topic}?{q}"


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
        for ckey, clabel, topic in CATEGORIES:
            try:
                titles = fetch_titles(feed_url(region, topic))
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
