"""Offline regression tests on disposable copies of the recorded tables."""

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from verify import HERE, verify


class VerificationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "study"
        shutil.copytree(HERE / "results", self.folder)

    def test_archived_study(self):
        with contextlib.redirect_stdout(io.StringIO()):
            verify(self.folder)

    def test_empty_evidence_selection(self):
        path = self.folder / "review.json"
        review = json.loads(path.read_text())
        review["support"] = []
        path.write_text(json.dumps(review))
        with self.assertRaisesRegex(ValueError, "Missing review selections"):
            verify(self.folder)

    def test_intervals(self):
        path = self.folder / "uncertainty.csv"
        source = pd.read_csv(path)
        for column, value, reason in [
            ("c_lo", source.loc[0, "c_hi"] + 1, "Reversed c interval"),
            ("pct_lo", -1.0, "Percentile outside"),
            ("d_hi", float("nan"), "Non-finite"),
        ]:
            with self.subTest(column=column):
                data = source.copy()
                data.loc[0, column] = value
                data.to_csv(path, index=False)
                with self.assertRaisesRegex(ValueError, reason):
                    verify(self.folder)

    def test_unmatched_row_cannot_disappear_in_join(self):
        path = self.folder / "band_ranks.csv"
        data = pd.read_csv(path)
        data.loc[len(data)] = [11, 1, 50]
        data.to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "Unexpected row count"):
            verify(self.folder)

    def test_wrong_year_with_unchanged_row_count(self):
        path = self.folder / "sensitivity.csv"
        data = pd.read_csv(path)
        data.loc[0, "pub_year"] = 1900
        data.to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "Invalid sensitivity grid"):
            verify(self.folder)
