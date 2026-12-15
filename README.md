# BioScroll

**生物学实验：记录与 Protocol**

**简体中文** | [English](README.en.md)

[快速体验与升级说明](docs/PREVIEW.md) · [变更记录](docs/CHANGELOG.md) · [包边界](docs/package-boundary.md) · [2.2 迁移](docs/migration-2.0.md)

**2.2.2 · 工程稳定版**　使用仓库自带的示例，输出文件放在程序目录外。Python 3.11–3.15。

2.2.2 是 2.2.1 的发布完整性补丁：新增 `requirements-dev.txt`，把发布测试所需的 `jsonschema` 从 CI 隐式安装改为显式开发依赖，并让源码构建在缺少该依赖时提前给出可操作的错误；同时把肿瘤免疫笔记的证据标签落到章节级表格，修正 README 中“explicit evidence tags”的措辞。Agent 运行时、记录格式、包边界、升级行为和评测门禁均未改变。默认最小 Agent 包与源码／测试／独立评测包仍保持分离，文件级 payload 清单、真实 Agent 执行证据 Schema 2.0、B0/B1/B2/F 条件与消融骨架、旧结果只读导入，以及独立冻结矩阵发布门禁不变。核心仍为纯 CLI、轻量依赖，不调用模型，不引入数据库、服务端、账号系统或图形界面。**行为门禁仍未评估：真实模型运行数为 0，没有冻结真实任务集；软件测试通过不等于模型行为验证通过。**详见[变更记录](docs/CHANGELOG.md)。

单项 CSV 默认导出到 `<记录名>.metadata.<栏目>.csv`。导出前会检查目标文件，遇到同名文件请换用新路径。旧项目若已有多份台账，请先备份，核对备注和取消编号后再合并。升级不会自动合并旧台账。

内部结构见 [docs/refactor-1.1.3.md](docs/refactor-1.1.3.md)；记录生命周期与校验报告见 [docs/record-lifecycle.md](docs/record-lifecycle.md)、[docs/validation-report.md](docs/validation-report.md)；项目级检查与索引见 [docs/project-doctor.md](docs/project-doctor.md)、[docs/project-index.md](docs/project-index.md)。

## 3 分钟体验

在技能根目录运行，把演示项目建在程序目录之外：

```sh
python -m pip install -r requirements.txt
python -m bio_scroll quickstart ../bioscroll-demo
```

`quickstart` 会复制一份匿名示例（记录、清单和一个小型示例 TIF 图像），建立 `experiments/`、`plans/`、`data/`、`analysis/` 和台账，执行严格校验，导出 `example-record.docx`，最后运行项目 `doctor --deep`。目标目录已存在时会拒绝；全程不联网，不读取本地 inventory，不写入安装目录。看到 `Doctor: passed` 后，打开 `../bioscroll-demo/example-record.docx`，再运行它打印的下一步命令。

只想要一个空项目时可以运行 `python -m bio_scroll init ../bioscroll-project`；它会创建四个目录和空台账，并打印下一条命令。

需要给脚本或 AI 读取项目清单时，用 `python -m bio_scroll list ../bioscroll-demo --json`；`search ../bioscroll-demo <关键词> --json` 返回匹配记录、匹配位置和上下文行。

## 追溯与交接 CLI

以下命令都只读写本地项目文件，不需要数据库、服务端或图形界面。

```bash
# 列出中断事务；检查、回滚或确认完成
python -m bio_scroll transaction status ../bioscroll-project --json
python -m bio_scroll transaction inspect ../bioscroll-project/experiments/<记录>.md --transaction-id <id> --json
python -m bio_scroll transaction rollback ../bioscroll-project/experiments/<记录>.md --transaction-id <id> --dry-run
python -m bio_scroll transaction complete ../bioscroll-project/experiments/<记录>.md --transaction-id <id> --apply

# 台账预览与安全应用；--strict 要求台账已经干净
python -m bio_scroll ledger check ../bioscroll-project --strict --json
python -m bio_scroll ledger reconcile ../bioscroll-project --apply --json

# 生成只读交接报告，不修改项目
python -m bio_scroll handoff ../bioscroll-project --json

# 只要一句话结论：≤20 行中文交接摘要，阻断项按错误码归类
python -m bio_scroll handoff ../bioscroll-project --summary

# 对照项目核验已有的外部备份，不解压、不写回
python -m bio_scroll handoff ../bioscroll-project --backup ../project.zip --strict --json
```

已有示例命令（只读仓库，不创建项目）：

```sh
python scripts/bioscroll.py validate references/examples --json
python scripts/bioscroll.py word references/examples/compliant-record.md -o ../demo.docx
```

第一次使用也可以从 [docs/PREVIEW.md](docs/PREVIEW.md) 的 First run 开始；记录项目始终放在程序目录外。

记录定稿与修订：

```sh
python -m bio_scroll finalize <记录.md> --author <定稿人> --reason <原因>
python -m bio_scroll amend <记录.md> --author <修订人> --reason <原因>
python -m bio_scroll history <记录.md> --verify
python -m bio_scroll doctor <记录目录> --deep
```

`finalize` 会再次严格校验、保存不可覆盖快照并写入 SHA-256 标记；`amend` 保留定稿版本后把记录解锁为待复核。`history --verify` 校验全部快照，`doctor` 检查项目级编号、定稿标记、快照、清单和台账。详见 [docs/record-lifecycle.md](docs/record-lifecycle.md) 与 [docs/project-doctor.md](docs/project-doctor.md)。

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
- 用 `doctor` 检查项目级编号、日期、重复编号、定稿标记、历史快照、清单归属、台账和孤立文件；`--deep` 校验原始文件大小与 SHA-256，`--strict` 将警告升级为阻断项。
- 备份包内写入 `backup-manifest.json`，恢复时逐文件校验大小与 SHA-256；没有清单的旧备份仍可恢复，但必须显式使用 `restore --allow-legacy`。
- 导出记录、资源、专用表、设计项和清单条目的 JSON 或 CSV 元数据，供台账或后续分析使用。
- 用轻量项目目录和编号规则保持记录、分析、原始数据、Protocol 和材料可追溯。
- 用 `list --json` 和 `search --json` 输出稳定版本的项目索引与结构化搜索结果，便于脚本、Agent 和外部工具读取。
- 源码包保留 `evals/` 的 16 条 Schema 1.x 开发用例，并提供独立 `bench/`：真实 Agent 的回答、工具轨迹、执行前后文件状态、资源与人工复核共同留证；B0/B1/B2/F 区分总体工具＋Skill 效应和相对 B2 的文档增量效应。Schema 1.x 只能导入为开发历史，mock 仅用于软件测试。当前研究状态见源码包 `bench/study-status.json`：未执行真实模型矩阵。
- 用可选轻量决策日志记录方法替换、对照失败后的取舍、样本/异常值排除、阈值和分析范围；常规操作选择写在讨论思考，不单独建日志。
- 校验内置记录配置、报告指南、设计清单和 Protocol 目录的结构、生命周期值与日期格式。
- 检查配置的 GitHub 更新源（默认 `SYSUSKY/bio-scroll`）是否有新版本；1.5.0 及以上可先 `--dry-run` 预演文件增删改，再下载、校验并保留备份地安装，确认后可用 `--prune-backups` 只保留最近若干份备份。
- 在源码包中生成默认 `agent.zip` 与完整 `source.zip`，固定 ZIP 权限元数据并附 SHA-256；Agent 包生成 `agent-payload-manifest.json`，逐一登记文件大小、哈希、许可和运行时必要性，不包含 tests、evals、bench、oracle、verifier 或开发缓存。

## 目录概览

- `SKILL.md`：技能主流程与触发规则。
- `docs/`：快速体验、变更记录、NOTICE、结构化校验、记录生命周期、项目医生、项目索引、备份校验与重构说明。
- `scripts/`：记录生成、严格校验、Word 汇编、Protocol 检索、知识库检索、计划生成、数据清单生成/校验、元数据导出、配置校验和版本检查升级；源码包另含 AI 评测与双包构建脚本。
- `assets/`：实验类型配置、历史方法文本、报告指南映射、元数据 Schema、Protocol 目录与开放材料。
- `references/`：记录规则、复现性清单、结果分析、Protocol 计划说明、关键资源表、数据清单、决策日志、项目目录规则、通用匿名设备/试剂清单（可加本地覆盖文件）、匿名示例、`references/knowledge/` 知识库、`references/foundations/` 基础理论笔记和 `references/writing/` 写作辅助。
- 仅源码包：`tests/` 回归夹具和运行脚本；`evals/` 16 条开发用例、评分规则和旧结果模板；`bench/` 独立真实 Agent 评测框架、Schema 2.0、合成软件冒烟任务和冻结计划模板。默认 Agent 包不含这些目录。
- 仅源码仓库／源码包：`.github/workflows/ci.yml`：GitHub Actions 工作流，在 Ubuntu 与 Windows 的 Python 3.11、3.12、3.13、3.14 和 3.15 上运行 Ruff、配置/评测包/链接/JSON 校验、编译、单元测试和回归测试，并用 `ci-ok` 汇总全部矩阵；同一分支的新推送会取消旧运行，并缓存 pip 下载。
- `agents/`：Agent 元数据配置，以及 `agents/roles/` 下的可选角色卡（记录撰写、方案设计、统计与图表审阅、写作理论顾问）。

根目录只保留技能入口、README、许可证、版本号和依赖文件；次级文档收在 `docs/`，发布清单收在 `scripts/`。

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

严格记录校验与配置校验（默认 Agent 包可用）：

```bash
python scripts/check_record.py <记录.md> --strict
python scripts/validate_configs.py
```

以下开发检查与回归仅在源码包运行：

```bash
python scripts/check_evals.py
python scripts/check_links.py
python scripts/check_json.py
python tests/run_regression.py
python scripts/bioscroll_bench.py run --task bench/tasks/software-smoke --condition B0 --output /tmp/bioscroll-smoke
```

发布构建与完整测试需要先安装开发依赖（包含运行时依赖和 `jsonschema`）：

```bash
python -m pip install -r requirements-dev.txt
```

版本检查（默认 Agent 包可用）与双包构建（源码包会跑完整测试）：

```bash
python scripts/update_skill.py --check
python scripts/update_skill.py --apply
python scripts/build_release.py --artifact all
```

## 常见问题

- `quickstart` 提示目标目录已存在：换一个新目录，或先确认旧目录内容后自行删除；命令不会覆盖现有文件。
- Word 导出失败：确认已执行 `python -m pip install -r requirements.txt`，并检查目标目录是否可写。
- Windows 终端中文乱码：先把终端切到 UTF-8；CMD 可运行 `chcp 65001`，PowerShell 可先执行 `[Console]::OutputEncoding = [Text.Encoding]::UTF8`。仓库文件始终按 UTF-8 读写，乱码属于终端编码链路问题。
- 发布包校验：默认安装使用 `agent.zip`，开发评测使用 `source.zip`，分别核对其 `.sha256`；同一版本在相同环境下独立重建应与对应官方 ZIP 字节一致，出现不一致时先调查构建环境，不要改动官方摘要去迁就本地结果。
- 打开 Word 后目录或页码未更新：在 Word 中按 `F9` 更新域；脚本已开启打开时更新。
- 需要保留本机设备、货号或配方：写入 `references/institution/lab-inventory.local.md`，不要改公共清单；该文件不进入发布包，升级时保留。
- 自动升级：先运行 `python scripts/update_skill.py --dry-run` 查看新增、退休、覆盖、修改过的官方文件和保留路径，再运行 `--apply`；如果检测到本地修改过的官方文件，`--apply` 会在改动安装前停止，除非显式传入 `--accept-official-overwrites`，升级前备份会保留旧字节。随包文档会随新版本更新，本地配置、私有模板和个人文件保留，安装前核对必需文件，安装后跑配置校验与 CLI 冒烟，失败会自动回滚。
- 卸载：删除独立的 BioScroll 程序副本即可；放在程序目录之外的记录项目不受影响。删除前先备份仍在使用的记录、清单和历史快照。

## 材料边界

- `assets/protocol-library/corpus/open/` 仅保留可分发的开放许可材料。
- `references/knowledge/` 是对公开说明书、标准和匿名化培训要点的原创整理，不复制原文；来源与边界见 `docs/NOTICE.md`。
- `references/foundations/` 是英文基础理论笔记，按知识类型重组概念和机制，不附具体论文引用或原始文件；正式写作时回查教材、综述和原始文献。
- 版权材料、免费访问网页和 CC BY-NC-ND 材料只保留题录、链接和许可判断，不转存正文或 PDF。
- 第三方材料的署名、来源和许可证见 `docs/NOTICE.md` 与 `assets/protocol-library/LICENSES/`。

## 许可证

- 代码、配置和 JSON：Apache-2.0，见 `LICENSE` 的 Part A。
- 原创 Markdown 文档和模板：CC BY 4.0，见 `LICENSE` 的 Part B。
- 第三方开放材料按其原始许可证保留。

## 版本

当前版本见 `VERSION`。
