"""Tests for import_csv.py — CSV import/export with header aliases."""

import tempfile
import unittest
from pathlib import Path

from listing_publisher.import_csv import export_listings_csv, import_listings_csv
from listing_publisher.models import MasterListing


CSV_GOOD = """sku,title,price,cost,condition,category,brand,quantity,photos,keywords,description
JACKET-1,Vintage Denim Jacket,45.00,18.00,like-new,Clothing,Levi's,1,jacket-front.jpg; jacket-back.jpg,vintage denim; levis,A classic trucker jacket.
MUG-1,Handmade Ceramic Mug,28.00,6.00,new,Home,Kiln & Co,5,mug-1.jpg,handmade mug,Hand-thrown stoneware mug.
"""

CSV_ALIASES = """Item SKU,Name,Sale Price,Cost,Condition
ALIAS-1,Test Item,10.00,4.00,good
"""

CSV_WITH_BAD_ROW = """sku,title,price,cost,condition
GOOD-1,Good Item,10.00,4.00,good
BAD-1,,10.00,4.00,good
BAD-2,Bad Price,not-a-price,4.00,good
GOOD-2,Second Item,20.00,5.00,new
"""


class ImportTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path


class TestImportListings(ImportTestCase):
    def test_good_csv(self):
        listings, errors = import_listings_csv(
            self._write("good.csv", CSV_GOOD), "2026-11-26"
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(listings), 2)
        self.assertEqual(listings[0].price_cents, 4500)
        self.assertEqual(listings[0].cost_cents, 1800)
        self.assertEqual(listings[0].condition, "like-new")
        self.assertEqual(listings[0].photos, ["jacket-front.jpg", "jacket-back.jpg"])
        self.assertEqual(listings[0].keywords, ["vintage denim", "levis"])
        self.assertEqual(listings[1].quantity, 5)

    def test_header_aliases(self):
        listings, errors = import_listings_csv(
            self._write("alias.csv", CSV_ALIASES), "2026-11-26"
        )
        self.assertEqual(errors, [])
        self.assertEqual(listings[0].sku, "ALIAS-1")
        self.assertEqual(listings[0].title, "Test Item")
        self.assertEqual(listings[0].price_cents, 1000)

    def test_bad_rows_skipped_not_aborting(self):
        listings, errors = import_listings_csv(
            self._write("bad.csv", CSV_WITH_BAD_ROW), "2026-11-26"
        )
        self.assertEqual(len(listings), 2)
        self.assertEqual(len(errors), 2)
        self.assertEqual(
            [i.sku for i in listings], ["GOOD-1", "GOOD-2"]
        )

    def test_missing_required_columns_rejected(self):
        path = self._write("nocols.csv", "foo,bar\n1,2\n")
        with self.assertRaises(ValueError):
            import_listings_csv(path, "2026-11-26")

    def test_attributes_parsed(self):
        text = "sku,title,price,attributes\nA-1,Item,10.00,Size=Medium; Colour=Blue\n"
        listings, _ = import_listings_csv(self._write("a.csv", text), "2026-11-26")
        self.assertEqual(listings[0].attributes, {"Size": "Medium", "Colour": "Blue"})

    def test_empty_sku_row_skipped(self):
        text = "sku,title,price\n,No SKU,10.00\nOK-1,Has SKU,10.00\n"
        listings, errors = import_listings_csv(self._write("e.csv", text), "2026-11-26")
        self.assertEqual(len(listings), 1)
        self.assertEqual(len(errors), 1)


class TestExportListings(ImportTestCase):
    def test_round_trip(self):
        listings, _ = import_listings_csv(
            self._write("good.csv", CSV_GOOD), "2026-11-26"
        )
        out = self.dir / "out.csv"
        self.assertEqual(export_listings_csv(listings, out), 2)
        reloaded, errors = import_listings_csv(out, "2026-11-26")
        self.assertEqual(errors, [])
        self.assertEqual(reloaded[0].sku, "JACKET-1")
        self.assertEqual(reloaded[0].price_cents, 4500)
        self.assertEqual(reloaded[0].keywords, ["vintage denim", "levis"])

    def test_export_empty(self):
        out = self.dir / "empty.csv"
        self.assertEqual(export_listings_csv([], out), 0)
        self.assertTrue(out.exists())


if __name__ == "__main__":
    unittest.main()
