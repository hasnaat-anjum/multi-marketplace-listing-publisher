"""Tests for store.py — atomic JSON store with .bak recovery."""

import json
import tempfile
import unittest
from pathlib import Path

from listing_publisher.models import MasterListing
from listing_publisher.store import Store, StoreError


def _listing(sku="TEST-001"):
    return MasterListing(
        sku=sku, title="Vintage Denim Jacket", price_cents=4500,
        cost_cents=1800, condition="like-new",
    )


class StoreTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "listings.json"

    def tearDown(self):
        self.tmp.cleanup()


class TestStoreBasics(StoreTestCase):
    def test_empty_store(self):
        store = Store(self.path)
        self.assertEqual(store.all_listings(), [])

    def test_add_and_get(self):
        store = Store(self.path)
        store.add(_listing())
        self.assertEqual(Store(self.path).get("TEST-001").title, "Vintage Denim Jacket")

    def test_duplicate_sku_rejected(self):
        store = Store(self.path)
        store.add(_listing())
        with self.assertRaises(StoreError):
            store.add(_listing())

    def test_update_missing_rejected(self):
        with self.assertRaises(StoreError):
            Store(self.path).update(_listing())

    def test_remove(self):
        store = Store(self.path)
        store.add(_listing())
        removed = store.remove("TEST-001")
        self.assertEqual(removed.sku, "TEST-001")
        self.assertEqual(store.all_listings(), [])

    def test_remove_missing_rejected(self):
        with self.assertRaises(StoreError):
            Store(self.path).remove("NOPE")

    def test_all_listings_sorted_by_sku(self):
        store = Store(self.path)
        store.add(_listing("B-002"))
        store.add(_listing("A-001"))
        self.assertEqual(
            [i.sku for i in store.all_listings()], ["A-001", "B-002"]
        )

    def test_backup_created_on_second_save(self):
        store = Store(self.path)
        store.add(_listing())
        store.add(_listing("B-002"))
        self.assertTrue(Path(str(self.path) + ".bak").exists())

    def test_corrupt_file_restored_from_backup(self):
        store = Store(self.path)
        store.add(_listing())
        store.add(_listing("B-002"))
        store.add(_listing("C-003"))
        self.path.write_text("{not valid json", encoding="utf-8")
        restored = Store(self.path)
        # The .bak holds the state before the last save (2 listings).
        self.assertEqual(len(restored.all_listings()), 2)
        self.assertIsNotNone(restored.get("A-001") or restored.get("TEST-001"))

    def test_corrupt_file_without_backup_starts_empty(self):
        self.path.write_text("{not valid json", encoding="utf-8")
        self.assertEqual(Store(self.path).all_listings(), [])

    def test_invalid_data_raises(self):
        self.path.write_text(json.dumps({"listings": [{"sku": "X"}]}), encoding="utf-8")
        with self.assertRaises(StoreError):
            Store(self.path)


if __name__ == "__main__":
    unittest.main()
