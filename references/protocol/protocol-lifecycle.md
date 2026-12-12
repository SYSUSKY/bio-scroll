# Protocol 生命周期

Protocol 不是写完就固定的文档。试剂版本、仪器、样本类型和失败模式变化后，旧版本应被标记、复核或替代，避免后续实验误用。

## 状态定义

| 状态 | 含义 | 使用规则 |
|---|---|---|
| `active` | 当前可参考 | 参数、来源和适用边界经过核对；未到复核日期 |
| `deprecated` | 不建议继续使用 | 可保留用于追溯历史记录，但新实验应先找替代来源 |
| `superseded` | 已被新版本替代 | 必须在 `superseded_by` 中写替代来源编号或版本 |
| `archived` | 仅存档 | 不再用于新实验；只保留题录和历史上下文 |

## 复核字段

| 字段 | 说明 |
|---|---|
| `owner` | 维护人或团队；内部信息可留空 |
| `review_date` | 最近一次复核日期 |
| `next_review_date` | 下次复核日期，格式 `YYYY-MM-DD` |
| `lifecycle_status` | 当前状态 |
| `superseded_by` | 替代来源编号、版本或链接 |
| `change_note` | 版本变更原因和影响范围 |

## 复核节奏

- 官方说明书和商业化试剂盒：试剂版本或货号更新时复核；建议每 12 个月检查一次。
- 同行评审 Protocol：方法长期稳定时可每 24 个月复核；涉及样本类型或仪器变化时提前复核。
- 机构内部 SOP：人员、仪器、试剂或安全要求变化时复核。
- 来源被撤稿、下架或许可变更：立即标记为 `deprecated` 或 `archived`。

目录初始版本未预填复核日期；首次复核后补 `review_date` 与 `next_review_date`，`--due` 只对已填日期的来源生效。

## 替代与删除规则

- 新版本替代旧版本时，旧版本标记为 `superseded`，并写入 `superseded_by`。
- 仍被历史记录引用的 Protocol 不直接删除；先保留题录和状态，再解除或更换关联。
- 没有被记录引用的旧版本，可在核对台账后归档或删除。
- 变更记录要写清：改了哪个参数、为什么改、影响哪些结果判读。

## 查询命令

```bash
# 查看当前可用来源
python scripts/search_protocols.py --status active

# 查看已到复核日期的来源
python scripts/search_protocols.py --due
```
