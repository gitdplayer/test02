#!/usr/bin/env python3
"""B-02 REVISION: player growth + skills + reward/drop analysis for chapter 1.

Revision fixes (GPT_REVIEW):
- tbhero_herolevel is OUT-OF-RUN persistent hero leveling (CODE_CONFIRMED via
  HotFix.dll: read by HeroDataModule/AddAttributeHero, NOT by RuntimePlayerData).
  It is NOT a fixed per-level increment; it is piecewise-accelerating.
- In-run player level uses tbchapter_skillexp (read by RuntimePlayerData.Init).
- Exp expectation chain is computed explicitly from per-stage battle counts.
- No hardcoded linear deltas; segments derived from table data.

Produces:
  B02_player_growth_rewards.csv
  B02_skills_firstpool.csv
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from b02_lib import Tables

OUT = Path("b02/out")
OUT.mkdir(parents=True, exist_ok=True)


def parse_attrs(s: str) -> dict:
    d = {}
    if s:
        for pair in s.split("|"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                d[k.strip()] = v.strip()
    return d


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


def hero_level_segments(t: Tables, hero_id: int) -> list[dict]:
    """Derive piecewise per-level increments from tbhero_herolevel (no hardcode)."""
    hl = sorted([r for r in t.get("tbhero_herolevel") if r.get("groupID") == hero_id],
                key=lambda x: x["level"])
    segs = []
    prev = None
    cur = None
    for r in hl:
        a = parse_attr_list(r["heroAttr"])
        lv = r["level"]
        if prev is None:
            base = a
            prev = a
            continue
        da = a["Attack"] - prev["Attack"]
        dh = a["HPMax"] - prev["HPMax"]
        dd = a["Defence"] - prev["Defence"]
        if cur is None:
            cur = {"start": lv, "end": lv, "dAtk": da, "dHp": dh, "dDef": dd}
        elif (da, dh, dd) == (cur["dAtk"], cur["dHp"], cur["dDef"]):
            cur["end"] = lv
        else:
            segs.append(cur)
            cur = {"start": lv, "end": lv, "dAtk": da, "dHp": dh, "dDef": dd}
        prev = a
    if cur:
        segs.append(cur)
    return {"hero_id": hero_id, "base_lv1": base, "total_levels": len(hl), "segments": segs}


def exp_expectation_chain(t: Tables) -> dict:
    """Explicit exp expectation chain for a 60-stage run.

    exp_total = sum_over_stages( battles(stage) * monsters_per_battle * exp_per_kill )
    """
    ch = t.row("tbchapter_chapter", 1)
    # battles per stage from eventQueue (battle-type event counts)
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
    # normal formations (group 2001, difficult 1): monster count + dropExp avg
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
    monsters_per_battle = sum(sizes) / len(sizes)
    exp_per_kill = sum(exps) / len(exps)
    stages = range(3, 61)  # 1-2 tutorial, battles start at 3
    total_exp_base = sum(battles.get(s, 1) for s in stages) * monsters_per_battle * exp_per_kill

    # exp curve
    se = sorted([r for r in t.get("tbchapter_skillexp") if r.get("groupId") == 101],
                key=lambda x: x["lv"])
    def lvl_from_exp(total):
        lv = 0
        rem = total
        for r in se:
            if rem >= r["expToNext"]:
                rem -= r["expToNext"]
                lv = r["lv"]
            else:
                return lv
        return 60

    return {
        "avg_battles_per_stage": round(sum(battles.values()) / len(battles), 2),
        "avg_monsters_per_battle": round(monsters_per_battle, 2),
        "avg_exp_per_kill": round(exp_per_kill, 1),
        "total_exp_base": round(total_exp_base),
        "run_level_base": lvl_from_exp(total_exp_base),
        "run_level_x1_5": lvl_from_exp(total_exp_base * 1.5),
        "run_level_x2": lvl_from_exp(total_exp_base * 2),
        "notes": "base = battle counts * monsters * exp; x1.5/x2 = kill-volume variance",
    }


def build():
    t = Tables()
    rows = []

    # ---- 1. player in-run base (member 301) ----
    member = t.row("tbgamemember_member", 301)
    rows.append({
        "domain": "player_base", "key": "hero_member_301",
        "value": json.dumps(parse_attrs(member.get("baseAttributes", "")), ensure_ascii=False),
        "detail": "roleType=%s skillIDs=%s | IN-RUN base reference (server formula UNKNOWN)" % (
            member.get("roleType"), str(member.get("skillIDs"))[:60]),
        "evidence": "RAW_CONFIG",
    })

    # ---- 2. OUT-OF-RUN hero level (tbhero_herolevel) ----
    seg = hero_level_segments(t, 301)
    rows.append({
        "domain": "hero_level", "key": "hero301_100lv",
        "value": json.dumps({
            "base_lv1": seg["base_lv1"],
            "total_levels": seg["total_levels"],
            "segments": seg["segments"],
        }, ensure_ascii=False),
        "detail": "OUT_OF_RUN persistent hero leveling; piecewise-accelerating, NOT linear. "
                  "CODE_CONFIRMED: read by HeroDataModule/AddAttributeHero (global hero attr), "
                  "not by RuntimePlayerData.",
        "evidence": "RAW_CONFIG+CODE_CONFIRMED",
    })
    # sample points
    hl = sorted([r for r in t.get("tbhero_herolevel") if r.get("groupID") == 301], key=lambda x: x["level"])
    for lv in [1, 10, 20, 40, 60, 100]:
        r = next((x for x in hl if x.get("level") == lv), None)
        if r:
            rows.append({
                "domain": "hero_level", "key": f"hero301_lv{lv}",
                "value": json.dumps(r.get("heroAttr"), ensure_ascii=False),
                "detail": f"levelupCost={r.get('levelupCost')} | OUT_OF_RUN",
                "evidence": "RAW_CONFIG",
            })

    # ---- 3. IN-RUN exp curve (tbchapter_skillexp) ----
    se = sorted([r for r in t.get("tbchapter_skillexp") if r.get("groupId") == 101], key=lambda x: x["lv"])
    rows.append({
        "domain": "exp_curve", "key": "skillexp_group101",
        "value": json.dumps([(r["lv"], r["expToNext"]) for r in se[:10]], ensure_ascii=False),
        "detail": f"lv1={se[0]['expToNext']} lv60={se[-1]['expToNext']} levels={len(se)} "
                  "| IN-RUN level (CODE_CONFIRMED: RuntimePlayerData.Init)",
        "evidence": "RAW_CONFIG+CODE_CONFIRMED",
    })

    # ---- 4. exp expectation chain ----
    chain = exp_expectation_chain(t)
    rows.append({
        "domain": "exp_income", "key": "exp_expectation_chain",
        "value": json.dumps(chain, ensure_ascii=False),
        "detail": "exp_total = Σ(battles_per_stage × monsters_per_battle × exp_per_kill); "
                  "monsters/exp from group-2001 diff=1 formations",
        "evidence": "DERIVED(inputs RAW_CONFIG)",
    })

    # ---- 5. skill pool ----
    fp = t.row("tbgameskillbuild_first", 1001)
    sb = {r["id"]: r for r in t.get("tbgameskillbuild_skillbuild")}
    fp_rows = []
    for sid in fp["skills"]:
        b = sb.get(sid, {})
        sk = t.row("tbgameskill_skill", sid) or {}
        fp_rows.append({
            "skill": sid, "quality": b.get("quality", ""), "weight": b.get("weight", ""),
            "level": b.get("level", ""), "skillType": sk.get("typeID", ""),
            "params": sk.get("parameters", "")[:120],
        })
    q = sum(1 for r in fp_rows if r["params"])
    rows.append({
        "domain": "skill_pool", "key": "firstpool_1001",
        "value": json.dumps({"size": len(fp_rows), "with_params": q}, ensure_ascii=False),
        "detail": f"quality dist: 0={sum(1 for r in fp_rows if r['quality']==0)}, "
                  f"1={sum(1 for r in fp_rows if r['quality']==1)}, 2={sum(1 for r in fp_rows if r['quality']==2)}",
        "evidence": "RAW_CONFIG",
    })
    sr = {r["id"]: r for r in t.get("tbgameskillbuild_skillrandom")}
    rows.append({
        "domain": "skill_pool", "key": "skillrandom_quality_weights",
        "value": json.dumps({k: v["weight"] for k, v in list(sr.items())[:8]}, ensure_ascii=False),
        "detail": "quality pool weights (raw weights, not %)", "evidence": "RAW_CONFIG",
    })
    rows.append({
        "domain": "skill_pool", "key": "selectskill_rules",
        "value": json.dumps(t.get("tblevel_selectskill"), ensure_ascii=False)[:300],
        "detail": "level->candidate rules", "evidence": "RAW_CONFIG",
    })

    # ---- 6. rewards ----
    ch = t.row("tbchapter_chapter", 1)
    prob_rows = []
    for did in ch.get("dropID", []):
        for rule in t.by("tbitem_drop", "drop_id", did):
            rewards = rule.get("reward") or []
            total_w = sum(int(r.split(",")[2]) for r in rewards if "," in r)
            for rw in rewards:
                if "," not in rw:
                    continue
                item, qty, w = rw.split(",")
                prob_rows.append({
                    "drop_id": did, "reward": rw, "pool_total_weight": total_w,
                    "real_prob_pct": round(100 * int(w) / total_w, 2) if total_w else "",
                    "evidence": "DERIVED(pool weight)",
                })
    rows.append({
        "domain": "reward_drop", "key": "chapter_dropID_probabilities",
        "value": json.dumps(prob_rows, ensure_ascii=False)[:400],
        "detail": "chapter 1 dropID probabilities", "evidence": "DERIVED",
    })
    rows.append({
        "domain": "reward_milestone", "key": "boxbuild",
        "value": json.dumps(ch.get("boxBuild"), ensure_ascii=False),
        "detail": f"boxBuild entries; box table ids={list({r['id'] for r in t.get('tbchapter_boxbuild')})[:10]}",
        "evidence": "RAW_CONFIG",
    })
    rows.append({
        "domain": "reward_milestone", "key": "reward_stages",
        "value": json.dumps(ch.get("rewardStage"), ensure_ascii=False),
        "detail": f"dropID={ch.get('dropID')} star={ch.get('star')}", "evidence": "RAW_CONFIG",
    })
    rows.append({
        "domain": "reward_economy", "key": "gold_and_etc",
        "value": json.dumps({
            "battleGoldDrop": ch.get("battleGoldDrop"), "goldDrop": ch.get("goldDrop"),
            "gemDrop": ch.get("gemDrop"), "packageDrop": ch.get("packageDrop"),
            "battleMaxDropGold": ch.get("battleMaxDropGold"),
        }, ensure_ascii=False),
        "detail": "gold/gem/package drops per battle", "evidence": "RAW_CONFIG",
    })

    cols = ["domain", "key", "value", "detail", "evidence"]
    with open(OUT / "B02_player_growth_rewards.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    with open(OUT / "B02_skills_firstpool.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["skill", "quality", "weight", "level", "skillType", "params"])
        w.writeheader()
        w.writerows(fp_rows)

    print(f"wrote B02_player_growth_rewards.csv ({len(rows)} rows) and B02_skills_firstpool.csv ({len(fp_rows)} rows)")
    print("exp chain:", json.dumps(chain, ensure_ascii=False))


if __name__ == "__main__":
    build()
