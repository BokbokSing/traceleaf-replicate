"""Rebuild the four-page article reproduction and the publisher comparison offline."""

import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import matplotlib
from pypdf import PdfReader, PdfWriter, Transformation

from comparison import BENCH, MEASURES, compare_published
from evidence import HERE, compare, tables
from verify import verify

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.textpath import TextToPath
from matplotlib.transforms import Bbox

W, H, M = 612, 792, 52
WIDTH = W - 2 * M
INK, SOFT = "#181918", "#404343"
GREEN, BERRY, GRAY = "#006c40", "#96224e", "#55595a"
TITLE = "Team size, disruption and citation impact"
PAPER = "https://doi.org/10.1038/s41586-019-0941-9"
MATRIX = "https://lingfeiwu.github.io/smallTeams/"
OTHER = "https://northwestern-cssi.github.io/sciscinet/"
FONT = TextToPath()
plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans"],
        "svg.hashsalt": "traceleaf-study",
        "font.size": 9,
        "text.color": INK,
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": INK,
        "axes.linewidth": 0.6,
        "axes.edgecolor": GRAY,
        "axes.axisbelow": True,
        "xtick.color": SOFT,
        "ytick.color": SOFT,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "legend.frameon": False,
        "axes.unicode_minus": True,
    }
)


def text(x, y, value, size=11.6, bold=False, italic=False, sans=False, color=INK, **kw):
    return plt.gcf().text(
        x / W,
        1 - y / H,
        value,
        va="top",
        fontsize=size,
        family="DejaVu Sans" if sans else "STIXGeneral",
        weight="bold" if bold else "normal",
        style="italic" if italic else "normal",
        color=color,
        **kw,
    )


def prose(y, paragraph, *, caption=False, x=M, width=WIDTH):
    size, leading = (10, 12.4) if caption else (11.8, 15.3)
    prop = FontProperties(family="STIXGeneral", size=size)
    lines = []
    current = ""
    for word in paragraph.split():
        candidate = (current + " " + word).strip()
        if (
            current
            and FONT.get_text_width_height_descent(candidate, prop, False)[0]
            > width - 1
        ):
            lines.append(current)
            current = word
        else:
            current = candidate
    lines.append(current)
    for line in lines:
        text(x, y, line, size, color=SOFT if caption else INK)
        y += leading
    return y


def section(y, heading):
    text(M, y, heading, 15.7, bold=True)


def begin(title, large=False):
    plt.figure(figsize=(W / 72, H / 72), facecolor="white")
    text(M, 44, title, 26 if large else 21.5, bold=True)


def finish(pdf):
    pdf.savefig(plt.gcf())
    plt.close()


def panel(x, y, w, h, title, years=False):
    axis = plt.gcf().add_axes((x / W, 1 - (y + h) / H, w / W, h / H))
    axis.set_title(title, loc="left", fontsize=9.2, fontweight="bold", pad=8)
    axis.set_axisbelow(True)
    axis.grid(axis="y", color="#dfe2e0", linewidth=0.5)
    if years:
        axis.set_xticks([1954, 1970, 1985, 2000, 2014])
        axis.set_xlim(1952, 2016)
        axis.set_xlabel("Publication year", labelpad=4, fontsize=8.6)
    else:
        axis.set_xticks(range(1, 11))
        axis.set_xlim(0.75, 10.25)
        axis.set_xlabel("Authors per paper", labelpad=4, fontsize=8.6)
    return axis


def export(dest, name, y1, y2):
    span = Bbox.from_extents(
        (M - 10) / 72, (H - y2) / 72, (W - M + 10) / 72, (H - y1) / 72
    )
    for suffix in [".png", ".pdf", ".svg"]:
        plt.gcf().savefig(
            dest / (name + suffix),
            bbox_inches=span,
            dpi=600,
            metadata={"CreationDate": None}
            if suffix == ".pdf"
            else ({"Date": None} if suffix == ".svg" else None),
        )


def series(ax, data, key, color, lo=None, hi=None):
    x = data.team_size
    if lo:
        ax.fill_between(x, data[lo], data[hi], color=color, alpha=0.18, linewidth=0)
    ax.plot(
        x, data[key], lw=1.55, color=color, marker="o", ms=3.6, mec="white", mew=0.55
    )


def heading_table(y, mae):
    for j, (key, stats) in enumerate([("", None), *mae.iterrows()]):
        if j == 0:
            row = (
                "Original panel",
                "Measure",
                "Points",
                "MAE",
                "Largest error",
                "Unit",
            )
        else:
            label, panel_id, unit = MEASURES[key]
            row = (
                panel_id,
                label,
                str(int(stats.n)),
                f"{stats.mae:.4f}",
                f"{stats.max_abs_error:.4f}",
                unit,
            )
        for k, (value, pos) in enumerate(zip(row, [M, M + 77, 316, 368, 454, 469])):
            text(
                pos,
                y + 16.3 * j,
                value,
                8.1,
                bold=j == 0,
                sans=True,
                ha="right" if k in [2, 3, 4] else "left",
            )
    for yy, lw in [(y - 5, 0.75), (y + 12.5, 0.45), (y + 129, 0.75)]:
        plt.gcf().add_artist(
            Line2D([M / W, 1 - M / W], [1 - yy / H] * 2, linewidth=lw, color=GRAY)
        )


def main_finding(pdf, figures, t, m, mae):
    one, ten = t.iloc[0], t.iloc[-1]
    info = json.loads((BENCH / "w_profile.json").read_text())
    if info["n"] != m["total"]:
        raise ValueError("Incompatible W diagnostic sample")
    med = info["citation_medians_by_team_size"]
    begin(TITLE, True)
    text(
        M,
        80,
        "A computational reproduction of selected article results from Wu, Wang and Evans (2019)",
        12.2,
        italic=True,
    )
    prose(
        114,
        f"Do larger teams receive more citations even as their work becomes less disruptive? Among {m['included']:,} cited articles with one to ten authors, mean disruption fell at every step in team size. Mean citations rose in eight of the nine comparisons. The exception was the move from two authors to three.",
    )
    section(188, "What the two measures capture")
    prose(
        214,
        "The disruption score D measures how later papers cite an article and its predecessors. A higher score indicates that later work more often cites the article without citing its predecessors. A citation count measures attention. The two measures can move in opposite directions.",
    )
    left = panel(79, 306, 208, 153, "a   Percentile of mean disruption")
    right = panel(345, 306, 208, 153, "b   Mean citations per paper")
    series(left, t, "d_pct", GREEN, "pct_lo", "pct_hi")
    series(right, t, "mean_c", BERRY, "c_lo", "c_hi")
    left.set(ylim=(30, 92), yticks=[30, 45, 60, 75, 90])
    right.set(ylim=(20, 32), yticks=[20, 23, 26, 29, 32])
    export(figures, "01_disruption_attention", 280, 499)
    prose(
        505,
        "Figure 1. Team size and citation patterns (original Fig. 2a). Each point represents one team size. Shading spans the 2.5th to 97.5th percentiles of 50 resampled means. Each draw samples 10% of the group with replacement. Panel a converts the mean and interval endpoints to ranks in the full distribution of D.",
        caption=True,
    )
    prose(
        566,
        f"Mean D fell from {one.mean_d:.6f} for solo papers to {ten.mean_d:.6f} for teams of ten. The corresponding percentile ranks were {one.d_pct:.2f} and {ten.d_pct:.2f}. D was exactly zero for {100 * info['zero_d'] / info['n']:.2f}% of papers, so a small change in a group mean near zero can move its rank substantially.".replace(
            "-0.", "−0."
        ),
    )
    prose(
        623,
        f"Solo papers received {one.mean_c:.2f} citations on average, compared with {ten.mean_c:.2f} for teams of ten. Two-author papers averaged {t.mean_c.iloc[1]:.2f} citations and three-author papers {t.mean_c.iloc[2]:.2f}. The published caption says median. I followed the authors’ code and used means. The endpoint medians were {med[0]:.0f} and {med[-1]:.0f}.",
    )
    prose(
        693,
        f"Across the ten team sizes, the mean absolute differences from the published source data were {mae.loc['rank', 'mae']:.3f} percentile points for disruption and {mae.loc['citations', 'mae']:.3f} citations per paper. The largest rank difference was {mae.loc['rank', 'max_abs_error']:.2f} points, for four authors.",
    )
    finish(pdf)


def method(pdf, m, mae, detail):
    begin("How closely do the estimates agree?")
    prose(
        86,
        f"The authors released a Web of Science matrix of {m['total']:,} cited papers with disruption scores already calculated. I excluded {m['zero_size']:,} rows with zero recorded authors and {m['larger']:,} with more than ten from team comparisons. The full matrix supplies the percentile distribution and both upper-tail thresholds.",
    )
    # A vector extract of the supplied diagram is merged into this space below.
    prose(
        341,
        "Figure 2. Black boxes denote model roles. The review command builds eight statements from the assembled tables. The reviewer selects IDs in a separate model call. After checking the selected text, the report script compares estimates with published values (Table 1).",
        caption=True,
    )
    section(394, "Two checks answer different questions")
    prose(
        420,
        "I specified the measures and inclusion rules. The study designer proposed a plan and the analyst wrote two queries. Both roles used the same language model. DuckDB ran each in isolation. All 320 entries, including identifiers, agreed with NumPy at relative and absolute tolerances of 1e−8 and 1e−11. Both methods use the same decoded records, so a common input error could pass this check.",
    )
    prose(
        495,
        "Table 1. Absolute differences from Nature Source Data. Each team size receives equal weight within a series. For Fig. 3a, each of the 60 team size and citation band combinations contributes once. MAE is the mean absolute error.",
        caption=True,
    )
    heading_table(539, mae)
    bad = detail.loc[detail[detail.measure == "band_rank"].abs_error.idxmax()]
    prose(
        687,
        f"The largest discrepancy in the stratified ranks occurs for {int(bad.team_size)} authors and 2–9 citations. The estimate is {bad.estimate:.2f} versus {bad.published:.2f} in the source data. The notebook used a random sample of 10,000 papers for ranking. I used all papers. This difference in method alone does not establish the cause of the discrepancy.",
    )
    finish(pdf)


def conditional(pdf, figures, t, b, m, detail):
    begin("The disruption gap widens with citation count")
    ranks = b.pivot(index="band", columns="team_size", values="d_pct")
    gap = ranks[1] - ranks[10]
    prose(
        84,
        f"For papers cited once, the percentile of mean D was {gap.iloc[0]:.2f} points higher for solo authors than for teams of ten. Among papers cited at least 84 times, the gap reached {gap.iloc[-1]:.2f} points. The endpoint gap widened across all six bands, although some curves rise locally at lower citation counts.",
    )
    pub = detail[detail.measure == "band_rank"]
    for j, label in enumerate(
        [
            "1 citation",
            "2–9 citations",
            "10–23 citations",
            "24–52 citations",
            "53–83 citations",
            "84 or more citations",
        ]
    ):
        group = b[b.band == j + 1]
        ax = panel(78 + 170 * (j % 3), 167 + 138 * (j // 3), 135, 89, label)
        ax.set(ylim=(10, 102), yticks=[20, 60, 100], xticks=[1, 3, 5, 7, 10], xlabel="")
        ax.tick_params(labelsize=7.6)
        if j // 3:
            ax.set_xlabel("Authors per paper", fontsize=8)
        comp = pub[pub.band == j + 1]
        ax.plot(
            comp.team_size,
            comp.published,
            marker="o",
            mfc="white",
            mec=GRAY,
            ms=4,
            mew=0.7,
            linestyle="none",
        )
        ax.plot(
            group.team_size, group.d_pct, color=GREEN, linewidth=1.25, marker="o", ms=2
        )
    export(figures, "02_citation_bands", 141, 435)
    prose(
        441,
        "Figure 3. Percentile of mean D within six citation bands (original Fig. 3a). Each vertical axis uses the same full-matrix rank scale. The green line connects the estimates. Open circles mark published values and often overlap the line. Grouping by later citations describes a conditional association.",
        caption=True,
    )
    section(498, "Which papers reach the upper tail?")
    ax = panel(78, 558, 202, 131, "Share / 0.05")
    ax.set(ylim=(0, 2), yticks=[0, 0.5, 1, 1.5, 2])
    ax.axhline(1, lw=0.7, ls="--", color=GRAY)
    ax.plot(
        t.team_size,
        t.high_d / 0.05,
        "o-",
        color=GREEN,
        lw=1.25,
        ms=3,
        label="Disruption",
    )
    ax.plot(
        t.team_size,
        t.high_c / 0.05,
        "s--",
        color=BERRY,
        lw=1.25,
        ms=3,
        label="Citations",
    )
    ax.legend(
        loc="upper right",
        bbox_to_anchor=(1.01, 1.12),
        fontsize=7.5,
        ncol=2,
        handlelength=1.4,
        columnspacing=1.1,
        borderaxespad=0,
    )
    export(figures, "05_upper_tail", 526, 735)
    prose(
        536,
        f"Using the full matrix, the 95th-percentile cutoffs are D ≥ {m['cutoff_d']:.6f} and at least {m['cutoff_c']:.0f} citations. Ties at either cutoff count toward the corresponding group.",
        x=308,
        width=252,
    )
    prose(
        609,
        f"Among solo papers, {100 * t.high_d.iloc[0]:.2f}% cleared the disruption cutoff, compared with {100 * t.high_d.iloc[-1]:.2f}% for teams of ten. The citation comparison runs the other way, from {100 * t.high_c.iloc[0]:.2f}% to {100 * t.high_c.iloc[-1]:.2f}%.",
        x=308,
        width=252,
    )
    prose(
        725,
        "Figure 4. Share at or above each cutoff divided by 0.05 (original Fig. 2d). The dashed baseline marks a 5% share.",
        caption=True,
    )
    finish(pdf)


def scope(pdf, figures, t, s):
    begin("References and publication year")
    prose(
        85,
        f"Solo papers cited references that were {t.age_mean.iloc[0] - t.age_mean.iloc[-1]:.2f} years older on average than those cited by teams of ten. The highest mean reference age, {t.age_mean.max():.2f} years, occurred at three authors. Median reference popularity rose from {t.pop_median.iloc[0]:.0f} for solo papers to {t.pop_median.iloc[-1]:.0f} for teams of ten.",
    )
    left = panel(79, 168, 208, 99, "a   Mean reference age (years)")
    right = panel(345, 168, 208, 99, "b   Median reference popularity")
    series(left, t, "age_mean", GREEN)
    series(right, t, "pop_median", BERRY)
    left.set(ylim=(7.8, 9.2), yticks=[8, 8.5, 9])
    right.set(ylim=(44, 71), yticks=[45, 55, 65])
    export(figures, "03_reference_profile", 141, 306)
    prose(
        310,
        "Figure 5. Reference characteristics (original Fig. 4a). Points summarize the authors’ paper-level measures. The analysis covers the central estimates only.",
        caption=True,
    )
    section(354, "Does the contrast persist within publication years?")
    alt = compare(s)
    prose(
        382,
        f"The released matrix lacks publication years. A separate sample of {alt['n']:,} SciSciNet v2 articles permits within-year comparisons. Solo papers had higher mean D in {alt['d']['years_positive']} of 61 years and lower mean citations in {alt['c']['years_negative']} of 61. Early ten-author groups were small. In the 29 years with at least 1,000 papers in both groups, both directions held in every year.",
    )
    for x, col, color, label in [
        (83, "d", GREEN, "a   Difference in mean D"),
        (345, "c", BERRY, "b   Difference in mean citations"),
    ]:
        axis = panel(x, 481, 204, 89, label, years=True)
        wide = s.assign(value=s["sum_" + col] / s.n).pivot(
            index="pub_year", columns="team_size", values="value"
        )
        delta = wide[1] - wide[10]
        axis.axhline(0, lw=0.7, color=GRAY)
        axis.vlines(delta.index, 0, delta, color=color, lw=0.85)
        axis.scatter(delta.index, delta, color=color, s=5, linewidths=0)
    export(figures, "04_year_check", 454, 611)
    prose(
        614,
        "Figure 6. Solo minus ten-author means, 1954–2014. Each point compares papers from the same year. SciSciNet covers a different population and may include some of the same articles.",
        caption=True,
    )
    prose(
        656,
        "Field and author composition may explain part of these differences. The records cannot show how the same researcher’s work changes with team size. This reproduction covers articles only. It uses the released D scores and leaves the underlying citation graph, patents and software outside its scope.",
    )
    text(
        M,
        722,
        "Wu, L., Wang, D. & Evans, J. A. Large teams develop and small teams disrupt science and technology.",
        9.8,
        url=PAPER,
    )
    text(
        M,
        736,
        "Nature 566, 378–382 (2019). doi.org/10.1038/s41586-019-0941-9",
        9.8,
        url=PAPER,
    )
    text(340, 736, "Authors’ data and code", 9.8, italic=True, url=MATRIX)
    text(459, 736, "SciSciNet v2", 9.8, italic=True, url=OTHER)
    finish(pdf)


def add_workflow(buffer, output):
    # Use only the vector workflow panel. The supplied comparison graphic is excluded.
    doc = PdfReader(buffer)
    art = PdfReader(BENCH / "workflow.pdf").pages[0]
    scale = WIDTH / float(art.mediabox.width)
    transform = (
        Transformation()
        .scale(scale)
        .translate(M, H - 149 - float(art.mediabox.height) * scale)
    )
    doc.pages[1].merge_transformed_page(art, transform)
    writer = PdfWriter()
    for page in doc.pages:
        writer.add_page(page)
    writer.add_metadata(
        {
            "/Title": TITLE,
            "/Subject": "Article-level reproduction of Wu, Wang and Evans (2019)",
        }
    )
    writer.write(output)


def run(where, dest):
    verify(where)
    t, b, s, m = tables(where)
    detail, mae = compare_published(t, b)
    # This narrative and the supplied workflow describe a fixed study.
    # Stop if the archived scientific claims would cease to apply.
    eligible = (
        s.pivot(index="pub_year", columns="team_size", values="n")[[1, 10]].min(axis=1)
        >= 1000
    )
    for col, sign in [("d", 1), ("c", -1)]:
        z = s.assign(v=s["sum_" + col] / s.n).pivot(
            index="pub_year", columns="team_size", values="v"
        )
        if eligible.sum() != 29 or not ((z[1] - z[10])[eligible] * sign > 0).all():
            raise ValueError("Recheck annual comparison before publication")
    gap = b.pivot(index="band", columns="team_size", values="d_pct")
    worst = detail[detail.measure == "band_rank"].nlargest(1, "abs_error").iloc[0]
    if not (
        m["included"] == 23573988
        and (t.mean_d.diff().iloc[1:] < 0).all()
        and t.loc[t.mean_c.diff() < 0, "team_size"].tolist() == [3]
        and t.team_size.iloc[t.age_mean.argmax()] == 3
        and ((gap[1] - gap[10]).diff().iloc[1:] > 0).all()
        and worst.band == 2
        and detail.loc[detail[detail.measure == "rank"].abs_error.idxmax(), "team_size"]
        == 4
    ):
        raise ValueError("This report is specific to the checked article sample")
    dest.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest) as tmp:
        stage = Path(tmp)
        figures = stage / "figures"
        figures.mkdir()
        detail.to_csv(stage / "comparison.csv", index=False)
        mae.to_csv(stage / "errors.csv")
        stream = BytesIO()
        with PdfPages(stream, metadata={"CreationDate": None}) as pdf:
            main_finding(pdf, figures, t, m, mae)
            method(pdf, m, mae, detail)
            conditional(pdf, figures, t, b, m, detail)
            scope(pdf, figures, t, s)
        name = "Team_size_and_disruption.pdf"
        add_workflow(stream, stage / name)

        def digest(path):
            return hashlib.sha256(path.read_bytes()).hexdigest()

        sources = [
            *sorted(where.glob("*.csv")),
            where / "meta.json",
            where / "events.jsonl",
            where / "run.json",
            where / "plan.json",
            where / "evidence.json",
            where / "checked_claims.json",
            where / "review.json",
            where / "teams.sql",
            where / "bands.sql",
            BENCH / "workflow.pdf",
            BENCH / "published.csv",
            BENCH / "w_profile.json",
            HERE / "comparison.py",
            HERE / "report.py",
            HERE / "verify.py",
            HERE / "evidence.py",
        ]
        record = {
            "inputs": {p.name: digest(p) for p in sources},
            "outputs": {
                str(p.relative_to(stage)): digest(p)
                for p in sorted(stage.rglob("*"))
                if p.is_file()
            },
        }
        (stage / "manifest.json").write_text(json.dumps(record, indent=2) + "\n")
        (dest / "figures").mkdir(exist_ok=True)
        for item in list(figures.iterdir()) + [
            stage / f for f in ("errors.csv", "comparison.csv", name, "manifest.json")
        ]:
            item.replace(dest / item.relative_to(stage))
    print("Published comparison, 120 matched points")
    print(dest / name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--inputs", type=Path, default=HERE / "results")
    cli.add_argument("--dest", type=Path, default=HERE / "report")
    args = cli.parse_args()
    run(args.inputs, args.dest)
