#!/usr/bin/env python3
"""B-03 task 5: first-run player strength envelope.

SCENARIO model (NOT real P25/P50/P75 quantiles) at run levels 27/35/43.
Compares player effective damage/survival vs chapter-1 monster stat curve
(stage 10/20/25/40/50/60) from B-02.

Assumptions (all stated, not hidden):
  - base player Attack = 90 (member 301), crit multiplier = 150% (standard)
  - skill picks ~= run level - 1 (one choice per level-up)
  - damage bonuses are ADDITIVE on the same stat, multiplied across stats
  - no server formula reconstructed: this is a SCENARIO envelope
Produces: B03_run_power_envelope.csv
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

OUT = Path(__file__).parent / "out"
OUT.mkdir(parents=True, exist_ok=True)

# monster final stats at key stages (from B-02 combat curve, final = base*(1+sum%))
MONSTERS = {
    10: {"kind": "normal", "atk": 51.3, "hp": 246.6},
    20: {"kind": "normal", "atk": 59.4, "hp": 315.1},
    25: {"kind": "elite", "atk": 69.6, "hp": 907.2},
    40: {"kind": "elite", "atk": 95.7, "hp": 1360.8},
    50: {"kind": "normal", "atk": 108.0, "hp": 575.4},
    60: {"kind": "boss", "atk": 159.6, "hp": 435.5},
}


def damage_mult(attack_bonus, damage_bonus, crit_rate, combo_rate, extra_hits=0.0):
    """Effective per-hit damage multiplier over base 90.

    attack_bonus  : +Attack% (0.0-1.0)
    damage_bonus  : +DamageAdd% / NormalDamageAdd% (0.0-1.0)
    crit_rate     : 0.0-1.0
    combo_rate    : 0.0-1.0 (extra hit chance)
    extra_hits    : flat extra attacks per round (e.g. RoundStartKnife=1)
    """
    atk = 1.0 + attack_bonus
    dmg = 1.0 + damage_bonus
    crit = 1.0 + crit_rate * 0.5  # 150% crit
    combo = 1.0 + combo_rate
    return atk * dmg * crit * combo * (1.0 + extra_hits)


def survival_mult(hp_bonus, shield_frac=0.0):
    return 1.0 + hp_bonus + shield_frac


# SCENARIO definitions (explicit, labeled) — skill sets plausible from the 54 pool
SCEN = {
    "conservative": {
        "desc": "low quality draws / bad luck; few minor passives",
        "skills": {"NormalCritRate%=15": 1, "Miss%=10": 1, "Revenge%=15": 1, "NormalCombo%=15": 1},
        "attack_bonus": 0.05, "damage_bonus": 0.20, "crit_rate": 0.15,
        "combo_rate": 0.15, "hp_bonus": 0.0, "shield": 0.0, "extra_hits": 0.0,
    },
    "typical": {
        "desc": "median build: 1-2 damage passives + crit/combo + a buff",
        "skills": {"NormalDamageAdd%=25": 1, "BigSkillDamageAdd%=30": 1, "NormalCritRate%=15": 1,
                   "NormalCombo%=15": 1, "Attack%=15(buff30202)": 1},
        "attack_bonus": 0.20, "damage_bonus": 0.55, "crit_rate": 0.20,
        "combo_rate": 0.20, "hp_bonus": 0.05, "shield": 0.05, "extra_hits": 0.0,
    },
    "strong": {
        "desc": "high synergy: burst + high damage + crit + combo + knife",
        "skills": {"Attack%=100 burst(30101)": 1, "NormalDamageAdd%=65": 1, "NormalCritRate%=15": 1,
                   "NormalCombo%=20+ComboCount": 1, "BigSkillDamageAdd%=100": 1, "ReviveCount=1": 1,
                   "KnifeSuper%=100": 1},
        "attack_bonus": 0.45, "damage_bonus": 1.15, "crit_rate": 0.30,
        "combo_rate": 0.30, "hp_bonus": 0.10, "shield": 0.10, "extra_hits": 0.5,
    },
}

# run levels to evaluate (from B-02 exp chain)
LEVELS = [27, 35, 43]


def main():
    rows = []
    for scen, s in SCEN.items():
        dmg = damage_mult(s["attack_bonus"], s["damage_bonus"], s["crit_rate"], s["combo_rate"], s["extra_hits"])
        surv = survival_mult(s["hp_bonus"], s["shield"])
        rows.append({
            "scenario": scen, "desc": s["desc"],
            "run_levels": json.dumps(LEVELS, ensure_ascii=False),
            "damage_multiplier_vs_base90": round(dmg, 2),
            "survival_multiplier_vs_base": round(surv, 2),
            "model": "SCENARIO(not quantiles)",
            "skill_evidence": ";".join(s["skills"]),
            "assumptions": "additive same-stat; crit mult 150%; +1 extra hit=1.0x",
        })
        # per-stage effective hits to kill
        eff_atk = 90 * dmg
        for st, m in MONSTERS.items():
            hits = m["hp"] / eff_atk
            rows.append({
                "scenario": scen, "desc": f"stage {st} ({m['kind']})",
                "run_levels": "", "damage_multiplier_vs_base90": "",
                "survival_multiplier_vs_base": "",
                "model": f"player_eff_atk={eff_atk:.0f}; monster_hp={m['hp']}",
                "skill_evidence": f"hits_to_kill~={hits:.1f}; monster_atk={m['atk']}",
                "assumptions": "base 90 x mult; no server formula",
            })

    cols = ["scenario", "desc", "run_levels", "damage_multiplier_vs_base90",
            "survival_multiplier_vs_base", "model", "skill_evidence", "assumptions"]
    with open(OUT / "B03_run_power_envelope.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print("wrote B03_run_power_envelope.csv")
    for r in rows:
        if r["damage_multiplier_vs_base90"]:
            print(f"  {r['scenario']:12s} dmg x{r['damage_multiplier_vs_base90']} surv x{r['survival_multiplier_vs_base']}")
        else:
            print(f"    {r['desc']:28s} {r['skill_evidence']}")


if __name__ == "__main__":
    main()
