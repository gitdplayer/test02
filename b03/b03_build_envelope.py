#!/usr/bin/env python3
"""B-03 task 5 REVISION: level-sensitive strength envelope.

Fixes (GPT_REVIEW):
- lv27/35/43 participate via pick counts picks(L)=L-1 (each level-up = one choice).
- Skill values parsed from RAW_CONFIG (baseAttributes/buff chain) per skill id.
- Only POSITIVE per-stat contributions counted (tradeoff skills are 0, not negative).
- Realistic caps (ASSUMPTION) prevent unbounded multiplicative blowup.
- Crit multiplier explicitly ASSUMPTION (150%, not config/code confirmed).
- No claim that skills are the ONLY means to beat +240% HP.

mult = (1+attack) * (1+damage) * (1 + crit*CRIT_BONUS) * (1+combo) * (1+extra_hits)
caps: damage<=2.0 attack<=1.0 crit<=0.40 combo<=0.40 extra_hits<=2.0

Produces: B03_run_power_envelope.csv
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / ".." / "b02"))
from b02_lib import Tables  # noqa: E402

OUT = Path(__file__).parent / "out"

CRIT_BONUS = 0.5  # 150% crit -> +0.5x  [ASSUMPTION, not config/code confirmed]
CRIT_BONUS_NOTE = "ASSUMPTION: crit multiplier 150% (not confirmed from config/code)"
CAPS = {"damage": 2.0, "attack": 1.0, "crit": 0.40, "combo": 0.40, "extra_hits": 2.0}
# scenario -> bias on drawing damage-relevant skills (pool proportion 14/54)
# conservative: weak bias; typical: as-is; strong: refresh/prioritize damage
TIER_BIAS = {"conservative": 0.7, "typical": 1.0, "strong": 1.4}

MONSTERS = {
    10: {"kind": "normal", "atk": 51.3, "hp": 246.6},
    20: {"kind": "normal", "atk": 59.4, "hp": 315.1},
    25: {"kind": "elite", "atk": 69.6, "hp": 907.2},
    40: {"kind": "elite", "atk": 95.7, "hp": 1360.8},
    50: {"kind": "normal", "atk": 108.0, "hp": 575.4},
    60: {"kind": "boss", "atk": 159.6, "hp": 435.5},
}


def parse_attrs(s: str) -> dict[str, float]:
    d = {}
    if not s:
        return d
    for pair in s.split("|"):
        pair = pair.strip()
        if "=" in pair:
            k, v = pair.split("=", 1)
            try:
                d[k.strip()] = float(v.strip())
            except ValueError:
                pass
    return d


def skill_value(t: Tables, sid: int) -> dict:
    sk = t.row("tbgameskill_skill", sid)
    sb = t.row("tbgameskillbuild_skillbuild", sid)
    out = {"sid": sid, "q": sb.get("quality") if sb else 0, "w": sb.get("weight", 0) if sb else 0,
           "damage": 0.0, "crit": 0.0, "combo": 0.0, "attack": 0.0, "extra_hits": 0.0}
    if not sk:
        return out
    a = parse_attrs(sk.get("baseAttributes", ""))
    # POSITIVE per-stat contributions only
    for k in ("NormalDamageAdd%", "SkillDamageAdd%", "BigSkillDamageAdd%", "DamageAdd%"):
        v = a.get(k, 0)
        if v > 0:
            out["damage"] += v / 100.0
    out["crit"] += max(0.0, a.get("NormalCritRate%", 0)) / 100.0
    out["crit"] += max(0.0, a.get("CritRate%", 0)) / 100.0
    out["combo"] += max(0.0, a.get("NormalCombo%", 0)) / 100.0
    if a.get("NormalComboCount", 0) > 0:
        out["extra_hits"] += 0.5
    if a.get("RoundStartKnifeCount", 0) > 0:
        out["extra_hits"] += 0.5
    # attack buffs via buff chain (addAttributes Attack%)
    for f in ("skillStartOwnerAddBuffs", "skillEndOwnerAddBuffs"):
        b = sk.get(f)
        if isinstance(b, dict):
            for bid in b.get("buffIDs", []):
                br = t.row("tbgamebuff_buff", bid)
                if br:
                    aa = parse_attrs(br.get("addAttributes", ""))
                    if aa.get("Attack%", 0) > 0:
                        out["attack"] += aa["Attack%"] / 100.0
    return out


def mult(d: dict) -> float:
    return ((1 + min(d["attack"], CAPS["attack"]))
            * (1 + min(d["damage"], CAPS["damage"]))
            * (1 + min(d["crit"], CAPS["crit"]) * CRIT_BONUS)
            * (1 + min(d["combo"], CAPS["combo"]))
            * (1 + min(d["extra_hits"], CAPS["extra_hits"])))


def main():
    t = Tables()
    fp = t.row("tbgameskillbuild_first", 1001)["skills"]
    vals = [skill_value(t, s) for s in fp]
    # damage-relevant pool = skills with any positive damage/crit/combo/attack contribution
    dmg_pool = [d for d in vals if (d["damage"] + d["crit"] + d["combo"] + d["attack"] + d["extra_hits"]) > 0]
    dmg_pool.sort(key=mult)
    n_dmg = len(dmg_pool)
    print(f"pool: {len(vals)} skills; damage-relevant: {n_dmg}; "
          f"value range x{mult(dmg_pool[0]):.2f}..x{mult(dmg_pool[-1]):.2f}")

    rows = []
    pool_dmg_share = n_dmg / len(vals)  # 14/54
    for level in (27, 35, 43):
        n_picks = level - 1
        for tier in ("conservative", "typical", "strong"):
            # damage skills drawn ~= picks * (damage share) * tier bias
            eff = int(n_picks * pool_dmg_share * TIER_BIAS[tier])
            eff = max(1, min(eff, n_dmg))
            # select eff skills: conservative=low ranks, strong=high ranks, typical=middle/weighted
            if tier == "conservative":
                pool = dmg_pool[: max(1, n_dmg // 2)]
            elif tier == "strong":
                pool = dmg_pool[n_dmg // 2:]
            else:
                pool = dmg_pool
            rnd = random.Random(level * 7919 + len(tier))
            wsum = sum(d["w"] for d in pool)
            chosen = []
            for _ in range(eff):
                r = rnd.uniform(0, wsum)
                acc = 0
                for d in pool:
                    acc += d["w"]
                    if r <= acc:
                        chosen.append(d)
                        break
            agg = {"damage": 0.0, "crit": 0.0, "combo": 0.0, "attack": 0.0, "extra_hits": 0.0}
            for d in chosen:
                for k in agg:
                    agg[k] += d[k]
            m = mult(agg)
            sids = sorted(set(d["sid"] for d in chosen))
            rows.append({
                "run_level": level, "scenario": tier, "picks": n_picks,
                "effective_damage_picks": eff,
                "skill_ids": ";".join(str(x) for x in sids[:15]),
                "damage_multiplier": round(m, 2),
                "agg": json.dumps({k: round(min(v, CAPS[k]), 3) for k, v in agg.items()},
                                  ensure_ascii=False),
                "crit_note": CRIT_BONUS_NOTE,
                "evidence": "picks=L-1(DERIVED); skill values RAW_CONFIG; caps+crit=ASSUMPTION",
            })
            for st, mst in MONSTERS.items():
                eff_atk = 90 * m
                rows.append({
                    "run_level": level, "scenario": f"{tier}@st{st}({mst['kind']})",
                    "picks": "", "effective_damage_picks": "",
                    "skill_ids": "",
                    "damage_multiplier": "",
                    "agg": f"player_eff_atk={eff_atk:.0f}; monster_hp={mst['hp']}; "
                           f"monster_atk={mst['atk']}; hits_to_kill={mst['hp']/eff_atk:.1f}",
                    "crit_note": "", "evidence": "DERIVED from envelope x monster curve",
                })

    cols = ["run_level", "scenario", "picks", "effective_damage_picks", "skill_ids",
            "damage_multiplier", "agg", "crit_note", "evidence"]
    with open(OUT / "B03_run_power_envelope.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    print("wrote B03_run_power_envelope.csv")
    for r in rows:
        if r["damage_multiplier"]:
            print(f"  lv{r['run_level']} {r['scenario']:12s} picks={r['picks']} "
                  f"eff={r['effective_damage_picks']} x{r['damage_multiplier']:>5}")


if __name__ == "__main__":
    main()
