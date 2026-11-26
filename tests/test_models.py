"""Tests for models.py — master listings and channel statuses."""

import unittest

from listing_publisher.models import (
    CONDITIONS,
    ChannelStatus,
    MasterListing,
    normalise_condition,
)


def _listing(**overrides):
    data = {
        "sku": "TEST-001",
        "title": "Vintage Denim Jacket",
        "description": "A great jacket.",
        "price_cents": 4500,
        "cost_cents": 1800,
        "condition": "like-new",
        "category": "Clothing",
        "brand": "Levi's",
        "attributes": {"Size": "Medium"},
        "photos": ["a.jpg", "b.jpg"],
        "quantity": 1,
        "keywords": ["vintage", "denim"],
    }
    data.update(overrides)
    return MasterListing(**data)


class TestNormaliseCondition(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(normalise_condition("new"), "new")

    def test_case_and_spaces(self):
        self.assertEqual(normalise_condition("Like New"), "like-new")

    def test_underscores(self):
        self.assertEqual(normalise_condition("for_parts"), "for-parts")

    def test_unknown_rejected(self):
        with self.assertRaises(ValueError):
            normalise_condition("mint")

    def test_all_known_conditions(self):
        for condition in CONDITIONS:
            self.assertEqual(normalise_condition(condition), condition)


class TestMasterListing(unittest.TestCase):
    def test_defaults(self):
        item = MasterListing(sku="A-1", title="Thing")
        self.assertEqual(item.price_cents, 0)
        self.assertEqual(item.condition, "good")
        self.assertEqual(item.quantity, 1)
        self.assertEqual(item.photos, [])

    def test_empty_sku_rejected(self):
        with self.assertRaises(ValueError):
            MasterListing(sku="  ", title="Thing")

    def test_empty_title_rejected(self):
        with self.assertRaises(ValueError):
            MasterListing(sku="A-1", title="  ")

    def test_negative_price_rejected(self):
        with self.assertRaises(ValueError):
            _listing(price_cents=-1)

    def test_negative_cost_rejected(self):
        with self.assertRaises(ValueError):
            _listing(cost_cents=-5)

    def test_zero_quantity_rejected(self):
        with self.assertRaises(ValueError):
            _listing(quantity=0)

    def test_bad_date_rejected(self):
        with self.assertRaises(ValueError):
            _listing(date_added="2026-13-01")

    def test_channel_status_defaults_to_draft(self):
        self.assertEqual(_listing().channel_status("ebay"), "draft")

    def test_set_channel_status(self):
        item = _listing()
        item.set_channel_status("ebay", "listed", "2026-11-26")
        self.assertEqual(item.channel_status("ebay"), "listed")
        self.assertEqual(item.updated, "2026-11-26")
        self.assertEqual(item.listed_channels(), ["ebay"])

    def test_sold_channel(self):
        item = _listing()
        item.set_channel_status("ebay", "listed", "2026-11-26")
        item.set_channel_status("ebay", "sold", "2026-11-27", 4500)
        self.assertEqual(item.sold_channel(), "ebay")
        self.assertEqual(item.channels["ebay"].sale_price_cents, 4500)

    def test_round_trip(self):
        item = _listing()
        item.set_channel_status("depop", "listed", "2026-11-20")
        restored = MasterListing.from_dict(item.to_dict())
        self.assertEqual(restored.sku, item.sku)
        self.assertEqual(restored.title, item.title)
        self.assertEqual(restored.attributes, {"Size": "Medium"})
        self.assertEqual(restored.photos, ["a.jpg", "b.jpg"])
        self.assertEqual(restored.channel_status("depop"), "listed")

    def test_display(self):
        self.assertIn("TEST-001", _listing().display())


class TestChannelStatus(unittest.TestCase):
    def test_bad_status_rejected(self):
        with self.assertRaises(ValueError):
            ChannelStatus(channel="ebay", status="shipped")

    def test_negative_sale_price_rejected(self):
        with self.assertRaises(ValueError):
            ChannelStatus(channel="ebay", status="sold", sale_price_cents=-1)

    def test_round_trip(self):
        entry = ChannelStatus(channel="etsy", status="sold", date="2026-11-25", sale_price_cents=2800)
        self.assertEqual(ChannelStatus.from_dict(entry.to_dict()), entry)


if __name__ == "__main__":
    unittest.main()
