#!/usr/bin/env python3
"""B-03: build the 54 first-pool skills master table + numeric effects + upgrade edges.

Evidence tags: RAW_CONFIG (config values) / CODE_CONFIRMED (from HotFix.dll) /
               DERIVED / UNKNOWN.
Produces:
  B03_firstpool_54_skills.csv
  B03_skill_numeric_effects.csv
  B03_skill_upgrade_edges.csv
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / ".." / "b02"))
from b02_lib import Tables  # noqa: E402

OUT = Path(__file__).parent / "out"
OUT.mkdir(parents=True, exist_ok=True)

BUFF_MEANING = {}  # filled at runtime from tbgamebuff_buff


def classify(r: dict) -> tuple[str, str]:
    """Return (category, detail) for a skill row."""
    tid = r.get("typeID")
    params = r.get("parameters") or ""
    base = r.get("baseAttributes") or ""
    hurt = r.get("hurtAttributes") or ""
    start_buffs = r.get("skillStartOwnerAddBuffs") or {}
    hit_buffs = r.get("skillHitTargetAddBuffs") or {}
    end_buffs = r.get("skillEndOwnerAddBuffs") or {}

    if tid == 21:
        return "conditional-attr", params
    if tid == 22:
        return "cd-reduce", params
    if tid == 99:
        return "trigger", params
    if hurt:
        return "special-attack", hurt
    if base:
        return "passive-attr", base
    if start_buffs or hit_buffs or end_buffs:
        return "buff", json.dumps({"start": start_buffs, "hit": hit_buffs, "end": end_buffs}, ensure_ascii=False)
    return "basic", "no numeric effect fields (default attack/state)"


def buff_effects(t: Tables, buff_ids) -> list[str]:
    out = []
    for bid in buff_ids or []:
        r = t.row("tbgamebuff_buff", bid)
        if r:
            add = r.get("addAttributes") or ""
            once = r.get("addAttributesOnce") or ""
            bt = r.get("buffType")
            out.append(f"{bid}(type{bt},{add or once or 'state'})")
        else:
            out.append(f"{bid}(?)")
    return out


def main():
    t = Tables()
    fp = t.row("tbgameskillbuild_first", 1001)
    skills = fp["skills"]
    sb_map = {r["id"]: r for r in t.get("tbgameskillbuild_skillbuild")}
    sk_map = {r["id"]: r for r in t.get("tbgameskill_skill")}

    rows = []
    eff_rows = []
    edge_rows = []

    for sid in skills:
        sk = sk_map.get(sid)
        sb = sb_map.get(sid)
        if not sk:
            rows.append({"skill": sid, "note": "MISSING skill row", "evidence": "UNKNOWN"})
            continue
        cat, detail = classify(sk)
        # readable name from localization
        name = sk.get("nameID", "")
        tid = sk.get("typeID")
        quality = sb.get("quality", "") if sb else ""
        weight = sb.get("weight", "") if sb else ""
        level = sb.get("level", "") if sb else ""

        # buffs resolution
        buff_ids = []
        for k in ("skillStartOwnerAddBuffs", "skillHitTargetAddBuffs",
                  "skillEndOwnerAddBuffs", "skillStartTargetAddBuffs"):
            v = sk.get(k)
            if isinstance(v, dict):
                buff_ids.extend(v.get("buffIDs", []))
        buff_str = ";".join(buff_effects(t, buff_ids))

        # upgrade sibling (100xxx -> 110xxx)
        gid = sk.get("skillGroupId")
        upgraded = None
        if gid:
            for cand in sk_map.values():
                if cand.get("skillGroupId") == gid and cand["id"] != sid:
                    upgraded = cand["id"]
                    break

        rows.append({
            "skill": sid, "nameID": name, "typeID": tid, "quality": quality,
            "weight": weight, "level": level, "category": cat,
            "detail": detail, "buffs": buff_str, "upgrade_to": upgraded or "",
            "evidence": "RAW_CONFIG",
        })
        eff_rows.append({
            "skill": sid, "category": cat, "baseAttributes": sk.get("baseAttributes", ""),
            "hurtAttributes": sk.get("hurtAttributes", ""),
            "parameters": sk.get("parameters", ""),
            "CD": sk.get("CD", ""), "maxCount": sk.get("maxCount", ""),
            "selectIDs": json.dumps(sk.get("selectIDs", "")),
            "fireBullets": sk.get("fireBullets", ""),
            "buffs_resolved": buff_str,
            "code_path": "SSkill_Default/SSkill_Trigger/SSkill_Condition per typeID (tbgameskill_skilltype)" if tid in (1, 99) else "via parameters",
            "evidence": "RAW_CONFIG",
        })

    # upgrade edges
    seen = set()
    for row in rows:
        up = row["upgrade_to"]
        if up and (row["skill"], up) not in seen:
            seen.add((row["skill"], up))
            # compare values
            a = sk_map.get(row["skill"]); b = sk_map.get(up)
            diff = ""
            if a and b:
                for f in ("baseAttributes", "parameters"):
                    if a.get(f) != b.get(f):
                        diff += f"{f}:{a.get(f)}->{b.get(f)};"
            edge_rows.append({"from": row["skill"], "to": up, "difference": diff, "evidence": "RAW_CONFIG"})

    # write
    cols = ["skill", "nameID", "typeID", "quality", "weight", "level", "category", "detail", "buffs", "upgrade_to", "evidence"]
    with open(OUT / "B03_firstpool_54_skills.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    ecols = ["skill", "category", "baseAttributes", "hurtAttributes", "parameters", "CD", "maxCount", "selectIDs", "fireBullets", "buffs_resolved", "code_path", "evidence"]
    with open(OUT / "B03_skill_numeric_effects.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=ecols)
        w.writeheader()
        w.writerows(eff_rows)
    with open(OUT / "B03_skill_upgrade_edges.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["from", "to", "difference", "evidence"])
        w.writeheader()
        w.writerows(edge_rows)

    # summary
    from collections import Counter
    cat_dist = Counter(r["category"] for r in rows)
    qual_dist = Counter(r["quality"] for r in rows)
    print(f"54 skills: categories={dict(cat_dist)}")
    print(f"quality dist: {dict(qual_dist)}")
    print(f"upgrade edges: {len(edge_rows)}")
    # numeric coverage
    with_effect = [r for r in rows if r["category"] not in ("basic",)]
    print(f"skills with numeric/buff/trigger effect: {len(with_effect)}/54")
    basic = [r["skill"] for r in rows if r["category"] == "basic"]
    print(f"basic (no numeric fields): {basic}")


if __name__ == "__main__":
    main()
