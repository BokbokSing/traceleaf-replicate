"""Run a scientist, executable-query writer, independent calculation and audit."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from authors import ROOT
from engine.harness import Run, save
from engine.isolation import execute

HERE = Path(__file__).resolve().parent
PRIMER = (HERE / "protocol.md").read_text()
SCHEMA = """DuckDB view papers has columns team_size INTEGER, citations INTEGER, disruption DOUBLE (D), age DOUBLE (reference age in years), popularity DOUBLE (reference popularity). Each row is a paper. No nulls. Avoid unnecessary joins. Use only this view."""
GROUPS = ["team_size", "n", "mean_d", "mean_c", "age_mean", "pop_median", "high_d", "high_c"]
STRATA = ["team_size", "band", "n", "mean_d"]
WORKER = """
import duckdb,json
c=duckdb.connect(config=dict(threads=1,memory_limit='1400MB',preserve_insertion_order=False))
c.execute("set allowed_paths=['/inputs/papers.parquet']")
c.execute("create view papers as from '/inputs/papers.parquet'")
c.execute("set enable_external_access=false")
c.execute('set lock_configuration=true')
sql=SQL_TEXT
if not sql.lstrip().lower().startswith(('select','with')):raise ValueError('One SELECT or WITH expected. No commentary.')
statements=c.extract_statements(sql)
if len(statements)!=1 or not str(statements[0].type).endswith('SELECT'): raise ValueError('Expected a single SELECT.')
res=c.sql(sql)
print(json.dumps(dict(columns=list(res.columns),rows=res.limit(101).fetchall()),allow_nan=False))
"""


def compute(sql):
    out = execute(
        WORKER.replace("SQL_TEXT", repr(sql)),
        {"papers.parquet": ROOT / "papers.parquet"},
        memory_mb=6100,
        seconds=65,
        out_bytes=100000,
    )
    data = json.loads(out)
    return pd.DataFrame(data["rows"], columns=data["columns"])


def validate(sql, reference):
    d = compute(sql)
    columns = list(reference)
    if set(d) != set(columns) or len(d) != len(reference):
        raise ValueError(
            f"Required exactly {columns} and {len(reference)} rows. Got {list(d)}, {len(d)} rows."
        )
    d = (
        d[columns]
        .sort_values(["team_size", "band"] if "band" in columns else "team_size")
        .reset_index(drop=True)
    )
    for k in columns:
        try:
            eq = np.allclose(d[k].astype(float), reference[k], rtol=1e-8, atol=1e-11)
        except (TypeError, ValueError):
            eq = False
        if not eq:
            raise ValueError(
                f"{k} does not match an independent numerical check. Verify filters, ties and units."
            )
    return d


def design(run):
    spec = run.structured(
        "Study designer",
        PRIMER
        + "\n"
        + SCHEMA
        + """
Plan a reproduction grounded in these sources. Give JSON with keys:
question (string), hypotheses (list), method (string describing the primary and stratified statistics),
checks (list), limitations (list), including one possible discrepancy that would narrow the claim. Do not claim to have observed results.""",
        {"question": str, "hypotheses": list, "method": str, "checks": list, "limitations": list},
        limit=2100,
    )
    save(run.folder / "plan.json", spec)
    return spec


def generate(where):
    run = Run(where)
    plan = design(run)
    req = (
        PRIMER
        + "\n"
        + SCHEMA
        + "\nPlan: "
        + json.dumps(plan)
        + "\nReturn exactly one executable DuckDB SELECT statement, no comments, headings, Markdown or other text."
    )
    goals = {
        "teams": """For team sizes 1 through 10, report team_size, n, mean_d, mean_c, age_mean, pop_median, high_d, high_c.
high_d and high_c are fractions, not percentages, meeting or exceeding their respective 95th percentile thresholds (quantile_cont) determined over the entire papers view including sizes outside 1..10. One row per team size, ascending. Keep full precision.""",
        "bands": """Using the six citation bands, compute mean disruption and size of each team_size by band cell (1–10 authors).
Return exactly team_size, band (integer labels 1 to 6 for 1, 2-9, 10-23, 24-52, 53-83, >=84 citations respectively), n, mean_d. Order by team_size, band. Keep full precision.""",
    }
    for name, prompt in goals.items():
        reference = pd.read_csv(ROOT / (name + "_ref.csv"))
        sql, table = run.build(
            "Scientific analyst",
            req + "\n" + prompt,
            name + ".sql",
            lambda s: validate(s, reference),
            limit=2300,
        )
        table.to_csv(where / (name + ".csv"), index=False)
        run.emit("Validation", f"{name}: all {table.size} cells agree with NumPy", rows=len(table))
    save(where / "run.json", dict(model=run.model, estimated_usd=run.spent))
    print("Generated and validated", where)


def review(where):
    run = Run(where)
    from evidence import claims

    facts = claims(where)
    save(where / "checked_claims.json", facts)
    obj = run.structured(
        "Evidence reviewer",
        PRIMER
        + "\nVerified statements:\n"
        + json.dumps(facts)
        + """
Use the supplied verified statements to choose the strongest supporting and qualifying evidence.
Return keys support (list of statement IDs), qualify (list of statement IDs), caveats (list of methodological limitations), next_test (a string describing a proposed study).
Do not paraphrase the results, recalculate, or introduce new findings. IDs only in support and qualify.""",
        {"support": list, "qualify": list, "caveats": list, "next_test": str},
        limit=1500,
    )
    for name in ("support", "qualify"):
        if not obj[name] or not all(k in facts for k in obj[name]):
            raise ValueError("Invalid evidence reference")
        obj[name] = [dict(id=k, text=facts[k]) for k in obj[name]]
    save(where / "review.json", obj)
    events = [json.loads(line) for line in (where / "events.jsonl").read_text().splitlines()]
    save(
        where / "run.json",
        dict(
            model=run.model, estimated_usd=round(sum(i.get("estimated_usd", 0) for i in events), 8)
        ),
    )
    print("Review ready")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["generate", "review"])
    parser.add_argument("--out", type=Path, default=HERE / "runs" / "live")
    args = parser.parse_args()
    (generate if args.action == "generate" else review)(args.out)
