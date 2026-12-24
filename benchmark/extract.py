"""Optional regeneration of the numerical benchmark from the publisher's Excel files."""

import argparse
import csv
import hashlib
from pathlib import Path

SOURCES = {
    4: "245568dfeff1ee0dbaf04eb25c38ab20d4814b29cc12d38b4f7a65a055f359e6",
    5: "3dcc5ccff8c0198ff58aa902b1f86d04a9e60b68d57ea3f140909b0ed9b20ef8",
    6: "5fc779ff0fc3bc83430ea95668304bf6654ea310af92fe5b84641226690220b6",
}
SHEETS = [
    (4, "a_main", ["citations", "rank"]),
    (4, "d", ["citation_ratio", "disruption_ratio"]),
    (5, "a", ["band_rank"] * 6),
    (6, "a_main", ["age", "popularity"]),
]


def extract(folder, output):
    import openpyxl

    out = []
    for number, sheet, measures in SHEETS:
        path = folder / f"41586_2019_941_MOESM{number}_ESM.xlsx"
        if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCES[number]:
            raise ValueError(f"Unexpected workbook {number}")
        book = openpyxl.load_workbook(path, data_only=True, read_only=True)
        values = list(book[sheet].values)[1:]
        book.close()
        if len(values) != 10:
            raise ValueError("Expected ten observed team sizes")
        for size, row in enumerate(values, 1):
            if row[-1] != size or len(row) != len(measures) + 2:
                raise ValueError(f"Unexpected columns or team order in {sheet}")
            for col, measure in enumerate(measures, 1):
                band = col if measure == "band_rank" else 0
                out.append([measure, size, band, row[col]])
    with output.open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["measure", "team_size", "band", "published"])
        writer.writerows(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.folder, args.output)
