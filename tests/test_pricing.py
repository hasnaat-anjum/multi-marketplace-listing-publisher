"""Tests for pricing.py — exact-cent fee math and target prices."""

import unittest

from listing_publisher.pricing import (
    channel_fee_cents,
    format_money,
    is_target_unreachable,
    margin_percent,
    net_profit_all_channels,
    net_profit_cents,
    parse_money,
    price_for_target_margin_cents,
    price_for_target_profit_cents,
)


class TestParseMoney(unittest.TestCase):
    def test_plain_amount(self):
        self.assertEqual(parse_money("24.99"), 2499)

    def test_dollar_sign_and_spaces(self):
        self.assertEqual(parse_money("  $11.50 "), 1150)

    def test_whole_dollars(self):
        self.assertEqual(parse_money("5"), 500)

    def test_zero(self):
        self.assertEqual(parse_money("0"), 0)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            parse_money("-1.00")

    def test_three_decimals_rejected(self):
        with self.assertRaises(ValueError):
            parse_money("1.999")

    def test_garbage_rejected(self):
        with self.assertRaises(ValueError):
            parse_money("abc")


class TestFormatMoney(unittest.TestCase):
    def test_positive(self):
        self.assertEqual(format_money(2499), "$24.99")

    def test_negative(self):
        self.assertEqual(format_money(-150), "-$1.50")

    def test_zero(self):
        self.assertEqual(format_money(0), "$0.00")


class TestChannelFees(unittest.TestCase):
    def test_ebay_fee(self):
        # 13.25% of $45.00 = $5.96 (rounded) + $0.30 = $6.26.
        self.assertEqual(channel_fee_cents("ebay", 4500), 626)

    def test_etsy_fee(self):
        # 9.5% of $28.00 = $2.66 + $0.45 = $3.11.
        self.assertEqual(channel_fee_cents("etsy", 2800), 311)

    def test_mercari_no_fee(self):
        self.assertEqual(channel_fee_cents("mercari", 3999), 0)

    def test_vinted_no_fee(self):
        self.assertEqual(channel_fee_cents("vinted", 5999), 0)

    def test_poshmark_twenty_percent(self):
        # 20% of $89.00 = $17.80.
        self.assertEqual(channel_fee_cents("poshmark", 8900), 1780)

    def test_poshmark_under_15_flat_fee(self):
        self.assertEqual(channel_fee_cents("poshmark", 1000), 295)

    def test_facebook_shipped_ten_percent(self):
        self.assertEqual(channel_fee_cents("facebook", 5999), 600)

    def test_facebook_local_pickup_free(self):
        self.assertEqual(channel_fee_cents("facebook", 5999, shipped=False), 0)

    def test_facebook_minimum_fee(self):
        # 10% of $2.00 is $0.20, below the $0.40 minimum.
        self.assertEqual(channel_fee_cents("facebook", 200), 40)

    def test_depop_fee(self):
        # 13.3% of $45.00 = $5.99 (rounded) + $0.45 = $6.44.
        self.assertEqual(channel_fee_cents("depop", 4500), 644)


class TestNetProfit(unittest.TestCase):
    def test_ebay_net(self):
        # $45.00 - $6.26 fee - $18.00 cost = $20.74.
        self.assertEqual(net_profit_cents("ebay", 4500, 1800), 2074)

    def test_mercari_keeps_full_price_minus_cost(self):
        self.assertEqual(net_profit_cents("mercari", 3999, 1400), 2599)

    def test_negative_net(self):
        self.assertLess(net_profit_cents("poshmark", 1000, 900), 0)

    def test_all_channels_returns_seven(self):
        profits = net_profit_all_channels(4500, 1800)
        self.assertEqual(len(profits), 7)
        self.assertEqual(profits["mercari"], 2700)


class TestTargetPrices(unittest.TestCase):
    def test_ebay_target_profit_exact(self):
        # Cost $18, target profit $20 on eBay: smallest price with
        # net >= $20 is $44.15 (fee $6.15, net $20.00).
        price = price_for_target_profit_cents("ebay", 1800, 2000)
        self.assertEqual(price, 4415)
        self.assertGreaterEqual(net_profit_cents("ebay", price, 1800), 2000)
        self.assertLess(net_profit_cents("ebay", price - 1, 1800), 2000)

    def test_mercari_target_profit_is_cost_plus_target(self):
        self.assertEqual(
            price_for_target_profit_cents("mercari", 1800, 2000), 3800
        )

    def test_target_profit_zero(self):
        self.assertEqual(
            price_for_target_profit_cents("ebay", 1800, 0),
            price_for_target_profit_cents("ebay", 1800, 0),
        )
        price = price_for_target_profit_cents("ebay", 1800, 0)
        self.assertGreaterEqual(net_profit_cents("ebay", price, 1800), 0)

    def test_negative_target_rejected(self):
        with self.assertRaises(ValueError):
            price_for_target_profit_cents("ebay", 1800, -100)

    def test_target_margin(self):
        price = price_for_target_margin_cents("ebay", 1800, 30.0)
        self.assertIsNotNone(price)
        self.assertGreaterEqual(margin_percent("ebay", price, 1800), 30.0)
        self.assertLess(margin_percent("ebay", price - 1, 1800), 30.0)

    def test_target_margin_too_high_impossible(self):
        # eBay fee 13.25% + 90% margin = over 100%.
        self.assertIsNone(price_for_target_margin_cents("ebay", 1800, 90.0))

    def test_target_margin_out_of_range_rejected(self):
        with self.assertRaises(ValueError):
            price_for_target_margin_cents("ebay", 1800, 100.0)

    def test_unreachable_when_over_3x(self):
        self.assertTrue(is_target_unreachable("ebay", 14000, 4500))

    def test_reachable_when_under_3x(self):
        self.assertFalse(is_target_unreachable("ebay", 4415, 4500))

    def test_unreachable_when_none(self):
        self.assertTrue(is_target_unreachable("ebay", None, 4500))


if __name__ == "__main__":
    unittest.main()
