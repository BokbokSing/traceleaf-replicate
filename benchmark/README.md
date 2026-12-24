# External checks and workflow artwork

The 120 values in [published.csv](published.csv) come from the Source Data for Wu, Wang & Evans, [Nature 566, 378–382 (2019)](https://doi.org/10.1038/s41586-019-0941-9). They enter only after the study tables are verified. They play no role in the analyst prompt, the SQL repair loop or the NumPy reference. The comparison uses the study's full-precision estimates and the precision in the workbooks.

| Workbook | Sheet | Measures in rows 2–11 | Team size |
|---|---|---|---|
| [Fig. 2](https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-019-0941-9/MediaObjects/41586_2019_941_MOESM4_ESM.xlsx) | a_main | B citations, C disruption rank | D |
| Fig. 2 | d | B citation ratio, C disruption ratio | D |
| [Fig. 3](https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-019-0941-9/MediaObjects/41586_2019_941_MOESM5_ESM.xlsx) | a | B–G disruption ranks in citation bands 1–6 | H |
| [Fig. 4](https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-019-0941-9/MediaObjects/41586_2019_941_MOESM6_ESM.xlsx) | a_main | B reference age, C reference popularity | D |

To check the transcription, place the three original workbooks in one directory under the publisher's file names. Run the following from the repository root. The optional extractor checks SHA-256 against [extract.py](extract.py), validates team order and reads saved values. Offline report generation needs only the CSV.

```bash
python -m pip install openpyxl==3.1.5
python benchmark/extract.py /path/to/workbooks /tmp/published-check.csv
cmp benchmark/published.csv /tmp/published-check.csv
```

For each measure, the mean absolute error is the unweighted mean over ten team sizes or over all sixty team and band pairs. The publication check concerns point estimates only. Compare the pointwise differences before drawing conclusions about the source of a discrepancy.

The [W profile](w_profile.json) records the full population size, zero-D count and citation medians by team size. After decoding the authors' data, run `python comparison.py` to check these diagnostics against the local Parquet file.

[workflow.pdf](workflow.pdf) contains the upper workflow panel from the project's own `TraceLeaf-Audited.pdf`, page 2 (source SHA-256 `add07e499d5a50e00eb4343e08a9fbbe24755f352a66e901053d51a6efef93da`). The PDF crop spans (10, 40) to (586, 246) points from the upper left. In the report copy, the evidence box reads “Collect checked tables” because the separate review command builds the eight statements. The report places the vector artwork on page 2. All quantitative figures are plotted from tables in the repository. If the artwork changes, replace the cropped panel, regenerate the report and check the manifest and page layout.
