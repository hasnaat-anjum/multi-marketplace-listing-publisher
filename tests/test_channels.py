"""Tests for channels.py — profiles, fee tables, prohibited words."""

import unittest

from listing_publisher.channels import (
    CHANNEL_ORDER,
    CHANNELS,
    find_prohibited_words,
    get_channel,
)


class TestChannels(unittest.TestCase):
    def test_seven_channels(self):
        self.assertEqual(len(CHANNELS), 7)
        self.assertEqual(set(CHANNEL_ORDER), set(CHANNELS))

    def test_every_profile_has_required_keys(self):
        required = (
            "slug", "name", "title_limit", "title_guidance",
            "description_guidance", "fee_percent", "fee_fixed_cents",
            "fee_note", "required_fields", "shipping_note", "tone",
        )
        for slug, profile in CHANNELS.items():
            for key in required:
                self.assertIn(key, profile, f"{slug} missing {key}")

    def test_title_limits_are_positive(self):
        for profile in CHANNELS.values():
            self.assertGreater(profile["title_limit"], 0)

    def test_ebay_limit_is_80(self):
        self.assertEqual(get_channel("ebay")["title_limit"], 80)

    def test_etsy_limit_is_140(self):
        self.assertEqual(get_channel("etsy")["title_limit"], 140)

    def test_unknown_channel_rejected(self):
        with self.assertRaises(ValueError):
            get_channel("amazon")

    def test_slug_case_insensitive(self):
        self.assertEqual(get_channel("EBAY")["name"], "eBay")

    def test_fee_rates_match_task_brief(self):
        self.assertEqual(get_channel("ebay")["fee_percent"], 13.25)
        self.assertEqual(get_channel("ebay")["fee_fixed_cents"], 30)
        self.assertEqual(get_channel("poshmark")["fee_percent"], 20.0)
        self.assertEqual(get_channel("mercari")["fee_percent"], 0.0)
        self.assertEqual(get_channel("vinted")["fee_percent"], 0.0)
        self.assertEqual(get_channel("facebook")["fee_percent"], 10.0)

    def test_required_fields_nonempty(self):
        for profile in CHANNELS.values():
            self.assertTrue(profile["required_fields"])


class TestProhibitedWords(unittest.TestCase):
    def test_guaranteed_flagged(self):
        self.assertIn("guaranteed", find_prohibited_words("Guaranteed to work!"))

    def test_authentic_flagged(self):
        self.assertIn("authentic", find_prohibited_words("100% authentic bag"))

    def test_clean_text_passes(self):
        self.assertEqual(find_prohibited_words("A lovely vintage jacket"), [])

    def test_free_shipping_flagged_when_not_free(self):
        self.assertIn(
            "free shipping",
            find_prohibited_words("Free shipping included"),
        )

    def test_free_shipping_ok_when_actually_free(self):
        self.assertEqual(
            find_prohibited_words("Free shipping included", shipping_is_free=True),
            [],
        )

    def test_replica_flagged(self):
        self.assertIn("replica", find_prohibited_words("replica watch, looks real"))


if __name__ == "__main__":
    unittest.main()
