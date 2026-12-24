"""Regression checks for the study-specific benchmark and delivered PDF."""

import hashlib
import json
import unittest

from pypdf import PdfReader

from comparison import compare_published
from evidence import HERE, tables


class ReportTests(unittest.TestCase):
    def test_publisher_comparison(self):
        t, b, _, _ = tables(HERE / "results")
        detail, metrics = compare_published(t, b)
        self.assertEqual(len(detail), 120)
        self.assertAlmostEqual(metrics.loc["rank", "mae"], 0.33322939137)
        self.assertAlmostEqual(metrics.loc["citations", "mae"], 0.03813921647)
        worst = detail[detail.measure == "band_rank"].nlargest(1, "abs_error").iloc[0]
        self.assertEqual((worst.team_size, worst.band), (5, 2))
        self.assertAlmostEqual(worst.abs_error, 6.89614917)
        self.assertAlmostEqual(metrics.loc["disruption_ratio", "mae"], 0.00840269869)
        self.assertEqual(len(detail[detail.measure == "age"]), 10)

    def test_key_join_and_missing_cell(self):
        t, b, _, _ = tables(HERE / "results")
        _, m = compare_published(t, b)
        _, shuffled = compare_published(t.iloc[::-1], b.iloc[::-1])
        self.assertTrue(m.equals(shuffled))
        with self.assertRaisesRegex(ValueError, "Unmatched"):
            compare_published(t, b.iloc[1:])

    def test_checked_in_files(self):
        folder = HERE / "report"
        checks = json.loads((folder / "manifest.json").read_text())
        for name, expected in checks["inputs"].items():
            path = next(
                x / name
                for x in (HERE, HERE / "benchmark", HERE / "results")
                if (x / name).is_file()
            )
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), expected, name
            )
        for name, expected in checks["outputs"].items():
            self.assertEqual(
                hashlib.sha256((folder / name).read_bytes()).hexdigest(), expected, name
            )
        doc = PdfReader(folder / "Team_size_and_disruption.pdf")
        self.assertEqual(len(doc.pages), 4)
        pages = [page.extract_text() for page in doc.pages]
        for i, term in enumerate(
            ("0.333", "320 table entries", "Figure 4.", "Figure 6.")
        ):
            self.assertIn(term, pages[i])
        self.assertIn("Study designer", pages[1])
        self.assertIn("Collect checked tables", pages[1])
        self.assertNotIn("Build 8 candidate claims", pages[1])
        for old in ("SCIENTIFIC REPRODUCTION", "COMPUTATIONAL STUDY", "01   /   04"):
            self.assertNotIn(old, " ".join(pages))
