"""Synthetic unit checks, separate from real dataset measurements."""

import sys
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from audit_workbook import decimal_value, exact_key, identifier  # noqa: E402
from download_data import safe_members, sha256  # noqa: E402


class AuditHelpersTest(unittest.TestCase):
    def test_identifier_preserves_missing_and_integer_like_values(self):
        self.assertIsNone(identifier(None))
        self.assertEqual(identifier(12345.0), "12345")
        self.assertEqual(identifier("00123"), "00123")
        self.assertEqual(identifier("12345.0"), "12345")

    def test_exact_duplicate_counts_are_frequency_based(self):
        a = exact_key(("C123", "POST", -1))
        b = exact_key(("C123", "POST", -2))
        left, right = Counter({a: 3, b: 1}), Counter({a: 2, b: 1})
        self.assertEqual(sum(count > 1 for count in left.values()), 1)
        self.assertEqual(sum(count - 1 for count in left.values()), 2)
        self.assertEqual(sum(min(left[key], right[key]) for key in left.keys() & right.keys()), 3)

    def test_decimal_and_sign_reconciliation(self):
        values = [decimal_value(value) for value in ("2.10", "0", "-1.05", None, "bad")]
        self.assertEqual(sum(value for value in values if value is not None), decimal_value("1.05"))
        self.assertEqual(sum(value is not None for value in values), 3)

    def test_file_integrity_rejects_changed_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.bin"
            path.write_bytes(b"official")
            digest = sha256(path)
            self.assertEqual(len(digest), 64)
            path.write_bytes(b"changed")
            self.assertNotEqual(sha256(path), digest)

    def test_archive_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "malicious.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("../outside.xlsx", b"synthetic")
            with zipfile.ZipFile(path) as archive:
                with self.assertRaises(ValueError):
                    list(safe_members(archive))

    def test_real_audit_summary_reconciles(self):
        # This checks the generated real-data summary, not a synthetic fixture.
        summary_path = Path(__file__).resolve().parents[1] / "reports" / "audit_summary.json"
        if not summary_path.exists():
            self.skipTest("Run the workbook audit first")
        import json
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        for sheet in summary["sheets"].values():
            rows = sheet["rows"]
            self.assertEqual(sum(sheet["monthly_rows"].values()) + sheet["unparseable_dates"], rows)
            for field in ("quantity", "price"):
                self.assertEqual(sum(sheet["signs"][field].values()), rows)
            self.assertLessEqual(sheet["excess_duplicate_rows_within_sheet"], rows)
            self.assertLessEqual(sheet["c_prefix_negative_quantity_rows"], sheet["c_prefix_rows"])


if __name__ == "__main__":
    unittest.main()
