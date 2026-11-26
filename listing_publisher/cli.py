"""Command-line interface for Multi-Marketplace Listing Publisher.

Every subcommand prints human-readable output and exits 0 on success.
Bad input prints a clear "Error: ..." message and exits 2 — never a
traceback. Run ``python -m listing_publisher --help`` for the full list.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

from . import __version__
from .channels import CHANNELS, CHANNEL_ORDER, get_channel
from .descriptions import build_description
from .import_csv import export_listings_csv, import_listings_csv
from .models import MasterListing, normalise_condition
from .pricing import (
    channel_fee_cents,
    format_money,
    is_target_unreachable,
    margin_percent,
    net_profit_cents,
    parse_money,
    price_for_target_margin_cents,
    price_for_target_profit_cents,
)
from .reports import (
    compute_alerts,
    dashboard_html,
    dashboard_markdown,
    dashboard_text,
    publish_checklist_text,
    write_publish_pack,
)
from .scoring import score_listing
from .store import Store, StoreError
from .titles import optimize_title, title_score

DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "listings.json"

# -- demo data ------------------------------------------------------------
# Eight realistic master listings across categories. Seeded relative
# to "today" so the demo always shows a meaningful picture: most items
# were updated a few days ago, one (the bookshelf) is a stale draft
# with no photos, and two items are not listed anywhere yet.
DEMO_LISTINGS = [
    {
        "sku": "DENIM-JACKET-88",
        "title": "Vintage Levi's Denim Jacket Trucker Style Medium Blue Wash",
        "description": "Classic vintage Levi's trucker jacket in a medium blue wash. Button front, two chest pockets, adjustable waist tabs. Broken in just right — no holes, stains or odours.",
        "price": "45.00", "cost": "18.00", "condition": "like-new",
        "category": "Clothing > Jackets", "brand": "Levi's",
        "attributes": "Size=Medium; Material=100% cotton denim; Colour=Medium blue wash; Era=1990s",
        "photos": "jacket-front.jpg; jacket-back.jpg; jacket-tag.jpg; jacket-pocket.jpg; jacket-detail.jpg; jacket-flat.jpg",
        "quantity": 1,
        "keywords": "vintage denim jacket; levis trucker; 90s jacket; medium",
        "days_ago": 2, "listed": ("depop", "poshmark"),
    },
    {
        "sku": "EARBUDS-AIR-PRO",
        "title": "Wireless Earbuds Pro Bluetooth 5.3 with Charging Case Amazing Sound",
        "description": "Wireless earbuds with Bluetooth 5.3, touch controls and a USB-C charging case. Up to 24 hours total playtime with the case. Tested and working, includes charging cable.",
        "price": "39.99", "cost": "14.00", "condition": "new",
        "category": "Electronics > Headphones", "brand": "SoundCore",
        "attributes": "Bluetooth=5.3; Battery=24h with case; Colour=Black; In the box=Earbuds, case, USB-C cable",
        "photos": "earbuds-1.jpg; earbuds-2.jpg; earbuds-3.jpg; earbuds-4.jpg; earbuds-5.jpg; earbuds-6.jpg; earbuds-7.jpg; earbuds-8.jpg",
        "quantity": 3,
        "keywords": "wireless earbuds; bluetooth earbuds; earbuds pro; charging case",
        "days_ago": 1, "listed": ("ebay", "mercari", "facebook"),
    },
    {
        "sku": "MUG-CERAMIC-HAND",
        "title": "Handmade Ceramic Mug Speckled Stoneware Coffee Tea Cup 12oz",
        "description": "Hand-thrown speckled stoneware mug, glazed in warm cream with a speckled finish. Holds 12oz — perfect for coffee or tea. Each mug is one of a kind; slight variations are part of the charm.",
        "price": "28.00", "cost": "6.00", "condition": "new",
        "category": "Home > Kitchen", "brand": "Kiln & Co",
        "attributes": "Capacity=12oz; Material=Stoneware; Care=Hand wash recommended; Colour=Cream speckled",
        "photos": "mug-1.jpg; mug-2.jpg; mug-3.jpg; mug-4.jpg; mug-5.jpg",
        "quantity": 5,
        "keywords": "handmade mug; ceramic mug; stoneware; coffee mug gift",
        "days_ago": 3, "listed": ("etsy",),
    },
    {
        "sku": "HANDBAG-LEATHER-TOTE",
        "title": "Genuine Leather Tote Handbag Shoulder Bag for Women Brown",
        "description": "Full-grain leather tote in rich brown. Roomy main compartment fits a 13-inch laptop, with an inside zip pocket and two slip pockets. Magnetic closure, adjustable shoulder strap.",
        "price": "89.00", "cost": "35.00", "condition": "good",
        "category": "Fashion > Handbags", "brand": "Artisan Leather Co",
        "attributes": "Material=Full-grain leather; Colour=Brown; Size=14 x 11 x 5 in; Closure=Magnetic snap",
        "photos": "bag-1.jpg; bag-2.jpg; bag-3.jpg; bag-4.jpg; bag-5.jpg; bag-6.jpg; bag-7.jpg",
        "quantity": 1,
        "keywords": "leather tote; leather handbag; shoulder bag; brown tote",
        "days_ago": 4, "listed": ("ebay", "poshmark"),
    },
    {
        "sku": "KEYBOARD-MECH-65",
        "title": "Mechanical Keyboard 65% Hot Swappable RGB Backlit Wired Gaming",
        "description": "Compact 65% mechanical keyboard with hot-swappable switches, RGB backlight and a braided USB-C cable. Linear switches, lubed stabilisers, PBT keycaps. Works with Windows and Mac.",
        "price": "79.99", "cost": "32.00", "condition": "like-new",
        "category": "Electronics > Keyboards", "brand": "KeyChron",
        "attributes": "Layout=65%; Switches=Linear hot-swappable; Backlight=RGB; Connection=USB-C wired",
        "photos": "keyboard-1.jpg; keyboard-2.jpg; keyboard-3.jpg; keyboard-4.jpg",
        "quantity": 1,
        "keywords": "mechanical keyboard; 65 keyboard; hot swappable; rgb keyboard",
        "days_ago": 6, "listed": (),
    },
    {
        "sku": "SHOES-RUN-10",
        "title": "Running Shoes Mens Size 10 Lightweight Breathable Trainers",
        "description": "Lightweight running trainers in size US 10. Breathable mesh upper, cushioned sole, plenty of life left in the tread. Worn for one season, cleaned and ready to run.",
        "price": "59.99", "cost": "22.00", "condition": "good",
        "category": "Clothing > Shoes", "brand": "Nike",
        "attributes": "Size=US 10; Colour=Black/white; Material=Mesh; Gender=Men",
        "photos": "shoes-1.jpg; shoes-2.jpg; shoes-3.jpg",
        "quantity": 1,
        "keywords": "running shoes; trainers; mens size 10; nike running",
        "days_ago": 5, "listed": ("facebook",),
    },
    {
        "sku": "LENS-DSLR-50MM",
        "title": "DSLR Camera Lens 50mm f/1.8 Prime Portrait Lens Canon EF Mount",
        "description": "Fast 50mm f/1.8 prime lens for Canon EF mount — the classic portrait lens. Sharp images, beautiful background blur. Glass is clean, no fungus or scratches; autofocus works perfectly.",
        "price": "149.00", "cost": "80.00", "condition": "good",
        "category": "Electronics > Camera Lenses", "brand": "Canon",
        "attributes": "Focal length=50mm; Aperture=f/1.8; Mount=Canon EF; Includes=Front and rear caps",
        "photos": "lens-1.jpg; lens-2.jpg; lens-3.jpg; lens-4.jpg; lens-5.jpg; lens-6.jpg; lens-7.jpg; lens-8.jpg",
        "quantity": 1,
        "keywords": "50mm lens; canon ef; prime lens; portrait lens",
        "days_ago": 2, "listed": ("ebay",),
    },
    {
        "sku": "BOOKSHELF-WOOD-OAK",
        "title": "Solid Oak Wooden Bookshelf 5 Tier Bookcase Storage Shelf",
        "description": "Solid oak bookshelf with five tiers. Sturdy and heavy — a proper piece of furniture, not flat-pack. Some scuffs on the lower shelves from normal use.",
        "price": "120.00", "cost": "45.00", "condition": "fair",
        "category": "Home > Furniture", "brand": "",
        "attributes": "Material=Solid oak; Height=72 in; Width=36 in; Shelves=5",
        "photos": "",
        "quantity": 1,
        "keywords": "wooden bookshelf; oak bookcase; solid wood shelf",
        "days_ago": 45, "listed": (),
    },
]


def _today(args) -> str:
    """The working date: --today when given (useful for repeatable
    demos and tests), otherwise the real current date."""
    from .models_helpers import validate_iso_date

    if args.today:
        return validate_iso_date(args.today, "--today")
    return date.today().isoformat()


def _load_store(args) -> Store:
    return Store(args.data)


def _require_listing(store: Store, sku: str) -> MasterListing:
    listing = store.get(sku)
    if listing is None:
        raise StoreError(f"no listing with SKU {sku!r} — see `list`")
    return listing


def _split_arg(text: str | None) -> list[str]:
    if not text:
        return []
    return [part.strip() for part in text.replace("|", ";").split(";") if part.strip()]


def _parse_attrs(text: str | None) -> dict:
    result: dict[str, str] = {}
    for part in _split_arg(text):
        if "=" in part:
            key, value = part.split("=", 1)
            result[key.strip()] = value.strip()
        elif ":" in part:
            key, value = part.split(":", 1)
            result[key.strip()] = value.strip()
    return result


# -- subcommand handlers ---------------------------------------------------

def cmd_add(args) -> int:
    store = _load_store(args)
    listing = MasterListing(
        sku=args.sku,
        title=args.title,
        description=args.description or "",
        price_cents=parse_money(args.price),
        cost_cents=parse_money(args.cost),
        condition=args.condition,
        category=args.category or "",
        brand=args.brand or "",
        attributes=_parse_attrs(args.attributes),
        photos=_split_arg(args.photos),
        quantity=args.quantity,
        keywords=_split_arg(args.keywords),
        notes=args.notes or "",
        date_added=_today(args),
        updated=_today(args),
    )
    store.add(listing)
    print(f"Added {listing.sku} — {listing.title}")
    print(f"  price {format_money(listing.price_cents)}  "
          f"cost {format_money(listing.cost_cents)}  condition {listing.condition}")
    return 0


def cmd_list(args) -> int:
    store = _load_store(args)
    listings = store.all_listings()
    if args.condition:
        listings = [i for i in listings if i.condition == args.condition]
    if args.unlisted:
        listings = [i for i in listings if not i.listed_channels()]
    if not listings:
        print("No listings yet. Run `demo` to load sample data,")
        print("or `add --help` to write your first master listing.")
        return 0
    print(f"{'SKU':20} {'Title':36} {'Price':>7}  {'Condition':8} Listed on")
    print("-" * 96)
    for listing in listings:
        listed = ", ".join(get_channel(s)["name"] for s in listing.listed_channels()) or "—"
        print(
            f"{listing.sku:20} {listing.title[:36]:36} "
            f"{format_money(listing.price_cents):>7}  "
            f"{listing.condition:8} {listed}"
        )
    print(f"\n{len(listings)} listing(s).")
    return 0


def cmd_show(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    print(f"{listing.sku} — {listing.title}")
    print(f"  Price: {format_money(listing.price_cents)}  "
          f"Cost: {format_money(listing.cost_cents)}  "
          f"Condition: {listing.condition}  Qty: {listing.quantity}")
    print(f"  Category: {listing.category or '—'}  Brand: {listing.brand or '—'}")
    print(f"  Description: {listing.description or '—'}")
    if listing.attributes:
        print("  Attributes:")
        for key, value in listing.attributes.items():
            print(f"    {key}: {value}")
    print(f"  Photos ({len(listing.photos)}): "
          f"{', '.join(listing.photos) if listing.photos else 'none'}")
    print(f"  Keywords: {', '.join(listing.keywords) if listing.keywords else '—'}")
    print(f"  Notes: {listing.notes or '—'}")
    print(f"  Added: {listing.date_added or '—'}  Updated: {listing.updated or '—'}")
    print("  Channels:")
    for slug in CHANNEL_ORDER:
        status = listing.channel_status(slug)
        entry = listing.channels.get(slug)
        extra = ""
        if entry and entry.date:
            extra = f" ({entry.date})"
        if entry and entry.sale_price_cents is not None:
            extra += f" sold for {format_money(entry.sale_price_cents)}"
        print(f"    {get_channel(slug)['name']:22} {status}{extra}")
    return 0


def cmd_edit(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    if args.title is not None:
        if not args.title.strip():
            raise ValueError("title must not be empty")
        listing.title = args.title
    if args.description is not None:
        listing.description = args.description
    if args.price is not None:
        listing.price_cents = parse_money(args.price)
    if args.cost is not None:
        listing.cost_cents = parse_money(args.cost)
    if args.condition is not None:
        listing.condition = normalise_condition(args.condition)
    if args.category is not None:
        listing.category = args.category
    if args.brand is not None:
        listing.brand = args.brand
    if args.attributes is not None:
        listing.attributes = _parse_attrs(args.attributes)
    if args.photos is not None:
        listing.photos = _split_arg(args.photos)
    if args.quantity is not None:
        if args.quantity < 1:
            raise ValueError("quantity must be at least 1")
        listing.quantity = args.quantity
    if args.keywords is not None:
        listing.keywords = _split_arg(args.keywords)
    if args.notes is not None:
        listing.notes = args.notes
    listing.touch(_today(args))
    store.update(listing)
    print(f"Updated {listing.sku} — {listing.title}")
    return 0


def cmd_delete(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    if not args.yes:
        answer = input(f"Delete {listing.sku} ({listing.title})? [y/N] ").strip().lower()
        if answer not in ("y", "yes"):
            print("Cancelled.")
            return 0
    store.remove(args.sku)
    print(f"Deleted {args.sku}.")
    return 0


def cmd_demo(args) -> int:
    store = _load_store(args)
    if store.listings and not args.force:
        print("The store already has listings. Use `demo --force` to replace them.")
        return 0
    today = date.fromisoformat(_today(args))
    store.listings = {}
    for raw in DEMO_LISTINGS:
        seeded_on = (today - timedelta(days=raw["days_ago"])).isoformat()
        listing = MasterListing(
            sku=raw["sku"],
            title=raw["title"],
            description=raw["description"],
            price_cents=parse_money(raw["price"]),
            cost_cents=parse_money(raw["cost"]),
            condition=raw["condition"],
            category=raw["category"],
            brand=raw["brand"],
            attributes=_parse_attrs(raw["attributes"]),
            photos=_split_arg(raw["photos"]),
            quantity=raw["quantity"],
            keywords=_split_arg(raw["keywords"]),
            date_added=seeded_on,
            updated=seeded_on,
        )
        for slug in raw["listed"]:
            listing.set_channel_status(slug, "listed", seeded_on)
            # Keep the seeded updated date: set_channel_status stamps
            # today, so restore it afterwards.
            listing.updated = seeded_on
        store.listings[listing.sku] = listing
    store.save()
    print(f"Loaded {len(DEMO_LISTINGS)} demo listings (seeded {_today(args)}).")
    print("Try: dashboard, preview DENIM-JACKET-88, price DENIM-JACKET-88,")
    print("     export DENIM-JACKET-88 --out examples/sample_publish_pack")
    return 0


def cmd_import(args) -> int:
    store = _load_store(args)
    listings, errors = import_listings_csv(args.file, _today(args))
    added = updated = 0
    for listing in listings:
        if store.get(listing.sku) is not None:
            store.update(listing)
            updated += 1
        else:
            store.add(listing)
            added += 1
    print(f"Imported {added} new listing(s), updated {updated} existing listing(s).")
    for error in errors:
        print(f"  skipped row: {error}")
    return 0


def cmd_export_items(args) -> int:
    store = _load_store(args)
    count = export_listings_csv(store.all_listings(), args.file)
    print(f"Exported {count} listing(s) to {args.file}.")
    return 0


def cmd_channels(args) -> int:
    print("Supported marketplaces — fee tables used by this tool:")
    print("(Rates change; check each marketplace's fee page before pricing.)\n")
    for slug in CHANNEL_ORDER:
        profile = CHANNELS[slug]
        print(f"{profile['name']} ({slug})")
        print(f"  Title limit: {profile['title_limit']} chars")
        print(f"  Fee: {profile['fee_note']}")
        print(f"  Required: {', '.join(profile['required_fields'])}")
        print(f"  Description: {profile['description_guidance']}")
        print(f"  Shipping: {profile['shipping_note']}")
        print()
    return 0


def cmd_preview(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    channels = [args.channel] if args.channel else list(CHANNEL_ORDER)
    for slug in channels:
        profile = get_channel(slug)
        title_result = optimize_title(
            listing.title, slug, listing.keywords, listing.condition
        )
        score = score_listing(listing, slug)
        print(f"--- {profile['name']} ---")
        print(f"Title ({title_result['length']}/{title_result['limit']}): {title_result['title']}")
        if title_result["dropped"]:
            print(f"Dropped: {', '.join(title_result['dropped'])}")
        print(f"Description ({len(build_description(listing, slug))} chars):")
        print(build_description(listing, slug))
        print(f"Price: {format_money(listing.price_cents)}  "
              f"Fee: {format_money(channel_fee_cents(slug, listing.price_cents))}  "
              f"Net: {format_money(net_profit_cents(slug, listing.price_cents, listing.cost_cents))}")
        print(f"Quality: {score['score']}/100 (grade {score['grade']})")
        print()
    return 0


def cmd_price(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    shipped = not args.local_pickup
    print(f"Pricing — {listing.sku} ({listing.title})")
    print(f"Master price: {format_money(listing.price_cents)}  "
          f"Cost: {format_money(listing.cost_cents)}")
    print()
    print(f"{'Channel':22} {'Fee':>8}  {'Net profit':>11}  {'Margin':>7}")
    print("-" * 54)
    for slug in CHANNEL_ORDER:
        profile = get_channel(slug)
        fee = channel_fee_cents(slug, listing.price_cents, shipped=shipped)
        profit = net_profit_cents(slug, listing.price_cents, listing.cost_cents, shipped=shipped)
        margin = margin_percent(slug, listing.price_cents, listing.cost_cents, shipped=shipped)
        flag = "  <-- LOSES MONEY" if profit < 0 else ""
        print(f"{profile['name']:22} {format_money(fee):>8}  {format_money(profit):>11}  {margin:>6.1f}%{flag}")
    if args.target_profit is not None:
        target = parse_money(args.target_profit)
        print(f"\nFee-adjusted price for a target profit of {format_money(target)}:")
        for slug in CHANNEL_ORDER:
            profile = get_channel(slug)
            price = price_for_target_profit_cents(slug, listing.cost_cents, target, shipped=shipped)
            if price is None:
                print(f"  {profile['name']:22} impossible — no price reaches it")
            elif is_target_unreachable(slug, price, listing.price_cents):
                print(f"  {profile['name']:22} {format_money(price)}  <-- more than 3x the master price")
            else:
                print(f"  {profile['name']:22} {format_money(price)}")
    if args.target_margin is not None:
        print(f"\nFee-adjusted price for a target margin of {args.target_margin}%:")
        for slug in CHANNEL_ORDER:
            profile = get_channel(slug)
            price = price_for_target_margin_cents(slug, listing.cost_cents, args.target_margin, shipped=shipped)
            if price is None:
                print(f"  {profile['name']:22} impossible — fees + margin exceed 100%")
            elif is_target_unreachable(slug, price, listing.price_cents):
                print(f"  {profile['name']:22} {format_money(price)}  <-- more than 3x the master price")
            else:
                print(f"  {profile['name']:22} {format_money(price)}")
    print("\nFee rates are the published rates used by this tool; they change —")
    print("check each marketplace's fee page before pricing a real listing.")
    return 0


def cmd_score(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    channels = [args.channel] if args.channel else list(CHANNEL_ORDER)
    for slug in channels:
        profile = get_channel(slug)
        result = score_listing(listing, slug)
        print(f"{profile['name']}: {result['score']}/100 (grade {result['grade']})")
        for fix in result["fixes"]:
            print(f"  - [{fix['impact']:>2} pts] {fix['fix']}")
        print()
    return 0


def cmd_export(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    files = write_publish_pack(listing, args.out, shipped=not args.local_pickup)
    print(f"Publish pack for {listing.sku} written to {args.out}:")
    for path in files:
        print(f"  {path}")
    print("Copy each channel file's title + description into that marketplace.")
    return 0


def cmd_checklist(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    print(publish_checklist_text(listing, _today(args)))
    return 0


def cmd_mark_listed(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    profile = get_channel(args.channel)
    listing.set_channel_status(args.channel, "listed", _today(args))
    store.update(listing)
    print(f"{listing.sku} is now listed on {profile['name']}.")
    return 0


def cmd_mark_sold(args) -> int:
    store = _load_store(args)
    listing = _require_listing(store, args.sku)
    profile = get_channel(args.channel)
    sale_price = (
        parse_money(args.sale_price) if args.sale_price else listing.price_cents
    )
    listing.set_channel_status(args.channel, "sold", _today(args), sale_price)
    store.update(listing)
    print(f"{listing.sku} sold on {profile['name']} for {format_money(sale_price)}.")
    others = [
        slug for slug in CHANNEL_ORDER
        if slug != args.channel and listing.channel_status(slug) == "listed"
    ]
    if others:
        print("\nDELIST CHECKLIST — remove this item from these channels so it cannot sell twice:")
        for slug in others:
            print(f"  - {get_channel(slug)['name']}")
    else:
        print("It was not listed anywhere else — nothing to delist.")
    return 0


def cmd_dashboard(args) -> int:
    store = _load_store(args)
    print(dashboard_text(store.all_listings(), _today(args)))
    return 0


def cmd_report(args) -> int:
    store = _load_store(args)
    listings = store.all_listings()
    if args.format == "md":
        Path(args.out).write_text(dashboard_markdown(listings, _today(args)), encoding="utf-8")
    elif args.format == "html":
        Path(args.out).write_text(dashboard_html(listings, _today(args)), encoding="utf-8")
    else:
        import json

        payload = {
            "generated": _today(args),
            "total_listings": len(listings),
            "alerts": compute_alerts(listings, _today(args)),
            "listings": [item.to_dict() for item in listings],
        }
        Path(args.out).write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    print(f"Report ({args.format}) written to {args.out}.")
    return 0


# -- argument parser -------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="listing_publisher",
        description=(
            "Write one master listing, get ready-to-publish listings for "
            "eBay, Etsy, Facebook Marketplace, Depop, Mercari, Poshmark "
            "and Vinted — each formatted to that channel, with "
            "fee-adjusted prices. Free, local, no API key."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--data", default=str(DEFAULT_DATA_PATH),
        help="path to the JSON store (default: data/listings.json)",
    )
    parser.add_argument(
        "--today", default=None, metavar="YYYY-MM-DD",
        help="pretend today is this date (for repeatable demos and tests)",
    )
    sub = parser.add_subparsers(dest="command", metavar="command")

    p = sub.add_parser("add", help="write a new master listing")
    p.add_argument("sku", help="unique product code, e.g. DENIM-JACKET-88")
    p.add_argument("--title", required=True, help="master title")
    p.add_argument("--description", default="", help="master description")
    p.add_argument("--price", required=True, help="master list price, e.g. 45.00")
    p.add_argument("--cost", default="0", help="what the item cost you (default 0)")
    p.add_argument("--condition", default="good",
                   choices=["new", "like-new", "good", "fair", "for-parts"])
    p.add_argument("--category", default="", help="category, e.g. Clothing > Jackets")
    p.add_argument("--brand", default="", help="brand")
    p.add_argument("--attributes", default="",
                   help="attributes as 'Size=Medium; Material=Cotton'")
    p.add_argument("--photos", default="",
                   help="photo filenames, separated by ';'")
    p.add_argument("--quantity", type=int, default=1, help="quantity (default 1)")
    p.add_argument("--keywords", default="",
                   help="search keywords, separated by ';'")
    p.add_argument("--notes", default="", help="free-form notes")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("list", help="list master listings")
    p.add_argument("--condition", choices=["new", "like-new", "good", "fair", "for-parts"])
    p.add_argument("--unlisted", action="store_true", help="only show listings not listed anywhere")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="show one master listing in full")
    p.add_argument("sku", help="SKU to show")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("edit", help="change a master listing")
    p.add_argument("sku", help="SKU to edit")
    p.add_argument("--title", help="new title")
    p.add_argument("--description", help="new description")
    p.add_argument("--price", help="new master price")
    p.add_argument("--cost", help="new cost")
    p.add_argument("--condition", choices=["new", "like-new", "good", "fair", "for-parts"])
    p.add_argument("--category", help="new category")
    p.add_argument("--brand", help="new brand")
    p.add_argument("--attributes", help="replace attributes ('Size=Medium; ...')")
    p.add_argument("--photos", help="replace photo list ('a.jpg; b.jpg')")
    p.add_argument("--quantity", type=int, help="new quantity")
    p.add_argument("--keywords", help="replace keywords ('a; b')")
    p.add_argument("--notes", help="replace the notes")
    p.set_defaults(func=cmd_edit)

    p = sub.add_parser("delete", help="delete a master listing")
    p.add_argument("sku", help="SKU to delete")
    p.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("demo", help="load 8 realistic demo listings")
    p.add_argument("--force", action="store_true", help="replace existing listings")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("import", help="import master listings from a CSV file")
    p.add_argument("file", help="CSV with sku, title, price, cost, ... columns")
    p.set_defaults(func=cmd_import)

    p = sub.add_parser("export-items", help="export master listings to a CSV file")
    p.add_argument("file", help="output CSV path")
    p.set_defaults(func=cmd_export_items)

    p = sub.add_parser("channels", help="show the channel profiles and fee tables")
    p.set_defaults(func=cmd_channels)

    p = sub.add_parser("preview", help="show the per-channel titles, descriptions and prices")
    p.add_argument("sku", help="SKU to preview")
    p.add_argument("--channel", choices=list(CHANNEL_ORDER), help="only one channel")
    p.set_defaults(func=cmd_preview)

    p = sub.add_parser("price", help="show net profit per channel and fee-adjusted prices")
    p.add_argument("sku", help="SKU to price")
    p.add_argument("--target-profit", help="target net profit, e.g. 20.00")
    p.add_argument("--target-margin", type=float, help="target net margin %, e.g. 30")
    p.add_argument("--local-pickup", action="store_true",
                   help="Facebook Marketplace local pickup (0% fee)")
    p.set_defaults(func=cmd_price)

    p = sub.add_parser("score", help="show the quality score per channel")
    p.add_argument("sku", help="SKU to score")
    p.add_argument("--channel", choices=list(CHANNEL_ORDER), help="only one channel")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("export", help="write the publish pack for one listing")
    p.add_argument("sku", help="SKU to export")
    p.add_argument("--out", required=True, help="output folder for the pack")
    p.add_argument("--local-pickup", action="store_true",
                   help="Facebook Marketplace local pickup (0% fee)")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("checklist", help="show the per-channel publish checklist")
    p.add_argument("sku", help="SKU to check")
    p.set_defaults(func=cmd_checklist)

    p = sub.add_parser("mark-listed", help="mark a listing as live on one channel")
    p.add_argument("sku", help="SKU")
    p.add_argument("channel", choices=list(CHANNEL_ORDER), help="channel it is live on")
    p.set_defaults(func=cmd_mark_listed)

    p = sub.add_parser("mark-sold", help="mark a listing sold on one channel (with delist checklist)")
    p.add_argument("sku", help="SKU")
    p.add_argument("channel", choices=list(CHANNEL_ORDER), help="channel it sold on")
    p.add_argument("--sale-price", help="actual sale price (defaults to master price)")
    p.set_defaults(func=cmd_mark_sold)

    p = sub.add_parser("dashboard", help="show the overview dashboard")
    p.set_defaults(func=cmd_dashboard)

    p = sub.add_parser("report", help="write a dashboard report (md, html or json)")
    p.add_argument("--format", required=True, choices=["md", "html", "json"])
    p.add_argument("--out", required=True, help="output file path")
    p.set_defaults(func=cmd_report)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except (ValueError, StoreError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"Error: file not found — {exc.filename}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
