"""Independent NumPy implementation with exact empirical ranks and sensitivity checks."""

import json

import numpy as np
import pandas as pd
from authors import ROOT
from scipy import stats


def main():
    w = np.load(ROOT / "w.npy", mmap_mode="r")
    d = np.array(w["disruption"])
    c = np.array(w["citations"])
    sizes = w["team_size"]
    if not (np.isfinite(d).all() and np.max(np.abs(d)) <= 1 and np.min(c) > 0):
        raise ValueError("Unexpected matrix values")
    bins = np.quantile(c, [0.1, 0.5, 0.75, 0.90, 0.95])
    if list(bins) != [1, 10, 24, 53, 84]:
        raise ValueError("Published citation cut points did not match")
    ranks = np.sort(d)
    cutoff_d, cutoff_c = np.quantile(d, 0.95), bins[-1]
    rng = np.random.default_rng(20261223)
    ref = rng.choice(d, 10000, replace=False)

    def rank(x):
        left, right = np.searchsorted(ranks, x, "left"), np.searchsorted(ranks, x, "right")
        return (left + right + int(left != right)) * 50 / len(d)

    teams, bands, aux = [], [], []
    br = []
    for n in range(1, 11):
        a = w[sizes == n]
        v = a["disruption"]
        team_avg = v.mean()
        teams.append(
            (
                n,
                len(a),
                team_avg,
                a["citations"].mean(),
                a["age"].mean(),
                np.median(a["popularity"]),
                np.mean(v >= cutoff_d),
                np.mean(a["citations"] >= cutoff_c),
            )
        )
        # Faithful 50 draws at 10% of cell size, with replacement, as in the released notebook.
        estimates = np.empty((50, 2))
        for b in range(len(estimates)):
            ix = rng.integers(len(v), size=len(v) // 10)
            estimates[b] = [v[ix].mean(), a["citations"][ix].mean()]
        lo, hi = np.percentile(estimates, [2.5, 97.5], axis=0)
        aux.append(
            [
                n,
                rank(team_avg),
                stats.percentileofscore(ref, team_avg),
                lo[0],
                hi[0],
                rank(lo[0]),
                rank(hi[0]),
                lo[1],
                hi[1],
            ]
        )
        levels = np.searchsorted([2, 10, 24, 53, 84], a["citations"], side="right") + 1
        for j in range(1, 7):
            vals = v[levels == j]
            bands.append([n, j, len(vals), vals.mean()])
            br.append([n, j, rank(vals.mean())])
    pd.DataFrame(
        teams, columns="team_size n mean_d mean_c age_mean pop_median high_d high_c".split()
    ).to_csv(ROOT / "teams_ref.csv", index=False)
    pd.DataFrame(bands, columns="team_size band n mean_d".split()).to_csv(
        ROOT / "bands_ref.csv", index=False
    )
    pd.DataFrame(br, columns="team_size band d_pct".split()).to_csv(
        ROOT / "band_ranks.csv", index=False
    )
    pd.DataFrame(
        aux, columns="team_size d_pct sample_pct d_lo d_hi pct_lo pct_hi c_lo c_hi".split()
    ).to_csv(ROOT / "uncertainty.csv", index=False)
    meta = dict(
        total=len(d),
        included=int(sum(t[1] for t in teams)),
        cutoff_d=float(cutoff_d),
        cutoff_c=float(cutoff_c),
        zero_size=int(np.sum(sizes == 0)),
        larger=int(np.sum(sizes > 10)),
        seed=20261223,
    )
    (ROOT / "meta.json").write_text(json.dumps(meta, indent=2))
    print(meta, flush=True)


if __name__ == "__main__":
    main()
