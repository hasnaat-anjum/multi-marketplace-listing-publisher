"""Tests for reports.py — dashboard, alerts, publish packs."""

import tempfile
import unittest
from pathlib import Path

from listing_publisher.models import MasterListing
from listing_publisher.reports import (
    compute_alerts,
    coverage,
    dashboard_html,
    dashboard_markdown,
    dashboard_text,
    publish_checklist_text,
    write_publish_pack,
)


def _listing(sku, **overrides):
    data = {
        "sku": sku,
        "title": f"Test Item {sku}",
        "description": "A solid test item with enough description to pass the length checks.",
        "price_cents": 4500,
        "cost_cents": 1800,
        "condition": "good",
        "category": "Test",
        "brand": "TestBrand",
        "attributes": {"Size": "Medium"},
        "photos": ["a.jpg", "b.jpg", "c.jpg", "d.jpg"],
        "keywords": ["test", "item", "demo", "sample", "quality"],
        "date_added": "2026-11-20",
        "updated": "2026-11-25",
    }
    data.update(overrides)
    return MasterListing(**data)


class TestAlerts(unittest.TestCase):
    def test_no_photos_is_critical(self):
        alerts = compute_alerts([_listing("A-1", photos=[])], "2026-11-26")
        self.assertTrue(any(
            a["severity"] == "critical" and "no photos" in a["message"]
            for a in alerts
        ))

    def test_no_price_is_critical(self):
        alerts = compute_alerts([_listing("A-1", price_cents=0)], "2026-11-26")
        self.assertTrue(any("no price" in a["message"] for a in alerts))

    def test_negative_net_on_poshmark_flagged(self):
        alerts = compute_alerts(
            [_listing("A-1", price_cents=1000, cost_cents=1500)], "2026-11-26"
        )
        self.assertTrue(any("Poshmark" in a["message"] for a in alerts))

    def test_unlisted_item_is_info(self):
        alerts = compute_alerts([_listing("A-1")], "2026-11-26")
        self.assertTrue(any(
            a["severity"] == "info" and "not listed" in a["message"]
            for a in alerts
        ))

    def test_stale_draft_flagged(self):
        alerts = compute_alerts(
            [_listing("A-1", updated="2026-10-01")], "2026-11-26"
        )
        self.assertTrue(any("stale draft" in a["message"] for a in alerts))

    def test_duplicate_title_flagged(self):
        alerts = compute_alerts(
            [_listing("A-1"), _listing("A-2", title="Test Item A-1")],
            "2026-11-26",
        )
        self.assertTrue(any("Duplicate title" in a["message"] for a in alerts))

    def test_healthy_listed_item_has_no_alerts(self):
        item = _listing("A-1")
        item.set_channel_status("ebay", "listed", "2026-11-25")
        self.assertEqual(compute_alerts([item], "2026-11-26"), [])

    def test_alerts_sorted_critical_first(self):
        alerts = compute_alerts(
            [_listing("A-1", photos=[], updated="2026-10-01")], "2026-11-26"
        )
        self.assertEqual(alerts[0]["severity"], "critical")


class TestCoverage(unittest.TestCase):
    def test_per_channel_counts(self):
        item = _listing("A-1")
        item.set_channel_status("ebay", "listed", "2026-11-25")
        item.set_channel_status("etsy", "listed", "2026-11-25")
        cov = coverage([item, _listing("A-2")])
        self.assertEqual(cov["per_channel"]["ebay"], 1)
        self.assertEqual(cov["per_channel"]["etsy"], 1)
        self.assertEqual(cov["per_channel"]["depop"], 0)
        self.assertEqual(len(cov["missing"]["A-1"]), 5)
        self.assertEqual(len(cov["missing"]["A-2"]), 7)


class TestDashboard(unittest.TestCase):
    def test_text_contains_totals(self):
        text = dashboard_text([_listing("A-1"), _listing("A-2")], "2026-11-26")
        self.assertIn("Total listings:       2", text)
        self.assertIn("Listings per channel:", text)
        self.assertIn("Alerts:", text)

    def test_empty_dashboard(self):
        text = dashboard_text([], "2026-11-26")
        self.assertIn("Total listings:       0", text)
        self.assertIn("No listings yet", text)

    def test_markdown(self):
        text = dashboard_markdown([_listing("A-1")], "2026-11-26")
        self.assertIn("# Multi-Marketplace", text)
        self.assertIn("## Alerts", text)

    def test_html(self):
        text = dashboard_html([_listing("A-1")], "2026-11-26")
        self.assertIn("<!DOCTYPE html>", text)
        self.assertIn("A-1", text)


class TestPublishPack(unittest.TestCase):
    def test_pack_has_nine_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = write_publish_pack(_listing("A-1"), Path(tmp) / "pack")
            self.assertEqual(len(files), 9)  # 7 channels + CSV + eBay File Exchange
            names = [Path(f).name for f in files]
            self.assertIn("ebay.txt", names)
            self.assertIn("etsy.txt", names)
            self.assertIn("all_channels.csv", names)
            self.assertIn("ebay_file_exchange.csv", names)

    def test_ebay_file_contains_title_and_price(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pack"
            write_publish_pack(_listing("A-1"), out)
            ebay_text = (out / "ebay.txt").read_text(encoding="utf-8")
            self.assertIn("Test Item A-1", ebay_text)
            self.assertIn("$45.00", ebay_text)
            self.assertIn("Quality score", ebay_text)

    def test_ebay_file_exchange_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pack"
            write_publish_pack(_listing("A-1"), out)
            content = (out / "ebay_file_exchange.csv").read_text(encoding="utf-8")
            self.assertIn("A-1", content)
            self.assertIn("45.00", content)

    def test_checklist(self):
        item = _listing("A-1")
        item.set_channel_status("ebay", "listed", "2026-11-25")
        text = publish_checklist_text(item, "2026-11-26")
        self.assertIn("already listed", text)
        self.assertIn("READY to publish", text)


if __name__ == "__main__":
    unittest.main()
