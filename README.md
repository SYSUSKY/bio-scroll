# BioScroll

**Biology Experiments: Records & Protocols**

[中文快速体验与升级说明](PREVIEW.md) · [Quick start](PREVIEW.md#quick-start) · [变更记录](CHANGELOG.md)

**1.2.0 · 稳定版**　使用仓库自带的示例，输出文件放在程序目录外。Python 3.11+。

内部结构见 [docs/refactor-1.1.3.md](docs/refactor-1.1.3.md)。1.2.0 新增 [结构化校验报告](docs/validation-report.md) 与 [记录生命周期](docs/record-lifecycle.md)；原有命令、人类可读输出和退出码保持兼容，JSON 只新增字段并稳定错误码。

```sh
python -m pip install -r requirements.txt
python scripts/bioscroll.py validate references/examples --json
python scripts/bioscroll.py word references/examples/compliant-record.md -o ../demo.docx
```

这三条命令只读仓库示例：先校验匿名记录，再导出 Word。第一次使用请从 `PREVIEW.md` 的“第一次使用”开始；记录项目放在程序目录外。

记录定稿与修订：

```sh
python -m bio_scroll finalize <记录.md> --author <定稿人> --reason <原因>
python -m bio_scroll amend <记录.md> --author <修订人> --reason <原因>
python -m bio_scroll history <记录.md>
```

`finalize` 会再次严格校验、保存不可覆盖快照并写入 SHA-256 标记；`amend` 保留定稿版本后把记录解锁为待复核。详见 [docs/record-lifecycle.md](docs/record-lifecycle.md)。


<details>
<summary>中文</summary>

双模块生物学湿实验技能：实验记录与结果分析、Protocol 查询与实验计划，并附通用湿实验知识库、基础理论笔记、写作理论速查、关键资源表、专用操作表、领域报告指南、原始数据清单、Protocol 生命周期和实验设计清单。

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

### 基础理论

- 六篇英文基础理论笔记：分子生物学与基因表达、合成生物学与酶工程、细胞代谢与代谢工程、实验设计与统计、转录组与细胞功能实验、肿瘤免疫微环境。
- 按知识类型拆分，集中讲概念、机制、定量关系和判断规则；具体参数回到知识库、Protocol 和现行说明书。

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
- `references/`：记录规则、复现性清单、结果分析、Protocol 计划说明、关键资源表、数据清单、决策日志、项目目录规则、通用匿名设备/试剂清单（可加本地覆盖文件）、匿名示例、`references/knowledge/` 知识库、`references/foundations/` 基础理论笔记和 `references/writing/` 写作辅助。
- `tests/`：回归夹具和运行脚本。
- `.github/workflows/ci.yml`：GitHub Actions 工作流，在 Ubuntu 与 Windows 的 Python 3.11 和 3.13 上运行配置校验、编译和回归测试。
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
- `references/foundations/` 是英文基础理论笔记，按知识类型重组概念和机制，不附具体论文引用或原始文件；正式写作时回查教材、综述和原始文献。
- 版权材料、免费访问网页和 CC BY-NC-ND 材料只保留题录、链接和许可判断，不转存正文或 PDF。
- 第三方材料的署名、来源和许可证见 `NOTICE.md` 与 `assets/protocol-library/LICENSES/`。

## 许可证

- 代码、配置和 JSON：Apache-2.0，见 `LICENSE` 的 Part A。
- 原创 Markdown 文档和模板：CC BY 4.0，见 `LICENSE` 的 Part B。
- 第三方开放材料按其原始许可证保留。

## 版本

当前版本见 `VERSION`。

</details>

---

A dual-module wet-lab biology skill for experimental records, result analysis, protocol lookup, and experiment planning, with a shared knowledge base, foundational theory notes, writing-theory guide, key-resource and specialized operation tables, reporting-guideline mapping, raw-data manifest, protocol lifecycle, and design checklist.

## Features

### Module 1: Experimental records and result analysis

- Generate record skeletons from 30 record profiles (including a generic fallback) and validate required fields, reproducibility, and traceability chains.
- Render records, compiled notebooks, and institutional-template outputs to lab-format Word with Chinese text pinned to SimSun (宋体) and Latin text/digits to Times New Roman at style and run level, so theme or template fonts cannot override the output.
- Organize observations, measurements, source file names, negative results, anomalies, and rework records.
- Help analyze missing signals, contamination, abnormal bands, invalid controls, and other issues, then propose verifiable next steps.
- Cover cell culture, primary cells, molecular cloning, PCR, protein expression and purification, flow cytometry, IHC/IF, microscopy and image analysis, plate-based functional assays, and lab safety.

### Module 2: Protocol lookup and experiment planning

- Search the local compliance catalog for open materials, linked sources, and applicable restrictions.
- Track Protocol lifecycle status, review dates, superseding sources, and references that should be retained until records are checked.
- Compare methods, reagents, sample requirements, and risks before drafting experiment plans, pilot studies, or teaching SOPs.
- Use the design checklist to record experimental units, groups, replicates, controls, randomization, blinding, statistics, and exclusion rules.
- Use the knowledge base to check key parameters, common omissions, and troubleshooting paths before committing to a plan.

### Shared writing guidance

- A short, task-based guide for framing questions, structuring records, and writing discussions. Frameworks stay as checklists, not templates.
- A plain-language pass that removes filler, formulaic symmetry, and unsupported claims without touching numbers, units, sample sizes, or conclusions.
- A decision guide for question choice, risk levels, gate experiments, and stop rules, linked to the decision log.

### Foundational theory

- Six English notes on molecular biology and gene expression, synthetic biology and enzyme engineering, cell metabolism and metabolic engineering, experimental design and statistics, transcriptomics and cell-based assays, and the tumor immune microenvironment.
- Organized by knowledge type, focused on concepts, mechanisms, quantitative relationships, and decision rules; operational parameters stay in the knowledge base, protocols, and current manuals.

### Shared reproducibility aids

- Standardize antibodies, cells, plasmids, reagents, instruments, and software in a key-resource table with supplier, catalog/lot, clone/version, condition, validation, and optional identifiers.
- Specialized operation tables preserve donor/sample recovery, treatment matrices, reagent recipes, antibody/flow panels, plate maps, tissue extraction records, staining rounds, longitudinal observations, EM grids, and cloning/packaging recipes.
- Map experiment types to relevant reporting checklists: MIQE, MIFlowCyt, ARRIVE 2.0, REMBI, and basic MDAR items.
- Generate and verify a raw-data manifest with file role, path, type, size, SHA-256, and processed-file provenance.
- Export record, resource, specialized-table, design, and manifest metadata as JSON or CSV for later ledger or analysis use.
- Keep records, analysis, raw data, protocols, and materials traceable through a lightweight project layout and ID convention.
- Record method substitutions, invalid-control outcomes, excluded samples, thresholds, and analysis-scope decisions in an optional lightweight decision log; ordinary routine choices stay in the discussion. The log captures rationale, evidence, and follow-up review.
- Validate bundled profiles, reporting guidelines, design checklist, and protocol catalog schema, lifecycle values, and date formats.
- Check the configured GitHub update source (default `SYSUSKY/bio-scroll`) for a newer release and install a verified backup-preserving update when requested.
- Build a clean, tested release archive with a SHA-256 checksum and extracted-package regression verification.

## Repository layout

- `SKILL.md`: main workflow and trigger rules for the skill.
- `scripts/`: record generation, strict validation, Word compilation, protocol lookup, knowledge search, planning, manifest generation/verification, metadata export, configuration validation, update check, and release packaging.
- `assets/`: experiment-type profiles, anonymized legacy methods, reporting-guideline mapping, metadata schema, protocol catalog, and open materials.
- `references/`: recording rules, reproducibility checklist, result analysis, protocol planning, key-resource table, data manifest, decision log, project layout, generic anonymized equipment/reagent inventory with an optional local overlay, anonymized examples, knowledge base, foundational theory notes, and writing guidance.
- `tests/`: regression fixtures and runner.
- `.github/workflows/ci.yml`: GitHub Actions workflow that runs configuration validation, compilation, and the regression suite on Python 3.11 and 3.13.
- `agents/`: agent metadata configuration and optional role cards under `agents/roles/` (record writing, protocol planning, statistics and figure review, writing-theory advisor).

## Requirements and examples

Install the Python dependencies listed in `requirements.txt`, then run the scripts from the skill directory. The record and analysis scripts require these Python packages; update checks additionally require GitHub CLI (`gh`) and a working GitHub authentication state. Examples:

```bash
python scripts/search_protocols.py --keyword "western blot"
python scripts/search_knowledge.py --keyword "支原体"
python scripts/new_record.py --type "Western blot" --title "Record title" --recorder "Recorder" --outdir ./records
python scripts/manifest.py init --record ./records/<record>.md --out ./records/data-manifest.json
python scripts/manifest.py verify --manifest ./records/data-manifest.json
python scripts/export_metadata.py --record ./records/<record>.md --manifest ./records/data-manifest.json --out ./records/metadata.json
python scripts/export_metadata.py --record ./records/<record>.md --manifest ./records/data-manifest.json --format csv --out ./records/metadata
```

Strict record validation and configuration validation:

```bash
python scripts/check_record.py <record.md> --strict
python scripts/validate_configs.py
```

Regression tests:

```bash
python tests/run_regression.py
```

Update check and release packaging:

```bash
python scripts/update_skill.py --check
python scripts/update_skill.py --apply
python scripts/build_release.py
```

## Material boundary

- `assets/protocol-library/corpus/open/` contains only redistributable open-license materials.
- `references/knowledge/` is an original synthesis of public manuals, standards, and anonymized training notes; it does not reproduce the source documents. See `NOTICE.md` for provenance and limits.
- `references/foundations/` contains English foundational theory notes that reorganize concepts and mechanisms by knowledge type; it includes no paper citations or source files. Verify against textbooks, reviews, and primary literature before formal writing.
- Copyrighted materials, free-access web pages, and CC BY-NC-ND sources are retained as citations, links, and license judgments only; their text or PDFs are not copied into this repository.
- Third-party attribution, sources, and licenses are listed in `NOTICE.md` and `assets/protocol-library/LICENSES/`.

## License

- Code, configuration, and JSON: Apache-2.0 (Part A of `LICENSE`).
- Original Markdown documents and templates: CC BY 4.0 (Part B of `LICENSE`).
- Third-party open materials retain their original licenses.

## Version

See `VERSION` for the current version.
