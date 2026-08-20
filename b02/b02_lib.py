#!/usr/bin/env python3
"""B-02 shared loader: load all exported Luban JSON tables into memory."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

JSON_DIR = Path("extracted_1.8.14/luban_tables/json")


class Tables:
    def __init__(self, json_dir: Path = JSON_DIR):
        self.dir = json_dir
        self.data: dict[str, list] = {}
        self.fields: dict[str, list] = {}
        for f in sorted(json_dir.glob("*.json")):
            name = f.stem
            with open(f, encoding="utf-8-sig") as fh:
                try:
                    rows = json.load(fh)
                except Exception:
                    rows = []
            if not isinstance(rows, list):
                rows = [rows]
            self.data[name] = rows
            if rows and isinstance(rows[0], dict):
                self.fields[name] = list(rows[0].keys())
            else:
                self.fields[name] = []

    def __contains__(self, name: str) -> bool:
        return name in self.data

    def get(self, name: str) -> list[dict]:
        return self.data.get(name, [])

    def row(self, name: str, row_id: Any) -> dict | None:
        for r in self.data.get(name, []):
            if isinstance(r, dict):
                first = next(iter(r.values()), None)
                if str(r.get("id", r.get("ID", r.get("Id", "")))) == str(row_id):
                    return r
        return None

    def by(self, name: str, key: str, value: Any) -> list[dict]:
        return [r for r in self.data.get(name, []) if str(r.get(key)) == str(value)]

    def dump(self, name: str, limit: int = 20, maxv: int = 120) -> None:
        print(f"===== {name} ({len(self.get(name))} rows) =====")
        for r in self.get(name)[:limit]:
            if not isinstance(r, dict):
                print("  ", repr(r)[:maxv])
                continue
            for k, v in r.items():
                vs = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
                print(f"    {k}: {vs[:maxv]}")
            print("  ---")


if __name__ == "__main__":
    import sys

    t = Tables()
    for name in sys.argv[1:]:
        t.dump(name)
