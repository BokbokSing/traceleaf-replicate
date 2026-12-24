"""Audit the figures directly from the archived CSVs without using the report builder."""

import csv
import math
import unittest
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parent


def rows(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class SubmissionTests(unittest.TestCase):
    def test_nonoverlapping_team_and_band_keys(self):
        for name, keys, expected in [
            ("teams", ["team_size"], {(i,) for i in range(1, 11)}),
            ("bands", ["team_size", "band"], {(i, j) for i in range(1, 11) for j in range(1, 7)}),
        ]:
            table = rows(f"results/{name}.csv")
            self.assertEqual(len(table), len(expected))
            self.assertEqual({tuple(int(r[k]) for k in keys) for r in table}, expected)
            self.assertEqual(sum(int(r["n"]) for r in table), 23_573_988)

    def test_fig2a_mae_against_source_data(self):
        published = rows("benchmark/published.csv")
        self.assertEqual(len(published), 120)
        errors = {r["measure"]: float(r["mae"]) for r in rows("report/errors.csv")}
        for name, file, column in [
            ("rank", "uncertainty", "d_pct"),
            ("citations", "teams", "mean_c"),
        ]:
            source = {r["team_size"]: float(r["published"]) for r in published
                      if r["measure"] == name and r["band"] == "0"}
            estimates = {r["team_size"]: float(r[column]) for r in rows(f"results/{file}.csv")}
            self.assertEqual(len(source), 10)
            self.assertEqual(source.keys(), estimates.keys())
            mae = fmean(abs(estimates[i] - source[i]) for i in source)
            self.assertTrue(math.isclose(mae, errors[name], abs_tol=1e-12))

    def test_sensitivity_endpoints(self):
        data = rows("results/sensitivity.csv")
        lookup = {(int(r["pub_year"]), int(r["team_size"])): r for r in data}
        self.assertEqual(len(lookup), 610)
        self.assertEqual(sum(int(r["n"]) for r in data), 33_839_943)

        def mean(year, size, metric):
            r = lookup[year, size]
            return float(r[metric]) / int(r["n"])

        years = range(1954, 2015)
        self.assertEqual(sum(mean(y, 1, "sum_d") > mean(y, 10, "sum_d") for y in years), 56)
        self.assertEqual(sum(mean(y, 1, "sum_c") < mean(y, 10, "sum_c") for y in years), 53)
