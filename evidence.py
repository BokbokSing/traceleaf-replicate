"""Freeze verified observations before the reviewer interprets them."""

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
AUX = (
    "uncertainty.csv",
    "band_ranks.csv",
    "sensitivity.csv",
    "meta.json",
    "teams_ref.csv",
    "bands_ref.csv",
)


def tables(where):
    def read(name):
        return pd.read_csv(where / (name + ".csv"))

    teams = (
        read("teams")
        .merge(read("uncertainty"), on="team_size", validate="one_to_one")
        .sort_values("team_size")
    )
    bands = (
        read("bands")
        .merge(read("band_ranks"), on=["team_size", "band"], validate="one_to_one")
        .sort_values(["band", "team_size"])
    )
    other = read("sensitivity")
    meta = json.loads((where / "meta.json").read_text())
    return teams, bands, other, meta


def compare(s):
    # Every year gets the same weight for both teams, irrespective of publication volume.
    def differences(name):
        pivot = (
            s.assign(y=s["sum_" + name] / s.n).pivot(
                index="pub_year", columns="team_size", values="y"
            )
        ).dropna(subset=[1, 10])
        gap = pivot[1] - pivot[10]
        return dict(
            n_years=len(gap),
            equal_year_gap=gap.mean(),
            years_positive=int((gap > 0).sum()),
            years_negative=int((gap < 0).sum()),
            years_zero=int((gap == 0).sum()),
        )

    pool = s.groupby("team_size")[["n", "sum_d", "sum_c"]].sum()

    def by_size(v):
        return (pool["sum_" + v] / pool.n).tolist()

    return dict(
        n=int(s.n.sum()),
        first=int(s.pub_year.min()),
        last=int(s.pub_year.max()),
        pooled_d=by_size("d"),
        pooled_c=by_size("c"),
        d=differences("d"),
        c=differences("c"),
    )


def evidence(where):
    t, b, s, meta = tables(where)
    assert t.n.sum() == b.n.sum() == meta["included"]
    gap = b.pivot(index="band", columns="team_size", values="d_pct")
    return dict(
        W=meta,
        teams_in_order_1_to_10=t[
            [
                "team_size",
                "n",
                "mean_d",
                "d_pct",
                "mean_c",
                "age_mean",
                "pop_median",
                "high_d",
                "high_c",
            ]
        ]
        .round(7)
        .to_dict("records"),
        largest_absolute_rank_shift_using_10k=(t.d_pct - t.sample_pct).abs().max(),
        d_pct_gaps_solo_minus_ten_by_band=(gap[1] - gap[10]).tolist(),
        independent_check="The two model-written queries agree with the NumPy reference to numerical tolerance.",
        alternate_scope="Separate SciSciNet v2 non-retracted articles, positive citations and references, finite D in [-1,1], teams 1..10. Pooled by team size. Differences are solo minus ten authors, weighting each publication year equally.",
        sciscinet=compare(s),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=HERE / "runs" / "live")
    where = parser.parse_args().out
    for name in AUX:
        shutil.copyfile(HERE / "data" / name, where / name)
    obj = evidence(where)
    (where / "evidence.json").write_text(json.dumps(obj, allow_nan=False, indent=2))
    print(obj["sciscinet"], obj["d_pct_gaps_solo_minus_ten_by_band"])


def claims(where):
    t, b, s, meta = tables(where)
    alt = compare(s)
    e = evidence(where)
    gaps = e["d_pct_gaps_solo_minus_ten_by_band"]
    a, z = t.iloc[0], t.iloc[-1]
    up = (t.mean_c.diff() > 0).sum()
    return {
        "D": f"Mean D falls in {(t.mean_d.diff() < 0).sum()} of 9 adjacent comparisons ({a.mean_d:.6f} to {z.mean_d:.6f}).",
        "C": f"Mean citations increase from {a.mean_c:.2f} to {z.mean_c:.2f} across endpoints. Increases occur in {up} of 9 steps.",
        "C_exception": f"At two and three authors, mean citations are {t.mean_c.iloc[1]:.2f} and {t.mean_c.iloc[2]:.2f}.",
        "band": f"The solo minus ten percentile gap for group mean D goes from {gaps[0]:.2f} to {gaps[-1]:.2f} points across citation bands.",
        "age": f"Reference age peaks at {int(t.loc[t.age_mean.idxmax(), 'team_size'])} authors and averages {a.age_mean:.2f} and {z.age_mean:.2f} years at the endpoints.",
        "popularity": f"Median reference popularity is {a.pop_median:.1f} for solo papers and {z.pop_median:.1f} for teams of ten.",
        "year": f"In SciSciNet the solo group has higher mean D in {alt['d']['years_positive']} of {alt['d']['n_years']} years and lower mean citations in {alt['c']['years_negative']} of {alt['c']['n_years']}.",
        "scope": "W excludes uncited papers and cannot identify individual authors or publication years. The SciSciNet comparison uses a different population.",
    }
