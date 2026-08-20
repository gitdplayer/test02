#!/usr/bin/env python3
"""B-02: build chapter-1 stage timeline + combat difficulty curve.

Produces:
  B02_day_1_60_timeline.csv  — per-stage event layout (day ~= stage)
  B02_combat_curve_1_60.csv  — per-stage representative monster stats

Evidence tags: RAW_CONFIG / CODE_CONFIRMED / DERIVED / UNKNOWN
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from b02_lib import Tables

OUT = Path("b02/out")
OUT.mkdir(parents=True, exist_ok=True)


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


def member_stats(t: Tables, mid: int) -> dict:
    r = t.row("tbgamemember_member", mid)
    if not r:
        return {}
    a = parse_attrs(r.get("baseAttributes", ""))
    return {
        "member": mid,
        "name": r.get("nameLanguageID", ""),
        "roleType": r.get("roleType", 0),
        "attack": a.get("Attack", 0),
        "hp": a.get("HPMax", 0),
        "defence": a.get("Defence", 0),
        "speed": a.get("Speed", 5),
        "dropExp": r.get("dropExp", [0, 0]),
        "dropCoin": r.get("dropCoin", [0, 0]),
    }


def formation_members(t: Tables, formation: dict) -> list[dict]:
    """Resolve pos1..15 -> member stats (dedup by member id, count as units)."""
    units = []
    for i in range(1, 16):
        mid = formation.get(f"pos{i}", 0)
        if mid:
            st = member_stats(t, mid)
            if st:
                units.append(st)
    return units


def build():
    t = Tables()
    ch = t.row("tbchapter_chapter", 1)
    total = int(ch["totalStage"])

    # parse eventQueue
    stage_events: dict[int, list[tuple[int, int]]] = {}
    for entry in ch["eventQueue"]:
        parts = entry.split(",")
        start, end = int(parts[0]), int(parts[1])
        evs = []
        for e in parts[2:]:
            eid, cnt = e.split("&")
            evs.append((int(eid), int(cnt)))
        for s in range(start, end + 1):
            stage_events[s] = evs

    start_events = ch.get("startEvent", [])
    normal_events = ch.get("normalEvent", [])
    difficult_stages = set(ch.get("difficultStage", []))
    reward_stages = set(ch.get("rewardStage", []))

    def event_semantics(evtid: int) -> dict:
        r = t.row("tbchapter_eventtype", evtid)
        if not r:
            return {"id": evtid, "gameEventType": "?", "battle": False, "desc": "?"}
        g = r["gameEventType"]
        ev = r["events"]
        first = ev[0] if isinstance(ev, list) else ev
        res = t.row("tbchapter_eventres", first) if first else None
        path = (res or {}).get("path", "")
        kind = {
            0: "begin/special-option",
            1: "battle-normal",
            2: "option-choice",
            3: "fight",
            4: "fight-elite",
            5: "fight-boss",
        }.get(g, f"type{g}")
        battle = g in (1, 3, 4, 5)
        return {
            "id": evtid, "gameEventType": g, "battle": battle,
            "desc": kind, "path": path,
        }

    # monster pools
    mc = t.get("tbmonstercfg_monstercfg")
    group_normal = [r for r in mc if r["group"] == 2001]
    form_elite = t.row("tbmonstercfg_monstercfg", 201)
    form_boss = t.row("tbmonstercfg_monstercfg", 301)

    # stage scaling from tbchapter_stageupgrade group 1
    su = {int(r["id"]): r for r in t.get("tbchapter_stageupgrade") if r["group"] == ch.get("stageUpgradeGroup", 1)}
    ch_attrs = parse_attrs(ch.get("attributes", ""))
    normal_attr = parse_attrs(ch.get("normalBattleAttr", ""))
    elite_attr = parse_attrs(ch.get("eliteBattleAttr", ""))
    boss_attr = parse_attrs(ch.get("bossBattleAttr", ""))

    # normalize member stat pools -> (units_per_battle_avg, avg_unit_stats)
    def pool_for(battle_kind: str) -> tuple[float, list[dict]]:
        if battle_kind == "elite":
            fm = formation_members(t, form_elite) if form_elite else []
            return (len(fm), fm)
        if battle_kind == "boss":
            fm = formation_members(t, form_boss) if form_boss else []
            return (len(fm), fm)
        # normal: per-formation averages over group 2001 difficult=1
        per_form = []
        all_units = []
        for f in group_normal:
            if f.get("difficult") == 1:
                fm = formation_members(t, f)
                if fm:
                    per_form.append(fm)
                    all_units.extend(fm)
        avg_per_battle = sum(len(x) for x in per_form) / len(per_form) if per_form else 0.0
        return (avg_per_battle, all_units)

    # row writer
    timeline_rows = []
    curve_rows = []
    for stage in range(1, total + 1):
        # determine events
        if stage in stage_events:
            evs = stage_events[stage]
        elif stage <= len(start_events):
            evs = [(start_events[stage - 1], 1)]
        else:
            evs = [(e, 1) for e in normal_events]

        sem = [event_semantics(e) for e, _ in evs]
        battle_events = [s for s in sem if s["battle"]]
        has_battle = bool(battle_events)

        # battle kind: event-driven (g5=final boss, g4=elite fight, difficultStage=elite)
        gtypes = sorted(s["gameEventType"] for s in sem if isinstance(s["gameEventType"], int))
        battle_kind = "none"
        if 5 in gtypes:
            battle_kind = "boss"
        elif 4 in gtypes:
            battle_kind = "elite"
        elif stage in difficult_stages:
            battle_kind = "elite"
        elif has_battle:
            battle_kind = "normal"

        # stage upgrade modifier (group 1, id == stage)
        su_row = su.get(stage, {})
        su_attrs = parse_attrs(su_row.get("attr", ""))

        # representative monster stats
        n_units_avg, units = pool_for(battle_kind) if battle_kind != "none" else (0.0, [])
        if units:
            atk = sum(u["attack"] for u in units) / len(units)
            hp = sum(u["hp"] for u in units) / len(units)
            spd = sum(u.get("speed", 5) for u in units) / len(units)
            n_units = n_units_avg
            battle_attr = {"normal": normal_attr, "elite": elite_attr, "boss": boss_attr}.get(battle_kind, {})

            final_atk = atk * (1 + (ch_attrs.get("Attack%", 0) + battle_attr.get("Attack%", 0) + su_attrs.get("Attack%", 0)) / 100)
            final_hp = hp * (1 + (ch_attrs.get("HPMax%", 0) + battle_attr.get("HPMax%", 0) + su_attrs.get("HPMax%", 0)) / 100)
            su_atk_pct = su_attrs.get("Attack%", 0)
            su_hp_pct = su_attrs.get("HPMax%", 0)
        else:
            atk = hp = spd = n_units = final_atk = final_hp = 0.0
            su_atk_pct = su_hp_pct = 0
            battle_attr = {}

        timeline_rows.append({
            "day_stage": stage,
            "battle_kind": battle_kind,
            "has_battle": has_battle,
            "event_ids": "+".join(f"{e}:{c}" for e, c in evs),
            "event_semantics": ";".join(f"{s['id']}={s['desc']}" for s in sem),
            "eventres_path": ";".join(s["path"].split("/")[-1] for s in sem if s["path"]),
            "difficultStage_flag": stage in difficult_stages,
            "rewardStage_flag": stage in reward_stages,
            "stage_upgrade_attack_pct": su_atk_pct,
            "stage_upgrade_hp_pct": su_hp_pct,
            "evidence": "RAW_CONFIG",
        })

        # relative durability index = monster final HP / player reference attack 90
        # NOTE: NOT a real TTK (player damage formula is server-side/UNKNOWN)
        ref_atk = 90.0
        dur_index = round(final_hp / ref_atk, 1) if final_hp else ""
        curve_rows.append({
            "day_stage": stage,
            "battle_kind": battle_kind,
            "monster_units": n_units,
            "monster_base_attack_avg": round(atk, 2),
            "monster_base_hp_avg": round(hp, 2),
            "monster_base_speed_avg": round(spd, 2),
            "stage_atk_pct": su_atk_pct,
            "stage_hp_pct": su_hp_pct,
            "battle_attr": json.dumps(battle_attr, ensure_ascii=False),
            "final_attack_avg": round(final_atk, 2),
            "final_hp_avg": round(final_hp, 2),
            "rel_durability_index_atk90": dur_index,
            "evidence": "DERIVED(factor=base*(1+sum%)), members RAW_CONFIG; "
                       "durability=HP/90 NOT real TTK",
        })

    # write CSVs
    tcols = ["day_stage", "battle_kind", "has_battle", "event_ids", "event_semantics",
             "eventres_path", "difficultStage_flag", "rewardStage_flag",
             "stage_upgrade_attack_pct", "stage_upgrade_hp_pct", "evidence"]
    ccols = ["day_stage", "battle_kind", "monster_units", "monster_base_attack_avg",
             "monster_base_hp_avg", "monster_base_speed_avg", "stage_atk_pct",
             "stage_hp_pct", "battle_attr", "final_attack_avg", "final_hp_avg",
             "rel_durability_index_atk90", "evidence"]
    with open(OUT / "B02_day_1_60_timeline.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=tcols)
        w.writeheader()
        w.writerows(timeline_rows)
    with open(OUT / "B02_combat_curve_1_60.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=ccols)
        w.writeheader()
        w.writerows(curve_rows)

    # summary print
    print("wrote B02_day_1_60_timeline.csv and B02_combat_curve_1_60.csv")
    for stage in [1, 6, 10, 20, 25, 26, 40, 41, 50, 60]:
        r = next(x for x in curve_rows if x["day_stage"] == stage)
        print(f"  stage {stage:3d} {r['battle_kind']:7s} units={int(r['monster_units']):3d} "
              f"atk {r['monster_base_attack_avg']:>6} -> {r['final_attack_avg']:>8} | "
              f"hp {r['monster_base_hp_avg']:>6} -> {r['final_hp_avg']:>8} | "
              f"dur_idx(atk90)={r['rel_durability_index_atk90']}")


if __name__ == "__main__":
    build()
