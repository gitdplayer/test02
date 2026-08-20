#!/usr/bin/env python3
"""B-01 mx.data probe — header/structure/entropy/signature evidence.

Usage:
    python b01_mxdata_probe.py <path-to-mx.data>

Outputs a plain-text evidence report used for the B-01 static analysis.
No external dependencies.
"""
from __future__ import annotations

import math
import re
import struct
import sys
from collections import Counter
from pathlib import Path


def entropy(block: bytes) -> float:
    c = Counter(block)
    n = len(block) or 1
    return -sum(v / n * math.log2(v / n) for v in c.values())


def hexdump(data: bytes, width: int = 16) -> str:
    out = []
    for i in range(0, len(data), width):
        chunk = data[i : i + width]
        hexs = " ".join(f"{b:02x}" for b in chunk)
        text = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
        out.append(f"{i:08x}  {hexs:<{width*3}}  {text}")
    return "\n".join(out)


SIGNATURES = [
    (b"\x04\x22\x4d\x18", "lz4 frame"),
    (b"\x28\xb5\x2f\xfd", "zstd"),
    (b"\x1f\x8b", "gzip"),
    (b"\x78\x9c", "zlib/deflate"),
    (b"\x78\xda", "zlib best"),
    (b"\x50\x4b\x03\x04", "zip"),
    (b"\xfd\x37\x7a\x58\x5a\x00", "xz"),
    (b"\x89\x50\x4e\x47", "png"),
    (b"\x00\x00\x00\x18", "unity ftyp/assetbundle"),
]


def probe(path: Path) -> int:
    data = path.read_bytes()
    size = len(data)
    print(f"file          : {path}")
    print(f"size          : {size} bytes ({size / 1024 / 1024:.2f} MiB)")

    # header
    print("\n--- header (first 64 bytes) ---")
    print(hexdump(data[:64]))

    magic = data[:2]
    print(f"\nmagic         : {magic!r}  ver-bytes={data[2:4].hex()}")

    # entropy
    print("\n--- entropy ---")
    for label, block in [
        ("first 4096", data[:4096]),
        ("sample every 1KiB", data[::1024]),
        ("sample every 4KiB", data[::4096]),
    ]:
        print(f"  {label:16s}: {entropy(block):.4f} b/byte")

    # compression / container signatures anywhere
    print("\n--- signature scan (first 8 MiB) ---")
    scan = data[: 8 * 1024 * 1024]
    found = 0
    for sig, name in SIGNATURES:
        hits = [m.start() for m in re.finditer(re.escape(sig), scan)]
        if hits:
            found += 1
            print(f"  {name:20s} @ {[hex(h) for h in hits[:8]]}")
    if not found:
        print("  none found in first 8 MiB")

    # printable strings
    print("\n--- printable strings (len>=6, first 20) ---")
    strs = re.findall(rb"[\x20-\x7e]{6,}", data[: 2 * 1024 * 1024])
    for s in strs[:20]:
        print(f"  {s.decode('ascii', 'replace')[:100]}")

    # u32 region around 0x170 (observed non-random-looking values in the wild file)
    print("\n--- u32 window 0x160..0x1b0 ---")
    for off in range(0x160, 0x1B0, 4):
        v = struct.unpack("<I", data[off : off + 4])[0]
        flag = ""
        if 0 < v < size:
            flag = "  <-- in-file range"
        elif v < 4096:
            flag = "  <-- small/count-like"
        print(f"  {off:08x}: {v:>10} ({v:#x}){flag}")

    # verdict helpers: how "random" is the bulk
    print("\n--- verdict input ---")
    print(f"  bulk entropy ~{entropy(data[::4096]):.2f} b/byte (>=7.5 is effectively random/encrypted)")
    print(f"  readable ASCII ratio (sample): "
          f"{sum(1 for b in data[:4096] if 32 <= b <= 126) / 4096:.4f}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    raise SystemExit(probe(Path(sys.argv[1])))
