# BioScroll 1.2.2 使用说明

从 v1.1.1 升级时请先复制项目。所有命令在技能根目录运行。程序不会主动执行网络更新。

## 第一次使用

用 Python 3.11 或更高版本创建独立环境并安装依赖。使用技能时选择包含 SKILL.md、scripts 和 assets 的目录。也可以在终端运行所有本地记录命令。请将新项目建在安装目录之外。

```sh
python -m pip install -r requirements.txt
python scripts/bioscroll.py init ../demo
python scripts/bioscroll.py validate references/examples --json
python scripts/bioscroll.py word references/examples/compliant-record.md -o ../demo/preview.docx
python scripts/bioscroll.py export --record tests/fixtures/records/good-cell-culture.md --out ../demo/example.json
```

`init` 会建立 `experiments/`、`plans/`、`data/` 和 `analysis/`。计划和记录放在不同目录；即使计划误放进 `experiments/`，项目命令也不会把它当作实验记录。

验证报告的 passed 为 true 时，对该次检查的所有文件均通过。JSON 中的 suggestions 仍需人工复核。定稿前还要核对未列入清单的附件与来源。查看 Word 中的宽表和分页后再打印。

## 老项目迁移

1. 确认每个编号中的日期与记录日期一致。缺少编号、编号重复或日期不一致会导致严格校验失败。每个项目使用同一个记录目录，分散目录独立编号时请在合并前运行项目检查。
2. 清单相对路径从清单所在目录计算。旧清单若位置不同，应对照原始文件修正路径并保留旧哈希。请勿为通过验证重新计算被修改文件的哈希。
3. 文件名含空格时，建议使用反引号或 Markdown 链接。多个样本的归属需要用户逐项填写。一个文件对应多个样本时分别建条目。自动提取只能生成草稿，需人工核对完整性。
4. 有清单时以记录头 manifest 为准。显式路径须一致。缺失、损坏、编号错配、空条目、待确认归属或本地哈希不符均会阻止元数据导出。远端链接只保留引用，不验证其内容。
5. 旧的记录和台账请先备份。rebuild 只写入新文件，旧台账的人工备注与已取消记录需要人工对照保留。
6. 更新器用于独立安装目录。Git 工作树请使用版本控制。新版本不自动接管旧文件夹。升级前请关闭正在使用该目录的程序，并将记录移到外部项目。
7. 公共的 `references/institution/lab-inventory.md` 会随版本更新。若本机需要保留自己的设备、货号或配方，把它写入 `references/institution/lab-inventory.local.md`；该文件不随发布包分发，升级时保留，技能会优先读取它。

## 项目命令

```sh
python scripts/bioscroll.py list ../demo/experiments
python scripts/bioscroll.py search ../demo/experiments LAB-
python scripts/bioscroll.py validate ../demo/experiments --json
python scripts/bioscroll.py rebuild ../demo/experiments --out ../demo/experiments/rebuilt.csv
python scripts/bioscroll.py backup ../demo --out ../demo-backup.zip
python scripts/bioscroll.py restore ../demo-backup.zip ../demo-restored
```

备份包含指定目录内文件与历史快照，不含目录外的数据。备份文件不加密，按原数据权限保管。恢复只允许新建目录，源项目不被替换。当前版本不自动跟踪编辑。修订前运行下列命令，使用输出路径与现稿比较。快照存放在记录旁的 .bioscroll/history 中，附有作者、理由、时间和摘要。

```sh
python scripts/bioscroll.py snapshot record.md --author "Editor" --reason "更正笔误"
python scripts/bioscroll.py diff old.md record.md
```

## Quick start

Use Python 3.11+ and install requirements.txt. Run the first example above to validate the anonymized records and create a Word document. Keep projects outside the program directory. Review sample IDs and paths before exporting. Only local files are hash-checked. The optional updater requires the GitHub CLI. Removing the skill only requires removing the independent program copy after safeguarding any local edits.

## 复验

```sh
python scripts/validate_configs.py
python -m unittest discover -s tests -v
python tests/run_regression.py
```

scripts/release-files.txt 列出允许分发的路径。新增公开文件时一并审查和更新。打包强制使用公开版机构配置并排除本地私有模板。发布前请在干净版本库再次复验。
