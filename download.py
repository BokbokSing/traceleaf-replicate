"""Fetch the fixed June 2025 SciSciNet-v2 paper table with resumable byte ranges."""

import base64
import concurrent.futures as cf
import os
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent / "data"
FILE = ROOT / "sciscinet_papers.parquet"
URL = "https://storage.googleapis.com/sciscinet-neo/v2/sciscinet_papers.parquet"
GEN = "1748814280324362"
SIZE = 5261714692
EXPECTED = "4CLV6w=="
BLOCK = 16 * 1024 * 1024


def part(i):
    start = i * BLOCK
    end = min(start + BLOCK, SIZE) - 1
    path = ROOT / "parts" / str(i)
    if path.exists() and path.stat().st_size == end - start + 1:
        return path
    for attempt in range(7):
        try:
            res = requests.get(
                URL,
                params={"generation": GEN},
                headers={"Range": f"bytes={start}-{end}"},
                timeout=70,
            )
            res.raise_for_status()
            if (
                res.headers.get("Content-Range") != f"bytes {start}-{end}/{SIZE}"
                or len(res.content) != end - start + 1
            ):
                raise ValueError("Unexpected byte range")
            path.write_bytes(res.content)
            return path
        except (requests.RequestException, ValueError) as exc:
            print("retry", i, attempt, type(exc).__name__, flush=True)
            if attempt == 6:
                raise
            time.sleep(1 + attempt**2)


def main():
    import google_crc32c

    (ROOT / "parts").mkdir(exist_ok=True, parents=True)
    if not FILE.exists():
        n = (SIZE + BLOCK - 1) // BLOCK
        t0 = time.time()
        with cf.ThreadPoolExecutor(6) as pool:
            for i, finished in enumerate(
                cf.as_completed([pool.submit(part, j) for j in range(n)]), 1
            ):
                finished.result()
                if i % 10 == 0 or i == n:
                    print(f"{i}/{n} in {time.time() - t0:.1f}s", flush=True)
        with FILE.with_suffix(".partial").open("wb") as out:
            for i in range(n):
                out.write(part(i).read_bytes())
        source = FILE.with_suffix(".partial")
    else:
        source = FILE
    check = google_crc32c.Checksum()
    with source.open("rb") as f:
        while block := f.read(BLOCK):
            check.update(block)
    if base64.b64encode(check.digest()).decode() != EXPECTED:
        raise ValueError("CRC32C failed, check downloaded chunks")
    if source != FILE:
        os.replace(source, FILE)
        for i in range(n):
            (ROOT / "parts" / str(i)).unlink()
    print("verified", FILE.name, SIZE, EXPECTED, flush=True)


if __name__ == "__main__":
    main()
