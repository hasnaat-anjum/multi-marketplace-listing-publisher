"""Reports, dashboard, publish packs and exports.

- Dashboard: totals, per-channel coverage, stale drafts, alerts.
- Publish pack: per-channel ready-to-paste text files, a generic CSV
  of all channel listings, and an eBay File Exchange-style CSV.
- Exports: terminal text, Markdown and self-contained HTML reports.
"""

from __future__ import annotations

import csv
import html as html_lib
from datetime import date, timedelta
from pathlib import Path

from .channels import CHANNELS, CHANNEL_ORDER, get_channel
from .descriptions import build_description
from .models import MasterListing
from .pricing import (
    channel_fee_cents,
    format_money,
    format_money_plain,
    net_profit_cents,
)
from .scoring import score_listing
from .titles import optimize_title

# A draft counts as stale when it has not been updated in this many days.
STALE_DAYS = 30


def _days_since(iso_date: str, today: str) -> int | None:
    """Days between ``iso_date`` and ``today``; None when unknown."""
    if not iso_date:
        return None
    try:
        return (date.fromisoformat(today) - date.fromisoformat(iso_date)).days
    except ValueError:
        return None


def compute_alerts(listings: list[MasterListing], today: str) -> list[dict]:
    """Dashboard alerts: duplicates, missing photos, negative net,
    listings with no channel listed yet, and stale drafts.

    Each alert is ``{"severity", "sku", "message", "action"}`` with
    severity critical | warning | info.
    """
    alerts: list[dict] = []
    seen_skus: dict[str, int] = {}
    seen_titles: dict[str, str] = {}
    for listing in listings:
        seen_skus[listing.sku] = seen_skus.get(listing.sku, 0) + 1
        title_key = listing.title.strip().lower()
        if title_key in seen_titles:
            alerts.append({
                "severity": "warning",
                "sku": listing.sku,
                "message": (
                    f"Duplicate title with {seen_titles[title_key]}: "
                    f"{listing.title!r}."
                ),
                "action": "Give one of them a distinct title or SKU.",
            })
        else:
            seen_titles[title_key] = listing.sku
        if not listing.photos:
            alerts.append({
                "severity": "critical",
                "sku": listing.sku,
                "message": f"{listing.sku} has no photos.",
                "action": "Add photos before publishing anywhere.",
            })
        if listing.price_cents <= 0:
            alerts.append({
                "severity": "critical",
                "sku": listing.sku,
                "message": f"{listing.sku} has no price set.",
                "action": "Set a price with `edit --price`.",
            })
        else:
            for slug in CHANNEL_ORDER:
                profit = net_profit_cents(
                    slug, listing.price_cents, listing.cost_cents
                )
                if profit < 0:
                    alerts.append({
                        "severity": "warning",
                        "sku": listing.sku,
                        "message": (
                            f"{listing.sku} loses {format_money(-profit)} "
                            f"per sale on {get_channel(slug)['name']} at "
                            f"{format_money(listing.price_cents)}."
                        ),
                        "action": (
                            f"Raise the price or use `price {listing.sku} "
                            f"--target-profit` to find a profitable price."
                        ),
                    })
        if not listing.listed_channels():
            alerts.append({
                "severity": "info",
                "sku": listing.sku,
                "message": f"{listing.sku} is not listed on any channel yet.",
                "action": "Run `export` to build its publish pack.",
            })
        age = _days_since(listing.updated or listing.date_added, today)
        if age is not None and age > STALE_DAYS and not listing.listed_channels():
            alerts.append({
                "severity": "warning",
                "sku": listing.sku,
                "message": (
                    f"{listing.sku} is a stale draft — not updated in "
                    f"{age} days."
                ),
                "action": "Update it or delete it so it stops cluttering the dashboard.",
            })
    for sku, count in seen_skus.items():
        if count > 1:
            alerts.append({
                "severity": "critical",
                "sku": sku,
                "message": f"Duplicate SKU {sku!r} appears {count} times.",
                "action": "Rename one of the listings — SKUs must be unique.",
            })
    severity_order = {"critical": 0, "warning": 1, "info": 2}
    alerts.sort(key=lambda a: (severity_order[a["severity"]], a["sku"]))
    return alerts


def coverage(listings: list[MasterListing]) -> dict:
    """Per-channel listing counts and per-listing missing channels."""
    per_channel = {slug: 0 for slug in CHANNEL_ORDER}
    per_listing_missing: dict[str, list[str]] = {}
    for listing in listings:
        for slug in CHANNEL_ORDER:
            if listing.channel_status(slug) == "listed":
                per_channel[slug] += 1
        missing = [
            slug for slug in CHANNEL_ORDER
            if listing.channel_status(slug) != "listed"
        ]
        per_listing_missing[listing.sku] = missing
    return {"per_channel": per_channel, "missing": per_listing_missing}


def dashboard_text(listings: list[MasterListing], today: str) -> str:
    """The full dashboard as human-readable terminal text."""
    alerts = compute_alerts(listings, today)
    cov = coverage(listings)
    counts = {"critical": 0, "warning": 0, "info": 0}
    for alert in alerts:
        counts[alert["severity"]] += 1
    stale = [
        listing for listing in listings
        if (_days_since(listing.updated or listing.date_added, today) or 0) > STALE_DAYS
        and not listing.listed_channels()
    ]
    lines = [
        f"Multi-Marketplace Listing Publisher — dashboard ({today})",
        "=" * 60,
        f"Total listings:       {len(listings)}",
        f"Listed anywhere:      {sum(1 for i in listings if i.listed_channels())}",
        f"Not listed anywhere:  {sum(1 for i in listings if not i.listed_channels())}",
        f"Stale drafts (>30d):  {len(stale)}",
        f"Alerts:               {counts['critical']} critical, "
        f"{counts['warning']} warning, {counts['info']} info",
        "",
        "Listings per channel:",
    ]
    for slug in CHANNEL_ORDER:
        lines.append(f"  - {get_channel(slug)['name']:22} {cov['per_channel'][slug]}")
    lines.append("")
    lines.append("Coverage gaps (channels each listing is missing):")
    if listings:
        for listing in listings:
            missing = cov["missing"][listing.sku]
            names = ", ".join(get_channel(s)["name"] for s in missing) or "none — listed everywhere"
            lines.append(f"  - {listing.sku:20} missing: {names}")
    else:
        lines.append("  No listings yet. Run `demo` to load sample data.")
    lines.append("")
    lines.append("Alerts:")
    if alerts:
        for alert in alerts:
            marker = {"critical": "[CRITICAL]", "warning": "[WARNING] ", "info": "[INFO]    "}[alert["severity"]]
            lines.append(f"  {marker} {alert['sku']}: {alert['message']}")
            lines.append(f"           -> {alert['action']}")
    else:
        lines.append("  No alerts. Everything looks healthy.")
    return "\n".join(lines)


def dashboard_markdown(listings: list[MasterListing], today: str) -> str:
    """The dashboard as Markdown, for pasting into notes or a wiki."""
    alerts = compute_alerts(listings, today)
    cov = coverage(listings)
    counts = {"critical": 0, "warning": 0, "info": 0}
    for alert in alerts:
        counts[alert["severity"]] += 1
    lines = [
        f"# Multi-Marketplace Listing Publisher — dashboard ({today})",
        "",
        f"- Total listings: **{len(listings)}**",
        f"- Listed anywhere: **{sum(1 for i in listings if i.listed_channels())}**",
        f"- Alerts: {counts['critical']} critical, {counts['warning']} warning, {counts['info']} info",
        "",
        "## Listings per channel",
        "",
    ]
    for slug in CHANNEL_ORDER:
        lines.append(f"- {get_channel(slug)['name']}: {cov['per_channel'][slug]}")
    lines.append("")
    lines.append("## Coverage gaps")
    lines.append("")
    for listing in listings:
        missing = cov["missing"][listing.sku]
        names = ", ".join(get_channel(s)["name"] for s in missing) or "none"
        lines.append(f"- **{listing.sku}** — missing: {names}")
    lines.append("")
    lines.append("## Alerts")
    lines.append("")
    for alert in alerts:
        lines.append(
            f"- **[{alert['severity']}] {alert['sku']}**: {alert['message']} "
            f"→ {alert['action']}"
        )
    if not alerts:
        lines.append("- No alerts.")
    return "\n".join(lines) + "\n"


def dashboard_html(listings: list[MasterListing], today: str) -> str:
    """The dashboard as a self-contained HTML document (inline CSS,
    no JavaScript)."""
    alerts = compute_alerts(listings, today)
    cov = coverage(listings)

    def esc(value: object) -> str:
        return html_lib.escape(str(value))

    rows = "".join(
        "<tr><td>{sku}</td><td>{title}</td><td>{price}</td><td>{cond}</td>"
        "<td>{photos}</td><td>{listed}</td></tr>".format(
            sku=esc(item.sku), title=esc(item.title),
            price=esc(format_money(item.price_cents)),
            cond=esc(item.condition), photos=len(item.photos),
            listed=esc(", ".join(get_channel(s)["name"] for s in item.listed_channels()) or "—"),
        )
        for item in listings
    )
    alert_items = "".join(
        "<li class=\"{sev}\"><strong>[{sev}] {sku}</strong> — {msg}<br>"
        "<em>Action: {action}</em></li>".format(
            sev=esc(a["severity"]), sku=esc(a["sku"]),
            msg=esc(a["message"]), action=esc(a["action"]),
        )
        for a in alerts
    ) or "<li>No alerts.</li>"
    channel_rows = "".join(
        "<tr><td>{name}</td><td>{count}</td></tr>".format(
            name=esc(get_channel(s)["name"]), count=cov["per_channel"][s]
        )
        for s in CHANNEL_ORDER
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Listing Publisher — dashboard {esc(today)}</title>
<style>
body {{ font-family: Arial, Helvetica, sans-serif; margin: 2em; color: #222; }}
h1, h2 {{ color: #0b3d91; }} table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: 6px 8px; text-align: left; font-size: 14px; }}
th {{ background: #0b3d91; color: #fff; }}
li.critical {{ color: #b00020; }} li.warning {{ color: #8a6d00; }} li.info {{ color: #444; }}
footer {{ margin-top: 2em; color: #666; font-size: 12px; }}
</style>
</head>
<body>
<h1>Multi-Marketplace Listing Publisher</h1>
<p>Report date: {esc(today)} &middot; Total listings: {len(listings)} &middot;
Alerts: {len(alerts)}</p>
<h2>Listings per channel</h2>
<table><tr><th>Channel</th><th>Listed</th></tr>{channel_rows}</table>
<h2>Listings</h2>
<table>
<tr><th>SKU</th><th>Title</th><th>Price</th><th>Condition</th><th>Photos</th><th>Listed on</th></tr>
{rows}
</table>
<h2>Alerts</h2>
<ul>{alert_items}</ul>
<footer>Generated by Multi-Marketplace Listing Publisher. Fee rates are
the published rates used by the tool and change over time — check each
marketplace's fee page before pricing a real listing.</footer>
</body>
</html>
"""


def channel_listing_text(
    listing: MasterListing, channel_slug: str, shipped: bool = True
) -> str:
    """One channel's ready-to-paste listing as plain text."""
    profile = get_channel(channel_slug)
    title_result = optimize_title(
        listing.title, channel_slug, listing.keywords, listing.condition
    )
    description = build_description(listing, channel_slug)
    fee = channel_fee_cents(channel_slug, listing.price_cents, shipped=shipped)
    profit = net_profit_cents(channel_slug, listing.price_cents, listing.cost_cents, shipped=shipped)
    score = score_listing(listing, channel_slug)
    lines = [
        f"{profile['name']} listing — {listing.sku}",
        f"Title ({title_result['length']}/{title_result['limit']} chars):",
        title_result["title"],
    ]
    if title_result["dropped"]:
        lines.append(f"Dropped from master title: {', '.join(title_result['dropped'])}")
    lines.append("")
    lines.append("Description:")
    lines.append(description)
    lines.append("")
    lines.append(f"Price: {format_money(listing.price_cents)}")
    lines.append(f"Channel fee: {format_money(fee)} ({profile['fee_note']})")
    lines.append(f"Net profit: {format_money(profit)}")
    lines.append(f"Quality score: {score['score']}/100 (grade {score['grade']})")
    if listing.attributes:
        lines.append("Item specifics:")
        for key, value in listing.attributes.items():
            lines.append(f"  {key}: {value}")
    lines.append(f"Photos: {', '.join(listing.photos) if listing.photos else '(none — add photos!)'}")
    return "\n".join(lines) + "\n"


def write_publish_pack(
    listing: MasterListing, out_dir: str | Path, shipped: bool = True
) -> list[str]:
    """Write the publish pack for one listing into ``out_dir``.

    Creates one ready-to-paste text file per channel, a generic CSV
    of all channel listings, and an eBay File Exchange-style CSV.
    Returns the list of files written.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for slug in CHANNEL_ORDER:
        path = out / f"{slug}.txt"
        path.write_text(channel_listing_text(listing, slug, shipped=shipped), encoding="utf-8")
        written.append(str(path))
    # Generic CSV of all channel listings.
    csv_path = out / "all_channels.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["channel", "sku", "title", "description", "price", "fee", "net_profit", "quality_score", "quality_grade"])
        for slug in CHANNEL_ORDER:
            title_result = optimize_title(
                listing.title, slug, listing.keywords, listing.condition
            )
            writer.writerow([
                get_channel(slug)["name"],
                listing.sku,
                title_result["title"],
                build_description(listing, slug),
                format_money_plain(listing.price_cents),
                format_money_plain(channel_fee_cents(slug, listing.price_cents, shipped=shipped)),
                format_money_plain(net_profit_cents(slug, listing.price_cents, listing.cost_cents, shipped=shipped)),
                score_listing(listing, slug)["score"],
                score_listing(listing, slug)["grade"],
            ])
    written.append(str(csv_path))
    # eBay File Exchange-style CSV (subset of the real File Exchange
    # columns — enough to paste into the eBay bulk upload template).
    ebay_path = out / "ebay_file_exchange.csv"
    title_result = optimize_title(
        listing.title, "ebay", listing.keywords, listing.condition
    )
    with open(ebay_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "Action(SiteID=US|Country=US|Currency=USD|Version=745)",
            "Custom label (SKU)", "Category", "Title", "Description",
            "ConditionID", "Start price", "Quantity",
            "Pic URL", "Brand", "Item specifics",
        ])
        condition_ids = {"new": "1000", "like-new": "3000", "good": "3000", "fair": "4000", "for-parts": "7000"}
        writer.writerow([
            "Add",
            listing.sku,
            listing.category,
            title_result["title"],
            build_description(listing, "ebay"),
            condition_ids.get(listing.condition, "3000"),
            format_money_plain(listing.price_cents),
            listing.quantity,
            "; ".join(listing.photos),
            listing.brand,
            "; ".join(f"{k}:{v}" for k, v in listing.attributes.items()),
        ])
    written.append(str(ebay_path))
    return written


def publish_checklist_text(listing: MasterListing, today: str) -> str:
    """Per-channel readiness checklist for one listing."""
    lines = [
        f"Publish checklist — {listing.sku} ({listing.title})",
        f"Master price: {format_money(listing.price_cents)}  "
        f"cost: {format_money(listing.cost_cents)}",
        "",
        f"{'Channel':22} {'Status':8} {'Score':>6}  Verdict",
        "-" * 62,
    ]
    for slug in CHANNEL_ORDER:
        profile = get_channel(slug)
        score = score_listing(listing, slug)
        status = listing.channel_status(slug)
        blockers = [fix["fix"] for fix in score["fixes"] if fix["impact"] >= 10]
        if status == "sold":
            verdict = "SOLD — delist elsewhere"
        elif status == "listed":
            verdict = "already listed"
        elif blockers:
            verdict = "BLOCKED: " + "; ".join(blockers)
        else:
            verdict = "READY to publish"
        lines.append(
            f"{profile['name']:22} {status:8} {score['score']:>5}/100  {verdict}"
        )
    return "\n".join(lines)
