# 实验室本地设备、试剂与配方清单（匿名化）

本文件把本实验室常用的设备、试剂货号、配方和商业试剂盒要点集中到一处，供写实验记录、设计实验和核对 Protocol 时使用。它解决的是“本实验室实际用什么、怎么配、货号是什么”，不替代现行 SOP、试剂盒说明书、仪器手册或安全数据表。

使用顺序：

1. 先查本文件，确认本实验室的设备型号、试剂货号和配方。
2. 再查 `references/record/lab-protocols.md` 和对应实验类型的必记项。
3. 最后查 `references/knowledge/` 的通用原理和排查路径。
4. 三者冲突时，以现行 SOP、随盒说明书、仪器手册和本批次实物标签为准，并在记录里注明版本或批号。

匿名化说明：本文件不含机构名称、人员姓名、房间号、内部项目名和联系方式；只保留设备/试剂的通用名称、品牌、型号和货号。设备编号、校准日期、存放位置等仍应在各实验室自己的资产台账中记录。

公开边界：本清单已删除直接身份字段，但设备型号、采购货号、本地配方和默认酶体系组合仍可能形成实验室指纹。公开分发前须确认实验室已同意；若清单涉及未公开采购信息，真实本地清单应放在私有配置中维护，公共包只保留通用模板和匿名示例。

## 一、常用设备

| 类别 | 设备 | 品牌/型号 | 典型用途 | 记录与核对要点 |
|---|---|---|---|---|
| 离心 | 台式冷冻离心机 | Eppendorf Centrifuge 5810/5417R | 细胞、培养液、较大体积样本离心 | 转子型号、相对离心力（×g）、温度、时间；冷冻离心前预冷 |
| 离心 | 台式高速冷冻离心机 | Eppendorf 5427R | 核酸、蛋白、少量样本高速离心 | 最高转速/×g、转子、温度；平衡和关盖 |
| 培养 | 高温恒温培养箱 | YAMATO | 细菌、细胞或恒温反应 | 设定温度、实际温度、湿度/CO₂（如适用） |
| 培养 | 恒温摇床 | 上海智城 | 细菌扩增、悬浮培养 | 温度、转速（rpm）、振幅、装液量 |
| 培养 | 超净台 | Haier | 无菌操作 | 紫外/风机开启时间、台面清洁、操作区气流 |
| 低温 | 程序降温盒 | 型号待补 | 细胞冻存缓慢降温 | 是否使用异丙醇、是否预冷、放置位置 |
| 温控 | 水浴锅 | 型号待补 | 解冻、孵育、溶胶 | 设定温度、实际温度、水位 |
| 低温 | 超低温冰箱 | Thermo Scientific 8960086V | -80 °C 保存样本、试剂 | 温度记录、报警、冻融次数 |
| 低温 | 液氮罐 | Thermo Scientific | 细胞/组织长期保存 | 液氮液位、冻存管密封、取放记录 |
| 分子 | PCR 仪 | Bio-Rad C1000 Touch | PCR、逆转录、程序降温 | 程序名、模块温度、热盖温度 |
| 混匀 | Vortex 涡旋仪 | Scientific Industries | 混匀、重悬 | 速度、时间；避免起泡和交叉污染 |
| 显微 | 倒置相差显微镜 | Nikon | 细胞形态、融合度、污染检查 | 物镜、放大倍数、拍照时间点 |
| 交联 | 紫外交联仪 | Analytik Jena | UV 交联、核酸固定 | 波长、能量（mJ/cm²）、曝光时间 |
| 定量 | 超微量分光光度计 | Thermo Scientific NanoDrop One | DNA/RNA/蛋白浓度和纯度 | 空白、A260/280、A260/230、检测限 |
| 定量 | 实时荧光定量 PCR 仪 | Roche LightCycler 480 | qPCR、熔解曲线 | 程序、荧光通道、ROX 需求、Ct 原始文件 |
| 流式 | 流式细胞仪 | Beckman Coulter CytoFLEX | 表面/胞内染色、细胞周期、凋亡 | 电压、补偿、阈值、收集管/板、FCS 文件 |
| 称量 | 电子分析天平 | Mettler Toledo | 试剂称量 | 量程、精度、校准、防风罩 |
| 酸度 | pH 计 | Mettler Toledo | 缓冲液、培养基 pH | 校准液、温度补偿、电极维护 |
| 纯水 | 超纯水系统 | Milli-Q | 缓冲液、培养基、分子实验用水 | 电阻率、TOC、滤芯更换日期 |
| 电泳 | PowerPac 电泳及转膜设备 | Bio-Rad | SDS-PAGE、核酸电泳、转膜 | 电压/电流、时间、冰浴、极性 |
| 成像 | 化学发光凝胶成像系统 | Syngene（清单写作 SynGene） | ECL、核酸胶成像 | 曝光时间、光圈、像素饱和度、原始文件 |

设备使用后至少记录：设备名称/型号、使用日期、关键参数、异常现象和处理。涉及校准的设备，记录校准日期或校准液批号；涉及温度的，记录设定温度和实际温度。

## 二、常用配方

### 2.1 缓冲液与储备液

| 名称 | 配方（终体积） | 保存 | 关键点 |
|---|---|---|---|
| 10× PBS | Na₂HPO₄·12H₂O 29.24 g；KH₂PO₄ 2 g；KCl 2 g；NaCl 80 g；加水 800 mL 混匀，定容至 1 L | 室温 | 使用时稀释 10 倍成 1× PBS；1× PBS 高压蒸汽灭菌后室温保存 |
| 10× TBS | Tris 碱 24.2 g；NaCl 80 g；加水至 1 L；盐酸调 pH 7.6 | 室温 | 稀释成 1× TBS 后使用；pH 以校准后的 pH 计为准 |
| TBST | 1× TBS 中加入 0.05%（v/v）Tween-20 | 室温 | 充分混匀，避免泡沫；现配或短期保存 |
| 50× TAE | Tris 242 g；Na₂EDTA·2H₂O 37.2 g；加 800 mL 去离子水搅拌溶解；加冰醋酸 57.1 mL；定容至 1 L | 室温 | 稀释成 1× TAE 使用；出现沉淀时更换 |
| 10% SDS | SDS 10 g；加去离子水至 100 mL | 室温 | 低温可能析出，可温和加热溶解；避免剧烈起泡 |
| 1.5 mol/L Tris-HCl（pH 8.8） | Tris 18.16 g；加 80 mL 去离子水溶解；HCl 调 pH 8.8；回室温后用 6 mol/L HCl 精调；定容至 100 mL | 室温 | 配胶分离胶用；pH 受温度影响，必须回室温后精调 |
| 1.0 mol/L Tris-HCl（pH 6.8） | Tris 12.12 g；加 80 mL 去离子水溶解；HCl 调 pH 6.8；回室温后用 6 mol/L HCl 精调；定容至 100 mL | 室温 | 配胶浓缩胶和上样缓冲液用 |
| 转膜缓冲液 | 甘氨酸 2.9 g；Tris 5.8 g；SDS 0.37 g；加去离子水至 800 mL；加甲醇 200 mL；混匀 | 4 °C | 现配现用或短期 4 °C 保存；转膜时冰浴/预冷，注意甲醇比例 |

### 2.2 SDS-PAGE 相关

| 名称 | 配方 | 保存 | 关键点 |
|---|---|---|---|
| 1× SDS 裂解液/上样缓冲液 | Tris-HCl（pH 6.8）62.5 mmol/L；SDS 2%（w/v）；甘油 10%（v/v）；DTT 50 mmol/L；溴酚蓝 0.01%（w/v） | 分装 -20 °C | DTT 现加或分装避反复冻融；上样前按 SOP 加热变性；溴酚蓝浓度较高，按本实验室习惯使用 |
| 10% TEMED 工作液 | TEMED 原液与去离子水按 1:9 稀释（10% v/v） | 4 °C，避光、密封 | **10% 指工作液浓度，不是 TEMED 原液浓度**；聚合时按体系加入工作液，记录实际加入体积 |
| 10% 过硫酸铵（APS） | APS 1 g；加去离子水至 10 mL | 新鲜配制，分装 -20 °C | 现配现用；反复冻融会降低聚合效率；避免与还原剂直接混合 |

### 2.3 DMEM 完全培养基（1 L 体系）

| 组分 | 用量 | 终浓度/说明 |
|---|---|---|
| HyClone DMEM 干粉（Cat. No. SH30003.01） | 13.4 g | 该货号为 10×1 L 包装，每袋配 1 L；含 4.0 mmol/L L-glutamine、4.5 g/L glucose，不含 sodium pyruvate |
| HEPES | 2.35 g | 10 mmol/L |
| Sodium pyruvate | 110 mg | 1 mmol/L |
| NaHCO₃ | 3.7 g | 44 mmol/L |
| 青霉素 | 按母液浓度换算 | 终浓度 100 U/mL |
| 链霉素 | 按母液浓度换算 | 终浓度 100 µg/mL |
| 细胞培养级水 | 加至 1 L | 最终体积 1 L |

抗生素体积必须按母液实际浓度换算，不能只记“0.5 mL”：

- 青霉素母液 200,000 U/mL：加 0.5 mL/L，得 100 U/mL。
- 青霉素母液 100,000 U/mL：加 1.0 mL/L，得 100 U/mL。
- 链霉素母液 200 mg/mL：加 0.5 mL/L，得 100 µg/mL。
- 链霉素母液 100 mg/mL：加 1.0 mL/L，得 100 µg/mL。

链霉素通常按质量浓度 µg/mL 表示；若产品标签以 U/mL 标注，按厂商给出的效价换算，并在记录中保留原单位。

配制顺序：

1. 称取 13.4 g DMEM 干粉，加入约 900 mL 细胞培养级水，15–30 °C 下温和搅拌溶解；不要加热。
2. 用少量水冲洗包装袋内壁，把残留干粉转入容器。
3. 加入 HEPES 2.35 g、sodium pyruvate 110 mg、NaHCO₃ 3.7 g，搅拌溶解。
4. 用 1 mol/L HCl 或 1 mol/L NaOH 把 pH 调到比工作 pH 低 0.1–0.3；DMEM 工作 pH 为 7.0–7.4。
5. 加细胞培养级水定容至 1 L。
6. 按无菌操作加入青霉素和链霉素，混匀；随即用 0.2 µm 滤膜过滤除菌。抗生素也可在过滤后无菌加入，二选一，但必须在记录中写明实际做法。
7. 分装到无菌容器，2–8 °C 避光保存。过滤后 pH 通常会上升 0.1–0.3，使用前复查。

关键点：

- 干粉极易吸湿，开封后尽快用完；称量前把包装平衡到室温，避免吸潮结块。
- 不要用高压蒸汽灭菌处理含 HEPES、丙酮酸钠、抗生素和血清的完全培养基；用 0.2 µm 过滤。
- 历史文本中链霉素终浓度字段缺失，个别旧版本还把 µg/mL 写成 mg/mL；以本表 100 µg/mL 为准。
- 若使用其他包装规格，按包装标签标示的“每升用量”称取；不要仅凭货号推断袋装量。
- 依据：Cytiva/HyClone 粉末培养基官方指南给出 DME high glucose 的 NaHCO₃ 3.7 g/L、工作 pH 7.0–7.4、0.2 µm 过滤、90% 水量先溶粉并定容至最终体积；官方指南未列干粉克重。中文配制资料给出 SH30003.03 的干粉约 13.4 g/L，并说明 SH30003.01 为同产品 10×1 L 包装；1 L 体系按标准配方称取约 13.4 g，包装规格和干粉用量最终以实物标签为准。

### 2.4 细胞消化液

| 名称 | 配方 | 保存 | 关键点 |
|---|---|---|---|
| 0.125% 胰蛋白酶-EDTA | 胰蛋白酶 0.125%（w/v）；EDTA 0.01%（w/v）；溶于 D-Hank’s 平衡盐溶液 | 过滤除菌，分装 -20 °C | 避免反复冻融；消化前预温；用含血清培养基终止；记录消化时间、温度和细胞形态 |

## 三、商业试剂与试剂盒

| 类别 | 产品 | 货号 | 关键用途 | 关键参数/注意 |
|---|---|---|---|---|
| 血清 | Gibco 胎牛血清（FBS） | 10437-028 | 细胞培养 | -20 °C 分装保存，避免反复冻融；新批号先做细胞生长验证；记录批号 |
| 质粒提取 | Magen HiPure Plasmid EF Mini Kit | P1112-03 | 低内毒素质粒小提中量 | 250 次规格；适合 10–20 mL 高拷贝菌液；厂商标称最高约 200 µg，典型产量和单柱结合量随拷贝数、菌液体积和操作变化，不能把 200 µg 写成保证产量；碱裂解+硅胶柱；洗脱体积 ≥75 µL；不要过载，裂解要温和，彻底去除乙醇 |
| 胶回收 | Magen HiPure Gel Pure DNA Mini Kit | D2111-03 | 琼脂糖凝胶 DNA 回收 | 切胶尽量小；按胶重加溶胶液，50–60 °C 溶胶；结合、洗涤、洗脱按说明书；洗脱用预热的低盐缓冲液或水 |
| 逆转录 | abm 5× All-In-One RT MasterMix | G492 | 第一链 cDNA 合成，含 gDNA 去除 | 20 µL 体系：RNA ≤2 µg；AccuRT 4× 2 µL，水补至 8 µL；42 °C 2 min 或室温 5 min；加 Stopper 2 µL；加 5× MasterMix 4 µL、水 6 µL；25 °C 10 min；42 °C 15 min（qPCR）或 50 min（PCR）；85 °C 5 min |
| 高保真 PCR | TOYOBO KOD One PCR Master Mix | KMM-101 | 高保真 PCR、长片段扩增 | 50 µL 体系：2× MasterMix 25 µL；10 µmol/L 引物各 1.5 µL（终浓度 0.3 µmol/L）；模板按说明书；98 °C 10 s，退火（Tm−5）°C 5 s，68 °C 1 s/≤1 kb、5 s/kb（1–10 kb）、10 s/kb（≥10 kb）；25–45 循环 |
| qPCR | Yeasen Hieff qPCR SYBR Green Master Mix（No Rox） | 11201ES08 | 实时荧光定量 PCR | 20 µL 体系：2× MasterMix 10 µL；10 µmol/L 引物各 0.4 µL（终浓度 0.2 µmol/L）；模板和水补足；95 °C 5 min；95 °C 10 s、60 °C 30 s，40 循环；熔解曲线按仪器默认；LC480 不需要 ROX |
| RNA 提取 | Invitrogen TRI Reagent Solution | AM9738 | 总 RNA 提取 | 每 1 mL TRI Reagent 对应 5–10×10⁶ 细胞或 50–100 mg 组织；加氯仿 0.2 mL/mL，取水相；异丙醇 0.5 mL/mL 沉淀；75% 乙醇 1 mL/mL 洗涤；RNA 溶于无酶水；手册给出总 RNA A260/280 预期 1.8–2.2；本地放行阈值以本室 SOP 或记录约定为准 |
| ECL | Thermo Scientific Pierce ECL Kit | 32106 | Western blot 化学发光 | 检测试剂 1 和 2 等体积混合；按 0.1 mL/cm² 覆盖膜；室温孵育约 1 min；工作液 1 h 内使用；避免叠氮钠和金属器械；戴手套 |
| 冻存 | DMSO（ACS 试剂级；非细胞培养/无菌认证） | Merck Millipore 317275 | 细胞冻存、溶剂 | 避光、分装、避免反复冻融；冻存终浓度通常 10%（v/v）；若用于细胞冻存，须按本地 SOP 完成无菌处理/验证并记录批号与级别；ACS 试剂级不能等同为细胞培养级；加 DMSO 时逐滴并混匀，减少局部过热 |
| 蛋白 marker | MIKX 预染蛋白 Marker（10–180 kD） | DB182-10 | SDS-PAGE/Western blot 分子量参照 | 10 条带：10、17、25、33、43、55、70、95、130、180 kD；70 kD 橙色、10 kD 绿色；室温解冻混匀，不要煮沸；常规上样 5 µL（5×1.5 mm 胶）或 5–10 µL；-20 °C 保存 |

以上商业试剂盒的关键参数用于写记录和做计划时快速核对；实际体系、孵育时间和循环条件以随盒说明书和本批次验证结果为准。记录中至少写：产品名、品牌、货号、批号、体系体积、关键温度/时间、仪器程序和原始数据文件名。

## 四、通用 Protocol 库中的 Q5 与本地 PCR 的边界

`assets/protocol-library/corpus/open/cc-by-4.0/CLN-04/` 中的 Q5 协议是 NEB **Q5 High-Fidelity DNA Polymerase（M0491）** 的 protocols.io 通用协议，许可证为 CC BY 4.0，来源和 PDF 均完整。它本身没有质量问题，也不是伪造文件。

它容易造成误解的地方是：它是**通用参考协议**，不是本实验室的 SOP。本实验室常规高保真 PCR 使用 **TOYOBO KOD One PCR Master Mix（KMM-101）**，与 Q5 不是同一个酶/缓冲体系。两者的引物浓度、退火温度、延伸时间和循环数不能直接互换：

- 查本实验室 PCR 方案时，默认按 KMM-101 的参数写。
- 只有用户明确要用 Q5、或要做不同高保真酶的比较时，才引用 CLN-04。
- 引用 CLN-04 时必须写明“外部通用协议，非本实验室 SOP”，并同时记录实际使用的酶和货号。
- 不要把 Q5 的 25 µL/50 µL 体系直接套到 KOD One 上，也不要把 KOD One 的 68 °C 延伸条件直接套到 Q5 上。

## 五、维护与来源

- 本清单来自实验室提供的设备、试剂和配方信息，以及公开的厂商说明书/产品页；整理时已去除机构名、人员姓名、房间号和内部项目名。
- 设备型号、试剂货号和包装规格可能随采购批次变化；每次记录以实物标签和随盒说明书为准。
- 新增设备或试剂时，补一行表格；配方变更时，保留旧版本并在记录中注明变更日期，不要直接覆盖历史记录。
- 相关文件：`references/record/lab-protocols.md`（历史方法对照）、`references/record/institution-adapter.md`（模板与机构配置）、`references/knowledge/`（通用原理与排查）。

### 参考来源

- Cytiva/HyClone 粉末培养基与平衡盐指南：<https://cdn.cytivalifesciences.com/api/public/content/digi-17671-pdf>
- Cytiva 日本 HyClone 产品目录：<https://www.cytivalifesciences.co.jp/catalog/39513.html>
- DMEM 干粉配制方法（含 SH30003.01 为 10×1 L、SH30003.03 为 13.4 g/L 的说明）：<https://www.yiqi.com/technews/detail_1f9452f5543f0ca6.html>
- abm G492 5× All-In-One RT MasterMix 说明书：<https://www.abmgoodchina.com/assets/images/products/RT/pdf/G492%205X%20All-In-One%20RT%20MasterMix%20(with%20AccuRT%20Genomic%20DNA%20Removal%20Kit).pdf>
- TOYOBO KOD One PCR Master Mix（KMM-101）说明书：<https://www.toyobo-global.com/sites/default/static_root/products/lifescience/support/manual/KMM-101_201.pdf>
- Yeasen Hieff qPCR SYBR Green Master Mix（No Rox）说明书：<https://upload.yeasen.com/website/file/20210721111845935.pdf>
- Invitrogen TRI Reagent Solution（AM9738）说明书：<https://documents.thermofisher.com/TFS-Assets/LSG/manuals/9738M_D.pdf>
- Thermo Scientific Pierce ECL Western Blotting Substrate（32106）说明书：<https://assets.thermofisher.cn/TFS-Assets/LSG/manuals/MAN0011536_Pierce_ECL_West_Blot_Subs_UG.pdf>
- MIKX 预染蛋白 Marker（10–180 kD，DB182-10）说明书：<https://28318385.s21i.faiusr.com/61/ABUIABA9GAAgt63ntAYo7KOcwgc.pdf>
- Magen HiPure Plasmid EF Mini Kit（P1112-03）官方产品页：<https://magen-tec.cn/products/186/>
