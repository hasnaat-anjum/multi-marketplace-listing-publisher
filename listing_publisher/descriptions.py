"""Per-channel description builder.

Each marketplace has its own tone: eBay structured, Etsy story-style,
Facebook Marketplace casual, Depop punchy, Mercari clean, Poshmark
closet-style, Vinted condition-first. Every description includes the
condition, the attributes/measurements, and shipping and returns
lines — the parts buyers actually read before messaging.
"""

from __future__ import annotations

from .channels import get_channel
from .models import MasterListing

CONDITION_LABELS = {
    "new": "Brand new, never used",
    "like-new": "Like new — barely used, no visible wear",
    "good": "Good used condition — normal signs of wear",
    "fair": "Fair condition — visible wear, fully working",
    "for-parts": "For parts / repair only — sold as seen",
}


def _attributes_block(listing: MasterListing) -> str:
    """Key: value lines for the item's attributes (measurements etc.)."""
    if not listing.attributes:
        return ""
    lines = ["Details:"]
    for key, value in listing.attributes.items():
        lines.append(f"- {key}: {value}")
    return "\n".join(lines)


def _condition_line(listing: MasterListing) -> str:
    return f"Condition: {CONDITION_LABELS.get(listing.condition, listing.condition)}"


def _shipping_line(listing: MasterListing, channel_slug: str) -> str:
    return get_channel(channel_slug)["shipping_note"]


def _keywords_line(listing: MasterListing) -> str:
    if not listing.keywords:
        return ""
    return "Tags: " + ", ".join(listing.keywords)


def build_description(listing: MasterListing, channel_slug: str) -> str:
    """Build the ready-to-paste description for one channel."""
    profile = get_channel(channel_slug)
    tone = profile["tone"]
    base = listing.description.strip()
    attrs = _attributes_block(listing)
    condition = _condition_line(listing)
    shipping = _shipping_line(listing, channel_slug)
    keywords = _keywords_line(listing)
    brand_line = f"Brand: {listing.brand}" if listing.brand else ""
    category_line = (
        f"Category: {listing.category}" if listing.category else ""
    )

    parts: list[str] = []
    if tone == "structured":  # eBay
        parts.append(listing.title)
        parts.append("")
        parts.append(base or "See item specifics below.")
        parts.append("")
        parts.append("ITEM SPECIFICS")
        specifics = [condition]
        if brand_line:
            specifics.append(brand_line)
        if category_line:
            specifics.append(category_line)
        specifics.append(f"Quantity available: {listing.quantity}")
        parts.append("\n".join(specifics))
        if attrs:
            parts.append("")
            parts.append(attrs)
        parts.append("")
        parts.append("SHIPPING & RETURNS")
        parts.append(shipping)
    elif tone == "story":  # Etsy
        parts.append(f"{listing.title} — handmade with care.")
        parts.append("")
        parts.append(base or "A unique piece, made to be used and loved.")
        if attrs:
            parts.append("")
            parts.append(attrs)
        parts.append("")
        parts.append(condition + ".")
        if brand_line:
            parts.append(brand_line + ".")
        parts.append("")
        parts.append("CARE & SHIPPING")
        parts.append(
            "Please handle with care and follow any care notes above. "
            + shipping
        )
        if keywords:
            parts.append("")
            parts.append(keywords)
    elif tone == "casual":  # Facebook Marketplace
        parts.append(base or listing.title)
        parts.append("")
        parts.append(condition + ".")
        if attrs:
            parts.append("")
            parts.append(attrs)
        parts.append("")
        parts.append("Pickup & payment")
        parts.append(shipping)
        parts.append("First come, first served — message me if interested!")
    elif tone == "punchy":  # Depop
        parts.append(base or listing.title)
        parts.append("")
        parts.append(condition + ".")
        if attrs:
            parts.append("")
            parts.append(attrs)
        parts.append("")
        parts.append(shipping)
        parts.append("Bundle & save — check my other listings!")
        if keywords:
            parts.append("")
            parts.append(keywords)
    elif tone == "clean":  # Mercari
        parts.append(base or listing.title)
        parts.append("")
        parts.append(condition + ".")
        if attrs:
            parts.append("")
            parts.append(attrs)
        parts.append("")
        parts.append("What's included: the item pictured, packed with care.")
        parts.append(shipping)
    elif tone == "closet":  # Poshmark
        parts.append(f"Hi! Thanks for stopping by my closet — {listing.title}.")
        parts.append("")
        parts.append(base or "A great find from my closet.")
        parts.append("")
        parts.append(condition + ".")
        if attrs:
            parts.append("")
            parts.append("MEASUREMENTS")
            parts.append(attrs)
        parts.append("")
        parts.append(
            "Bundle 2+ items for 10% off — send me an offer, "
            "I love to negotiate!"
        )
        parts.append(shipping)
    else:  # condition-first — Vinted
        parts.append(condition + ".")
        parts.append("")
        parts.append(base or listing.title)
        if attrs:
            parts.append("")
            parts.append(attrs)
        parts.append("")
        parts.append(shipping)
        parts.append("Feel free to ask any questions before buying.")

    text = "\n".join(parts)
    # Collapse accidental triple blank lines from empty sections.
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    return text.strip()
