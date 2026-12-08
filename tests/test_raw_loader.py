"""Small synthetic checks of source identity and value preservation."""

import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from load_raw import fingerprint, parse_row, source_row_id  # noqa: E402


class RawLoaderTest(unittest.TestCase):
    def test_identical_content_at_different_locations_remains_distinct(self):
        row = (123456, "00123", None, -2, datetime(2010, 12, 1, 9, 30), 1.005, None, "United Kingdom")
        digest = fingerprint(row)
        self.assertNotEqual(source_row_id("a" * 64, "Year 2009-2010", 2, digest),
                            source_row_id("a" * 64, "Year 2009-2010", 3, digest))
        self.assertNotEqual(source_row_id("a" * 64, "Year 2009-2010", 2, digest),
                            source_row_id("a" * 64, "Year 2010-2011", 2, digest))

    def test_missing_identifiers_and_three_decimal_price(self):
        row = (123456, "00123", None, -2, datetime(2010, 12, 1, 9, 30), 1.005, None, "United Kingdom")
        parsed = parse_row("a" * 64, "batch", "Year 2009-2010", 2, row)
        self.assertEqual(parsed[7], "123456")
        self.assertEqual(parsed[8], "00123")
        self.assertIsNone(parsed[9])
        self.assertEqual(parsed[10], Decimal("-2"))
        self.assertEqual(parsed[12], Decimal("1.005"))
        self.assertIsNone(parsed[13])

    def test_bad_number_fails_with_source_location(self):
        row = (123456, "12345", "item", "bad", datetime(2010, 12, 1), 1.0, None, "UK")
        with self.assertRaisesRegex(ValueError, "Year 2009-2010:7"):
            parse_row("a" * 64, "batch", "Year 2009-2010", 7, row)


if __name__ == "__main__":
    unittest.main()
