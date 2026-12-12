# Protocol 目录与合规边界

本地目录在 `assets/protocol-library/`，由 52 条已筛选湿实验来源组成。目录只保存题录、许可信息、开放许可材料和原创模板；版权材料不随技能分发。

## 目录位置

- `catalog/sources.csv`：机器可读目录，字段见下表。
- `catalog/license_audit.csv`：许可审计表。
- `catalog/references.md`：完整引用。
- `catalog/LICENSE_SUMMARY.md`：纳入 / 仅链接分类摘要。
- `corpus/open/`：仅开放许可材料，按许可证分目录。
- `docs/`：原创 Protocol 模板、结果判读清单、评分表、覆盖矩阵和排除说明。

## 字段说明

| 字段 | 含义 |
|---|---|
| `id` | 目录编号，如 `PRT-03`、`FLW-03`。 |
| `category` | 实验大类。 |
| `title`、`authors`、`publisher`、`year_version` | 题名、作者或机构、出版方、版本/年份。 |
| `quality_grade` | A / A− / B+；C 级论坛内容不入库。 |
| `license` | 原始材料许可证。 |
| `redistribute`、`derivatives_allowed`、`commercial_use` | 是否允许再分发、改编、商业使用。 |
| `github_action` | `include` 表示材料在 `corpus/open/`；`link-only` 表示只保留链接。 |
| `owner`、`review_date`、`next_review_date` | 维护人、最近复核日期和下次复核日期。 |
| `lifecycle_status` | `active`、`deprecated`、`superseded` 或 `archived`。 |
| `superseded_by`、`change_note` | 替代来源编号/版本，以及版本变更原因和影响范围。 |
| `use_for` | 可参考的实验环节。 |
| `limitations` | 适用边界；未填写时按题录、来源类型和许可判断，不把通用方案直接套到新样本。 |

## 许可处理

- **CC BY 4.0 / CC BY 3.0**：可纳入；改编后需署名。
- **CC BY-SA 3.0**：纳入单独目录；改编材料需以相同许可发布。
- **CC BY-NC-ND 4.0**：只保留题录和链接，不改编、不转存。
- **Proprietary/free-access**：说明书、机构网页、标准文档等可在线阅读，但没有再分发许可；仓库内只写引用和链接。

## 查询顺序

1. 先用 `scripts/search_protocols.py` 按关键词、类别或等级筛选。
2. 读 `use_for` 和 `limitations`，判断是否匹配当前实验。
3. 纳入材料直接读 `corpus/open/` 对应文件；link-only 材料按 `doi_or_url` 访问原始来源。
4. 写计划或记录时，引用目录编号和题录；不要把 link-only 说明书整段复制到交付物。
5. 找不到匹配来源时，在计划中写“以本机构 SOP、现行说明书和仪器手册为准”，不用论坛经验补位。

## 边界

- 目录是参考底稿，不是现行 SOP。试剂、抗体、仪器版本会更新，以本次实际使用材料为准。
- 开放文献中的方法可参考；预实验、对照和本机构可行性判断仍需独立完成。
- 记录里写“本次实际操作”；Protocol 作为对照，标准步骤不记为本次完成事实。
