#!/usr/bin/env python3
"""B-02 task 1: reference map for the first-run (chapter 1) data chain."""
from __future__ import annotations

import csv
from pathlib import Path

OUT = Path("b02/out")

# source_table, source_field, target_table, target_field, relation, confidence, note
ROWS = [
    ("tbchapter_chapter", "eventQueue", "tbchapter_eventtype", "id",
     "stage-range -> eventtype ids (eventQueue 'start,end,id&cnt,...')", "HIGH(RAW_CONFIG)", "27 ranges cover stages 6-60; stages 1-5 via startEvent"),
    ("tbchapter_chapter", "startEvent", "tbchapter_eventtype", "id",
     "stage 1..5 -> eventtype id (array index)", "HIGH(RAW_CONFIG)", "event types 1-5"),
    ("tbchapter_chapter", "normalEvent", "tbchapter_eventtype", "id",
     "fallback normal events for uncovered stages", "MEDIUM(DERIVED)", "not used in ch1 (all stages covered)"),
    ("tbchapter_eventtype", "gameEventType", "-", "-",
     "0=begin/special-option,1=battle-normal,2=option-choice,3=fight,4=fight-elite,5=fight-boss", "HIGH(RAW_CONFIG+CODE)", "401/402/403 -> g3/g4/g5 fight events; 105/106/102 -> g1"),
    ("tbchapter_eventtype", "events", "tbchapter_eventres", "id",
     "eventtype -> concrete event asset ids", "HIGH(RAW_CONFIG)", ""),
    ("tbchapter_eventres", "path", "-", "-",
     "Unity ScriptableObject event asset (content not in JSON)", "HIGH(RAW_CONFIG)", "battle formation / option content lives in the .asset"),
    ("tbchapter_chapter", "monsterGroup", "tbmonstercfg_monstercfg", "group/id",
     "index 0=normal pool (group=2001), 1=elite (id=201), 2=boss (id=301) [DERIVED]", "MEDIUM(DERIVED)", "GetMonsterGroup(battleType) indexes list; exact index map inferred"),
    ("tbmonstercfg_monstercfg", "pos1..pos15", "tbgamemember_member", "id",
     "formation slot -> unit member id", "HIGH(RAW_CONFIG)", "up to 15 slots; baseSpeed on formation"),
    ("tbgamemember_member", "baseAttributes", "-", "-",
     "'Attack=x|HPMax=y|Defence=z' unit base stats", "HIGH(RAW_CONFIG)", "player hero id=301: Attack=90 HPMax=400 Def=25 Speed=5"),
    ("tbgamemember_member", "roleType", "-", "-",
     "2=hero/player, 3=normal monster, 4=elite monster", "HIGH(RAW_CONFIG)", ""),
    ("tbchapter_chapter", "stageUpgradeGroup", "tbchapter_stageupgrade", "group",
     "chapter -> per-stage attack/HP scaling group", "HIGH(CODE_CONFIRMED)", "CalcAttributesUpgrade reads this table"),
    ("tbchapter_stageupgrade", "attr", "-", "-",
     "'Attack%=x|HPMax%=y' per-stage monster stat modifier", "HIGH(RAW_CONFIG)", "group1: stage1-10 atk-5%; 11-15 hp+10%; ... 56-60 atk+120%/hp+240%"),
    ("tbchapter_chapter", "attributes", "-", "-",
     "chapter-wide monster stat modifier", "HIGH(RAW_CONFIG)", "ch1: Attack%=0|HPMax%=0"),
    ("tbchapter_chapter", "normalBattleAttr/eliteBattleAttr/bossBattleAttr", "-", "-",
     "battle-type stat modifiers", "HIGH(RAW_CONFIG)", "ch1 normal atk+0%/hp-10%, elite atk-5%/hp-10%, boss atk-10%/hp-5%"),
    ("tbchapter_chapter", "difficultStage", "-", "-",
     "elite-stage markers [26,41]", "HIGH(RAW_CONFIG)", "used by GetDifficult"),
    ("tbchapter_chapter", "rewardStage", "-", "-",
     "milestone/reward stages [25,40,60]", "HIGH(RAW_CONFIG)", "25/40 fight 402, 60 fight 403(final)"),
    ("tbgamemember_member", "dropExp", "-", "-",
     "exp gained on kill (range)", "HIGH(RAW_CONFIG)", "e.g. 200401=[60,80]"),
    ("tbgamemember_member", "dropCoin", "-", "-",
     "coin gained on kill (range)", "HIGH(RAW_CONFIG)", "e.g. 200401=[150,250]"),
    ("tbhero_herolist", "memberId", "tbgamemember_member", "id",
     "hero -> combat member", "HIGH(RAW_CONFIG)", "hero 301 -> member 301"),
    ("tbhero_herolevel", "groupID/level", "tbhero_herolist", "id",
     "hero level -> heroAttr (HPMax/Attack/Defence)", "HIGH(RAW_CONFIG)", "+148 HP/+37 Atk/+8 Def per level"),
    ("tbchapter_skillexp", "groupId/lv", "-", "-",
     "in-run level -> expToNext (level curve)", "HIGH(RAW_CONFIG)", "group101 lv1=75, then +10/level to lv60"),
    ("tbgameskillbuild_first", "id/skills", "tbgameskillbuild_skillbuild", "id",
     "first-run skill pool (1001=54 skills) -> skillbuild entries", "HIGH(RAW_CONFIG)", "quality 0/1/2, weight 100/70"),
    ("tbgameskillbuild_skillbuild", "skillId", "tbgameskill_skill", "id",
     "skillbuild -> skill definition", "HIGH(RAW_CONFIG)", ""),
    ("tbgameskill_skill", "typeID/parameters", "-", "-",
     "skill type + JSON effect params (firebullet/buff ids)", "HIGH(RAW_CONFIG)", "10/54 first-pool skills have params; type1 basics are code-driven"),
    ("tbgameskillbuild_skillrandom", "id", "-", "-",
     "quality weight pools for skill draw", "HIGH(RAW_CONFIG)", "e.g. id1=[7500,2500,0]"),
    ("tblevel_selectskill", "ID", "-", "-",
     "candidate count/rules for skill choice", "HIGH(RAW_CONFIG)", "['3','1','1','1']=3 candidates"),
    ("tbchapter_chapter", "dropID", "tbitem_drop", "drop_id",
     "chapter -> drop rule ids", "HIGH(RAW_CONFIG)", "ch1=[10011,10012,10013]"),
    ("tbitem_drop", "reward", "-", "-",
     "'item,qty,weight' reward entries (weight pool)", "HIGH(RAW_CONFIG)", "prob = weight / pool_total"),
    ("tbchapter_chapter", "boxBuild", "tbchapter_boxbuild", "id",
     "box type weights", "HIGH(RAW_CONFIG)", "ch1 ['1,0,100','2,50,100','3,50,100']"),
    ("tbchapter_boxbuild", "memberId", "tbgamemember_member", "id",
     "box -> granted member (skill/hero)", "HIGH(RAW_CONFIG)", "10201-10203"),
    ("tbchapter_chapter", "battleGoldDrop/goldDrop/gemDrop/packageDrop", "-", "-",
     "economy: gold ranges, gem, package weights", "HIGH(RAW_CONFIG)", "battleGoldDrop ['30,90','200,350','300,450']"),
    ("tbchapter_chapter", "battleSkillArea/battleAttributeArea", "-", "-",
     "skill/attribute event counts on board", "MEDIUM(DERIVED)", "ch1: skill 45, attr 9"),
    ("tbchapter_chapter", "staminaReturn", "-", "-",
     "stamina returned at milestones", "HIGH(RAW_CONFIG)", "[3,2,1]"),
    ("tbchapter_chapter", "cost", "-", "-",
     "chapter cost (stamina?)", "HIGH(RAW_CONFIG)", "[9,5]"),
]


def main():
    with open(OUT / "B02_reference_map.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["source_table", "source_field", "target_table", "target_field", "relation", "confidence", "note"])
        for r in ROWS:
            w.writerow(r)
    print(f"wrote B02_reference_map.csv ({len(ROWS)} rows)")


if __name__ == "__main__":
    main()
