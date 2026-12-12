<!-- SPDX-License-Identifier: CC-BY-4.0 -->
> 本文件为原创整理，按 CC BY 4.0 授权；所引第三方方法、参数与标准见 `../catalog/references.md`。

# 实验类型 → Protocol 来源覆盖矩阵

> 对照当前版本 `assets/protocol-map.json` 中的 29 类专用实验。

> 说明：一个类型可以有多个来源；优先用 A/A−，B+ 只作补充。`缺口` 表示当前语料库没有可直接照做的全文，不得用论坛内容硬补。

| 实验类型 | 首选来源 | 补充来源 | 覆盖判断 |
|---|---|---|---|
| 细胞培养 | CEL-04 ATCC Animal Cell Culture Guide；CEL-06 ATCC Subculturing | CEL-05 ATCC Primary Cell Culture Guide | 完整 |
| 传代冻存 | CEL-06 ATCC Subculturing；CEL-04 ATCC Animal Guide | CEL-02 STAR PBMC 冻存 | 完整 |
| 细胞转染/感染 | VIR-01 Lipofectamine 3000 | VIR-02/03/04 慢病毒；VIR-06 AAV | 完整 |
| 敲低/过表达 | VIR-02/03/04 慢病毒；CRS-01/02 CRISPR | VIR-05 Bio-protocol 稳定细胞系；CRS-03 Moffitt | 完整 |
| RNA提取与qPCR | RNA-01 QIAGEN RNeasy；RNA-02 SuperScript IV | RNA-03/04 MIQE；RNA-05 STAR qPCR | 完整 |
| Western blot | PRT-01 Addgene WB；PRT-02 Bio-protocol WB | PRT-03 STAR WB；PRT-05 定量 WB | 完整 |
| 免疫共沉淀 | PRT-04 STAR STING WB/IP/IF | PRT-01/03 WB 检测步骤 | 基本完整（通用 Co-IP 专门 protocol 偏少） |
| 免疫组化/免疫荧光 | IHC-01 CST IHC Guide | IHC-02 全片多重 IHC；IHC-03 迭代 IF | 完整 |
| 多重组化染色 | IHC-02 全片多重 IHC | IHC-03 迭代 IF；IHC-01 CST IHC Guide | 基本完整（全片多标/迭代 IF；实验室逐轮洗脱按本机构 SOP） |
| 显微成像与图像分析 | **缺口** | 知识库 `microscopy-imaging.md`（采集与记录要点） | 未收录：采集参数以仪器软件和 REMBI 检查项为准 |
| 流式细胞术 | FLW-01 Bio-Rad FC4；FLW-02 STAR blood/marrow | FLW-03 肿瘤流式；FLW-04/05 MIFlowCyt | 完整 |
| 流式分选 | FLW-06 STAR FACS 单细胞分选 | FLW-01 染色/补偿；FLW-02 门控 | 基本完整（缺少“仅分选”的通用 SOP） |
| ELISA | ELISA-01 Abcam ELISA Guide | ELISA-02 Bio-Rad indirect ELISA/hints | 完整 |
| ELISpot | ELISA-03 Bio-protocol ELISpot | — | 完整（以 IFN-γ 为例） |
| 动物实验 | ANM-01 STAR 皮下瘤自发转移 | — | 基本完整（仅覆盖皮下瘤模型；其他模型需补） |
| 组织蛋白提取 | PRT-01 Addgene WB 裂解；PRT-03 STAR WB | PRT-05 定量 WB | 完整 |
| 原代细胞分离 | CEL-01 Miltenyi PBMC；CEL-05 ATCC Primary | CEL-02 STAR PBMC；CEL-07 T 细胞 | 基本完整（PBMC/ T 细胞为主；其他组织原代需补） |
| 髓系细胞培养 | CEL-01 Miltenyi PBMC；CEL-05 ATCC Primary | 本机构 3.1/3.2 单核巨噬培养；知识库 `primary-cells.md` | 基本完整（单核/巨噬为主；DC/组织巨噬需补） |
| 分血 | CEL-01 Miltenyi PBMC；CEL-02 STAR PBMC | CEL-03 PBMC multiomic | 完整 |
| B细胞培养 | CEL-08 Frontiers B 细胞分化 | — | 基本完整（以 TD/TI 刺激/分化为主） |
| T细胞培养 | CEL-07 STAR T 细胞激活 | CEL-03 PBMC multiomic | 基本完整（激活/扩增为主；长期扩增需补） |
| 电镜 | EM-01 protocols.io TEM | — | 基本完整（通用细胞 TEM；专家复核） |
| Seahorse | **缺口** | — | 未收录：Agilent 官方 PDF 自动下载 403；不用镜像/论坛充数 |
| 分子克隆 | CLN-01 Vazyme C117；CLN-03 NEB Gibson | CLN-02 C112；CLN-04 Q5；CLN-05/06 Addgene cloning | 完整 |
| PCR扩增 | CLN-04 NEB Q5 | CLN-01/02 重组克隆的扩增段 | 完整 |
| 原核表达与纯化 | **缺口** | — | 未收录：以表达载体/宿主/树脂说明书为准；知识库只给通用参数 |
| 细胞增殖与毒性 | **缺口** | — | 未收录：CCK-8/MTT 原厂说明书多为 link-only；知识库给判读框架 |
| 细胞迁移与侵袭 | **缺口** | — | 未收录：Transwell 原厂说明书与 STAR 全文待补 |
| 细胞凋亡检测 | **缺口** | — | 未收录：Annexin V/TUNEL 原厂说明书与 STAR 全文待补 |

注：`CLN-04` 的 Q5 是 NEB 通用参考协议，不是本实验室 SOP；本实验室常规高保真 PCR 使用 TOYOBO KOD One PCR Master Mix（KMM-101）。检索 PCR 方案时先按 KMM-101 的参数写，只有用户明确指定 Q5 或做酶比较时才引用 CLN-04。

---

## 缺口与下一步

1. **Seahorse**：需要一份可公开下载的 Agilent 官方 User Guide 或 STAR Protocols 全文；建议人工从官网下载后放入 `corpus/open/` 对应许可证目录，再补条目 `SEA-01`。
2. **通用 Co-IP**：现有 PRT-04 是 STING 异构体案例，步骤完整但偏专用；建议补一份通用 Co-IP protocol（STAR/Bio-protocol）。
3. **流式分选**：FLW-06 是单细胞 RNA-seq 场景；建议补一份“仅分选/纯度/得率”的通用 SOP。
4. **动物模型**：ANM-01 只覆盖皮下瘤自发转移；如涉及原位肿瘤/PDX，需要另补。
5. **原代细胞**：当前 PBMC/T 细胞较强；肝细胞、巨噬细胞、内皮细胞等需按课题补。
6. **原核表达与纯化**：缺通用开放全文；建议补一份 STAR 或厂商开放说明书，覆盖宿主、诱导、上清/沉淀、Ni-NTA/GST。
7. **细胞增殖与毒性**：缺开放全文；建议补 CCK-8/MTT 原厂说明书或 STAR protocol，并核对线性范围。
8. **细胞迁移与侵袭**：缺 Transwell/划痕开放全文；建议补 STAR 或原厂说明书，覆盖孔径、包被、趋化与计数。
9. **细胞凋亡检测**：缺 Annexin V/TUNEL 开放全文；建议补 STAR 或原厂说明书，覆盖收集、缓冲液、单染对照与门控。
10. **B/T 细胞长期培养**：CEL-07/08 覆盖激活/分化；长期扩增、耗竭、代谢实验需补。

> 缺口处理原则：优先官方说明书/同行评审 Protocol；找不到时写“以本机构 SOP/仪器培训为准”，不要用论坛内容填空。
