# Multi-Marketplace Listing Publisher

Write one master listing, get ready-to-publish listings for eBay, Etsy, Facebook Marketplace, Depop, Mercari, Poshmark and Vinted — each formatted to that channel's title limits, description style and fees, with fee-adjusted prices. Free, local-first, open source. Python CLI, no API key needed.

## The problem it solves

Sellers who list the same item on several marketplaces rewrite every title and description by hand. The tools that do it for them are paid SaaS — Vendoo, Crosslist and List Perfectly, from roughly $15–50/month — or Chrome extensions that need a live listing first and a Google sign-in. There is no free, local, open-source tool that writes once and produces per-channel formatted listings with fee-adjusted prices and a quality score.

This tool fills that gap: write the listing once, and it produces a ready-to-paste title, description, price and quality score for all seven marketplaces, tracks where each item is listed, and warns you before an item sells twice.

## What it does

- **Master listings** — SKU (unique), title, description, price, cost, condition (new / like-new / good / fair / for-parts), category, brand, attributes (size, material, measurements…), photo filenames, quantity, keywords/tags, and notes. Full CRUD: `add`, `list`, `show`, `edit`, `delete`.
- **7 channel profiles** — eBay, Etsy, Facebook Marketplace, Depop, Mercari, Poshmark, Vinted. Each has its title character limit, description guidance, fee structure, required fields, prohibited-word check, and shipping-note default. Run `channels` to see the tables in use.
- **Title optimizer** — rewrites a master title to fit each channel's limit: filler words dropped first ("amazing", "brand new" when the condition already says new, "look"), keywords kept and moved first, never cut mid-word, and it reports exactly what was dropped.
- **Per-channel descriptions** — a template per channel tone: eBay structured with an item-specifics block + condition + shipping/returns; Etsy story-style with materials and care; Facebook Marketplace casual and local-pickup friendly; Depop short and punchy; Mercari clean; Poshmark closet-style with a measurements prompt; Vinted short and condition-first.
- **Fee-adjusted pricing** — net profit per channel at the master price, plus the exact list price that hits a target net profit or target margin on each channel (solved in integer cents, so the answer is exact). Warns when a target needs more than 3× the master price, or when a channel's fees make the listing lose money.
- **Quality score 0–100 (grade A–F)** per channel, with a concrete fix list ordered by impact: title fit, keyword coverage, description length, photo count (0 = fail, 1–3 weak, 4–7 good, 8+ best), price above cost after fees, required fields, prohibited words, attributes filled.
- **Publish packs** — `export` writes one ready-to-paste text file per channel, a generic CSV of all channel listings, and an eBay File Exchange-style CSV. `checklist` shows per listing which channels are ready vs blocked and why.
- **Status tracking + oversell guard** — per listing, per channel: draft → listed → sold (with date and sale price). `mark-sold` on one channel prints a delist checklist for every other channel where the item is listed, so it cannot sell twice.
- **Dashboard** — total listings, listings per channel, coverage (which items are listed where, and what's missing), stale drafts (not updated in 30 days), and alerts: duplicate titles/SKUs, missing photos, price below cost after fees, listings with no channel listed yet. Terminal, Markdown and HTML output.
- **CSV import** — import master listings with tolerant header aliases (`title`/`name`, `price`, `cost`, `sku`, `condition`, `category`, `brand`, `quantity`, `photos`, `description`, `keywords`). Bad rows are reported and skipped — a bad row never aborts the whole import.
- **Safe storage** — atomic JSON store (`data/listings.json`): writes go to a temp file and are swapped in with `os.replace`, the previous good copy is kept as `.bak`, and a corrupt main file is auto-restored from the backup.

## Fee tables used

These are the published rates the tool uses. **Marketplaces change their fees — check each marketplace's own fee page before pricing a real listing.** The `channels` command prints the same table.

| Channel | Fee used |
| --- | --- |
| eBay | 13.25% + $0.30 per order (most categories) |
| Etsy | 6.5% transaction + 3% + $0.25 payment processing + $0.20 listing (combined as 9.5% + $0.45) |
| Facebook Marketplace | 10% on shipped sales (minimum $0.40); 0% on local pickup |
| Depop | 10% + ~3.3% + $0.45 payment processing (combined as 13.3% + $0.45) |
| Mercari | No seller fee (buyer pays the service fee) |
| Poshmark | 20% on sales of $15+; flat $2.95 under $15 |
| Vinted | No seller fee (buyer pays the buyer-protection fee) |

## Who it helps

- **Multi-marketplace sellers** who list the same item on eBay, Etsy, Depop and the rest and are tired of rewriting every listing by hand.
- **eBay / Etsy / Poshmark sellers** who want to know their real profit per channel before they publish — Poshmark's 20% and eBay's 13.25% change the price.
- **Small businesses and resellers** who want crosslisting without paying $15–50/month for a SaaS tool.
- **Freelancers / virtual assistants** who manage a client's listings and need a clean publish pack to paste.

## Requirements

Python 3.10+ and nothing else — standard library only, no dependencies to install.

## Installation

```bash
git clone https://github.com/hasnaat-anjum/multi-marketplace-listing-publisher.git
cd multi-marketplace-listing-publisher
# nothing to install — standard library only
python -m listing_publisher --help
```

## Usage

```bash
# load 8 realistic demo listings and see it in action
python -m listing_publisher demo
python -m listing_publisher dashboard
python -m listing_publisher preview DENIM-JACKET-88
python -m listing_publisher price DENIM-JACKET-88 --target-profit 20.00
python -m listing_publisher score DENIM-JACKET-88

# write a master listing of your own
python -m listing_publisher add JACKET-1 --title "Vintage Denim Jacket" \
    --price 45.00 --cost 18.00 --condition like-new \
    --category "Clothing > Jackets" --brand "Levi's" \
    --attributes "Size=Medium; Material=Cotton denim" \
    --photos "front.jpg; back.jpg" --keywords "vintage denim; levis"

# see one listing, change it, or delete it
python -m listing_publisher show JACKET-1
python -m listing_publisher edit JACKET-1 --price 49.99
python -m listing_publisher delete JACKET-1 --yes

# build the publish pack (one file per channel + CSVs)
python -m listing_publisher export JACKET-1 --out packs/JACKET-1

# check what is ready to publish and what is blocked
python -m listing_publisher checklist JACKET-1

# track where it is live, and what happens when it sells
python -m listing_publisher mark-listed JACKET-1 ebay
python -m listing_publisher mark-sold JACKET-1 ebay --sale-price 45.00

# import / export the master listings
python -m listing_publisher import my-listings.csv
python -m listing_publisher export-items my-listings.csv

# dashboard reports
python -m listing_publisher report --format md --out report.md
python -m listing_publisher report --format html --out report.html

# use a different data file
python -m listing_publisher --data ~/my-store.json dashboard
```

### Example output

After loading the demo data (`demo`, 2026-11-26):

```text
$ python -m listing_publisher dashboard
Multi-Marketplace Listing Publisher — dashboard (2026-11-26)
============================================================
Total listings:       8
Listed anywhere:      6
Not listed anywhere:  2
Stale drafts (>30d):  1
Alerts:               1 critical, 1 warning, 2 info

Listings per channel:
  - eBay                   3
  - Etsy                   1
  - Facebook Marketplace   2
  - Depop                  1
  - Mercari                1
  - Poshmark               2
  - Vinted                 0

Alerts:
  [CRITICAL] BOOKSHELF-WOOD-OAK: BOOKSHELF-WOOD-OAK has no photos.
           -> Add photos before publishing anywhere.
  [WARNING]  BOOKSHELF-WOOD-OAK: BOOKSHELF-WOOD-OAK is a stale draft — not updated in 45 days.
           -> Update it or delete it so it stops cluttering the dashboard.
  [INFO]     BOOKSHELF-WOOD-OAK: BOOKSHELF-WOOD-OAK is not listed on any channel yet.
           -> Run `export` to build its publish pack.
  [INFO]     KEYBOARD-MECH-65: KEYBOARD-MECH-65 is not listed on any channel yet.
           -> Run `export` to build its publish pack.
```

The demo is designed to show real alerts: the wooden bookshelf has no photos and is a 45-day-old stale draft, and two items are not listed anywhere yet.

```text
$ python -m listing_publisher price DENIM-JACKET-88 --target-profit 20.00
Pricing — DENIM-JACKET-88 (Vintage Levi's Denim Jacket Trucker Style Medium Blue Wash)
Master price: $45.00  Cost: $18.00

Channel                     Fee   Net profit   Margin
------------------------------------------------------
eBay                      $6.26       $20.74    46.1%
Etsy                      $4.73       $22.27    49.5%
Facebook Marketplace      $4.50       $22.50    50.0%
Depop                     $6.44       $20.56    45.7%
Mercari                   $0.00       $27.00    60.0%
Poshmark                  $9.00       $18.00    40.0%
Vinted                    $0.00       $27.00    60.0%

Fee-adjusted price for a target profit of $20.00:
  eBay                   $44.15
  Etsy                   $42.49
  Facebook Marketplace   $42.22
  Depop                  $44.35
  Mercari                $38.00
  Poshmark               $47.50
  Vinted                 $38.00
```

```text
$ python -m listing_publisher score DENIM-JACKET-88 --channel ebay
eBay: 92/100 (grade A)
  - [ 4 pts] Add more keywords — aim for 5+.
  - [ 4 pts] 6 photos — good, but 8+ sells best.
```

### The money math, worked

Vintage denim jacket, cost $18.00, target net profit $20.00, on eBay (13.25% + $0.30):

- List price $44.15 → fee = round($44.15 × 13.25%) + $0.30 = $5.85 + $0.30 = $6.15
- Net profit = $44.15 − $6.15 − $18.00 = **$20.00** — exactly the target, and $44.14 would only net $19.99, so $44.15 is the smallest price that hits it.

At the master price of $45.00 the same jacket nets $20.74 on eBay, $27.00 on Mercari and Vinted (no seller fee), and only $18.00 on Poshmark (20% fee) — the same item, the same price, a $9.00 difference in profit depending on where it sells.

## Demo instructions

```bash
python -m listing_publisher demo
python -m listing_publisher dashboard
python -m listing_publisher preview DENIM-JACKET-88
python -m listing_publisher price DENIM-JACKET-88 --target-profit 20.00
python -m listing_publisher score DENIM-JACKET-88
python -m listing_publisher export DENIM-JACKET-88 --out examples/sample_publish_pack
python -m listing_publisher checklist BOOKSHELF-WOOD-OAK
python -m listing_publisher mark-sold DENIM-JACKET-88 depop --sale-price 45.00
python -m listing_publisher report --format html --out report.html
```

`examples/` also contains `demo_listings.csv` (the 8 demo listings, importable with `import`), `sample_dashboard.txt` and `sample_report.html` (the actual dashboard output and HTML report from the demo run), and `sample_publish_pack/` (the real publish pack for the denim jacket: one file per channel, `all_channels.csv`, and `ebay_file_exchange.csv`).

## Data files

| File | What it holds |
| --- | --- |
| `data/listings.json` | All master listings and their per-channel statuses. Created on first run. |
| `data/listings.json.bak` | The previous good copy, kept automatically for crash recovery. |
| `examples/demo_listings.csv` | The 8 demo listings as a CSV. |
| `examples/sample_publish_pack/` | The real publish pack generated for the demo denim jacket. |

Your data stays on your machine — the tool makes no network calls at all.

## Project structure

```text
listing_publisher/
  __init__.py      package version
  __main__.py      `python -m listing_publisher` entry point
  cli.py           argparse CLI — all 18 subcommands + demo data
  models.py        MasterListing / ChannelStatus dataclasses + validation
  models_helpers.py  shared date validation
  channels.py      7 channel profiles + fee tables + prohibited words
  titles.py        per-channel title optimizer + title scorer
  descriptions.py  per-channel description templates (7 tones)
  pricing.py       exact-cent fee, net profit and target-price math
  scoring.py       0-100 quality score + fix list per channel
  store.py         atomic JSON store with .bak backup and auto-restore
  import_csv.py    CSV import/export with header aliases
  reports.py       dashboard, alerts, publish packs, MD/HTML reports
tests/             167 tests (models, channels, pricing, titles,
                   descriptions, scoring, store, import, reports, CLI)
examples/          demo listings, sample dashboard, HTML report, publish pack
run_tests.py       unittest discovery runner
```

## Tests

```bash
python run_tests.py
# Ran 167 tests — OK
```

Tests use temporary directories only and never touch the real `data/` directory.

## Technologies

Python 3.10+ standard library only: `argparse`, `json`, `csv`, `decimal`, `dataclasses`, `unittest`. No third-party packages.

## License

MIT — see [LICENSE](LICENSE).
