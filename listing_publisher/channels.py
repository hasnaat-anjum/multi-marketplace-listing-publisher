"""Marketplace channel profiles and fee tables.

One profile per supported marketplace. Each profile carries the
title character limit, the description guidance, the fee structure
the tool uses, the fields that marketplace requires, the words that
must not appear in a listing, and the default shipping note.

FEE NOTE — read this before quoting a rate: the fee tables below are
the published rates the tool uses at the time of writing. Marketplaces
change their fees; always check the marketplace's own fee page before
you price a real listing. The ``channels`` command prints the rates
in use, and every fee-adjusted price the tool prints names the rate
it was computed with.
"""

from __future__ import annotations

# Words that get listings flagged or removed, or that mislead buyers.
# "authentic" and "guaranteed" are only a problem as unprovable claims;
# the checker flags them so the seller can add proof or drop the word.
PROHIBITED_WORDS = (
    "guaranteed",
    "authentic",
    "100% genuine",
    "free shipping",  # only when shipping is not actually free
    "not responsible",
    "no returns",
    "as is no returns",
    "replica",
    "fake",
    "counterfeit",
)

CHANNELS: dict[str, dict] = {
    "ebay": {
        "slug": "ebay",
        "name": "eBay",
        "title_limit": 80,
        "title_guidance": (
            "Keyword-first, 80 characters max. Put brand, model, size and "
            "key features first; no ALL CAPS, no filler."
        ),
        "description_guidance": (
            "Structured: item specifics block, condition, measurements, "
            "shipping and returns."
        ),
        "fee_percent": 13.25,
        "fee_fixed_cents": 30,
        "fee_note": (
            "13.25% final-value fee + $0.30 per order "
            "(most categories; some categories differ)."
        ),
        "required_fields": ("title", "price", "condition", "category"),
        "shipping_note": (
            "Ships within 1 business day via tracked USPS. "
            "Returns accepted within 30 days."
        ),
        "tone": "structured",
    },
    "etsy": {
        "slug": "etsy",
        "name": "Etsy",
        "title_limit": 140,
        "title_guidance": (
            "140 characters max. Front-load the search terms buyers type; "
            "long, descriptive, gift-friendly titles work best."
        ),
        "description_guidance": (
            "Story-style: what it is, how it was made, materials, care "
            "instructions, and who it is for."
        ),
        "fee_percent": 9.5,
        "fee_fixed_cents": 45,
        "fee_note": (
            "6.5% transaction fee + 3% + $0.25 payment processing + "
            "$0.20 listing fee (combined here as 9.5% + $0.45)."
        ),
        "required_fields": ("title", "price", "description", "category"),
        "shipping_note": (
            "Made to order / ships in 1-3 business days. "
            "Carefully packed; message me with any questions."
        ),
        "tone": "story",
    },
    "facebook": {
        "slug": "facebook",
        "name": "Facebook Marketplace",
        "title_limit": 140,
        "title_guidance": (
            "140 characters max. Plain, local-buyer language: what it is, "
            "brand, size, condition. No keyword stuffing."
        ),
        "description_guidance": (
            "Casual and local-pickup friendly: condition first, then "
            "details, pickup location and payment."
        ),
        "fee_percent": 10.0,
        "fee_fixed_cents": 0,
        "fee_note": (
            "10% selling fee on shipped orders (minimum $0.40); "
            "0% on local pickup."
        ),
        "required_fields": ("title", "price", "condition"),
        "shipping_note": (
            "Local pickup preferred; shipping available on request. "
            "Cash or secure payment on pickup."
        ),
        "tone": "casual",
    },
    "depop": {
        "slug": "depop",
        "name": "Depop",
        "title_limit": 140,
        "title_guidance": (
            "140 characters max. Short, punchy, trend-aware; lead with the "
            "style keywords Depop buyers search for."
        ),
        "description_guidance": (
            "Short and punchy: vibe first, then measurements, condition "
            "and bundle offers."
        ),
        "fee_percent": 13.3,
        "fee_fixed_cents": 45,
        "fee_note": (
            "10% Depop fee + ~3.3% + $0.45 payment processing "
            "(combined here as 13.3% + $0.45)."
        ),
        "required_fields": ("title", "price", "condition"),
        "shipping_note": (
            "Ships in 1-2 business days. Bundle two or more items for a "
            "discount — message me first."
        ),
        "tone": "punchy",
    },
    "mercari": {
        "slug": "mercari",
        "name": "Mercari",
        "title_limit": 80,
        "title_guidance": (
            "80 characters max. Clear and searchable: brand, item, size, "
            "condition. Mercari buyers search plainly."
        ),
        "description_guidance": (
            "Clean and factual: condition, measurements, what's included, "
            "smoke-free home, fast shipping."
        ),
        "fee_percent": 0.0,
        "fee_fixed_cents": 0,
        "fee_note": (
            "No seller fee — the buyer pays Mercari's service fee. "
            "Seller keeps the full list price minus shipping costs."
        ),
        "required_fields": ("title", "price", "condition", "description"),
        "shipping_note": (
            "Ships within 1 business day with tracking. "
            "Smoke-free home."
        ),
        "tone": "clean",
    },
    "poshmark": {
        "slug": "poshmark",
        "name": "Poshmark",
        "title_limit": 80,
        "title_guidance": (
            "80 characters max. Closet-style: brand + item + size + "
            "condition, with style keywords buyers follow."
        ),
        "description_guidance": (
            "Closet-style: friendly opener, measurements, condition, "
            "bundle discount and offer prompt."
        ),
        "fee_percent": 20.0,
        "fee_fixed_cents": 0,
        "fee_note": (
            "20% commission on sales of $15 and over; flat $2.95 fee on "
            "sales under $15."
        ),
        "required_fields": ("title", "price", "condition", "brand"),
        "shipping_note": (
            "Ships in 1-2 business days via USPS Priority (buyer pays "
            "shipping on Poshmark). Bundle for 10% off."
        ),
        "tone": "closet",
    },
    "vinted": {
        "slug": "vinted",
        "name": "Vinted",
        "title_limit": 100,
        "title_guidance": (
            "100 characters max. Short and honest; condition first, "
            "then brand and size."
        ),
        "description_guidance": (
            "Short, condition-first: what it is, condition, measurements, "
            "and a note that the buyer pays the protection fee."
        ),
        "fee_percent": 0.0,
        "fee_fixed_cents": 0,
        "fee_note": (
            "No seller fee — the buyer pays Vinted's buyer-protection "
            "fee. Seller keeps the full list price."
        ),
        "required_fields": ("title", "price", "condition"),
        "shipping_note": (
            "Ships within 2 business days. Buyer pays the buyer-"
            "protection fee; no extra cost to the seller."
        ),
        "tone": "condition-first",
    },
}

# Stable display order for channels everywhere in the tool.
CHANNEL_ORDER = ("ebay", "etsy", "facebook", "depop", "mercari", "poshmark", "vinted")


def get_channel(slug: str) -> dict:
    """Return the profile for a channel slug, or raise ValueError."""
    key = str(slug).strip().lower()
    if key not in CHANNELS:
        raise ValueError(
            f"unknown channel {slug!r} — choose one of: "
            f"{', '.join(CHANNEL_ORDER)}"
        )
    return CHANNELS[key]


def find_prohibited_words(text: str, shipping_is_free: bool = False) -> list[str]:
    """Words in ``text`` that marketplaces flag, lower-cased matches.

    "free shipping" is only flagged when the listing does not
    actually offer free shipping.
    """
    found: list[str] = []
    lowered = f" {text.lower()} "
    for word in PROHIBITED_WORDS:
        if word == "free shipping" and shipping_is_free:
            continue
        if word in lowered:
            found.append(word)
    return found
