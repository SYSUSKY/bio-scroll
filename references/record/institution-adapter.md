# 记录模板与机构配置适配

公开包使用匿名化的通用章节骨架和 Markdown 模板；本地私有 Word 模板不随公开包分发。本文件说明资产结构、如何新增实验类型，以及如何在本机可选地接入私有固定表格模板。

## 一、资产结构

```text
assets/institution/
├── config.json          # 版式与输出配置（字体、字号、页边距、页眉页脚）
├── record-template.md   # 通用记录骨架
└── templates/           # 可选：本机私有 Word 模板；公开包不附带
assets/record-profiles.json   # 实验类型 → 章节骨架 / 专用操作表 / 必记项
references/institution/lab-inventory.md  # 通用匿名设备、试剂货号、配方和试剂盒要点
references/institution/lab-inventory.local.md  # 可选本地覆盖；不随发布包分发，更新时保留
references/record/template-index.md  # 按实验类型查看必记项
```

## 二、写一条记录时的取用顺序

1. 由 `experiment_type` 在 `assets/record-profiles.json` 找到章节骨架。
2. 优先读 `references/institution/lab-inventory.local.md`（若存在），否则读 `references/institution/lab-inventory.md`，核对设备、试剂货号和配方。
3. 在 `references/record/template-index.md` 查看该类型必须记录的字段和常见漏步。
4. 按 `references/record/field-dictionary.md` 写正文。
5. 用 `scripts/build_docx.py` 按 `config.json` 的版式生成 Word。

上述来源冲突时：**现行规范与素材事实 > 字段词典的通用建议 > 默认骨架**。

## 三、新增一类实验模板

1. 在 `assets/record-profiles.json` 增加一项：

```json
"类器官培养": {
  "label": "类器官培养",
  "sections": ["实验目的", "实验材料", "实验步骤", "注意事项", "异常点", "实验结果", "结果小结", "讨论思考"],
  "template": null,
  "multi_day": true,
  "aliases": ["organoid", "类器官"],
  "repro": [
    {"label": "基质胶批号", "pattern": "Matrigel|基质胶"},
    {"label": "传代比例或接种密度", "pattern": "传代|密度|个/"}
  ]
}
```

2. 如有关键信息表，补 `key_table`（两列表字段名）；如原模板有专用操作表，补 `tables`（`id`、`section`、`title`、`columns`、`rows`）。标准 11 列资源表由骨架自动生成，不需要重复配置。`repro` 是严格模式按正则逐条检查的必记项，新增类型时必须补。
3. 在 `references/record/template-index.md` 增加一行：类型、章节骨架、必读时机、额外要求。
4. 在 `assets/protocol-map.json` 补该类对应的 `doc`/`section`/`omissions`；没有对应章节就留空，不要编造。
5. 用一条样例记录跑通 `new_record.py → check_record.py → build_docx.py`。

## 四、可选：本机私有固定表格模板

公开包不包含内部填好的样例和 Word 模板。若本机另有经许可使用的私有模板，可放入 `assets/institution/templates/`，再按下面方式接入。

1. 不要改模板原件；`build_docx.py` 会复制一份再填。
2. 两种填法，任选：
   - **占位符**：先把模板待填格改成 `{{字段名}}`，字段名取 frontmatter 键、章节名或表格行标题。
   - **cell_mapping**：模板坐标固定时，在 `config.json` 按模板文件名写“行标题 → 单元格坐标”，`table/row/col` 从 0 开始。

```json
"cell_mapping": {
  "示例模板.docx": {
    "细胞系名称": {"table": 1, "row": 0, "col": 1},
    "载体编号": {"table": 1, "row": 4, "col": 1}
  }
}
```

3. 生成：`python scripts/build_docx.py record.md --template "<模板路径>" -o out.docx`。
4. 生成后逐格核对：示例值必须全部被替换或标 `【待补】`，不得残留在成稿里。

## 五、config.json 字段

| 键 | 作用 | 默认值 |
|---|---|---|
| `font_body` / `font_heading` | 中文正文字体 / 中文标题字体 | 宋体 / 宋体 |
| `size_body` / `size_title` | 正文字号 / 标题字号 | 12 / 16 |
| `line_spacing` | 行距倍数 | 1.5 |
| `margin_cm` | 页边距 | 2.54 / 2.54 / 3.17 / 3.17 cm |
| `show_header` | 是否显示页眉 | false |
| `show_page_number` | 是否显示页脚页码 | false |
| `footer_text` | 页脚附加文字 | 空 |
| `extra_fields` | 需在记录头追加的字段 | 空 |
| `cell_mapping` | 私有纸质表行标题到单元格坐标的映射 | 空 |

内置版式和私有模板输出都按 `config.json` 的中文字体设置，西文固定 Times New Roman；模板提供版式，字体统一由 `build_docx.py` 覆盖。

## 六、验证清单

- [ ] 章节顺序与实验类型骨架一致
- [ ] 该类型必记项逐项有对应字段
- [ ] 关键试剂有货号/批号，抗体有稀释比与种属
- [ ] 每一步有量、时间或温度，无“适量/过夜”这类模糊表述
- [ ] 原始数据文件名与存放路径可实际打开
- [ ] `check_record.py --strict` 为 0 错误、0 警告；建议项已复核
- [ ] 固定文字、表头未被改动
- [ ] 标题格式 `YYYYMMDD——实验名称`
- [ ] 实验人信息行完整且与记录头一致
- [ ] 表格在 A4 页面内不溢出
- [ ] 成稿中没有模板示例值残留

## 注意

- 私有模板只读；需要改模板时另存新文件，并在索引中注明替换关系。
- 模板要求与记录规范冲突时（如模板要求手写、但用户要电子版），提示风险，由用户决定。
- 纯图片或 PDF 模板无法直接填充时，按版式在 Word 中重建，并标注“重建版”。
