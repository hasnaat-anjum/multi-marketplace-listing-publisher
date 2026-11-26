"""Master listing model: one product written once, published everywhere.

A master listing is the single source of truth. Channel listings are
derived from it (titles, descriptions, prices) and are never stored
as separate products — that is the whole point of the tool.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .models_helpers import validate_iso_date

CONDITIONS = ("new", "like-new", "good", "fair", "for-parts")

# Per-channel listing status. "draft" = written, not published yet.
CHANNEL_STATUSES = ("draft", "listed", "sold")


def normalise_condition(value: str) -> str:
    """Normalise a condition string ("Like New", "like_new") to a
    canonical value, or raise ValueError."""
    cleaned = str(value).strip().lower().replace(" ", "-").replace("_", "-")
    if cleaned in CONDITIONS:
        return cleaned
    raise ValueError(
        f"condition must be one of {', '.join(CONDITIONS)}, got {value!r}"
    )


@dataclass
class ChannelStatus:
    """Where one master listing stands on one marketplace."""

    channel: str
    status: str = "draft"  # draft | listed | sold
    date: str = ""  # YYYY-MM-DD of the last status change
    sale_price_cents: int | None = None  # filled in when sold

    def __post_init__(self) -> None:
        if self.status not in CHANNEL_STATUSES:
            raise ValueError(
                f"channel status must be one of {', '.join(CHANNEL_STATUSES)}, "
                f"got {self.status!r}"
            )
        if self.date:
            validate_iso_date(self.date, "status date")
        if self.sale_price_cents is not None and self.sale_price_cents < 0:
            raise ValueError("sale price must not be negative")

    def to_dict(self) -> dict:
        return {
            "channel": self.channel,
            "status": self.status,
            "date": self.date,
            "sale_price_cents": self.sale_price_cents,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ChannelStatus":
        return cls(
            channel=data["channel"],
            status=data.get("status", "draft"),
            date=data.get("date", ""),
            sale_price_cents=data.get("sale_price_cents"),
        )


@dataclass
class MasterListing:
    """One product, written once, published on many marketplaces."""

    sku: str
    title: str
    description: str = ""
    price_cents: int = 0  # master list price
    cost_cents: int = 0  # what the item cost you
    condition: str = "good"
    category: str = ""
    brand: str = ""
    attributes: dict = field(default_factory=dict)  # key -> value
    photos: list = field(default_factory=list)  # filenames
    quantity: int = 1
    keywords: list = field(default_factory=list)  # search tags
    notes: str = ""
    date_added: str = ""
    updated: str = ""  # last edit date, YYYY-MM-DD
    channels: dict = field(default_factory=dict)  # slug -> ChannelStatus

    def __post_init__(self) -> None:
        self.sku = self.sku.strip()
        if not self.sku:
            raise ValueError("SKU must not be empty")
        if not self.title.strip():
            raise ValueError("title must not be empty")
        if self.price_cents < 0:
            raise ValueError("price must not be negative")
        if self.cost_cents < 0:
            raise ValueError("cost must not be negative")
        self.condition = normalise_condition(self.condition)
        if self.quantity < 1:
            raise ValueError("quantity must be at least 1")
        if self.date_added:
            validate_iso_date(self.date_added, "date added")
        if self.updated:
            validate_iso_date(self.updated, "updated date")
        # Normalise channel statuses given as plain dicts (from JSON).
        normalised: dict[str, ChannelStatus] = {}
        for slug, entry in self.channels.items():
            normalised[slug] = (
                entry if isinstance(entry, ChannelStatus)
                else ChannelStatus.from_dict(entry)
            )
        self.channels = normalised
        # Normalise photos/keywords given as a single string.
        if isinstance(self.photos, str):
            self.photos = [p for p in self.photos.split(";") if p.strip()]
        if isinstance(self.keywords, str):
            self.keywords = [k for k in self.keywords.split(";") if k.strip()]

    # -- channel status helpers -----------------------------------------
    def channel_status(self, slug: str) -> str:
        """Current status on a channel ("draft" when never touched)."""
        entry = self.channels.get(slug)
        return entry.status if entry else "draft"

    def set_channel_status(
        self, slug: str, status: str, today: str,
        sale_price_cents: int | None = None,
    ) -> None:
        """Set the status on one channel and stamp the date."""
        entry = self.channels.get(slug) or ChannelStatus(channel=slug)
        entry.status = status
        entry.date = today
        entry.sale_price_cents = sale_price_cents
        self.channels[slug] = entry
        self.updated = today

    def listed_channels(self) -> list[str]:
        """Channels where this listing is currently live."""
        return sorted(
            slug for slug, entry in self.channels.items()
            if entry.status == "listed"
        )

    def sold_channel(self) -> str | None:
        """The channel this item sold on, if any."""
        for slug, entry in self.channels.items():
            if entry.status == "sold":
                return slug
        return None

    def touch(self, today: str | None = None) -> None:
        """Stamp the listing as updated today."""
        self.updated = today or date.today().isoformat()

    # -- serialisation ----------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "sku": self.sku,
            "title": self.title,
            "description": self.description,
            "price_cents": self.price_cents,
            "cost_cents": self.cost_cents,
            "condition": self.condition,
            "category": self.category,
            "brand": self.brand,
            "attributes": self.attributes,
            "photos": list(self.photos),
            "quantity": self.quantity,
            "keywords": list(self.keywords),
            "notes": self.notes,
            "date_added": self.date_added,
            "updated": self.updated,
            "channels": {
                slug: entry.to_dict() for slug, entry in self.channels.items()
            },
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MasterListing":
        return cls(
            sku=data["sku"],
            title=data["title"],
            description=data.get("description", ""),
            price_cents=int(data.get("price_cents", 0)),
            cost_cents=int(data.get("cost_cents", 0)),
            condition=data.get("condition", "good"),
            category=data.get("category", ""),
            brand=data.get("brand", ""),
            attributes=dict(data.get("attributes", {})),
            photos=list(data.get("photos", [])),
            quantity=int(data.get("quantity", 1)),
            keywords=list(data.get("keywords", [])),
            notes=data.get("notes", ""),
            date_added=data.get("date_added", ""),
            updated=data.get("updated", ""),
            channels=data.get("channels", {}),
        )

    def display(self) -> str:
        """One-line summary for terminal listings."""
        listed = ",".join(self.listed_channels()) or "—"
        return (
            f"{self.sku:20} {self.title[:36]:36} "
            f"${self.price_cents // 100}.{self.price_cents % 100:02d}  "
            f"{self.condition:8} listed: {listed}"
        )
