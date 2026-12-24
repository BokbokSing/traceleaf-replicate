"""Download the authors' public data archive. Do not execute any embedded code."""

import hashlib
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent / "data"
URL = "https://dl.dropboxusercontent.com/s/tb8ofxji7wr1pdy/SmallTeam_DataForMainFigures.zip"
TOTAL = 539798604
BLOCK = 8 * 1024 * 1024
FILE = ROOT / "main_figures.zip"


def fetch(i):
    p = ROOT / "parts" / f"wu_{i}"
    start = i * BLOCK
    end = min(TOTAL, start + BLOCK) - 1
    if p.exists() and p.stat().st_size == end - start + 1:
        return
    for t in range(7):
        try:
            r = requests.get(URL, headers={"Range": f"bytes={start}-{end}"}, timeout=75)
            r.raise_for_status()
            if (
                r.headers.get("content-range") != f"bytes {start}-{end}/{TOTAL}"
                or len(r.content) != end - start + 1
            ):
                raise ValueError("Unexpected partial response")
            p.write_bytes(r.content)
            return
        except (ValueError, requests.RequestException):
            if t == 6:
                raise
            time.sleep(2 + t**2)


def main():
    (ROOT / "parts").mkdir(exist_ok=True, parents=True)
    n = (TOTAL + BLOCK - 1) // BLOCK
    if not FILE.is_file():
        with ThreadPoolExecutor(5) as pool:
            for i, f in enumerate(as_completed([pool.submit(fetch, j) for j in range(n)])):
                f.result()
                if i % 5 == 0:
                    print(i + 1, n, flush=True)
        with FILE.with_suffix(".part").open("wb") as dest:
            for i in range(n):
                dest.write((ROOT / "parts" / f"wu_{i}").read_bytes())
        FILE.with_suffix(".part").rename(FILE)
    with FILE.open("rb") as src:
        print("SHA256", hashlib.file_digest(src, "sha256").hexdigest())
    with zipfile.ZipFile(FILE) as z:
        print([(a.filename, a.file_size) for a in z.infolist()][:16])
    for i in range(n):
        (ROOT / "parts" / f"wu_{i}").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
