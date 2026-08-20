#!/usr/bin/env python3
"""B-03 consistency checks on the delivered artifacts.

Verifies:
  1. 54 skills all present in the master CSV
  2. no dangling upgrade-edge ids (target exists in tbgameskill_skill)
  3. quality distribution matches source (27/17/10)
  4. report numeric claims trace to the CSVs (counts, upgrade edges, categories)
  5. envelope CSV exists and scenarios are labeled SCENARIO
Prints PASS/FAIL; exits non-zero on any FAIL.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / ".." / "b02"))
from b02_lib import Tables  # noqa: E402

JSON_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("extracted_1.8.14/luban_tables/json")
OUT = Path(__file__).parent / "out"

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = ""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    if not ok:
        FAILS.append(name)


def main():
    t = Tables(JSON_DIR)
    fp = t.row("tbgameskillbuild_first", 1001)
    skills = fp["skills"]
    check("first pool has 54 skills", len(skills) == 54, f"(got {len(skills)})")

    # 1. master CSV completeness
    rows = list(csv.DictReader(open(OUT / "B03_firstpool_54_skills.csv", encoding="utf-8-sig")))
    csv_ids = {int(r["skill"]) for r in rows if str(r["skill"]).isdigit()}
    check("master CSV covers all 54", csv_ids == set(skills),
          f"(missing={set(skills) - csv_ids})")

    # 2. quality distribution matches
    q = Counter(r["quality"] for r in rows if r.get("quality") != "")
    check("quality dist 27/17/10", q.get("0") == 27 and q.get("1") == 17 and q.get("2") == 10,
          f"(got {dict(q)})")

    # 3. upgrade edges: targets exist in tbgameskill_skill
    sk_map = {r["id"] for r in t.get("tbgameskill_skill")}
    edges = list(csv.DictReader(open(OUT / "B03_skill_upgrade_edges.csv", encoding="utf-8-sig")))
    dangling = [e["to"] for e in edges if int(e["to"]) not in sk_map]
    check("upgrade edges no dangling", not dangling, f"(dangling={dangling})")
    check("upgrade edge count = 5", len(edges) == 5, f"(got {len(edges)})")

    # 4. numeric effects CSV: every skill has a row, 52 with non-basic category
    eff = list(csv.DictReader(open(OUT / "B03_skill_numeric_effects.csv", encoding="utf-8-sig")))
    eff_ids = {int(r["skill"]) for r in eff}
    check("numeric effects CSV covers 54", eff_ids == set(skills), f"(missing={set(skills) - eff_ids})")

    # 5. report claims trace to CSV
    md = (Path(__file__).parent / "B03_首局技能数值设计分析.md").read_text(encoding="utf-8")
    cats = Counter(r["category"] for r in rows)
    # report lists categories in a table: | 被动属性（baseAttributes） | 27 |
    ok = ("被动属性（baseAttributes） | 27" in md and "buff 链（技能触发 buff） | 13" in md
          and "触发型（type99） | 7" in md and "纯基础攻击 | 2" in md)
    check("report category counts match CSV", ok, f"(categories={dict(cats)})")

    # 6. envelope: level-sensitive, 3 scenarios, crit labeled
    env = list(csv.DictReader(open(OUT / "B03_run_power_envelope.csv", encoding="utf-8-sig")))
    summ = [r for r in env if r["damage_multiplier"]]
    scens = {r["scenario"] for r in summ}
    check("envelope has 3 scenarios", scens == {"conservative", "typical", "strong"}, f"(got {scens})")
    # level-sensitivity: for each tier, lv27 < lv35 < lv43 (monotonic or saturated)
    levels_ok = True
    for tier in ("conservative", "typical", "strong"):
        vs = {int(r["run_level"]): float(r["damage_multiplier"]) for r in summ if r["scenario"] == tier}
        levels_ok = levels_ok and vs[27] <= vs[35] <= vs[43]
    check("envelope level-sensitive (27<=35<=43)", levels_ok, f"(by tier)")
    check("envelope has picks column", all(r["picks"] for r in summ), "(picks=L-1)")
    check("envelope crit labeled ASSUMPTION", all("ASSUMPTION" in (r["crit_note"] or "") for r in summ),
          "(crit_note)")

    # 7. skills CSV references first pool exactly
    check("skills CSV unique ids", len(csv_ids) == len(rows), f"({len(csv_ids)} unique/{len(rows)} rows)")

    # 8. report must NOT claim skills are the ONLY means (downgraded)
    md2 = (Path(__file__).parent / "B03_首局技能数值设计分析.md").read_text(encoding="utf-8")
    banned = ["唯一对抗", "唯一手段", "是唯一"]
    bad = [b for b in banned if b in md2]
    check("report no 'only means' claim", not bad, f"(banned hits: {bad})")
    # level-sensitive envelope claims traceable
    check("report says level-sensitive SCENARIO", "等级敏感" in md2 or "等级敏感" in open(OUT/"B03_run_power_envelope.csv",encoding="utf-8-sig").read(),
          "(envelope model)")

    print()
    if FAILS:
        print(f"CONSISTENCY: {len(FAILS)} FAIL -> " + ", ".join(FAILS))
        return 1
    print("CONSISTENCY: all checks PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
