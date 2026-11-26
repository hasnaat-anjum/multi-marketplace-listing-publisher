"""CSV import and export for master listings.

Header aliases are tolerated so real-world exports work without
re-formatting: "SKU", "Item SKU", "sku" all mean the same column, and
so on. Rows with invalid data are skipped and reported instead of
aborting the whole import.
"""

from __future__ import annotations

import csv
from decimal import Decimal
from pathlib import Path

from .models import MasterListing, normalise_condition
from .pricing import format_money_plain

# Canonical field -> accepted header spellings (lower-cased, stripped).
HEADER_ALIASES = {
    "sku": ("sku", "item sku", "product sku", "id"),
    "title": ("title", "item title", "product", "product title", "name"),
    "description": ("description", "desc", "item description"),
    "price": ("price", "list price", "sale price", "price ($)", "amount"),
    "cost": ("cost", "item cost", "purchase price", "cost price"),
    "condition": ("condition", "item condition", "state"),
    "category": ("category", "item category", "department"),
    "brand": ("brand", "brand name", "manufacturer"),
    "attributes": ("attributes", "item specifics", "measurements", "details"),
    "photos": ("photos", "photo", "images", "image", "photo filenames"),
    "quantity": ("quantity", "qty", "stock", "count"),
    "keywords": ("keywords", "tags", "search terms", "keyword"),
    "notes": ("notes", "note", "comments"),
    "date_added": ("date_added", "date added"),
    "updated": ("updated", "last updated", "date updated"),
}


def _normalise_headers(fieldnames: list[str] | None) -> dict[str, str]:
    """Map each canonical field name to the actual CSV column header
    that matches one of its aliases."""
    if not fieldnames:
        raise ValueError("CSV file has no header row")
    lookup = {name.strip().lower(): name for name in fieldnames}
    mapping: dict[str, str] = {}
    for canonical, options in HEADER_ALIASES.items():
        for option in options:
            if option in lookup:
                mapping[canonical] = lookup[option]
                break
    return mapping


def _clean(value: object) -> str:
    return "" if value is None else str(value).strip()


def _money_field(row: dict, column: str | None, default: int = 0) -> int:
    if column is None:
        return default
    text = _clean(row.get(column))
    if not text:
        return default
    from .pricing import parse_money

    return parse_money(text)


def _split_list(text: str) -> list[str]:
    """Split a semicolon- or pipe-separated list field."""
    if not text:
        return []
    parts = text.replace("|", ";").split(";")
    return [part.strip() for part in parts if part.strip()]


def _parse_attributes(text: str) -> dict:
    """Parse "key=value; key=value" into a dict; bare words are kept
    under a "note" key only when they cannot be split."""
    result: dict[str, str] = {}
    for part in _split_list(text):
        if "=" in part:
            key, value = part.split("=", 1)
            result[key.strip()] = value.strip()
        elif ":" in part:
            key, value = part.split(":", 1)
            result[key.strip()] = value.strip()
        else:
            result[part] = ""
    return result


def import_listings_csv(
    path: str | Path, today: str
) -> tuple[list[MasterListing], list[str]]:
    """Read master listings from a CSV file.

    Returns (listings, errors). Rows with invalid data are skipped
    and reported in ``errors`` instead of aborting the whole import.
    """
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        mapping = _normalise_headers(reader.fieldnames)
        if "sku" not in mapping or "title" not in mapping:
            raise ValueError("CSV must have at least 'sku' and 'title' columns")
        listings: list[MasterListing] = []
        errors: list[str] = []
        for line_no, row in enumerate(reader, start=2):
            try:
                sku = _clean(row.get(mapping["sku"]))
                if not sku:
                    raise ValueError("empty SKU")
                condition = _clean(row.get(mapping.get("condition", ""))) or "good"
                quantity_text = _clean(row.get(mapping.get("quantity", "")))
                listing = MasterListing(
                    sku=sku,
                    title=_clean(row.get(mapping["title"])),
                    description=_clean(row.get(mapping.get("description", ""))),
                    price_cents=_money_field(row, mapping.get("price")),
                    cost_cents=_money_field(row, mapping.get("cost")),
                    condition=normalise_condition(condition),
                    category=_clean(row.get(mapping.get("category", ""))),
                    brand=_clean(row.get(mapping.get("brand", ""))),
                    attributes=_parse_attributes(
                        _clean(row.get(mapping.get("attributes", "")))
                    ),
                    photos=_split_list(_clean(row.get(mapping.get("photos", "")))),
                    quantity=int(quantity_text) if quantity_text else 1,
                    keywords=_split_list(_clean(row.get(mapping.get("keywords", "")))),
                    notes=_clean(row.get(mapping.get("notes", ""))),
                    date_added=_clean(row.get(mapping.get("date_added", ""))) or today,
                    updated=_clean(row.get(mapping.get("updated", ""))) or today,
                )
                listings.append(listing)
            except (ValueError, TypeError) as exc:
                errors.append(f"line {line_no}: {exc} — row skipped")
        return listings, errors


def export_listings_csv(listings: list[MasterListing], path: str | Path) -> int:
    """Write the master listings to CSV. Returns the row count."""
    fieldnames = [
        "sku", "title", "description", "price", "cost", "condition",
        "category", "brand", "attributes", "photos", "quantity",
        "keywords", "notes", "date_added", "updated",
    ]
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for listing in listings:
            writer.writerow({
                "sku": listing.sku,
                "title": listing.title,
                "description": listing.description,
                "price": format_money_plain(listing.price_cents),
                "cost": format_money_plain(listing.cost_cents),
                "condition": listing.condition,
                "category": listing.category,
                "brand": listing.brand,
                "attributes": "; ".join(
                    f"{k}={v}" for k, v in listing.attributes.items()
                ),
                "photos": "; ".join(listing.photos),
                "quantity": listing.quantity,
                "keywords": "; ".join(listing.keywords),
                "notes": listing.notes,
                "date_added": listing.date_added,
                "updated": listing.updated,
            })
    return len(listings)
