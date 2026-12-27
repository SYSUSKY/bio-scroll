# BioScroll 内容规范 2.0

**状态**：内容升级已完成，随 2.2.0 发布；2.2.1 对步骤级复孔/视野数做示例化收口；2.2.2 完成证据标签的章节级落地与发布构建依赖补强；2.2.3 与 2.2.4 仅刷新 README 与版本元数据；2.2.5 为数据可靠性修复；2.2.6 为评测框架完整性升级；2.3.0 为研究就绪升级（B3、配对任务元数据、两阶段人工审核），2.3.1 为评测正确性与证据绑定修复，均不改变科学判读口径。
**日期**：2026-12-15
**范围**：生物学内容、判读规则、资源字段与知识库索引；不改变 CLI 行为、记录 JSON Schema、包边界或评测门禁。

## 1. 为什么叫“内容规范 2.0”

2.1.0 是发布完整性小版本，内容层仍沿用 1.x 的写法。本轮不是再增加 Protocol 数量，而是把“可能误导结论的表述”和“缺少验证契约的模块”一次性收紧；因此单独标记为内容规范 2.0。包版本从 2.1.0 升至 2.2.0，不回退到 2.0.0。

## 2. 采纳与不采纳

| 审查建议 | 决定 | 理由与落点 |
|---|---|---|
| 反向 Co-IP 不能证明直接互作 | 采纳 | 改为“正向+反向只支持同一复合物；直接结合需纯化组分/生物物理证据”；`result-analysis-checklists.md` |
| qPCR “无 Ct=阴性”、80 °C 区分二聚体 | 采纳 | 改为“未检出/无可靠 Cq”；熔解曲线单峰不是特异性证明；引入 MIQE 2.0；`pcr-variants.md` |
| ELISpot >50 SFC/10⁶ 作为通用阈值 | 采纳 | 改为 assay-specific、预设并验证的 cut point；50 只作示例；`result-analysis-checklists.md`、`plate-assays.md` |
| QGY-7703 作为普通 HCC 模型 | 采纳 | 从推荐表移除，新增问题细胞系表；补 SMMC-7721、BEL-7402、BGC-823、WRL-68；`cell-culture.md`、`cell-line-identity.md` |
| ECAR 等同于糖酵解 | 采纳 | 区分 ECAR/PER/glycoPER/mitoPER，补 buffer factor/CCF；`plate-assays.md` |
| 肿瘤免疫基础笔记缺少证据边界 | 部分采纳 | 不收窄为“只有 HCC”，但改为“HCC 机制案例笔记”，增加证据标签与章节级边界表；不伪造逐条 DOI；`06-tumor-immune-microenvironment.md`、`foundations/README.md` |
| 同型对照与 FMO 可互换 | 采纳 | 明确两者回答不同问题；`result-analysis-checklists.md`、`flow-cytometry.md` |
| A260/280、28S/18S、−RT ΔCq 硬阈值 | 采纳 | 改为“常见起点/需体系验证”，保留可执行范围；`nucleic-acid-prep.md` |
| 固定复孔数、视野数 | 采纳 | 改为“示例起点”，绑定实验单元、抽样规则和精度；`result-analysis-checklists.md`、`ihc-if.md` |
| CCK-8 OD >2.0 通用阈值 | 采纳 | 绑定读板仪线性范围与反应体系；`plate-assays.md` |
| 新增细胞系身份与适用性卡 | 采纳 | 新增 `cell-line-identity.md`，资源表 Cellosaurus/RRID/ICLAC 有则必填 |
| 新增应用特异抗体验证矩阵 | 采纳 | 新增 `antibody-validation.md`，覆盖 WB/IP/IHC/IF/流式/ELISA 与 PTM 抗体 |
| 新增定量成像分析契约 | 采纳 | 扩展 `microscopy-imaging.md`，补采集元数据、原图—处理—结果链、抽样/分割验证、结果表 |
| 新增光谱流式与稀有事件模块 | 采纳 | 扩展 `flow-cytometry.md`，补补偿/解混区别、参考谱、Poisson 精度、LOD/LOQ |
| 新增完整 dPCR 模块 | 延期 | 当前缺完整 dMIQE 2020 来源和真实使用场景；只在 qPCR 文件中加边界提示，不扩实验类型 |
| 批量补 Protocol 以填覆盖矩阵 | 不采纳 | 本轮目标是证据质量，不是数量；开放资源清单保留为后续 backlog |
| 扩张三维重建、空间组学、AI 图像分析 | 不采纳 | 先做扎实定量成像契约；大主题需独立来源链和验证数据 |
| 用普通论文 Methods/论坛/二手转载填缺口 | 不采纳 | 与“高质量、可核查、许可允许”原则冲突；只保留可引用来源 |

## 3. 文件变更

### 修正

- `assets/protocol-library/docs/result-analysis-checklists.md`
  - Co-IP 直接互作边界；
  - ELISpot 阈值语义；
  - 同型/IgG 与 FMO 分工；
  - IHC/迁移实验的视野/复孔表述；
  - 流式稀有事件采集量。
- `references/knowledge/pcr-variants.md`
  - MIQE 2.0 口径；
  - 无 Cq/熔解曲线/扩增效率/重复的表述；
  - dPCR 边界提示。
- `references/knowledge/nucleic-acid-prep.md`
  - A260/280、A260/230、28S/18S、RIN、−RT 的硬阈值改为条件化表述。
- `references/knowledge/cell-culture.md`
  - 移除 QGY-7703 推荐行；
  - 新增问题细胞系警示；
  - 2.2.1 补充：生长曲线复孔数改为按精度预设的示例起点。
- `references/knowledge/plate-assays.md`
  - CCK-8 线性范围；
  - ELISpot 背景上限；
  - ECAR/PER/glycoPER/CCF；
  - 2.2.1 补充：迁移/划痕的视野和复孔数改为示例起点。
- `references/knowledge/ihc-if.md`
  - 视野数与抽样规则。
- `references/knowledge/flow-cytometry.md`
  - 同型/FMO 分工；
  - 光谱解混；
  - 稀有事件 Poisson 精度。
- `references/foundations/06-tumor-immune-microenvironment.md`
  - 改为 HCC 机制案例笔记；
  - 证据标签与章节级边界表。
- `references/foundations/README.md`
  - 标题、定位与引用边界。
- `references/record/resource-table.md`
  - RRID/Cellosaurus/ICLAC 有则必填；
  - 抗体/细胞分类型重点与交叉链接。

### 新增

- `references/knowledge/cell-line-identity.md`
- `references/knowledge/antibody-validation.md`
- `docs/content-2.0.md`（本文件）

### 扩展

- `references/knowledge/microscopy-imaging.md`
  - 第七节“定量成像分析契约”。
- `references/knowledge/index.md`
  - 新增两行文件地图、流程入口与索引说明。

## 4. 质量与许可

- 新增/改写内容为原创整理，按 CC BY 4.0 授权。
- 不含姓名、机构、科室、样本编号、本地路径或联系方式；细胞系、试剂和仪器只保留公共名称/编号。
- 引用标准/论文只保留题录、DOI 和改写后的要点，不复制原文。
- 细胞系标识（CVCL/ICLAC）、MIQE 2.0、IWGAV、REMBI、光谱流式与稀有事件文献均给出可核查入口。
  - MIQE 2.0：`10.1093/clinchem/hvaf043`
  - IWGAV：`10.1038/nmeth.3995`
  - REMBI：`10.1038/s41592-021-01166-8`
  - Culley 2024：`10.1111/jmi.13208`
  - Sharma 2024：`10.1038/s41592-023-02042-3`
  - Hedley 2013：`10.1111/ijlh.12068`
  - FLUCOP ELISpot：`10.3389/fimmu.2022.984642`
  - GCC ELISpot white paper：`10.4155/bio-2022-0010`
- 未引入 CC BY-NC/ND/SA 或 proprietary 全文；后续若引入开放资源，仍需逐篇核对 license，不能按期刊统一假定。

## 5. 验证

本轮至少执行：

```bash
python -m pytest -q
python scripts/check_links.py
python scripts/check_json.py
python scripts/validate_configs.py
python scripts/check_evals.py
```

并人工复核：

- 新增文件在 `references/knowledge/index.md` 有入口；
- 记录资源表字段与 JSON 合约不冲突；
- 没有把示例阈值写成通用阈值；
- 中英文术语一致（Cq/Ct、PER/glycoPER、FMO/同型、RRID/Cellosaurus/ICLAC）。

## 6. 后续建议

1. 本轮随 2.2.0 发布；2.2.1 仅做步骤级复孔/视野数措辞补丁，不改变 CLI/记录 Schema；
2. 下一轮再评估 dPCR、光谱流式 panel 设计模板、抗体验证记录字段是否进入 `record-profiles.json`；
3. 开放资源清单（CRISPR/动物/微生物/肿瘤免疫/Co-IP/病毒载体）作为独立 backlog，按“许可允许 + 真实使用场景”逐条引入，不追覆盖数字。