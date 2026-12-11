# bio-record

[English](README.md) | [简体中文](README.zh-CN.md)

双模块生物学湿实验技能：实验记录与结果分析、Protocol 查询与实验计划。

## 功能

### 模块一：实验记录与结果分析

- 按实验类型生成记录骨架，校验必记项、复现性和追溯链。
- 整理现象、数值、原始文件名、阴性结果、异常和返工记录。
- 辅助分析无信号、污染、条带异常、对照不成立等问题，并给出可验证的下一步。

### 模块二：Protocol 查询与实验计划

- 在本地合规目录中检索开放材料、链接来源和适用限制。
- 比对方法、试剂、样本要求和风险，形成实验计划、预实验方案或教学 SOP。

## 目录概览

- `SKILL.md`：技能主流程与触发规则。
- `scripts/`：记录生成、严格校验、Word 汇编、Protocol 检索和计划生成脚本。
- `assets/`：实验类型配置、历史方法文本、Protocol 目录与开放材料。
- `references/`：字段词典、记录规则、复现性清单、结果分析和 Protocol 计划说明。
- `agents/`：面板元数据配置。

## 运行依赖与示例

安装 `requirements.txt` 中的 Python 依赖后，可在技能目录下执行脚本：

```bash
python scripts/search_protocols.py --keyword "western blot"
python scripts/new_record.py --type "Western blot" --title "记录标题" --recorder "实验人" --outdir ./records
```

严格记录校验：

```bash
python scripts/check_record.py <记录.md> --strict
```

## 材料边界

- `assets/protocol-library/corpus/open/` 仅保留可分发的开放许可材料。
- 版权材料、免费访问网页和 CC BY-NC-ND 材料只保留题录、链接和许可判断，不转存正文或 PDF。
- 第三方材料的署名、来源和许可证见 `NOTICE.md` 与 `assets/protocol-library/LICENSES/`。

## 许可证

- 代码、配置和 JSON：Apache-2.0，见 `LICENSE-CODE`。
- 原创 Markdown 文档和模板：CC BY 4.0，见 `LICENSE-DOCS`。
- 第三方开放材料按其原始许可证保留。

## 版本

当前版本见 `VERSION`。
