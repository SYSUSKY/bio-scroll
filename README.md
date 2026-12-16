# BioScroll

**生物学实验：记录与 Protocol**

**简体中文** | [English](README.en.md)

[快速开始](docs/PREVIEW.md)

**2.2.4 · 正式版**

2.2.4 是面向生物学湿实验的本地 CLI：记录实验与结果分析，检索 Protocol、设计实验计划；不调用模型，不依赖数据库或图形界面。**行为门禁尚未评估：真实模型运行数为 0，软件测试通过不等于模型行为验证通过。**

## 3 分钟体验

在技能根目录运行，把演示项目建在程序目录之外：

```sh
python -m pip install -r requirements.txt
python -m bio_scroll quickstart ../bioscroll-demo
```

`quickstart` 会复制匿名示例，建立目录和台账，执行严格校验，导出 `example-record.docx` 并运行 `doctor --deep`。目标目录已存在时会拒绝，全程不联网，不写入安装目录。

空项目用 `python -m bio_scroll init ../bioscroll-project`。读取项目清单用 `list --json`，检索用 `search ../bioscroll-demo <关键词> --json`。

只读示例（不创建项目）：

```sh
python scripts/bioscroll.py validate references/examples --json
python scripts/bioscroll.py word references/examples/compliant-record.md -o ../demo.docx
```

## 常用命令

### 记录定稿与修订

```sh
python -m bio_scroll finalize <记录.md> --author <定稿人> --reason <原因>
python -m bio_scroll amend <记录.md> --author <修订人> --reason <原因>
python -m bio_scroll history <记录.md> --verify
python -m bio_scroll doctor <记录目录> --deep
```

`finalize` 校验并保存不可覆盖快照，`amend` 保留定稿版本后解锁为待复核；`history --verify` 与 `doctor --deep` 校验快照和项目一致性。详见 [记录生命周期](docs/record-lifecycle.md) 与 [项目医生](docs/project-doctor.md)。

### 事务、台账与交接

```bash
# 列出中断事务；检查、回滚或确认完成
python -m bio_scroll transaction status ../bioscroll-project --json
python -m bio_scroll transaction inspect ../bioscroll-project/experiments/<记录>.md --transaction-id <id> --json
python -m bio_scroll transaction rollback ../bioscroll-project/experiments/<记录>.md --transaction-id <id> --dry-run
python -m bio_scroll transaction complete ../bioscroll-project/experiments/<记录>.md --transaction-id <id> --apply

# 台账预览与安全应用；--strict 要求台账已经干净
python -m bio_scroll ledger check ../bioscroll-project --strict --json
python -m bio_scroll ledger reconcile ../bioscroll-project --apply --json

# 只读交接报告；--summary 输出 ≤20 行中文摘要；--backup 对照外部备份核验
python -m bio_scroll handoff ../bioscroll-project --json
python -m bio_scroll handoff ../bioscroll-project --summary
python -m bio_scroll handoff ../bioscroll-project --backup ../project.zip --strict --json
```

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
- `doctor` 检查项目级编号、日期、重复编号、定稿标记、历史快照、清单归属、台账和孤立文件；`--deep` 校验原始文件大小与 SHA-256，`--strict` 将警告升级为阻断项。
- 备份包内写入 `backup-manifest.json`，恢复时逐文件校验大小与 SHA-256；没有清单的旧备份需显式使用 `restore --allow-legacy`。
- 导出记录、资源、专用表、设计项和清单条目的 JSON 或 CSV 元数据；用 `list --json` 和 `search --json` 输出项目索引与搜索结果。
- 用轻量项目目录和编号规则保持记录、分析、原始数据、Protocol 和材料可追溯；用可选决策日志记录方法替换、对照失败后的取舍、样本/异常值排除、阈值和分析范围。
- 校验内置记录配置、报告指南、设计清单和 Protocol 目录的结构、生命周期值与日期格式。
- 检查配置的 GitHub 更新源（默认 `SYSUSKY/bio-scroll`）是否有新版本；1.5.0 及以上可先 `--dry-run` 预演，再下载、校验并保留备份地安装，确认后可用 `--prune-backups` 只保留最近若干份备份。
- 源码包保留 `evals/` 的 16 条 Schema 1.x 开发用例，并提供独立 `bench/`：真实 Agent 的回答、工具轨迹、执行前后文件状态、资源与人工复核共同留证；B0/B1/B2/F 区分总体工具＋Skill 效应和相对 B2 的文档增量效应。当前研究状态见源码包 `bench/study-status.json`：未执行真实模型矩阵。
- 在源码包中生成 `agent.zip` 与 `source.zip`，附 SHA-256；Agent 包生成 `agent-payload-manifest.json`，登记文件大小、哈希、许可和运行时必要性，不包含 tests、evals、bench、oracle、verifier 或开发缓存。

## 目录概览

- `SKILL.md`：技能主流程与触发规则。
- `docs/`：快速体验、变更记录、包边界、记录生命周期、项目检查等文档。
- `scripts/`：生成、校验、Word 汇编、检索、计划、清单、导出、配置校验与升级脚本；源码包另含评测与构建脚本。
- `assets/`：实验类型配置、报告指南映射、元数据 Schema、Protocol 目录与开放材料。
- `references/`：记录规则、复现性清单、结果分析、Protocol 计划说明、关键资源表、数据清单、决策日志、知识库、基础理论笔记、写作辅助和匿名示例。
- `agents/`：Agent 元数据与可选角色卡。
- 仅源码包：`tests/`、`evals/`、`bench/` 和 `.github/workflows/ci.yml`；默认 Agent 包不含这些目录。

## 运行依赖与示例

```bash
python -m pip install -r requirements.txt

python scripts/search_protocols.py --keyword "western blot"
python scripts/search_knowledge.py --keyword "支原体"
python scripts/new_record.py --type "Western blot" --title "记录标题" --recorder "实验人" --outdir ./records
python scripts/manifest.py init --record ./records/<记录>.md --out ./records/data-manifest.json
python scripts/manifest.py verify --manifest ./records/data-manifest.json
python scripts/export_metadata.py --record ./records/<记录>.md --manifest ./records/data-manifest.json --out ./records/metadata.json
python scripts/export_metadata.py --record ./records/<记录>.md --manifest ./records/data-manifest.json --format csv --out ./records/metadata
```

单项 CSV 默认导出到 `<记录名>.metadata.<栏目>.csv`；遇到同名文件请换用新路径。版本检查额外依赖 GitHub CLI（`gh`）及可用的 GitHub 认证状态。

```bash
python scripts/check_record.py <记录.md> --strict
python scripts/validate_configs.py
```

以下命令仅在源码包运行：

```bash
python scripts/check_evals.py
python scripts/check_links.py
python scripts/check_json.py
python tests/run_regression.py
python scripts/bioscroll_bench.py run --task bench/tasks/software-smoke --condition B0 --output /tmp/bioscroll-smoke
```

发布构建与完整测试需要开发依赖（含运行时依赖和 `jsonschema`）：

```bash
python -m pip install -r requirements-dev.txt
python scripts/build_release.py --artifact all
```

升级用 `python scripts/update_skill.py --check` 或 `--apply`。

## 常见问题

- `quickstart` 提示目标目录已存在：换一个新目录，或确认旧目录内容后自行删除；命令不会覆盖现有文件。
- Word 导出失败：确认已安装 `requirements.txt`，并检查目标目录是否可写。
- Windows 终端中文乱码：先切到 UTF-8，CMD 用 `chcp 65001`；仓库文件始终按 UTF-8 读写。
- 发布包校验：安装用 `agent.zip`，开发评测用 `source.zip`，各自核对 `.sha256`。
- 本机设备、货号或配方：写入 `references/institution/lab-inventory.local.md`，不要改公共清单；升级时保留。
- 升级：先 `--dry-run` 预览，再 `--apply`；本地修改过的官方文件默认阻止升级，可用 `--accept-official-overwrites` 覆盖，升级前自动备份。
- 打开 Word 后目录或页码未更新：按 `F9` 更新域。
- 卸载：删除独立的 BioScroll 程序副本即可；程序目录之外的记录项目不受影响。

## 材料边界

- `assets/protocol-library/corpus/open/` 仅保留可分发的开放许可材料。
- `references/knowledge/` 是对公开说明书、标准和匿名化培训要点的原创整理，不复制原文。
- `references/foundations/` 是英文基础理论笔记，不附具体论文引用或原始文件；正式写作时回查教材、综述和原始文献。
- 版权材料、免费访问网页和 CC BY-NC-ND 材料只保留题录、链接和许可判断，不转存正文或 PDF。
- 第三方来源与许可证见 `docs/NOTICE.md` 与 `assets/protocol-library/LICENSES/`。

## 许可证

- 代码、配置和 JSON：Apache-2.0，见 `LICENSE` 的 Part A。
- 原创 Markdown 文档和模板：CC BY 4.0，见 `LICENSE` 的 Part B。
- 第三方开放材料按其原始许可证保留。

## 版本

当前版本见 `VERSION`。