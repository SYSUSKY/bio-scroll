# BioScroll 1.2.3 使用说明

从 1.2.x 升级时请先复制项目。所有命令在技能根目录运行。程序不会主动执行网络更新。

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
python scripts/bioscroll.py doctor ../demo/experiments --deep
python scripts/bioscroll.py backup ../demo --out ../demo-backup.zip
python scripts/bioscroll.py restore ../demo-backup.zip ../demo-restored
```

`doctor` 检查编号、日期、重复编号、定稿标记、历史快照、清单归属和台账；`--deep` 额外校验原始文件大小与 SHA-256，`--strict` 把警告也作为失败。`validate` 仍负责正文内容校验，两者互补。

新备份包含 `backup-manifest.json`。恢复到新目录前逐文件核对大小与 SHA-256；成员缺失、被篡改或路径越界会拒绝恢复。没有清单的旧备份仍按兼容路径恢复。备份文件不加密，按原数据权限保管。

修订前运行下列命令，使用输出路径与现稿比较。快照存放在记录旁的 `.bioscroll/history` 中，附有作者、理由、时间和摘要。`history --verify` 校验全部快照；`restore-record --verify` 在复制前拒绝未通过校验的快照。

```sh
python scripts/bioscroll.py snapshot record.md --author "Editor" --reason "更正笔误"
python scripts/bioscroll.py diff old.md record.md
python scripts/bioscroll.py history record.md --verify
python scripts/bioscroll.py restore-record record.md --version <版本> --out record.restored.md --verify
```

## 快速体验

使用 Python 3.11 或更高版本并安装 `requirements.txt`。运行上面的第一个示例，校验匿名记录并生成 Word。项目放在程序目录外。导出前核对样本编号和路径。只有本地文件参与哈希校验。可选更新器需要 GitHub CLI。卸载时只需在保管好本地修改后删除独立的程序副本。

## 复验

```sh
python scripts/validate_configs.py
python -m unittest discover -s tests -v
python tests/run_regression.py
```

scripts/release-files.txt 列出允许分发的路径。新增公开文件时一并审查和更新。打包强制使用公开版机构配置并排除本地私有模板。发布前请在干净版本库再次复验。
