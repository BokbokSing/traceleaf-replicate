# Team size and disruption

[Four-page report](report/Team_size_and_disruption.pdf) · [Watch the demo](https://bokboksing.github.io/traceleaf-demo/watch/replicate/) · [Architecture](docs/architecture.png) · [Rebuild offline](#rebuild-from-included-results)

**Question.** How does the size of a research team relate to disruption, citation impact and the literature it builds on?

[View the plots](report/figures) · [Inspect the measured aggregates](results) · [Read the protocol](protocol.md)

![Disruption and attention by team size](report/figures/01_disruption_attention.png)

This computational reproduction covers selected article statistics in Figures 2a, 2d, 3a and 4a of [Wu, Wang and Evans, *Large teams develop and small teams disrupt science and technology*, Nature 566, 378–382 (2019)](https://doi.org/10.1038/s41586-019-0941-9). The authors released paper-level measures and their analysis notebook through the [project website](https://lingfeiwu.github.io/smallTeams/). The separate [SciSciNet v2](https://northwestern-cssi.github.io/sciscinet/) sensitivity analysis addresses publication-year composition.

## What reproduced

The released W matrix contains 24,174,022 observations. Of these, 23,573,988 have one to ten authors. Mean disruption falls in all nine adjacent comparisons. Mean citation count rises in eight and falls from two to three authors. The solo-minus-ten difference in the percentile of mean disruption increases from 5.81 points for papers cited once to 76.71 points for papers cited at least 84 times. Mean reference age peaks at three authors. Median reference popularity rises from 47 to 68 between the endpoints.

These are observational comparisons. Team size, field, period and collaboration choices may covary. The matrix has positive citations, precomputed D and no author identifiers. The work does not reconstruct D from a raw citation graph, follow the same individuals over time, or reproduce patent and software analyses. The alternate sample has different coverage and may overlap with W.

## Reading the report

Page 1 asks whether disruption and citations change together. Page 2 shows how the two computational paths meet, then compares the verified estimates with the published points. Page 3 examines citation bands and both upper tails. Page 4 examines reference choices and a secondary within-year analysis.

The SQL checks and publication comparison answer different questions. The first test is computational agreement on shared inputs. After it passes, the report compares 120 point estimates with [Nature Source Data](benchmark/README.md). For Figure 2a the mean absolute errors are 0.333 percentile points for disruption and 0.038 citations per paper. The largest band discrepancy is 6.90 percentile points for teams of five in the 2–9 citation band. Its cause remains unresolved. The notebook uses mean citations while the published caption states a median. We report the mean and give median endpoints as a check.

Inspect [pointwise differences](report/comparison.csv), [errors by measure](report/errors.csv) and the [file hashes](report/manifest.json). Matplotlib draws the five quantitative figures. The PDF uses pypdf to include the study workflow from the design figure. It is a static report. A separate interactive experiment in TraceLeaf used a copy of the yearly sensitivity table.

## Following one result

![Study protocol, SQL generation, shared data, reference calculation, claim review and comparison with published values.](docs/architecture.png)

The [study plan](results/plan.json), [SQL for team sizes](results/teams.sql), [SQL for citation bands](results/bands.sql) and [review selections](results/review.json) record the model's contributions. The study protocol, decoding, reference computations, checks and report layout are supplied in code.

1. **Computation.** A DuckDB query computes mean disruption for each team size. [Independent reference code](reference.py) also computes these means and ranks each mean against all 24,174,022 disruption scores. Both implementations share the authors' decoded input. An error in that input could affect both.
2. **Verification.** The 10 team sizes give 10 × 8 table entries. The 6 citation bands give 60 × 4 entries. All 320 entries agree within tolerance, including grouping keys. The [verifier](verify.py) can also recount ties and lower values for each rank using the full input.
3. **Comparison with the paper.** The left plot in the design figure shows the published series and the right plot shows the project estimates. The 120 [pointwise comparisons](report/comparison.csv) use a separate benchmark. The rank error for Fig. 2a is measured in percentile points. The citation error uses mean citations per paper.

The [shared engine](engine) is vendored from the same codebase as [TraceLeaf Explore](https://github.com/BokbokSing/traceleaf-explore). Each repository runs independently. The report uses Matplotlib. The interactive charts in Explore use a separate JavaScript rendering path.

## Rebuild from included results

The report and offline checks work without a key, raw downloads, a database server or access to the other coding project. Python 3.12 was tested.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python verify.py
python -m unittest -v test_verify test_report test_submission
python report.py --dest rebuilt
```

If ensurepip is missing, a host installation of pip can bootstrap the environment with `python3 -m venv --without-pip .venv` and `python3 -m pip --python .venv install pip -r requirements.txt`. The offline verifier checks table dimensions, unique group keys, finite values, interval ordering, and reviewed claim references. Regression tests introduce defects in temporary copies. The PDF contains a checked narrative for this study. Review the prose before applying the script to any other snapshot.

## Reproduce from the source tables

Use a trusted local Linux machine with bubblewrap, util-linux prlimit, working user namespaces, and a dedicated virtual environment. Allow room for downloads, temporary byte ranges and decoded tables. The SciSciNet file alone takes about 5.26 GB and uses roughly twice that during assembly. The staged source files are ignored by Git. A fresh local directory avoids collisions with previous work.

```bash
python authors.py
python decode.py
python reference.py
python verify.py --raw
python comparison.py
python download.py
python sensitivity.py
```

1. `authors.py` fetches the [authors’ main-figure archive](https://www.dropbox.com/s/tb8ofxji7wr1pdy/SmallTeam_DataForMainFigures.zip?dl=0). `decode.py` checks SHA-256, then decodes a strict numeric subset of the published record format. It never unpickles the archive or executes its contents. The paper matrix becomes a structured NumPy array and Parquet file. The separate D distribution file is outside this reconstruction.
2. `reference.py` uses NumPy and SciPy to calculate an independent reference, including quantiles, band ranks, and the seeded resampling ranges. See [the released source notebook](https://www.dropbox.com/s/2k9sqq9nhnxstjy/SmallTeam_CodeForMainFigures.ipynb?dl=0) and the cell mapping in the protocol. The notebook was inspected as text. The analysis uses full empirical percentile ranks and a seeded 10,000-row sensitivity check in place of an unseeded rank sample. Figure 2d shows the two upper-tail ratios for all ten team sizes. Figure 4a uses point estimates.
3. `verify.py --raw` reruns the two archived SQL programs on the local Parquet file inside an isolated DuckDB process. It compares all 80 team-table and 240 band-table cells with independent reference outputs, with relative tolerance 1e−8 and absolute tolerance 1e−11. Checks also reconcile the pooled and stratified averages. A separate pass counts observations below and tied at each of 70 group means and 20 disruption interval endpoints against the full decoded distribution. This checks rank conversion. It does not repeat the bootstrap draws. This verifies the computation on the decoded input. It cannot detect errors shared by the original data and both downstream calculations.
4. `download.py` fetches a specific generation of the [SciSciNet paper table](https://storage.googleapis.com/sciscinet-neo/v2/sciscinet_papers.parquet) and verifies CRC32C. `sensitivity.py` filters and aggregates 33,839,943 articles into 610 year-by-size cells. The analysis compares solo and ten-author groups within year, weighting each year equally. A secondary check uses years with at least 1,000 papers in both endpoint groups. These sensitivity checks are exploratory.

To rebuild the evidence from newly computed reference and sensitivity data while retaining the recorded model queries and reviews, use a fresh directory.

```bash
mkdir -p runs
cp -r results runs/local-recheck
python evidence.py --out runs/local-recheck
python verify.py --inputs runs/local-recheck --raw
python report.py --inputs runs/local-recheck --dest rebuilt-from-data
```

## Run the agents again

The following optional workflow makes paid calls. Provide `OPENAI_API_KEY` privately through the environment. The default model is `gpt-5.4-mini`. The backend uses the Responses API with storage disabled. It sends the protocol, schema, plans, repair diagnostics and aggregate evidence to the model. The row-level archive remains local. A shared SQLite ledger reserves estimated costs under a default cumulative 15 USD ceiling, configurable downward through `RUN_BUDGET_USD`. The provider’s billing dashboard determines actual spend.

```bash
python agent.py generate --out runs/fresh
python evidence.py --out runs/fresh
python agent.py review --out runs/fresh
python verify.py --inputs runs/fresh --raw
python report.py --inputs runs/fresh --dest report-fresh
```

The local `engine/` contains the same harness source as TraceLeaf, copied for independent use. This command-line pipeline has its own roles, prompts, SQL checks and evidence records. It never calls the interactive web workflow. Matplotlib and the report script generate the plots and PDF from checked tables. A study designer translates the human-specified [protocol](protocol.md) into a [plan](results/plan.json). A scientific analyst writes [team](results/teams.sql) and [band](results/bands.sql) queries. The runtime permits one SELECT per query, disables external database access, limits resources, and passes execution errors or numerical discrepancies back for repair. The analyst sees the schema and targets, while the independent validator holds the reference numbers. A final reviewer selects [checked statements](results/checked_claims.json) and records caveats and a proposed next test in [review.json](results/review.json). New generations may vary or fail validation. Reports use computed tables, and a failed check stops publication.

## Evidence and decisions

- [Run trace](results/events.jsonl) and [cost estimate](results/run.json) record the study run and its review iterations. Early free-text reviews confused a sign change with a trend reversal and confused percentile ranks with threshold shares. The final review uses statement identifiers resolved to calculated text. Free-text methodological suggestions still require human review. The report uses the verified statistics directly.
- [Teams](results/teams.csv), [citation bands](results/bands.csv), [resampling ranges](results/uncertainty.csv), [rank transformation](results/band_ranks.csv) and [year totals](results/sensitivity.csv) support every reported figure.
- The original main-figure archive had SHA-256 `fa7a9fce4f6181d8748373a3ced646c5215c37b1433277120eee72b7cb5e498e`. The inspected notebook had SHA-256 `35246f748b8daa56069e3d854a9d107a9b723a8154785faf554aef98ec4bedf7`. The SciSciNet object has generation `1748814280324362` and CRC32C `4CLV6w==`. External download links or access conditions may change.
