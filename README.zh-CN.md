# 生物卷轴

**湿实验记录与方案**

[English](README.md) | [简体中文](README.zh-CN.md)

双模块生物学湿实验技能：实验记录与结果分析、Protocol 查询与实验计划，并附通用湿实验知识库、写作理论速查、关键资源表、专用操作表、领域报告指南、原始数据清单、Protocol 生命周期和实验设计清单。

## 功能

### 模块一：实验记录与结果分析

- 按 30 种记录配置（含通用骨架）生成记录骨架，校验必记项、复现性和追溯链。
- 输出单条记录、汇编或机构模板 Word 时，中文固定宋体（SimSun）、西文和数字固定 Times New Roman，并在样式与文本两个层面锁定，主题字体或模板字体不能覆盖。
- 整理现象、数值、原始文件名、阴性结果、异常和返工记录。
- 辅助分析无信号、污染、条带异常、对照不成立等问题，并给出可验证的下一步。
- 覆盖细胞培养、原代细胞、分子克隆、PCR、蛋白表达与纯化、流式、IHC/IF、显微成像与图像分析、微孔板功能实验和实验室安全。

### 模块二：Protocol 查询与实验计划

- 在本地合规目录中检索开放材料、链接来源和适用限制。
- 管理 Protocol 生命周期状态、复核日期、替代来源和仍被记录引用的保护关系。
- 比对方法、试剂、样本要求和风险，形成实验计划、预实验方案或教学 SOP。
- 用设计清单核对实验单元、分组、重复、对照、随机化、盲法、统计方法和排除规则。
- 用知识库先核对关键参数、常见漏步和排查路径，再定计划。

### 写作辅助

- 一组简洁框架，按“计划—记录—讨论”分工，当检查表用，不把理论当模板套话。
- 一遍中文自然化处理：删铺垫和总结、把形容词换成数字、拆掉三段式对称；数值、单位、样本量和结论方向不动。
- 一份选题与风险判断参考：风险分级、关卡实验、停止标准，与决策日志衔接。

### 复现性辅助

- 用标准资源表统一记录抗体、细胞、质粒、试剂、仪器和软件的供应商、货号/批号、克隆/版本、工作条件、验证方式和可选标识符。
- 专用操作表保留样本/Donor 回收、分组矩阵、试剂配方、抗体/流式 Panel、板位、组织提取、染色轮次、纵向观察、电镜铜网和克隆/包装配方。
- 按实验类型映射 MIQE、MIFlowCyt、ARRIVE 2.0、REMBI 和 MDAR 基础检查项。
- 生成并校验原始数据 manifest，记录文件角色、路径、类型、大小、SHA-256 和处理副本来源。
- 导出记录、资源、专用表、设计项和清单条目的 JSON 或 CSV 元数据，供台账或后续分析使用。
- 用轻量项目目录和编号规则保持记录、分析、原始数据、Protocol 和材料可追溯。
- 用可选轻量决策日志记录方法替换、对照失败后的取舍、样本/异常值排除、阈值和分析范围；常规操作选择写在讨论思考，不单独建日志。
- 校验内置记录配置、报告指南、设计清单和 Protocol 目录的结构、生命周期值与日期格式。
- 检查配置的 GitHub 更新源（默认 `SYSUSKY/bio-scroll`）是否有新版本，并在确认后下载、校验并保留备份地安装更新。
- 生成干净、已测试的 Release 压缩包，附带 SHA-256 校验值和解压后回归复验。

## 目录概览

- `SKILL.md`：技能主流程与触发规则。
- `scripts/`：记录生成、严格校验、Word 汇编、Protocol 检索、知识库检索、计划生成、数据清单生成/校验、元数据导出、配置校验、版本检查升级和 Release 打包脚本。
- `assets/`：实验类型配置、历史方法文本、报告指南映射、元数据 Schema、Protocol 目录与开放材料。
- `references/`：记录规则、复现性清单、结果分析、Protocol 计划说明、关键资源表、数据清单、决策日志、项目目录规则、匿名化实验室设备/试剂清单、匿名示例、`references/knowledge/` 知识库和 `references/writing/` 写作辅助。
- `tests/`：回归夹具和运行脚本。
- `.github/workflows/ci.yml`：GitHub Actions 工作流，在 Python 3.11 和 3.13 上运行配置校验、编译和回归测试。
- `agents/`：Agent 元数据配置，以及 `agents/roles/` 下的可选角色卡（记录撰写、方案设计、统计与图表审阅、写作理论顾问）。

## 运行依赖与示例

安装 `requirements.txt` 中的 Python 依赖后，可在技能目录下执行脚本。记录与分析脚本依赖这些 Python 包；版本检查额外依赖 GitHub CLI（`gh`）及可用的 GitHub 认证状态。示例：

```bash
python scripts/search_protocols.py --keyword "western blot"
python scripts/search_knowledge.py --keyword "支原体"
python scripts/new_record.py --type "Western blot" --title "记录标题" --recorder "实验人" --outdir ./records
python scripts/manifest.py init --record ./records/<记录>.md --out ./records/data-manifest.json
python scripts/manifest.py verify --manifest ./records/data-manifest.json
python scripts/export_metadata.py --record ./records/<记录>.md --manifest ./records/data-manifest.json --out ./records/metadata.json
python scripts/export_metadata.py --record ./records/<记录>.md --manifest ./records/data-manifest.json --format csv --out ./records/metadata
```

严格记录校验与配置校验：

```bash
python scripts/check_record.py <记录.md> --strict
python scripts/validate_configs.py
```

回归测试：

```bash
python tests/run_regression.py
```

版本检查与打包：

```bash
python scripts/update_skill.py --check
python scripts/update_skill.py --apply
python scripts/build_release.py
```

## 材料边界

- `assets/protocol-library/corpus/open/` 仅保留可分发的开放许可材料。
- `references/knowledge/` 是对公开说明书、标准和匿名化培训要点的原创整理，不复制原文；来源与边界见 `NOTICE.md`。
- 版权材料、免费访问网页和 CC BY-NC-ND 材料只保留题录、链接和许可判断，不转存正文或 PDF。
- 第三方材料的署名、来源和许可证见 `NOTICE.md` 与 `assets/protocol-library/LICENSES/`。

## 许可证

- 代码、配置和 JSON：Apache-2.0，见 `LICENSE` 的 Part A。
- 原创 Markdown 文档和模板：CC BY 4.0，见 `LICENSE` 的 Part B。
- 第三方开放材料按其原始许可证保留。

## 版本

当前版本见 `VERSION`。
