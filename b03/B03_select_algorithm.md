# B-03 三选一技能选择算法还原

证据标注：`CODE_CONFIRMED`（HotFix.dll 反汇编）/ `RAW_CONFIG`（配置表）/ `DERIVED` / `UNKNOWN`。

## 参与的系统与类

| 组件 | 类 / 表 | 角色 |
|---|---|---|
| 首局技能池 | `tbgameskillbuild_first` id=1001 | 54 个可出技能 |
| 技能配置 | `tbgameskillbuild_skillbuild` | weight(100/70)、quality、level、skillId |
| 技能定义 | `tbgameskill_skill` | typeID、parameters、baseAttributes、buff 链 |
| 品质权重 | `tbgameskillbuild_skillrandom` | `[7500,2500,0]` 等品质池权重 |
| 候选规则 | `tblevel_selectskill` | `["3","1","1","1"]`（候选数等） |
| 服务端算法 | `Server.LearnSkillController.GetRandomSkills` | 候选生成（CODE_CONFIRMED） |
| 池过滤 | `ServerGameEvent.RuntimeSkillBuildFactory` | GetActiveOtherSkills/GetActiveComposeSkills |
| 客户端触发 | `HotFix.PlayerBehaviorData.AddLevelUpSelectSkill` | refreshNum、beginSelectSkillList |
| 首抽 | `RuntimeSkillBuildFactory.GetFirstSelectSkillSeed` | 首抽种子 |

## 算法伪代码

```
# 每次"学习技能"事件（升级、特殊事件、battleSkillArea 技能点）
function SelectSkill(level):
    # 1) 取技能池（首局 = tbgameskillbuild_first 1001 -> 54 技能）
    pool = get_first_pool()                          # RAW_CONFIG

    # 2) 过滤（服务端，CODE_CONFIRMED）
    candidates = []
    for skill in pool:
        if skill.id not in learned_skills:          # 已学技能出池
            if skill passes prereq (needGroup):      # 前置检查
                candidates.append(skill)

    # 3) 加权抽取 N 个候选（N 来自 select 规则，默认 3）
    #    权重 = skillbuild.weight（100/70）
    #    品质先用 skillrandom 权重池抽品质，再在品质内按技能权重抽
    #    （boss 变体用 tag 累加，RuntimeSkillBuildFactory.RandomSkill，CODE_CONFIRMED）
    for i in range(candidate_count):                 # RAW_CONFIG: 3
        quality = roll_quality(skillrandom_weights)  # DERIVED
        skill = weighted_draw(candidates, quality, weight)
        candidates.remove(skill)                     # 不重复出同一技能

    # 4) 去重/已满级处理
    #    同一技能组（skillGroupId）已抽到 -> 给升级版（100xxx -> 110xxx）
    #    upgrade_edge = same skillGroupId next level  # RAW_CONFIG

    # 5) 玩家选 1 -> learned_skills.add(selected)
    #    若已满级（GetSkillBuildGroupMaxLevel）则移出池   # CODE_CONFIRMED

# 刷新机制
function RefreshSkill():
    if refreshNum < GetCanRefreshSkillCount():      # CODE_CONFIRMED
        重新生成候选；refreshNum++

# 首抽特殊规则
function FirstSelect():
    seed = GetFirstSelectSkillSeed()                # CODE_CONFIRMED
    # 首局固定给第一个技能（特殊规则，具体选择 DERIVED/UNKNOWN）
```

## 已确认点（CODE_CONFIRMED）

1. **已学技能从池中移除**：`GetRandomSkills` 中对每个候选调用 `GetLearnedSkills`，已学则跳过（反汇编确认）。
2. **加权抽取**：`RuntimeSkillBuildFactory.RandomSkill` 用 `tag` 累加做加权随机（Boss 技能组变体）；主循环权重来自 skillbuild.weight（DERIVED 推理：weight 字段 100/70）。
3. **种子驱动**：`GetFirstSelectSkillSeed` / `GetRefreshSkillSeed` / `levelUpSkillSeed` — 服务端种子决定随机序列（客户端镜像）。
4. **刷新计数**：`AddLevelUpSelectSkill(refreshNum, ...)`、`GetCanRefreshSkillCount` — 每局有刷新次数限制。
5. **升级**：同一 `skillGroupId` 组内 100xxx→110xxx 为升级版（RAW_CONFIG，5 组确认）。

## 未确认点（UNKNOWN / DERIVED）

- 品质权重 `[7500,2500,0]` **具体在哪个等级/阶段使用**（skillrandom 有 8+ 个 id，语义为不同场景/等级池）→ UNKNOWN。
- 候选数"3"的具体来源（tblevel_selectskill 首元素=3，但主循环是否恒 3 未完全确认）→ DERIVED。
- 首抽固定给哪个技能 → UNKNOWN（种子/服务端）。
- 三个候选是否可同品质/同系列 → UNKNOWN（未见显式互斥配置）。
- `tblevel_selectskill` 数组各字段（`["3","1","1","1"]`）逐字段语义 → DERIVED（首元素候选数，其余 UNKNOWN）。

## 关键结论

三选一 = **"池（54）→ 已学过滤 → 品质加权(7500/2500/0) → 技能加权(100/70) → 抽3选1 → 重复给升级版"**。
决定权在服务端（种子），客户端镜像展示；这是防作弊/确定性的标准做法。
