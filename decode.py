"""Decode only the numeric rows of the published protocol-4 table.

No pickle execution, unpickler, imports from the archive or extraction to disk.
A strict parser consumes literal integer/float records and fixed structural bytes.
"""

import hashlib
import re
import struct
import time
import zipfile

import duckdb
import numpy as np
import pandas as pd
from authors import FILE, ROOT

HASH = "fa7a9fce4f6181d8748373a3ced646c5215c37b1433277120eee72b7cb5e498e"
N = 24174022
HEADER = bytes.fromhex(
    "8c156e756d70792e636f72652e6d756c74696172726179948c067363616c61729493948c056e756d7079948c0564747970659493948c026638944b004b0187945294284b038c013c944e4e4e4affffffff4affffffff4b00749462"
)
INT = rb"(K.|M..|J....)"
ROW = re.compile(
    rb"\x5d\x94\("
    + INT
    + INT
    + rb"G(.{8})G(.{8})(?:h\x04h\x0a|"
    + re.escape(HEADER)
    + rb")C\x08(.{8})\x94\x86\x94R\x94e",
    re.S,
)


def parse(f):
    if f.read(2) != b"\x80\x04":
        raise ValueError("Incorrect input format")
    buf = b""
    count = 0
    while frame := f.read(9):
        if frame[0] != 149 or len(frame) != 9:
            raise ValueError("Bad frame")
        size = int.from_bytes(frame[1:], "little")
        if size > 1048576:
            raise ValueError("Frame size too large")
        buf += f.read(size)
        pos = 0
        if count == 0:
            if not buf.startswith(b"]\x94("):
                raise ValueError("Expected row list")
            pos = 3
        while len(buf) - pos >= 160:
            if buf[pos : pos + 2] == b"e(":
                pos += 2
            m = ROW.match(buf, pos)
            if not m:
                raise ValueError((count, buf[pos : pos + 62].hex()))
            pos = m.end()
            yield (
                int.from_bytes(m[1][1:], "little"),
                int.from_bytes(m[2][1:], "little"),
                struct.unpack(">d", m[3])[0],
                struct.unpack(">d", m[4])[0],
                struct.unpack("<d", m[5])[0],
            )
            count += 1
        buf = buf[pos:]
    pos = 0
    while pos < len(buf) - 2:
        if buf[pos : pos + 2] == b"e(":
            pos += 2
        m = ROW.match(buf, pos)
        if not m:
            raise ValueError((count, buf[pos : pos + 62].hex()))
        pos = m.end()
        yield (
            int.from_bytes(m[1][1:], "little"),
            int.from_bytes(m[2][1:], "little"),
            struct.unpack(">d", m[3])[0],
            struct.unpack(">d", m[4])[0],
            struct.unpack("<d", m[5])[0],
        )
        count += 1
    if buf[pos:] != b"e." or count != N:
        raise ValueError((count, buf[pos:]))


def main():
    with FILE.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != HASH:
            raise ValueError("Unexpected archive")
    t = time.time()
    mem = np.lib.format.open_memmap(
        ROOT / "w.npy",
        mode="w+",
        dtype=[
            ("team_size", "i4"),
            ("citations", "i4"),
            ("disruption", "f8"),
            ("age", "f8"),
            ("popularity", "f8"),
        ],
        shape=(N,),
    )
    with zipfile.ZipFile(FILE) as z, z.open("teamsize_impact_disrup_refAge_refPop.pkl") as f:
        for i, row in enumerate(parse(f)):
            mem[i] = row
            if i % 2000000 == 0:
                print(i, round(time.time() - t, 2), flush=True)
    mem.flush()
    con = duckdb.connect(config={"threads": 3, "memory_limit": "1GB"})
    con.register("papers", pd.DataFrame({k: mem[k] for k in mem.dtype.names}, copy=False))
    print(
        con.sql(
            "select count(*), min(disruption),max(disruption),quantile_cont(citations,[0.10,0.50,0.75,0.90,0.95]) from papers"
        ).fetchall()
    )
    con.sql("select * from papers").write_parquet(str(ROOT / "papers.parquet"), compression="zstd")


if __name__ == "__main__":
    main()
