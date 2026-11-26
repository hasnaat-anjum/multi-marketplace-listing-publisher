"""Tests for descriptions.py — per-channel description templates."""

import unittest

from listing_publisher.descriptions import build_description
from listing_publisher.models import MasterListing


def _listing(**overrides):
    data = {
        "sku": "TEST-001",
        "title": "Vintage Denim Jacket",
        "description": "A classic trucker jacket in medium blue wash.",
        "price_cents": 4500,
        "cost_cents": 1800,
        "condition": "like-new",
        "category": "Clothing",
        "brand": "Levi's",
        "attributes": {"Size": "Medium", "Material": "Cotton denim"},
        "photos": ["a.jpg"],
        "keywords": ["vintage denim"],
    }
    data.update(overrides)
    return MasterListing(**data)


class TestDescriptions(unittest.TestCase):
    def test_all_seven_channels_produce_text(self):
        listing = _listing()
        for slug in ("ebay", "etsy", "facebook", "depop", "mercari", "poshmark", "vinted"):
            text = build_description(listing, slug)
            self.assertTrue(len(text) > 50, slug)
            self.assertIn("Medium", text, slug)

    def test_ebay_has_item_specifics_and_returns(self):
        text = build_description(_listing(), "ebay")
        self.assertIn("ITEM SPECIFICS", text)
        self.assertIn("SHIPPING & RETURNS", text)
        self.assertIn("Like new", text)

    def test_etsy_is_story_style(self):
        text = build_description(_listing(), "etsy")
        self.assertIn("handmade with care", text)
        self.assertIn("CARE & SHIPPING", text)

    def test_facebook_is_casual(self):
        text = build_description(_listing(), "facebook")
        self.assertIn("First come, first served", text)

    def test_depop_is_punchy(self):
        text = build_description(_listing(), "depop")
        self.assertIn("Bundle & save", text)

    def test_poshmark_is_closet_style(self):
        text = build_description(_listing(), "poshmark")
        self.assertIn("my closet", text)
        self.assertIn("MEASUREMENTS", text)

    def test_vinted_leads_with_condition(self):
        text = build_description(_listing(), "vinted")
        self.assertTrue(text.startswith("Condition: Like new"))

    def test_mercari_mentions_smoke_free(self):
        text = build_description(_listing(), "mercari")
        self.assertIn("Smoke-free home", text)

    def test_condition_label_for_parts(self):
        text = build_description(_listing(condition="for-parts"), "ebay")
        self.assertIn("For parts", text)

    def test_empty_description_still_builds(self):
        text = build_description(_listing(description=""), "ebay")
        self.assertIn("Vintage Denim Jacket", text)

    def test_no_attributes_no_crash(self):
        text = build_description(_listing(attributes={}), "etsy")
        self.assertTrue(len(text) > 20)

    def test_unknown_channel_rejected(self):
        with self.assertRaises(ValueError):
            build_description(_listing(), "amazon")


if __name__ == "__main__":
    unittest.main()
