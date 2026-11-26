"""Listing quality score 0-100 (grade A-F) per channel.

The score is computed from the master listing plus the channel's
own rules, so the same item can score well on Etsy and badly on
eBay. Every lost point comes with a concrete fix, ordered by impact
(biggest point loss first), so the seller knows what to fix first.
"""

from __future__ import annotations

from .channels import CHANNELS, find_prohibited_words, get_channel
from .models import MasterListing
from .pricing import net_profit_cents
from .titles import title_score


def grade_for(score: int) -> str:
    """Letter grade for a 0-100 score."""
    if score >= 90:
        return "A"
    if score >= 75:
        return "B"
    if score >= 60:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def score_listing(listing: MasterListing, channel_slug: str) -> dict:
    """Score one listing for one channel.

    Returns ``{"score", "grade", "fixes"}`` where each fix is a dict
    with ``impact`` (points lost) and ``fix`` (what to do). Points:

    - title fit + quality: 25
    - keyword coverage: 10
    - description length: 20
    - photos: 20 (0 = fail, 1-3 weak, 4-7 good, 8+ best)
    - price present and profitable after fees: 10
    - required fields present: 10
    - prohibited words: 5
    """
    profile = get_channel(channel_slug)
    fixes: list[dict] = []
    score = 100

    def lose(points: int, fix: str) -> None:
        nonlocal score
        score -= points
        fixes.append({"impact": points, "fix": fix})

    # Title (25 points, from the title scorer scaled to 25).
    title_result = title_score(listing.title, channel_slug, listing.keywords)
    title_points = round(title_result["score"] * 25 / 100)
    if title_points < 25:
        lose(25 - title_points, "Improve the title: " + "; ".join(title_result["notes"])
             if title_result["notes"] else "Improve the title.")

    # Keyword coverage (10): at least 3 keywords, ideally 5+.
    if len(listing.keywords) < 3:
        lose(10, f"Add keywords — only {len(listing.keywords)} set, aim for 5+.")
    elif len(listing.keywords) < 5:
        lose(4, "Add more keywords — aim for 5+.")

    # Description length (20).
    desc_len = len(listing.description.strip())
    if desc_len == 0:
        lose(20, "Write a description — empty descriptions do not sell.")
    elif desc_len < 50:
        lose(12, "Description is very short — add condition, details and shipping.")
    elif desc_len < 150:
        lose(5, "Description is short — add measurements and care details.")

    # Photos (20).
    photo_count = len(listing.photos)
    if photo_count == 0:
        lose(20, "Add photos — listings with no photos barely sell.")
    elif photo_count <= 3:
        lose(10, f"Only {photo_count} photo(s) — add more, aim for 8.")
    elif photo_count <= 7:
        lose(4, f"{photo_count} photos — good, but 8+ sells best.")

    # Price present and profitable after this channel's fees (10).
    if listing.price_cents <= 0:
        lose(10, "Set a price — the listing has no price.")
    else:
        profit = net_profit_cents(channel_slug, listing.price_cents, listing.cost_cents)
        if profit < 0:
            lose(10, "Price is below cost after this channel's fees — raise it.")
        elif profit == 0:
            lose(5, "Price only breaks even after fees — raise it a little.")

    # Required fields present (10, split across missing fields).
    missing = []
    for field_name in profile["required_fields"]:
        value = getattr(listing, field_name, "")
        if field_name == "price":
            if listing.price_cents <= 0:
                missing.append("price")
        elif field_name == "description":
            if not listing.description.strip():
                missing.append("description")
        elif not str(value).strip():
            missing.append(field_name)
    if missing:
        per_field = max(1, 10 // len(profile["required_fields"]))
        lose(min(10, per_field * len(missing)),
             f"Missing required field(s) for {profile['name']}: {', '.join(missing)}.")

    # Attributes filled (bonus check folded into required-field points):
    # listings with no attributes lose nothing here, but the fix list
    # nudges the seller when attributes are empty and the channel
    # expects measurements.
    if not listing.attributes:
        fixes.append({"impact": 0, "fix": "Add attributes (size, material, measurements) — buyers filter on them."})

    # Prohibited words (5).
    bad_words = find_prohibited_words(
        f"{listing.title} {listing.description}"
    )
    if bad_words:
        lose(5, f"Remove flagged word(s): {', '.join(bad_words)}.")

    score = max(0, min(100, score))
    fixes.sort(key=lambda fix: fix["impact"], reverse=True)
    return {"score": score, "grade": grade_for(score), "fixes": fixes}


def score_all_channels(listing: MasterListing) -> dict[str, dict]:
    """Quality score per channel, keyed by channel slug."""
    return {slug: score_listing(listing, slug) for slug in CHANNELS}
