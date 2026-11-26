"""Tests for titles.py — the per-channel title optimizer."""

import unittest

from listing_publisher.titles import optimize_title, title_score


class TestOptimizeTitle(unittest.TestCase):
    def test_short_title_unchanged(self):
        result = optimize_title("Vintage Denim Jacket", "ebay")
        self.assertEqual(result["title"], "Vintage Denim Jacket")
        self.assertTrue(result["fits"])
        self.assertEqual(result["dropped"], [])

    def test_filler_dropped_for_new_condition(self):
        result = optimize_title(
            "Amazing Brand New Wireless Earbuds", "ebay", condition="new"
        )
        self.assertNotIn("Amazing", result["title"])
        self.assertNotIn("Brand", result["title"])
        self.assertIn("Amazing", result["dropped"])

    def test_brand_new_kept_when_not_new(self):
        result = optimize_title(
            "Brand New Looking Vintage Jacket", "ebay", condition="good"
        )
        # "Brand New" is only dropped when the condition says new.
        self.assertIn("Brand", result["title"])

    def test_long_title_fits_ebay_80(self):
        long_title = (
            "Vintage Levi's Denim Jacket Trucker Style Medium Blue Wash "
            "Amazing Rare Look At This Great Deal"
        )
        result = optimize_title(long_title, "ebay")
        self.assertLessEqual(result["length"], 80)
        self.assertTrue(result["fits"])
        self.assertTrue(result["dropped"])

    def test_never_cut_mid_word(self):
        long_title = " ".join(["Supercalifragilisticexpialidocious"] * 6)
        result = optimize_title(long_title, "ebay")
        for word in result["title"].split():
            self.assertIn(word, long_title)

    def test_keywords_kept_when_shrinking(self):
        long_title = (
            "Vintage Levi's Denim Jacket Trucker Style Medium Blue Wash "
            "Extra Words Here To Fill The Title Up Completely Now"
        )
        result = optimize_title(
            long_title, "ebay", keywords=["denim jacket", "levis"]
        )
        lowered = result["title"].lower()
        self.assertIn("denim", lowered)
        self.assertIn("jacket", lowered)
        self.assertLessEqual(result["length"], 80)

    def test_keywords_first(self):
        result = optimize_title(
            "A Nice Jacket Vintage Denim Style", "ebay",
            keywords=["vintage denim"],
        )
        self.assertTrue(result["title"].lower().startswith("vintage denim"))

    def test_etsy_limit_is_140(self):
        long_title = "Handmade Ceramic Mug " + "Speckled Stoneware " * 10
        result = optimize_title(long_title, "etsy")
        self.assertEqual(result["limit"], 140)
        self.assertLessEqual(result["length"], 140)

    def test_unknown_channel_rejected(self):
        with self.assertRaises(ValueError):
            optimize_title("Title", "amazon")


class TestTitleScore(unittest.TestCase):
    def test_good_title_scores_high(self):
        result = title_score(
            "Vintage Levi's Denim Jacket Trucker Style Medium",
            "ebay", ["vintage denim", "levis"],
        )
        self.assertGreaterEqual(result["score"], 75)
        self.assertIn(result["grade"], ("A", "B"))

    def test_over_limit_title_loses_points(self):
        result = title_score("x" * 100, "ebay")
        self.assertLess(result["score"], 60)
        self.assertTrue(any("over" in note for note in result["notes"]))

    def test_all_caps_penalised(self):
        good = title_score("Vintage Denim Jacket Medium Blue", "ebay")
        shouty = title_score("VINTAGE DENIM JACKET MEDIUM BLUE", "ebay")
        self.assertLess(shouty["score"], good["score"])

    def test_missing_keyword_noted(self):
        result = title_score("Denim Jacket", "ebay", ["vintage denim", "levis"])
        self.assertTrue(any("missing keywords" in n for n in result["notes"]))

    def test_filler_noted(self):
        result = title_score("Amazing Vintage Denim Jacket Wow", "ebay")
        self.assertTrue(any("filler" in n for n in result["notes"]))

    def test_grade_boundaries(self):
        self.assertEqual(title_score("x" * 200, "ebay")["grade"], "F")


if __name__ == "__main__":
    unittest.main()
