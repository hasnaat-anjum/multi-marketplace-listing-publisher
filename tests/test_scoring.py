"""Tests for scoring.py — the 0-100 quality score per channel."""

import unittest

from listing_publisher.models import MasterListing
from listing_publisher.scoring import grade_for, score_all_channels, score_listing


def _listing(**overrides):
    data = {
        "sku": "TEST-001",
        "title": "Vintage Levi's Denim Jacket Trucker Style Medium Blue Wash",
        "description": (
            "Classic vintage Levi's trucker jacket in medium blue wash. "
            "Button front, two chest pockets, adjustable waist tabs. "
            "Broken in just right — no holes, stains or odours."
        ),
        "price_cents": 4500,
        "cost_cents": 1800,
        "condition": "like-new",
        "category": "Clothing",
        "brand": "Levi's",
        "attributes": {"Size": "Medium"},
        "photos": ["a.jpg", "b.jpg", "c.jpg", "d.jpg", "e.jpg", "f.jpg", "g.jpg", "h.jpg"],
        "keywords": ["vintage denim", "levis", "trucker jacket", "90s", "medium"],
    }
    data.update(overrides)
    return MasterListing(**data)


class TestGradeFor(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(grade_for(100), "A")
        self.assertEqual(grade_for(90), "A")
        self.assertEqual(grade_for(89), "B")
        self.assertEqual(grade_for(75), "B")
        self.assertEqual(grade_for(74), "C")
        self.assertEqual(grade_for(60), "C")
        self.assertEqual(grade_for(59), "D")
        self.assertEqual(grade_for(40), "D")
        self.assertEqual(grade_for(39), "F")
        self.assertEqual(grade_for(0), "F")


class TestScoreListing(unittest.TestCase):
    def test_great_listing_scores_high(self):
        result = score_listing(_listing(), "ebay")
        self.assertGreaterEqual(result["score"], 85)
        self.assertIn(result["grade"], ("A", "B"))

    def test_no_photos_is_a_fail(self):
        result = score_listing(_listing(photos=[]), "ebay")
        self.assertLess(result["score"], 85)
        self.assertTrue(any("photos" in f["fix"] for f in result["fixes"]))

    def test_empty_description_loses_points(self):
        result = score_listing(_listing(description=""), "ebay")
        self.assertTrue(any("description" in f["fix"].lower() for f in result["fixes"]))

    def test_price_below_cost_after_fees_flagged(self):
        result = score_listing(_listing(price_cents=1000, cost_cents=1500), "poshmark")
        self.assertTrue(any("below cost" in f["fix"] for f in result["fixes"]))

    def test_missing_brand_flagged_on_poshmark(self):
        result = score_listing(_listing(brand=""), "poshmark")
        self.assertTrue(any("brand" in f["fix"] for f in result["fixes"]))

    def test_prohibited_word_flagged(self):
        result = score_listing(
            _listing(title="Guaranteed Authentic Vintage Jacket"), "ebay"
        )
        self.assertTrue(any("flagged" in f["fix"] for f in result["fixes"]))

    def test_fixes_ordered_by_impact(self):
        result = score_listing(_listing(photos=[], description=""), "ebay")
        impacts = [f["impact"] for f in result["fixes"]]
        self.assertEqual(impacts, sorted(impacts, reverse=True))

    def test_score_stays_in_range(self):
        for slug in ("ebay", "etsy", "facebook", "depop", "mercari", "poshmark", "vinted"):
            result = score_listing(_listing(), slug)
            self.assertGreaterEqual(result["score"], 0)
            self.assertLessEqual(result["score"], 100)

    def test_all_channels_returns_seven(self):
        self.assertEqual(len(score_all_channels(_listing())), 7)

    def test_few_photos_loses_points(self):
        full = score_listing(_listing(), "ebay")["score"]
        few = score_listing(_listing(photos=["a.jpg"]), "ebay")["score"]
        self.assertLess(few, full)


if __name__ == "__main__":
    unittest.main()
