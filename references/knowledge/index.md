# 湿实验知识库索引

本目录把细胞系身份、抗体验证、核酸提取、电泳与转膜、分子克隆、RNA 干扰、PCR 变体、文库筛选、细胞培养、原代细胞、流式、组化、微孔板检测、安全与数据管理的通用知识集中整理，供模块一的记录撰写、模块二的方法选择和教学 SOP 共用。

知识库回答“这类实验通常怎么做、关键参数在哪里、失败先查什么”。本次操作以本机构现行 SOP、试剂盒说明书和仪器手册为准；记录只写本次实际完成的步骤。

## 一、文件地图

| 主题 | 文件 | 什么时候查 | 对应记录类型 |
|---|---|---|---|
| 细胞培养与细胞库 | `cell-culture.md` | 配液、传代、冻存复苏、细胞状态判断、污染排查、常见细胞系档案 | 细胞培养、传代冻存 |
| 细胞系身份与适用性 | `cell-line-identity.md` | STR/Cellosaurus/ICLAC 核查、问题细胞系、模型适用边界、身份卡写法 | 细胞培养、传代冻存、所有细胞实验 |
| 应用特异的抗体验证 | `antibody-validation.md` | WB/IP/IHC/IF/流式的验证矩阵、PTM/糖型抗体、批次与对照 | Western blot、免疫共沉淀、免疫组化/免疫荧光、流式 |
| 原代细胞与免疫细胞 | `primary-cells.md` | PBMC、单核巨噬、DC、中性粒、组织消化、磁珠分选、T/B 培养 | 分血、原代细胞分离、B/T 细胞培养 |
| 核酸提取与质量评估 | `nucleic-acid-prep.md` | 质粒碱裂解、基因组 DNA、RNA 提取、纯度判断、无 RNase 操作 | 分子克隆、RNA 提取与 qPCR、PCR 扩增 |
| 电泳与转膜 | `electrophoresis.md` | 琼脂糖胶浓度与电压、SDS-PAGE、转膜、封闭、显影与再生 | 分子克隆、PCR 扩增、Western blot |
| 分子克隆 | `molecular-cloning.md` | 引物/载体设计、酶切、连接/重组、转化、菌落 PCR、质粒鉴定 | 分子克隆、PCR 扩增、敲低/过表达 |
| 末端保护碱基 | `restriction-flanking-bases.md` | 引物 5′ 加几位碱基、逐酶切割率、末端酶切为什么切不开 | 分子克隆、PCR 扩增 |
| PCR 的变体与定量 | `pcr-variants.md` | 引物设计、保真度、RT-PCR、qPCR、RACE、定点突变、易错 PCR、OE-PCR | PCR 扩增、RNA 提取与 qPCR、分子克隆 |
| 文库构建与筛选 | `library-screening.md` | 基因组/cDNA/宏基因组文库、覆盖度、滴度、杂交/PCR/功能筛选 | 分子克隆、PCR 扩增 |
| 原核表达与纯化 | `protein-expression.md` | 诱导表达、溶解度判断、Ni-NTA 纯化、透析与定量 | 原核表达与纯化 |
| 流式细胞术 | `flow-cytometry.md` | panel 设计、补偿、表面/胞内染色、周期/凋亡、分选、光谱解混、稀有事件、marker 选择 | 流式细胞术、流式分选、细胞凋亡检测 |
| 免疫组化与免疫荧光 | `ihc-if.md` | 取材固定、抗原修复、封闭、抗体、显色、多标、对照与判读 | 免疫组化/免疫荧光 |
| 显微成像与图像分析 | `microscopy-imaging.md` | 物镜倍率、通道、曝光、原始图、ROI/阈值、定量成像契约、对照与图像处理链 | 显微成像与图像分析 |
| RNA 干扰 | `rna-interference.md` | siRNA/shRNA 靶点设计、转染与对照、敲低无效或毒性排查 | 敲低/过表达、RNA 提取与 qPCR |
| 微孔板与细胞功能 | `plate-assays.md` | MTT/CCK-8、BrdU/CFSE、Transwell、划痕、ELISA/ELISpot、Seahorse | 细胞增殖与毒性、细胞迁移与侵袭、ELISA、ELISpot、Seahorse |
| 实验室安全 | `lab-safety.md` | 生物/化学安全、离心、液氮、灭菌、废物、急救 | 所有类型 |
| 数据管理 | `../record/data-management.md` | 原始数据命名、双索引、备份、归档、交接 | 所有类型 |

## 二、质量门槛

一条操作要点要进知识库，至少满足下面三条：

1. 有可核查的依据：经典教材/方法学专著、厂商现行说明书、同行评审 Protocol，或本领域通用标准（如 MIQE 2.0、MIFlowCyt、REMBI、ARRIVE 2.0）。
2. 参数可执行：给出浓度、时间、温度、离心力、体积或判断标准；只写“注意”“适当”的不收。
3. 不依赖特定个人或机构：去除姓名、房间号、内部电话、具体采供血机构或医疗机构信息；细胞系名和公共试剂名可以保留。

以下材料明确不收：

- 论坛、问答、公众号评论区里的经验争论，除非能被教材或说明书交叉验证。
- 考试题里的口语化猜测、带有“不知道为什么”的答案。
- 仪器操作界面的逐屏截图说明和厂商完整手册；只提炼通用原则，手册本身不转存。
- 含真实姓名、单位、患者信息、内部流程的表单和 PPT。
- 课程讲义、课件只提炼通用原理、参数和排查路径；授课人、机构、课程编号、学生名单一律不进知识库。
- 有版权但无再分发许可的全文；只保留题录和链接。

## 三、使用方式

- 写记录：先按 `assets/record-profiles.json` 定类型，再查本目录对应文件的“关键参数”和“失败排查”，把本次实际值与标准值对照，差异写进讨论思考。
- 写计划：先查本目录确认方法可行，再用 `scripts/search_protocols.py` 找可引用的开放来源；计划里写清来源编号、版本和适用边界。
- 写教学 SOP：以 `assets/protocol-library/docs/protocol-template.md` 为骨架，从本目录取参数和故障排查，不要整段复制教材或说明书。
- 结果分析：先看对照是否成立，再按 `assets/protocol-library/docs/result-analysis-checklists.md` 排查；本目录只补充“这一步为什么关键”。

## 四、按流程找文件

| 阶段 | 先读 | 再读 |
|---|---|---|
| 细胞系引入与建库 | `cell-line-identity.md` | `cell-culture.md`（培养与污染） |
| 抗体选择与验证 | `antibody-validation.md` | `ihc-if.md` / `flow-cytometry.md`（应用对照） |
| 取材、核酸制备与质检 | `nucleic-acid-prep.md` | `electrophoresis.md`（完整性判断） |
| 扩增、定量与突变 | `pcr-variants.md` | `molecular-cloning.md`（引物与位点） |
| 酶切、连接、转化、鉴定 | `molecular-cloning.md` | `nucleic-acid-prep.md`（质粒质量） |
| 分离、转膜与显影 | `electrophoresis.md` | `protein-expression.md`（表达检测） |
| 表达与纯化 | `protein-expression.md` | `electrophoresis.md`（纯度判断） |
| 建库与筛选 | `library-screening.md` | `nucleic-acid-prep.md`（DNA 质量） |
| 敲低/过表达 | `rna-interference.md` | `molecular-cloning.md`（载体）、`cell-culture.md`（转染） |
| 图像采集与定量 | `microscopy-imaging.md` | `ihc-if.md`（染色判读） |

## 五、基础理论笔记

分子生物学与基因表达、合成生物学与酶工程、细胞代谢与代谢工程、实验设计与统计、转录组与细胞功能实验、肿瘤免疫微环境的概念框架见 `../foundations/README.md`。它回答“概念和机制是什么”，不提供具体实验参数；操作参数仍以本目录、Protocol 和现行说明书为准。

## 六、引用与许可

本目录为原创整理，按 CC BY 4.0 授权；事实和参数来自公开教材、通用标准、厂商公开说明书，以及匿名化后的实验室培训材料。未复制受版权保护的原文；引用培训材料时只保留通用参数，不附原文。引用时写：

> 参考：`references/knowledge/cell-culture.md`（细胞培养与细胞库），并结合本次试剂说明书。

若某条参数与现行说明书冲突，以说明书为准，并在记录中注明版本或批号。知识库按 CC BY 4.0 授权；其引用的原始培训材料或厂商手册许可仍归各自权利人。
