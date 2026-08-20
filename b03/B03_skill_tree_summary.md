# B-03 技能升级链 / 技能树摘要

## 升级机制（RAW_CONFIG + CODE_CONFIRMED）

- 同一 `skillGroupId` 组内的 `100xxx → 110xxx` 是 **Lv1 → Lv2** 升级版（`tbgameskill_skill`）。
- **升级触发**：玩家已拥有 Lv1 后再抽到同组技能 → 升级为 Lv2（服务端 `GetSkillBuildGroupMaxLevel` 检查，CODE_CONFIRMED）。
- 升级版**不在**首局池 `tbgameskillbuild_first` 中 → 只能通过重复抽取获得（RAW_CONFIG：池内无 110xxx）。

## 已确认的升级边（5 条，RAW_CONFIG）

| Lv1 | Lv2 | 变化 |
|---|---|---|
| 100004 | 110004 | `NormalCritRate% 15 → 25` |
| 100005 | 110005 | `Revenge% 15 → 25` |
| 100007 | 110007 | `NormalCombo% 15 → 25` |
| 100023 | 110023 | 护盾 buff 触发概率 40% → 65% |
| 100301 | 110301 | 触发技能 triggerCount 1 → 2 |

升级形态：**属性被动 = 固定 +10 个百分点**；触发/概率类 = 概率/次数提升。每级约 ×1.4–1.7（DERIVED）。

## 未找到升级版的技能（42 个）

其余 42 个第一池技能无 `100xxx→110xxx` 升级边（同一 skillGroupId 内只有单条）。可能：
- 升级通过**同名不同 id 的更高 Lv**（在池 1002/1003 或其他池，未在本池出现）→ UNKNOWN；
- 或这类技能为**单级技能**（抽到即满，不升级）→ DERIVED（无证据时倾向单级）。

> 注：`tbgameskillbuild_first` 还有池 1002/1003/2001/2002/2003（不同章节/英雄）。本摘要只覆盖首局池 1001。

## 组合进阶（compose）

`tbgameskillbuild_skillbuild` 含 `compose/composeType/needGroup/addGroupId/removeGroupId` 字段，指向**技能合成/组依赖**系统，但第一池 54 技能的这些字段均为空（RAW_CONFIG）。首局阶段未启用组合进阶。

## 技能树形态结论

首局技能树是**星形**而非树形：54 个独立技能 + 5 条可升级边（重复抽取升级）。无前置依赖、无组合进阶（第一池范围内）。
