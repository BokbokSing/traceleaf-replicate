"""Numerical comparisons with the publisher's data, downstream of agent review."""

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

BENCH = Path(__file__).resolve().parent / "benchmark"
PUBLISHED_SHA = "5627a3405034751e956bd7d7bdedd85ac27cf7407fad19f3c3adf7780da2c0af"

# Label, paper panel, unit. Ratio estimates divide the inclusive upper-tail share by .05.
MEASURES = {
    "rank": ("Percentile of mean D", "2a", "percentile points"),
    "citations": ("Mean citations", "2a", "citations per paper"),
    "disruption_ratio": ("High disruption", "2d", "ratio"),
    "citation_ratio": ("High citations", "2d", "ratio"),
    "band_rank": ("D rank by citation band", "3a", "percentile points"),
    "age": ("Mean reference age", "4a", "years"),
    "popularity": ("Median reference popularity", "4a", "popularity units"),
}


def compare_published(t, bands, source=BENCH / "published.csv"):
    if hashlib.sha256(source.read_bytes()).hexdigest() != PUBLISHED_SHA:
        raise ValueError("Unexpected Source Data extract")
    published = pd.read_csv(source, converters={"published": float})
    fields = {
        "rank": t.d_pct,
        "citations": t.mean_c,
        "disruption_ratio": t.high_d / 0.05,
        "citation_ratio": t.high_c / 0.05,
        "age": t.age_mean,
        "popularity": t.pop_median,
    }
    pieces = [
        pd.DataFrame(
            {"measure": name, "team_size": t.team_size, "band": 0, "estimate": values}
        )
        for name, values in fields.items()
    ]
    pieces.append(
        bands[["team_size", "band", "d_pct"]]
        .rename(columns={"d_pct": "estimate"})
        .assign(measure="band_rank")
    )
    merged = published.merge(
        pd.concat(pieces),
        how="outer",
        validate="one_to_one",
        on=["measure", "team_size", "band"],
    )
    if (
        len(merged) != 120
        or not np.isfinite(merged[["published", "estimate"]]).all().all()
    ):
        raise ValueError("Unmatched team or citation band in Source Data")
    merged["difference"] = merged.estimate - merged.published
    merged["abs_error"] = merged.difference.abs()
    groups = merged.groupby("measure").abs_error
    summary = groups.agg(n="size", mae="mean", max_abs_error="max").loc[list(MEASURES)]
    summary["panel"] = [v[1] for v in MEASURES.values()]
    summary["unit"] = [v[2] for v in MEASURES.values()]
    return merged, summary


def w_diagnostics(path):
    """Two ancillary checks of interpretation on the decoded papers."""
    import duckdb

    with duckdb.connect(config={"threads": 1}) as db:
        counts = db.execute(
            "SELECT count(*), count(*) FILTER (WHERE disruption=0) FROM read_parquet(?)",
            [str(path)],
        ).fetchone()
        med = db.execute(
            "SELECT median(citations) FROM read_parquet(?) WHERE team_size BETWEEN 1 AND 10 "
            "GROUP BY team_size ORDER BY team_size",
            [str(path)],
        ).fetchall()
    return {
        "n": counts[0],
        "zero_d": counts[1],
        "citation_medians_by_team_size": [r[0] for r in med],
    }


if __name__ == "__main__":
    import json

    from authors import ROOT

    profile = w_diagnostics(ROOT / "papers.parquet")
    if profile != json.loads((BENCH / "w_profile.json").read_text()):
        raise ValueError("The decoded population differs from the archived W profile")
    print(profile)
