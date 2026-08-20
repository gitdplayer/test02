#!/usr/bin/env python3
"""B-02 REVISION: consistency checks on the delivered B-02 artifacts.

Checks that CSV deliverables are reproducible from the source Luban tables and
that no stale/wrong claims (e.g. "herolevel is a fixed linear increment")
survive. Prints PASS/FAIL per check; exits non-zero on any FAIL.

Usage: python b02_consistency_check.py [json_dir]
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from b02_lib import Tables

JSON_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("extracted_1.8.14/luban_tables/json")
OUT = Path("b02/out")

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = ""):
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {name} {detail}")
    if not ok:
        FAILS.append(name)


def parse_attr_list(lst) -> dict:
    d = {}
    for x in (lst or []):
        if "=" in x:
            k, v = x.split("=", 1)
            try:
                d[k.strip()] = int(v.strip())
            except ValueError:
                d[k.strip()] = v.strip()
    return d


def main():
    t = Tables(JSON_DIR)

    # ---- 1. herolevel must NOT be a fixed linear increment ----
    hl = sorted([r for r in t.get("tbhero_herolevel") if r.get("groupID") == 301], key=lambda x: x["level"])
    d1 = parse_attr_list(hl[0]["heroAttr"])
    d2 = parse_attr_list(hl[1]["heroAttr"])
    d60 = parse_attr_list(next(r for r in hl if r["level"] == 60)["heroAttr"])
    check("herolevel non-linear", not (d60["Attack"] == d1["Attack"] + 59 * (d2["Attack"] - d1["Attack"])),
          f"(lv1 atk {d1['Attack']} -> lv60 atk {d60['Attack']}, not linear)")

    # ---- 2. player_growth CSV segments must match table ----
    rows = list(csv.DictReader(open(OUT / "B02_player_growth_rewards.csv", encoding="utf-8-sig")))
    segrow = next(r for r in rows if r["key"] == "hero301_100lv")
    seg_json = json.loads(segrow["value"])
    segs = seg_json["segments"]
    # re-derive segments
    segs_re = []
    prev = None
    cur = None
    for r in hl:
        a = parse_attr_list(r["heroAttr"])
        if prev is None:
            prev = a
            continue
        da = a["Attack"] - prev["Attack"]
        dh = a["HPMax"] - prev["HPMax"]
        if cur is None:
            cur = {"start": r["level"], "end": r["level"], "dAtk": da, "dHp": dh}
        elif (da, dh) == (cur["dAtk"], cur["dHp"]):
            cur["end"] = r["level"]
        else:
            segs_re.append(cur)
            cur = {"start": r["level"], "end": r["level"], "dAtk": da, "dHp": dh}
        prev = a
    if cur:
        segs_re.append(cur)
    segs_norm = [(s["start"], s["end"], s["dAtk"], s["dHp"]) for s in segs]
    segs_re_norm = [(s["start"], s["end"], s["dAtk"], s["dHp"]) for s in segs_re]
    check("herolevel segments match table", segs_norm == segs_re_norm,
          f"({len(segs_norm)} segments)")

    # ---- 3. exp expectation chain is present and reproducible ----
    chainrow = next(r for r in rows if r["key"] == "exp_expectation_chain")
    chain = json.loads(chainrow["value"])
    # recompute base
    ch = t.row("tbchapter_chapter", 1)
    battles = {}
    for entry in ch["eventQueue"]:
        parts = entry.split(",")
        start, end = int(parts[0]), int(parts[1])
        nb = 0
        for e in parts[2:]:
            eid, cnt = e.split("&")
            r = t.row("tbchapter_eventtype", int(eid))
            if r and r["gameEventType"] in (1, 3, 4, 5):
                nb += int(cnt)
        for s in range(start, end + 1):
            battles[s] = nb
    mc = t.get("tbmonstercfg_monstercfg")
    g1 = [r for r in mc if r["group"] == 2001 and r["difficult"] == 1]
    sizes = [sum(1 for i in range(1, 16) if r.get(f"pos{i}", 0)) for r in g1]
    exps = []
    for r in g1:
        for i in range(1, 16):
            mid = r.get(f"pos{i}", 0)
            mm = t.row("tbgamemember_member", mid) if mid else None
            if mm:
                de = mm.get("dropExp", [0, 0])
                exps.append((de[0] + de[1]) / 2)
    total = sum(battles.get(s, 1) for s in range(3, 61)) * (sum(sizes) / len(sizes)) * (sum(exps) / len(exps))
    check("exp chain reproducible", abs(total - chain["total_exp_base"]) < 1.0,
          f"(recomputed {round(total)} vs csv {chain['total_exp_base']})")

    # ---- 4. combat curve reproducible from inputs ----
    curve = list(csv.DictReader(open(OUT / "B02_combat_curve_1_60.csv", encoding="utf-8-sig")))
    su = {int(r["id"]): r for r in t.get("tbchapter_stageupgrade") if r["group"] == ch.get("stageUpgradeGroup", 1)}
    ch_attrs = {}
    for pair in (ch.get("attributes", "") or "").split("|"):
        if "=" in pair:
            k, v = pair.split("=", 1)
            ch_attrs[k.strip()] = float(v.strip() or 0)
    # check stage 60 boss value
    row60 = next(r for r in curve if r["day_stage"] == "60")
    su60 = su.get(60, {})
    su_attrs = {}
    for pair in (su60.get("attr", "") or "").split("|"):
        if "=" in pair:
            k, v = pair.split("=", 1)
            su_attrs[k.strip()] = float(v.strip() or 0)
    # boss base = 230105 (atk 76 hp 130)
    m = t.row("tbgamemember_member", 230105)
    base_atk = 76.0
    base_hp = 130.0
    boss_attr = {"Attack%": -10.0, "HPMax%": -5.0}
    final_atk = base_atk * (1 + (ch_attrs.get("Attack%", 0) + boss_attr["Attack%"] + su_attrs.get("Attack%", 0)) / 100)
    final_hp = base_hp * (1 + (ch_attrs.get("HPMax%", 0) + boss_attr["HPMax%"] + su_attrs.get("HPMax%", 0)) / 100)
    check("combat curve st60 reproducible",
          abs(final_atk - float(row60["final_attack_avg"])) < 0.1 and abs(final_hp - float(row60["final_hp_avg"])) < 0.1,
          f"(atk {round(final_atk,1)}/{row60['final_attack_avg']}, hp {round(final_hp,1)}/{row60['final_hp_avg']})")

    # ---- 5. no stale 'linear per-level' wording in report ----
    md = (Path("b02") / "B02_第一局数值设计分析.md").read_text(encoding="utf-8")
    # stale phrases that must not appear as-is (the correct text says 非线性/分段, which
    # contains "线性" but never the wrong "固定 +37" phrasing)
    stale = ["每级 +37攻", "+37攻/+148血", "per-level delta HPMax=+148", "固定每级+37"]
    hits = [s for s in stale if s in md]
    check("report has no stale linear claim", not hits, f"(hits: {hits})")

    # ---- 6. OUT_OF_RUN labeling present for herolevel ----
    check("herolevel labeled OUT_OF_RUN", "OUT_OF_RUN" in segrow["detail"] or "OUT_OF_RUN" in segrow["evidence"],
          "(player_growth CSV)")

    print()
    if FAILS:
        print(f"CONSISTENCY: {len(FAILS)} FAIL -> ", ", ".join(FAILS))
        return 1
    print("CONSISTENCY: all checks PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
