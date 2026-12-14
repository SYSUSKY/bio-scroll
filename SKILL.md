---
name: bio-scroll
license: "Apache-2.0 AND CC-BY-4.0"
metadata:
  version: "1.9.1"
description: 面向生物学湿实验的实验记录、结果分析、Protocol 检索与实验计划。用于把纸质笔记、语音、照片和仪器导出整理成实验记录或记录本，补写和修订记录；校验关键资源、原始数据、manifest 与 SHA-256，导出 JSON/CSV 元数据；分析 Western blot、qPCR、流式、ELISA、ELISpot、IHC/IF、多重组化染色、Co-IP、显微成像、细胞、动物、电镜、克隆、蛋白纯化或细胞功能实验的结果与失败原因；检索和管理 Protocol 版本，设计分组、对照、重复、盲法和统计安排，撰写预实验方案或教学 SOP；查询湿实验知识库、基础理论笔记及 MIQE/MIFlowCyt/ARRIVE/REMBI/MDAR 报告项。仅用于湿实验；纯生信分析、临床病历、论文方法学写作、与湿实验无关的通用写作，以及脱离实验记录语境的去 AI 痕迹任务不使用。
---

# 生物卷轴｜湿实验记录与方案

## 适用范围

本技能处理两类工作：

1. **模块一：实验记录与结果分析**。把已有素材整理成符合记录规范的 Markdown/Word；校验复现性；判读结果；分析异常、失败和可改进点。
2. **模块二：Protocol 查询与实验计划**。在本地合规目录中查找方法来源，比较适用条件、参数和风险，撰写实验计划、预实验方案或教学 SOP。

记录是“本次实际做了什么”，Protocol 是“标准做法和参考来源”。标准步骤只写进 Protocol，本次完成的事实才写入记录。

第一次使用可运行 `python -m bio_scroll quickstart ../bioscroll-demo`。它会在安装目录外创建带匿名记录、清单和小型数据文件的演示项目，严格校验、导出 Word 并运行 `doctor --deep`；目标已存在时拒绝执行，不联网，也不读取本地 inventory。

从空项目开始时运行 `python -m bio_scroll init ../bioscroll-project`。它会创建 `experiments/`、`plans/`、`data/`、`analysis/` 和带标准表头的空台账，并打印下一条记录命令；已有台账不会被覆盖。

另有**通用实验知识库** `references/knowledge/`，为两个模块提供实验要点、关键参数、常见失败和排查路径。参数与现行说明书冲突时，以说明书为准，并在记录里注明版本。

常用设备、试剂货号、配方和商业试剂盒要点见 `references/institution/lab-inventory.md`。如果安装目录存在 `references/institution/lab-inventory.local.md`，优先读这个本地覆盖文件；没有时再读公共清单。写记录或计划时先查清单，确认“实际用什么、怎么配、货号是什么”；再查通用知识库和外部 Protocol。清单与现行 SOP、随盒说明书或实物标签冲突时，以后者为准。

**写作理论速查** `references/writing/theory.md` 用一组常用框架检查计划、记录和讨论的写法。理论用于找漏洞和改结构；记录事实以本次实验为准；按需选用框架，不必全套套用。

**基础理论笔记** `references/foundations/README.md` 汇总分子生物学与基因表达、合成生物学与酶工程、细胞代谢与代谢工程、实验设计与统计、转录组与细胞功能实验、肿瘤免疫微环境的核心概念。用于补背景、教学和跨领域核对；以概念、机制和判断规则为主，不替代教材、综述和原始文献；具体操作参数回到流程 F/I 和现行说明书。

## 路由

| 用户意图 | 流程 |
|---|---|
| 新建一条实验记录 | 流程 A |
| 补写历史记录 / 修订已定稿记录 | 流程 B |
| 记录编号、台账、汇编成册 | 流程 C |
| 检查项目完整性、编号/清单/台账/快照关系 | 流程 C |
| 整理原始数据清单、核对文件存在性与 SHA-256 | 流程 C |
| 记录方法替换、对照失败后的取舍、阈值或分析范围等决策依据 | 流程 C |
| 导出记录、资源、设计和清单的 JSON/CSV 元数据 | 流程 C |
| 填写本地机构 Word 模板 | 流程 D |
| 分析结果、对照是否成立、失败原因 | 流程 E |
| 查询某类实验的 Protocol 或来源 | 流程 F |
| 检查 Protocol 状态、复核日期或替代关系 | 流程 F |
| 设计实验组、对照、时间安排，写实验计划 | 流程 G |
| 把成熟流程写成教学 SOP | 流程 H |
| 查实验要点、关键参数、注意事项或失败排查 | 流程 I |
| 想用理论检查计划、记录或讨论的写法 | 流程 J |
| 检查 bio-scroll 是否有新版本或升级 Skill | 流程 K |
| 想补基础理论、教学背景或跨领域概念 | 流程 L |

## 通用规则

- **模板优先。** 先读对应实验类型的必记项；本地私有模板只作粒度参考，模板与样例冲突时以现行规范和素材事实为准。
- **专用表按场景保留。** 样本/Donor 回收、分组矩阵、试剂配方、抗体/流式 Panel、板位、组织提取、染色轮次、纵向观察和电镜铜网等表用于复现排布与用量；主资源仍写入标准资源表。
- **不补造参数。** 素材没有的批号、浓度、时间、温度、样本编号，写 `【待补：字段名】`；不用“适量”“常规”“少许”替代。
- **失败和异常必须记录。** 无信号、污染、条带异常、操作失误、返工都要写；阴性结果同样是数据。
- **结果与讨论分开。** 结果段写现象、数值和原始文件名；小结段概括事实；讨论思考分析原因、漏步和下一步。
- **来源可追溯。** 引用 Protocol 时写目录编号、题名、版本和链接；link-only 材料不转存、不整段复制。
- **知识库不当挡箭牌。** 知识库只给通用要点和排查方向；写成“本次必须如何”的参数，必须有说明书、SOP 或记录依据。
- **定稿前校验。** Markdown 定稿必须通过 `scripts/check_record.py --strict`：0 错误、0 警告；建议项是可选提醒，应逐条复核但不阻断定稿。

## 流程 A：新建记录

1. **定类型。** 从 `assets/record-profiles.json` 选最接近的 `experiment_type`，拿到章节骨架、专用操作表和必记项。
2. **读参考方法。** 按 `references/record/template-index.md` 查看该类型必记项；按 `references/institution/lab-inventory.local.md`（若存在，否则 `references/institution/lab-inventory.md`）核对设备、试剂货号和配方；按 `references/record/lab-protocols.md` 找本地历史方法章节和常见漏步；按 `references/knowledge/index.md` 找对应的实验要点和排查表。外部合规目录见 `references/protocol/protocol-catalog.md`。
3. **盘点素材。** 逐份列出照片、语音、文字、仪器文件和可提取字段；缺口合并后一次问 3–5 条，按重要性排序。素材零散、需要逐段成稿时，读 `agents/roles/record-writer.md`。
4. **生成骨架。**

   ```bash
   python scripts/new_record.py --type "<类型>" --title "<对象+处理+指标>" --recorder "<实验人>" --outdir <目录>
   ```

5. **填写内容。** 字段写法见 `references/record/field-dictionary.md`，单位和命名见 `references/record/style-sheet.md`，素材转写规则见 `references/record/writing-guide.md`。跨天实验用 `### YYYY-MM-DD` 分日。
6. **写尾部三段。**
   - 实验结果：组别、n、数值、统计量、图像或原始文件名；失败也写。
   - 结果小结：2–4 句事实概括，含对照是否成立和是否达到判据。
   - 讨论思考：异常对象、可能原因（技术优先、生物学其次）、与 Protocol 的差异或漏步、可验证的下一步。
   - 写完用 `references/writing/theory.md` 的 IMRaD、MEAL、ALCOA+ 快速过一遍，只挑与本次最相关的 1–2 项改，不堆术语。
7. **校验与出 Word。**

   ```bash
   python scripts/check_record.py <记录.md> --strict
   python scripts/build_docx.py <记录.md> -o <记录.docx>
   ```

   `build_docx.py` 结束时会打印版面检查提示；按提示核对宽表、列宽、分页和图片嵌入限制，细节见 `references/record/docx-layout-checklist.md`。模板导出同样适用。

8. **回报缺口。** 列出待补字段、待确认参数和缺失原始数据。

## 流程 B：补写与修订

- 补写：标题后加 `（补记 YYYY-MM-DD）`；`date` 写实验发生日期，信息行记录时间写补录日期；异常点写补记原因。只能依据可核实素材。
- 修订：先读原文件再改；已定稿记录按 `references/record/record-rules.md` 划改，保留原文。用户手动改过文件时，必须重新读取，不得凭上下文覆盖。
- 1.2.0 起，定稿和修订使用生命周期命令：`python -m bio_scroll finalize <记录.md> --author <定稿人> --reason <原因>`；需修改定稿时先 `python -m bio_scroll amend <记录.md> --author <修订人> --reason <原因>`，改完再次 `finalize`。`history` 查看版本，`restore-record` 将旧版复制到新文件；若定稿文件在生命周期外被修改，核对差异后用 `amend --accept-drift` 接收并解锁。1.2.3 起，`history <记录.md> --verify` 校验全部快照的元数据与 SHA-256，`restore-record ... --verify` 在复制前拒绝未通过校验的快照；项目级检查用 `python -m bio_scroll doctor <记录目录>`，需要核对原始文件哈希时加 `--deep`。

## 流程 C：台账与汇编

- 记录编号 `LAB-YYYYMMDD-NN` 由 `new_record.py` 自动生成，只进台账，不进 Word 正文。
- 1.5.2 起，项目内不同子目录共用根目录台账和编号。恢复历史版本作对照时省略 `--out`，避免把同编号副本当作新记录。导出前选择未使用的文件名，保留原有数据与导出结果。
- 1.5.3 起，备份先写临时 ZIP 并校验后原子发布；重建清单遇到空结果不会覆盖旧文件；创建记录时若台账写入失败会删除本次记录；`doctor` 会检查台账路径、状态、重复编号和重复 front-matter 字段。恢复无 `backup-manifest.json` 的旧归档必须显式使用 `restore --allow-legacy`。
- 1.5.4 起，JSON/Word 导出前复核定稿标记与清单漂移；`manifest link` 可把记录关联到匹配清单；doctor 报告会提示未关联清单；单份记录读取失败不会中断整个项目扫描；批量 CSV 导出先暂存、成功后整批提交。
- 1.5.5 起，清单关联同时校验条目归属、样本归属和样本编号；doctor 会报告损坏、缺 `entries` 或缺 `record_id` 的清单；清单预演给出逐行 diff；升级预演单独列出被移除且本地改过的官方文件；旧归档恢复时提示复核遗留锁/事务目录。
- 1.6.0 起，`transaction` 只读检查中断事务并支持显式回滚或确认完成；`ledger reconcile` 先 dry-run、只应用无冲突变更并保护备注/自定义列；`manifest refresh` 保留人工字段、阻断定稿记录直接刷新；`handoff` 输出只读交接汇总，覆盖历史链、台账、清单、待复核记录和孤立 sidecar。
- 1.6.1 起，`transaction rollback` 在活动记录、marker 或清单偏离前态/后态时返回 `TRANSACTION_CONFLICT` 并拒绝写入；事务和历史链按原始字节校验，CRLF 记录可正常 inspect/complete/回滚；台账保留原行尾与行序，行宽异常、路径冲突和陈旧计划阻断 `--apply`；`manifest refresh` 支持 `--json`、默认阻断未解析样本并提供 `--allow-unresolved`；`handoff` 补齐严重级别、备份、未解析样本、外链与扫描范围。
- 1.7.0 起，一次命令内共享只读项目快照，`list`、`search`、`doctor`、历史链、台账、清单和交接报告不重复扫描/读取同一 Markdown；搜索返回匹配位置、匹配词和上下文，支持 `--context`、`--limit`、`--case-sensitive`；本地基准脚本覆盖 100 / 1,000 / 10,000 条记录的耗时、内存和读盘次数。
- 1.7.1 起，目录级校验和台账重建复用同一快照的标题缓存；基准报告同时记录清单数和历史快照数；项目目录说明明确不写持久化搜索索引或数据库。
- 1.8.0 起，AI 行为评测使用 criterion 级证据链：稳定 criterion ID、输入/输出片段引用、评审人与环境、评审状态，以及校验器重算的通过率、风险分类率、数值/单位保留率、归属歧义保留率和路由准确率；本地报告和两次运行对比均为只读 CLI 输出。
- 1.8.1 起，校验器要求用例结论与 criterion 证据一致（pass 不可覆盖 fail/uncertain），`release_ok: true` 必须同时满足 `review.status: confirmed` 和全部证据 `review_status: confirmed`；输入片段在省略行号时也必须在用例输入中可查；`--report-md` 写入失败返回 `REPORT_WRITE_ERROR` 与退出码 2。
- 1.8.2 起，schema 1.0 旧行为记录只读可比较，但不能再声明 `release_ok: true`；数值用例必须提供与用例定义等量的 `quantities`，结论为 `pass` 时所有数量必须保留；评审者可在硬门槛已满足时用 `release_hold_reason` 主动暂缓发布。
- 1.8.3 起，评测运行校验评审人与顶层评审人一致，`date`/`reviewed_at` 不得为未来日期，引用 `source` 限定为 `case.input` / `model_output`，同一用例内重复 `criterion_id` 会被拦截；新增错误码注册表与防漂移测试，管道关闭时 CLI 不再打印堆栈。
- 1.9.0 起，错误码集中登记到 `core/codes.py` 并与源码、文档三向对齐；项目级命令对缺失目录统一返回 `PROJECT_NOT_FOUND` 与退出码 1；两次运行对比标注两侧 `skill_version`/`schema_version`，跨版本只提示 `version_mismatch` 不阻断；计划与清单初始化的日期、来源、冲突错误均携带稳定错误码。
- 1.9.1 起，记录级命令收到目录目标时统一返回 `RECORD_REQUIRED` 与退出码 1，缺失文件仍为 `FILE_NOT_FOUND`；错误码注册表纳入 `FINALIZATION_BLOCKED`，扫描兼容单引号，并补齐 CLI 信封码与遗留纯文本退出的文档口径。
- 台账 `lab-ledger.csv` 字段：记录编号、日期、实验类型、实验名称、实验人、状态、文件路径、备注。
- 汇编：

  ```bash
  python scripts/build_docx.py --compile <a.md> <b.md> ... -o <记录本.docx> --project <课题>
  ```

- 优先在程序目录外建立项目。同一项目使用同一记录根目录。清单以自身所在目录为路径基准，多样本文件保留空归属直到人工核对。交接前运行 `python scripts/bioscroll.py validate <记录目录> --json`，再运行 `python scripts/bioscroll.py doctor <记录目录> --deep` 检查编号、定稿标记、历史快照、清单与台账之间的关系。
- 需要机器可读的项目清单时，运行 `python -m bio_scroll list <记录目录> --json`；结构化搜索用 `python -m bio_scroll search <记录目录> <关键词> --json`。两者都只读，不写项目、不联网。
- 修改已定稿记录前执行 `python scripts/bioscroll.py amend <记录.md> --author <更正人> --reason <原因>`；完成后重新 `finalize`。`history` 列出快照，`restore-record` 将旧版复制到新文件，不覆盖当前记录；加 `--verify` 可在恢复前校验快照哈希。1.1.x 旧定稿没有 marker 时，可先 `snapshot` 保留原件，再按旧流程修订。修订历史可作为讨论思考之后的一个二级附录。
- 追溯链：样本编号 → 处理记录 → 检测记录 → 原始数据文件；断链在台账备注标“断链”。
- 原始数据清单：

  ```bash
  python scripts/manifest.py init --record <记录.md> --out data-manifest.json
  python scripts/manifest.py verify --manifest data-manifest.json --record <记录.md>
  ```

- 记录元数据导出：

  ```bash
  python scripts/export_metadata.py --record <记录.md> --manifest data-manifest.json --out metadata.json
  python scripts/export_metadata.py --record <记录.md> --manifest data-manifest.json --format csv --out metadata
  python scripts/export_metadata.py --record <记录.md> --format csv --section tables --out metadata-tables
  ```

  JSON 含 `resources` 和 `specialized_tables`（表 id、标题、章节、列、已填行）；CSV 输出 record/resources/tables/manifest 四张表，其中 tables 为长表（一行一个非空单元格）。

- 仅当发生方法替换、对照失败取舍、样本/异常值排除、阈值或分析范围决策时，把关键决策、理由、依据和复核事项写入可选决策日志；常规操作选择写在讨论思考。字段与示例见 `references/record/decision-log.md`。
- 资源、文件角色、哈希和处理副本来源见 `references/record/resource-table.md` 与 `references/record/data-manifest.md`。

## 流程 D：本地机构 Word 模板

- 公开包不附带内部填好的样例和私有 Word 模板；如本机另有私有模板，可放入 `assets/institution/templates/` 并在配置中引用。
- 不改模板原件；`build_docx.py --template <模板路径>` 复制后填写。
- 模板提供版式；填完后按 `config.json` 强制中文字体和 Times New Roman，覆盖模板里的主题字体与直接格式。
- 可把待填格改成 `{{字段名}}` 占位符；或在 `assets/institution/config.json` 的 `cell_mapping` 写行标题到表格/行/列的映射。
- 生成后逐格核对：模板示例值（细胞名、编号、XX、序列）必须被替换或标待补。同时按 `build_docx.py` 的版面提示检查模板表格是否被挤压，细节见 `references/record/institution-adapter.md` 和 `references/record/docx-layout-checklist.md`。

## 流程 E：结果分析

1. 先核对原始文件、对照和定量基础，再判断处理效应。
2. 按实验类型查 `assets/protocol-library/docs/result-analysis-checklists.md`。
3. 结果段只写事实；原因、推测和下一步放讨论思考。
4. 讨论按四步：指出现象 → 列原因和证据 → 对照 Protocol 查漏 → 给下一步。原因分析可用 5 Whys 追到可改变的操作点，下一步写成 PDSA 的下一轮 Plan，见 `references/writing/theory.md`。
5. 分析流程和常见错误见 `references/analysis/result-analysis.md`。需要核对重复类型、统计方法和图表可追溯性时，读 `agents/roles/stats-figure-reviewer.md`。

## 流程 F：查询 Protocol

1. 检索本地目录：

   ```bash
   python scripts/search_protocols.py --keyword "<关键词>"
   python scripts/search_protocols.py --category "<类别>" --grade A
   python scripts/search_protocols.py --action include --limit 20
   python scripts/search_protocols.py --status active --due
   ```

2. 读 `use_for` 和 `limitations`（有值时），判断是否匹配当前样本、试剂和读出指标；`limitations` 为空时按题录、来源类型和许可判断适用边界。涉及当前工作环境已有的试剂或设备时，先查 `references/institution/lab-inventory.local.md`（若存在，否则 `references/institution/lab-inventory.md`），把“目录里的通用协议”和“实际 SOP/试剂”分开。
3. 核对生命周期状态：`active` 可参考；`deprecated` / `superseded` / `archived` 只用于追溯历史记录。被替代来源必须读取 `superseded_by`。
4. `include` 材料可直接读 `corpus/open/`；`link-only` 材料按原始链接访问，不转存。
5. 找不到可靠来源时，写“以本机构 SOP、现行说明书和仪器手册为准”，不用论坛经验补位。
6. 状态定义、复核节奏和替代规则见 `references/protocol/protocol-lifecycle.md`。

## 流程 G：实验计划

1. 明确检测对象、处理因素和读出指标，用 PICOT 写一句可回答的问题，用 SMART 写带判据的预期方向；样本、分组和重复按 Fisher 三原则写清随机化、独立重复 n、区组，见 `references/writing/theory.md`。
2. 用流程 F 选来源，记录目录编号和版本。
3. 设计样本、分组、`n`、重复类型、对照、随机化、盲法、统计方法、材料、流程、时间线、成功判据和备选方案；逐项核对 `references/protocol/design-checklist.md`。
4. 生成计划初稿：

   ```bash
   python scripts/new_plan.py --type "<类型>" --title "<计划名称>" --sources "<ID1;ID2>"
   ```

5. 计划是草稿，不是正式记录；实验执行后再用流程 A 建档。计划写法见 `references/protocol/protocol-planning.md`。需要安排分组、对照、重复和排期时，读 `agents/roles/protocol-planner.md`。

## 流程 H：教学 SOP

把成熟流程整理成别人可照做的 Protocol。结构参考 `assets/protocol-library/docs/protocol-template.md`：元数据、目的原理、适用范围、材料表、步骤、质控点、预期结果、故障排查、复现性清单。教学 Protocol 要写清关键参数、对照、预期结果和失败排查，不写空泛注意事项。

## 流程 I：知识库查询

1. 先看索引，再决定读哪份：

   ```bash
   python scripts/search_knowledge.py --list
   python scripts/search_knowledge.py --keyword "<关键词>"
   python scripts/search_knowledge.py --category molecular-cloning --keyword "同源臂"
   ```

2. 读命中文件的对应小节；需要原始出处时，按文件末尾“依据”回查目录编号或说明书。
3. 回答分三层：通用要点、本次样本/试剂的具体判断、还缺哪些信息。不要把所有知识库内容一次性倒给用户。
4. 知识库没有覆盖的，回到流程 F 查合规 Protocol，或明确说“以现行说明书/本机构 SOP 为准”。

## 流程 J：写作理论检查

1. 先判断任务：计划用 FINER/PICOT/SMART/Fisher/PDCA；记录用 ALCOA+/GLP/IMRaD/Gopen & Swan/MEAL；讨论用 PDSA/5 Whys/Ishikawa/FAIR。需要判断选题、风险分级、是否该停，读 `references/writing/experiment-strategy.md`。
2. 读 `references/writing/theory.md` 的对应小节，只选 1–2 个框架，不要全套堆给用户；需要角色化提示时读 `agents/roles/theory-advisor.md`。
3. 先诊断再改：指出缺的是问题、设计、记录完整性还是段落逻辑；给 1 个改前/改后示例句。
4. 用户要求“去 AI 味”“自然一点”“像人写的”，仅限本次湿实验记录或方案；按 `references/writing/plain-language.md` 改：删铺垫和总结、把形容词换成数字、拆掉三段式对称。不承接通用写作润色。改完逐项确认数值、单位、样本量、显著性和结论方向未变。
5. 输出三行以内能执行的建议；理论名称保留，但不写教科书式长篇解释。

## 流程 K：版本检查与升级

1. 先只检查配置的 GitHub 更新源（默认 `SYSUSKY/bio-scroll`）是否有更新：

   ```bash
   python scripts/update_skill.py --check
   ```

2. 确认有新版本后，先预演这次升级会改动哪些文件：

   ```bash
   python scripts/update_skill.py --dry-run
   ```

   预演只读取暂存目录，不写安装目录、不建备份；输出会列出新增、删除、改动的文件数量与前几条，以及会被保留的本地文件。确认无误后再安装：

   ```bash
   python scripts/update_skill.py --apply
   ```

3. 在安装目录外保管个人记录和工作文件。升级会随新版本更新 `README.md`、`docs/` 等随包文档，并保留本地机构配置、私有模板、inventory 和不与新版本文件重名的个人文件；保留但新版本已不存在的文件会列在输出里，不会自动删除。Git 工作树请使用版本控制管理，禁止原地替换。
4. 默认更新源为 `SYSUSKY/bio-scroll`；升级前保留当前版本备份。安装前会核对暂存目录是否含 `VERSION`、`SKILL.md`、两份 README 和 `requirements.txt`，缺失则中止；安装后运行配置校验和 CLI 冒烟测试，失败时自动回滚到备份并返回非零状态。若网络、认证、GitHub CLI 或 Release 资产不可用，脚本应返回非零状态，并提示检查网络、认证、GitHub CLI 与 Release 资产；不要把“无法确认”报告为“已是最新”。
5. 自动升级不可用时，不要反复重试同一命令；可在浏览器打开公开 Release 下载归档，或通过 Git 管理工作树。手动更新前核对 `VERSION` 与 `docs/CHANGELOG.md`，并先备份本地机构配置、私有模板和个人记录；归档校验以公开 Release 附带的 ZIP 与 `.sha256` 为准，本地重建包只用于自检。
6. 升级后确认脚本输出的版本号与备份目录。备份会累积；确认新版本工作正常后，可用 `python scripts/update_skill.py --prune-backups 3` 只保留最近 3 份备份（只删除严格的 `*.backup-<数字>` 目录，不影响其他目录）。如需额外核验，再运行回归套件；安装后自检已覆盖配置校验和 CLI 冒烟，不必重复执行同一条命令。

## 流程 L：基础理论查询

1. 先读索引，再按主题选一篇，不要一次读全套：

   ```bash
   sed -n '1,200p' references/foundations/README.md
   ```

2. 读命中文件的对应小节；回答分三层：概念与机制、定量关系或判断规则、适用边界。
3. 笔记为英文；用户用中文提问时用中文解释，术语保留英文并在首次出现时给中文对应。
4. 需要具体浓度、时间、温度、货号或操作步骤时，回到流程 F/I 和现行说明书；笔记中的数值只作示例或数量级，不当作操作参数。
5. 用于论文或正式写作时，按笔记中的提示回查教材、综述或原始文献；笔记不附具体论文引用，不把“笔记说”当作原始出处。
6. 统一称这套材料为“基础理论笔记”或“补充理论参考”，不写课程、课件、授课或机构内部材料。

## 定稿门槛

- 记录头、标题、信息行、类型和实验人齐全。
- 对应类型的必记项逐项打勾；关键试剂有货号，关键批次有批号。
- 尾部三段齐全：实验结果非空，结果小结 2–4 句，讨论思考有原因、漏步和下一步。
- 原始数据按记录路径能打开，文件名与正文一致；关键资源和处理副本已进入资源表或 manifest。
- 适用报告指南的关键项已补齐；缺项写 `【待补：字段名】`。
- 草稿可留 `【待补：…】`；状态改为定稿前必须清零。
- `check_record.py --strict` 为 0 错误、0 警告；建议项已复核，不阻断定稿。
- 满足门槛后运行 `python -m bio_scroll finalize <记录.md> --author <定稿人> --reason <原因>`；该命令会再次严格校验、写入定稿快照和 SHA-256 marker。
- 交接、归档或打包前运行 `python -m bio_scroll doctor <记录目录> --deep`；需要把警告也作为阻断项时加 `--strict`。

## 版式

- 默认按 `assets/institution/config.json`：A4，页边距 2.54 / 2.54 / 3.17 / 3.17 cm，中文宋体 12 pt、西文 Times New Roman，1.5 倍行距，标题 16 pt 加粗居中。
- 单条记录默认无页眉页脚；汇编成册时加封面、目录和连续页码。
- 标题格式 `YYYYMMDD——实验名称`；信息行 `实验人：… 记录时间：… 实验地点：…`。
- 表格表头浅灰底、跨页重复表头；`【待补：…】` 显示为红色加粗。
- 中文与字号按 `config.json` 调整；西文固定 Times New Roman，避免主题字体覆盖。

## 资源索引

- `assets/record-profiles.json`：实验类型、章节骨架、专用操作表和必记项。
- `assets/protocol-map.json`：实验类型到本地历史方法章节和常见漏步。
- `assets/legacy-methods/`：匿名化整理后的历史方法文本。
- `assets/protocol-library/catalog/`：52 条来源目录、许可审计和引用。
- `assets/protocol-library/docs/`：Protocol 模板、结果判读清单、评分表、覆盖矩阵、排除说明。
- `references/record/`：字段词典、模板索引、复现性清单、风格表、记录规则、历史方法对照、数据管理、关键资源表、manifest、决策日志、Word 版面检查和项目目录规则。
- `references/institution/`：通用匿名的设备、试剂货号、常用配方和商业试剂盒要点（`lab-inventory.md`）；可选的本地覆盖文件为 `lab-inventory.local.md`，更新时保留且不随发布包分发。
- `references/examples/`：匿名合规记录、失败记录、教学 SOP 和改前/改后写法对照。
- `references/knowledge/`：核酸提取与质量评估、电泳与转膜、分子克隆、RNA 干扰、末端保护碱基、PCR 变体与定量、文库构建与筛选、原核表达与纯化、细胞培养、原代细胞、流式、IHC/IF、显微成像、微孔板功能实验和实验室安全。
- `references/writing/`：写作理论速查（问题与设计、记录规范、段落逻辑）、湿实验记录/方案的中文自然化与去 AI 腔（`references/writing/plain-language.md`）、选题与风险判断（`references/writing/experiment-strategy.md`）。
- `agents/roles/`：可选角色卡（记录撰写、方案设计、统计与图表审阅、写作理论顾问），分别对应流程 A、G、E、J。
- `assets/reporting-guidelines.json`：实验类型到 MIQE/MIFlowCyt/ARRIVE/REMBI/MDAR 检查项的映射。
- `assets/design-checklist.json`：实验单元、分组、重复、对照、随机化、盲法、统计和原始数据检查项。
- `references/protocol/`：Protocol 目录说明、实验计划写法、生命周期规则和设计清单。
- `references/analysis/`：结果分析流程与领域报告指南映射。
- `scripts/`：建记录、校验记录、出 Word、检索目录、检索知识库、生成计划、生成和校验数据清单、导出元数据、校验配置、版本检查与升级、可复现 Release 打包。

## 许可

- 代码、配置和 JSON：Apache-2.0，见 `LICENSE` 的 Part A。
- 原创 Markdown 文档和模板：CC BY 4.0，见 `LICENSE` 的 Part B。
- 第三方开放材料按 `docs/NOTICE.md` 和 `assets/protocol-library/LICENSES/` 保留原始许可证。
