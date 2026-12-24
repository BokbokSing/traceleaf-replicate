"""Verify the study tables offline. With --raw, rerun SQL and check ranks on W."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from evidence import HERE, claims, evidence, tables


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_ranks(t, b):
    """Count ties and lower observations directly, independently of reference.py's sort."""
    import duckdb
    from authors import ROOT

    with duckdb.connect(config={"threads": 1}) as db:
        d = db.execute(
            "SELECT disruption FROM read_parquet(?)", [str(ROOT / "papers.parquet")]
        ).fetchnumpy()["disruption"]
    require(len(d) and np.isfinite(d).all(), "Expected finite D values in W")
    for frame, value, rank in (
        (t, "mean_d", "d_pct"),
        (b, "mean_d", "d_pct"),
        (t, "d_lo", "pct_lo"),
        (t, "d_hi", "pct_hi"),
    ):
        for x, observed in zip(frame[value], frame[rank], strict=True):
            below = np.count_nonzero(d < x)
            tied = np.count_nonzero(d == x)
            expected = 100 * (below + ((tied + 1) / 2 if tied else 0)) / len(d)
            np.testing.assert_allclose(
                observed,
                expected,
                rtol=0,
                atol=1e-10,
                err_msg=f"Incorrect {rank} for {value}={x}",
            )


def verify(folder, raw=False):
    def read(name):
        return json.loads((folder / name).read_text())

    t, b, s, m = tables(folder)
    sizes = set(range(1, 11))
    require(list(t.team_size) == sorted(sizes), "Incomplete team sizes")
    require(
        m["total"] == m["included"] + m["larger"] + m["zero_size"]
        and t.n.sum() == m["included"],
        "Inconsistent study population",
    )
    require(
        len(b) == 60
        and set(zip(b.team_size, b.band))
        == {(i, j) for i in sizes for j in range(1, 7)},
        "Invalid citation strata",
    )
    require(
        len(s) == 610
        and set(zip(s.team_size, s.pub_year))
        == {(i, y) for i in sizes for y in range(1954, 2015)},
        "Invalid sensitivity grid",
    )
    for frame in (t, b, s):
        require(
            np.isfinite(frame.to_numpy(dtype=float)).all(), "Non-finite table values"
        )
        require(
            (frame.n > 0).all() and (frame.n % 1 == 0).all(), "Invalid paper counts"
        )
    for vals in [t.d_pct, t.sample_pct, t.pct_lo, t.pct_hi, b.d_pct]:
        require(vals.between(0, 100).all(), "Percentile outside [0, 100]")
    for col in ("d", "pct", "c"):
        require((t[col + "_lo"] <= t[col + "_hi"]).all(), f"Reversed {col} interval")
    require(
        (t.c_lo >= 1).all() and (t.d_lo >= -1).all() and (t.d_hi <= 1).all(),
        "Interval outside the measured domain",
    )
    by_size = b.groupby("team_size")
    np.testing.assert_array_equal(by_size.n.sum(), t.n)
    reweighted = (b.n * b.mean_d).groupby(b.team_size).sum() / by_size.n.sum()
    np.testing.assert_allclose(reweighted, t.mean_d, rtol=1e-8, atol=1e-11)
    for name, expected in (("uncertainty", 10), ("band_ranks", 60)):
        require(
            len(pd.read_csv(folder / (name + ".csv"))) == expected,
            f"Unexpected row count in {name}",
        )
    for name in ("teams", "bands"):
        got = pd.read_csv(folder / (name + ".csv"))
        ref = pd.read_csv(folder / (name + "_ref.csv"))
        require(list(got) == list(ref), f"Unexpected columns in {name}")
        np.testing.assert_allclose(got, ref, rtol=1e-8, atol=1e-11)
        if raw:
            from agent import validate

            validate((folder / (name + ".sql")).read_text(), ref)
    if raw:
        check_ranks(t, b)
    facts = claims(folder)
    require(read("checked_claims.json") == facts, "Stale checked statements")
    review = read("review.json")
    for group in ["support", "qualify"]:
        items = review.get(group)
        require(
            isinstance(items, list) and items, f"Missing review selections in {group}"
        )
        for item in items:
            require(
                item["id"] in facts and facts[item["id"]] == item["text"],
                f"Unknown or changed claim in {group}",
            )
    comparisons = evidence(folder)
    require(comparisons == read("evidence.json"), "Stale evidence snapshot")
    print(
        "PASS 320 SQL cells, 10 weighted reconstructions, 610 year cells, evidence and review references"
    )
    if raw:
        print(
            "PASS saved SQL executed again in isolation, 70 ranks and 20 rank endpoints checked against full W"
        )
    for line in facts.values():
        print(line)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", type=Path, default=HERE / "results")
    p.add_argument("--raw", action="store_true")
    args = p.parse_args()
    verify(args.inputs, args.raw)
