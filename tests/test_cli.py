"""Tests for cli.py — end-to-end commands against a temp store."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from listing_publisher.cli import main


class CliTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = str(Path(self.tmp.name) / "listings.json")
        self.base = ["--data", self.data, "--today", "2026-11-26"]

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(list(self.base) + list(argv))
        return code, buffer.getvalue()


class TestCrud(CliTestCase):
    def test_add_list_show(self):
        code, out = self.run_cli(
            "add", "JACKET-1", "--title", "Vintage Denim Jacket",
            "--price", "45.00", "--cost", "18.00", "--condition", "like-new",
        )
        self.assertEqual(code, 0)
        self.assertIn("Added JACKET-1", out)
        code, out = self.run_cli("list")
        self.assertIn("JACKET-1", out)
        code, out = self.run_cli("show", "JACKET-1")
        self.assertIn("Vintage Denim Jacket", out)
        self.assertIn("$45.00", out)

    def test_add_duplicate_fails(self):
        self.run_cli("add", "JACKET-1", "--title", "Jacket", "--price", "45.00")
        code, _ = self.run_cli("add", "JACKET-1", "--title", "Jacket", "--price", "45.00")
        self.assertEqual(code, 2)

    def test_add_bad_price_fails(self):
        code, _ = self.run_cli("add", "X-1", "--title", "Thing", "--price", "abc")
        self.assertEqual(code, 2)

    def test_edit_updates_price(self):
        self.run_cli("add", "JACKET-1", "--title", "Jacket", "--price", "45.00")
        code, out = self.run_cli("edit", "JACKET-1", "--price", "49.99")
        self.assertEqual(code, 0)
        _, out = self.run_cli("show", "JACKET-1")
        self.assertIn("$49.99", out)

    def test_edit_missing_sku_fails(self):
        code, _ = self.run_cli("edit", "NOPE", "--price", "10.00")
        self.assertEqual(code, 2)

    def test_delete_with_yes(self):
        self.run_cli("add", "JACKET-1", "--title", "Jacket", "--price", "45.00")
        code, out = self.run_cli("delete", "JACKET-1", "--yes")
        self.assertEqual(code, 0)
        self.assertIn("Deleted", out)
        _, out = self.run_cli("list")
        self.assertNotIn("JACKET-1", out)

    def test_show_missing_sku_fails(self):
        code, _ = self.run_cli("show", "NOPE")
        self.assertEqual(code, 2)

    def test_list_unlisted_filter(self):
        self.run_cli("add", "A-1", "--title", "Item A", "--price", "10.00")
        self.run_cli("add", "B-1", "--title", "Item B", "--price", "10.00")
        self.run_cli("mark-listed", "A-1", "ebay")
        _, out = self.run_cli("list", "--unlisted")
        self.assertIn("B-1", out)
        self.assertNotIn("A-1", out)


class TestDemoAndDashboard(CliTestCase):
    def test_demo_loads_eight(self):
        code, out = self.run_cli("demo")
        self.assertEqual(code, 0)
        self.assertIn("Loaded 8 demo listings", out)
        _, out = self.run_cli("dashboard")
        self.assertIn("Total listings:       8", out)

    def test_demo_twice_without_force_refuses(self):
        self.run_cli("demo")
        code, out = self.run_cli("demo")
        self.assertEqual(code, 0)
        self.assertIn("already has listings", out)

    def test_demo_force_replaces(self):
        self.run_cli("demo")
        code, _ = self.run_cli("demo", "--force")
        self.assertEqual(code, 0)
        _, out = self.run_cli("dashboard")
        self.assertIn("Total listings:       8", out)


class TestPricingAndScore(CliTestCase):
    def test_price_command(self):
        self.run_cli("demo")
        code, out = self.run_cli("price", "DENIM-JACKET-88", "--target-profit", "20.00")
        self.assertEqual(code, 0)
        self.assertIn("eBay", out)
        # Fee-adjusted eBay price for $20 profit on an $18 cost item.
        self.assertIn("$44.15", out)

    def test_score_command(self):
        self.run_cli("demo")
        code, out = self.run_cli("score", "DENIM-JACKET-88")
        self.assertEqual(code, 0)
        self.assertIn("eBay:", out)
        self.assertIn("/100", out)

    def test_preview_command(self):
        self.run_cli("demo")
        code, out = self.run_cli("preview", "DENIM-JACKET-88", "--channel", "ebay")
        self.assertEqual(code, 0)
        self.assertIn("eBay", out)
        self.assertIn("Quality:", out)

    def test_channels_command(self):
        code, out = self.run_cli("channels")
        self.assertEqual(code, 0)
        self.assertIn("13.25%", out)
        self.assertIn("Poshmark", out)


class TestExportAndStatus(CliTestCase):
    def test_export_pack(self):
        self.run_cli("demo")
        out_dir = str(Path(self.tmp.name) / "pack")
        code, out = self.run_cli("export", "DENIM-JACKET-88", "--out", out_dir)
        self.assertEqual(code, 0)
        self.assertTrue((Path(out_dir) / "ebay.txt").exists())
        self.assertTrue((Path(out_dir) / "etsy.txt").exists())
        self.assertTrue((Path(out_dir) / "all_channels.csv").exists())
        self.assertTrue((Path(out_dir) / "ebay_file_exchange.csv").exists())

    def test_checklist(self):
        self.run_cli("demo")
        code, out = self.run_cli("checklist", "DENIM-JACKET-88")
        self.assertEqual(code, 0)
        self.assertIn("Publish checklist", out)

    def test_mark_sold_delist_checklist(self):
        self.run_cli("demo")
        code, out = self.run_cli("mark-sold", "DENIM-JACKET-88", "depop", "--sale-price", "45.00")
        self.assertEqual(code, 0)
        self.assertIn("sold on Depop", out)
        self.assertIn("DELIST CHECKLIST", out)
        self.assertIn("Poshmark", out)

    def test_mark_sold_nothing_else_listed(self):
        self.run_cli("demo")
        code, out = self.run_cli("mark-sold", "LENS-DSLR-50MM", "ebay")
        self.assertEqual(code, 0)
        self.assertIn("nothing to delist", out)

    def test_mark_listed(self):
        self.run_cli("demo")
        code, out = self.run_cli("mark-listed", "KEYBOARD-MECH-65", "ebay")
        self.assertEqual(code, 0)
        self.assertIn("now listed on eBay", out)

    def test_report_html(self):
        self.run_cli("demo")
        out_path = str(Path(self.tmp.name) / "report.html")
        code, _ = self.run_cli("report", "--format", "html", "--out", out_path)
        self.assertEqual(code, 0)
        self.assertIn("<!DOCTYPE html>", Path(out_path).read_text(encoding="utf-8"))

    def test_report_markdown(self):
        self.run_cli("demo")
        out_path = str(Path(self.tmp.name) / "report.md")
        code, _ = self.run_cli("report", "--format", "md", "--out", out_path)
        self.assertEqual(code, 0)
        self.assertIn("# Multi-Marketplace", Path(out_path).read_text(encoding="utf-8"))

    def test_import_and_export_items(self):
        self.run_cli("demo")
        csv_path = str(Path(self.tmp.name) / "items.csv")
        code, _ = self.run_cli("export-items", csv_path)
        self.assertEqual(code, 0)
        self.assertTrue(Path(csv_path).exists())
        code, out = self.run_cli("import", csv_path)
        self.assertEqual(code, 0)
        self.assertIn("updated 8", out)

    def test_no_command_prints_help(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main(["--data", self.data])
        self.assertEqual(code, 0)
        self.assertIn("listing_publisher", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
