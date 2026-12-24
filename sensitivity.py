"""Alternate corpus check. Publication windows and populations differ from W."""

import duckdb
from authors import ROOT
from download import FILE


def main():
    con = duckdb.connect(
        config={"threads": 3, "memory_limit": "1500MB", "preserve_insertion_order": False}
    )
    con.sql("from read_parquet(?)", params=[str(FILE)]).create_view("scisci")
    print(con.sql("describe scisci").fetchall()[:10], flush=True)
    print(
        con.sql(
            "select doctype,count(*) from scisci group by doctype order by 2 desc limit 8"
        ).fetchall(),
        flush=True,
    )
    frame = con.sql("""
    SELECT year AS pub_year, team_size, count(*) AS n,
           sum(disruption) AS sum_d, sum(citation_count) AS sum_c
    FROM scisci
    WHERE year BETWEEN 1954 AND 2014 AND team_size BETWEEN 1 AND 10
        AND lower(doctype)='article' AND NOT is_retracted
        AND citation_count>0 AND reference_count>0
        AND isfinite(disruption) AND disruption BETWEEN -1 AND 1
    GROUP BY 1,2 ORDER BY 1,2
    """).df()
    if frame.empty:
        raise ValueError("Check document-type codes and inclusion rules.")
    print(frame.tail(), len(frame), int(frame.n.sum()), flush=True)
    frame.to_csv(ROOT / "sensitivity.csv", index=False)


if __name__ == "__main__":
    main()
