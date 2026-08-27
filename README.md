# Object Crusher · Trending Topic Video Prompt Builder

> **🔴 Live site:** https://heshanflash.github.io/Object-Crusher-Trending-Topic-Video-Prompt-Builder/
> *(also linked in the repo's **About → Description** so visitors reach the live site straight from the repo page)*

A zero-dependency static website that:

1. **Fetches the current top twenty trending topics** (Google News trending headlines, refreshed automatically every 6 hours by a GitHub Action),
2. lets the visitor **pick an object category and a region** — or search any custom topic (JCB, truck, car, smartphones, supercars…),
3. **inserts the selected object as the `TARGET SUBJECT`** of the fixed **Object Crusher master video prompt** (industrial twin-shaft shredder, raw 9:16 documentary footage, workshop ASMR audio) — every base instruction stays byte-for-byte identical,
4. outputs the complete, ready-to-paste master prompt with one-click **copy** and **.txt download**.

Built for AI industrial shredder/crushing videos.

---

## How it works

```
GitHub Action (every 6h)
   scripts/fetch_trends.py ──► data/trends.json  (8 categories × 4 regions × top 20)
                                        │
GitHub Pages ◄────────────────── index.html reads it at load time
                                        │
   visitor: category → top 20 trends → pick one → TARGET SUBJECT replaced → copy / download
```

- **No API keys, no backend, no build step.** Plain HTML/CSS/JS in one file.
- Preset categories load instantly from the baked JSON. The **custom search box** fetches live headlines at click-time through a relay chain (rss2json → r.jina.ai → allorigins, with 10 s timeouts and graceful fallback).
- **Never goes stale (three refresh layers):**
  1. **GitHub Action** republishes `data/trends.json` every 6 hours (see *Troubleshooting* if its runs fail instantly — that's an account/billing lock, not this repo).
  2. **In-browser auto-refresh:** if the snapshot is older than **6 h** — e.g. while Actions is paused — the page silently live-refreshes **all 8 categories** for your region via the relay chain in the background, updates the freshness badge, and caches the result in `localStorage` (so the next visit is fresh even if `trends.json` is unreachable). Switching region triggers the same auto-refresh for that region.
  3. **Click-time self-heal:** clicking any category on a stale/empty snapshot fetches that category live first; on failure it falls back to the newest cached copy, then to the offline fallback list.
- The last good snapshot is **never wiped**: `fetch_trends.py` retries every feed 3×, backfills sparse categories from Global/US and the previous snapshot, writes atomically, and refuses to publish an empty file.
- If `data/trends.json` can't be loaded at all, the site drops into offline mode: a cached fallback list is shown, and prompt generation still works for any typed object.

## Project structure

```
├── index.html                        # the whole app (UI + locked master prompt template)
├── data/
│   └── trends.json                   # generated trending topics (auto-committed)
├── scripts/
│   └── fetch_trends.py               # stdlib-only Google News RSS → trends.json (top 20)
├── .github/workflows/
│   └── update-trends.yml             # 6-hourly refresh via GitHub Actions
└── push-to-github.sh                 # helper: commit + push to your GitHub repo
```

## Categories & regions

- **Object categories:** Gadgets & Phones · Cars & Supercars · Trucks & Heavy Machinery · Motorcycles & Bikes · Drones & Cameras · Home Appliances · Gaming & Consoles · Smartwatches & Wearables (top **20**  trending objects each — no politics/world news)
- **Regions:** Sri Lanka (default) · Global/US · Singapore · India
- Missing/sparse category feeds are automatically backfilled from the Global/US edition.

## Editing the master prompt

The base crusher prompt lives **verbatim** inside `index.html` in the
`<script type="text/plain" id="master-template">` block. Edit anything there —
the site only ever replaces `{{OBJECT_NAME}}` with the selected object; it never
touches your instructions.

## Run locally

```bash
python3 -m http.server 8080
# open http://localhost:8080
```

Refresh the trending data manually:

```bash
python3 scripts/fetch_trends.py
```

## Deploy to GitHub Pages

1. Create an **empty** repo on GitHub (no README/license).
2. Push this project: `./push-to-github.sh` (or `git remote add origin … && git push -u origin main`).
   > Pushing `.github/workflows/*.yml` over HTTPS requires a token with the **`workflow`** scope.
3. **Settings → Pages → Source: "Deploy from a branch" → Branch: `main` / root → Save.**
4. Copy the live URL (`https://<username>.github.io/<repo>/`) into the repo's
   **⚙ About → Description**, and update the link at the top of this README.
5. **Actions tab → enable workflows** — the trend feed refreshes every 6 hours
   (or manually via *Run workflow*).

## Troubleshooting

- **Action runs fail instantly (a few seconds, no log steps):** that means
  GitHub Actions itself is blocked on the account — almost always a billing
  lock. Clear it at <https://github.com/settings/billing> and the 6-hourly
  refresh resumes on its own. **The site keeps itself fresh meanwhile** via
  the in-browser auto-refresh (see "Never goes stale" above), so visitors see
  live trends either way.
- **Live search button does nothing for a few seconds:** normal — it walks a chain
  of relays with 10 s timeouts and shows results as soon as one answers.

## License

MIT — see [LICENSE](LICENSE).
