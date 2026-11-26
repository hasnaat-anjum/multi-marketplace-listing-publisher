"""Atomic JSON store for the listing data.

The store lives at ``data/listings.json`` (or a custom path). Every
save writes to a temporary file in the same directory and then swaps
it into place with ``os.replace``, so a crash mid-write can never
leave a half-written file. The previous good file is kept as
``.bak``; if the main file is corrupt on load, the backup is
restored automatically.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from .models import MasterListing

STORE_VERSION = 1


class StoreError(Exception):
    """Raised when the store cannot be read or written."""


class Store:
    """Holds the master listings, keyed by SKU."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.listings: dict[str, MasterListing] = {}
        self._load()

    # -- loading ---------------------------------------------------------
    def _load(self) -> None:
        if not self.path.exists():
            return  # fresh store; nothing to load yet
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._restore_backup()
            return
        try:
            self._load_data(data)
        except (KeyError, TypeError, ValueError) as exc:
            raise StoreError(f"store file is invalid: {exc}") from exc

    def _restore_backup(self) -> None:
        """Try the .bak file; if it is also unusable, start empty."""
        backup = self.path.with_suffix(self.path.suffix + ".bak")
        if not backup.exists():
            return
        try:
            data = json.loads(backup.read_text(encoding="utf-8"))
            self._load_data(data)
            # Promote the good backup back to the main file.
            shutil.copyfile(backup, self.path)
        except (json.JSONDecodeError, UnicodeDecodeError, KeyError, TypeError, ValueError):
            return

    def _load_data(self, data: dict) -> None:
        self.listings = {}
        for raw in data.get("listings", []):
            listing = MasterListing.from_dict(raw)
            self.listings[listing.sku] = listing

    # -- saving ----------------------------------------------------------
    def save(self) -> None:
        """Atomically write the store, keeping the previous good copy
        as a .bak file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": STORE_VERSION,
            "listings": [item.to_dict() for item in self.listings.values()],
        }
        text = json.dumps(payload, indent=2, sort_keys=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent), prefix=self.path.name + ".", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())
            if self.path.exists():
                backup = self.path.with_suffix(self.path.suffix + ".bak")
                shutil.copyfile(self.path, backup)
            os.replace(tmp_name, self.path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    # -- listing access ---------------------------------------------------
    def get(self, sku: str) -> MasterListing | None:
        return self.listings.get(sku)

    def add(self, listing: MasterListing) -> None:
        if listing.sku in self.listings:
            raise StoreError(f"a listing with SKU {listing.sku!r} already exists")
        self.listings[listing.sku] = listing
        self.save()

    def update(self, listing: MasterListing) -> None:
        if listing.sku not in self.listings:
            raise StoreError(f"no listing with SKU {listing.sku!r}")
        self.listings[listing.sku] = listing
        self.save()

    def remove(self, sku: str) -> MasterListing:
        listing = self.listings.pop(sku, None)
        if listing is None:
            raise StoreError(f"no listing with SKU {sku!r}")
        self.save()
        return listing

    def all_listings(self) -> list[MasterListing]:
        return sorted(self.listings.values(), key=lambda item: item.sku)
