#!/usr/bin/env python3
"""B-01 verify + summarize exported Luban config tables.

Reads the JSON export dir produced by export_luban_tables_1814.ps1 and prints
an aggregate report plus samples from combat/growth/probability tables, so a
reviewer can confirm the tables carry real game numeric values.

Usage:
    python b01_table_verify.py <luban_tables/json_dir>
"""
from __future__ import annotations

import glob
import json
import sys
from collections import Counter
from pathlib import Path

# High-value categories called out by the B-01 issue.
KEY_PATTERNS = {
    "monster": "monster",
    "equip": "equip",
    "skill": "skill",
    "hero": "hero",
    "chapter": "chapter",
    "drop": "drop",
    "probability": "prob",
    "plinko": "plinko",
    "boss": "boss",
    "gameconfig": "gameconfig",
    "pet": "pet",
    "guild": "guild",
    "activity": "activity",
    "talent": "talent",
    "item": "item",
}


def load(path: Path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def summarize(json_dir: Path) -> int:
    files = sorted(glob.glob(str(json_dir / "*.json")))
    print(f"json tables   : {len(files)}")

    counts: dict[str, int] = {}
    total_rows = 0
    empty = 0
    for f in files:
        try:
            d = load(Path(f))
        except Exception as exc:
            counts.setdefault("parse_error", []).append((Path(f).name, str(exc)))
            continue
        if not isinstance(d, list):
            continue
        total_rows += len(d)
        if not d:
            empty += 1

    print(f"total rows    : {total_rows}")
    print(f"empty tables  : {empty}")

    # category breakdown
    print("\n--- category table count ---")
    buckets: Counter[str] = Counter()
    for f in files:
        name = Path(f).stem.lower()
        hit = next((k for k, p in KEY_PATTERNS.items() if p in name), "other")
        buckets[hit] += 1
    for k, v in buckets.most_common():
        print(f"  {k:12s}: {v}")

    # field names of a few high-value tables
    print("\n--- samples (first row, truncated) ---")
    for pattern in [
        "tbmonstercfg_monstercfg",
        "tbequip_equip",
        "tbgameskill_heroskill",
        "tbhero_herolist",
        "tbchapter_chapter",
        "tbitem_drop",
        "tbgameconfig_config",
        "tbplinko_plinkobase",
        "tbplinko_plinkorewardspecialprobability",
    ]:
        match = next((f for f in files if Path(f).stem == pattern), None)
        if not match:
            print(f"  ! missing: {pattern}")
            continue
        d = load(Path(match))
        if not d:
            print(f"  {pattern}: EMPTY")
            continue
        row0 = d[0] if isinstance(d[0], dict) else d[0]
        print(f"\n  {Path(match).name}  rows={len(d)}")
        if isinstance(row0, dict):
            print(f"    fields: {list(row0.keys())[:20]}")
            print(f"    first : {json.dumps(row0, ensure_ascii=False)[:300]}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    raise SystemExit(summarize(Path(sys.argv[1])))
