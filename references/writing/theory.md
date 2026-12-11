# 写作理论速查

> 用法：写计划或记录前，按任务选 1–2 个框架，不要把所有理论都塞进一篇。理论是检查表，不是格式模板；用完就回到本次实验的事实。
>
> GLP、ALCOA+ 等来自受监管实验室的质量体系。这里借用其记录习惯，不表示本技能或使用者的实验室已通过 GLP 认证；是否适用，以本机构质量体系和课题要求为准。
>
> 需要改文风、去“AI 腔”时读 `plain-language.md`；需要判断选题、风险或是否该停时读 `experiment-strategy.md`。本文件只管结构。

## 一、写实验计划

### 1. FINER：这个问题值不值得做

| 字母 | 含义 | 自问 |
|---|---|---|
| F | Feasible | 时间、样本、技术、经费够吗？ |
| I | Interesting | 你和同行为什么关心？ |
| N | Novel | 补了什么空白，或改进了什么方法？ |
| E | Ethical | 伦理、知情同意、动物福利是否合规？ |
| R | Relevant | 结果能改变什么判断或做法？ |

**写法**：在“实验目的”后加 5 个短句，每个字母一句；任何一项答不上来，先改问题，不要急着写步骤。

### 2. PICOT：把问题说成一句话

`在【P 人群/样本】中，【I 干预/处理】相比【C 对照】，能否改变【O 结局】，并在【T 时间】内观察到？`

- P：细胞系、代次、动物品系、患者人群；不要只写“细胞”。
- I：剂量、时长、载体、操作；不要只写“加药”。
- C：空白、溶剂、阴性/阳性、sham；写清匹配条件。
- O：主结局和次结局；写清检测方法与判据。
- T：处理时长、随访/观察窗口。

**写法**：计划首页用一句话写完整 PICOT；写不完整，说明设计还没想清。

### 3. SMART：目标要能被验收

- Specific：对象、处理、指标具体。
- Measurable：有数值、单位、检测方法。
- Achievable：样本量、技术、时间可达到。
- Relevant：直接回答 PICOT。
- Time-bound：写清起止日期和检查点。

**写法**：把“研究某基因的作用”改成“在示例细胞系中敲低 GeneX，48 h 后用 qPCR 检测 mRNA，较对照下降 ≥60%（3 个独立重复，按预设统计方法比较）”。

### 4. Fisher 三原则：实验设计的底线

- **随机化**：处理分配到实验单元要随机，避免人为选择。
- **重复**：同一处理要有独立重复；生物学重复≠技术复孔。
- **区组**：把批次、孔位、动物窝别等已知变异放进区组，减少噪声。

**写法**：在“样本与分组”里明确写“随机化方法、独立重复数 n、区组因素”；只写“设对照组”不算设计。

### 5. PDCA：计划要留检查点和退路

- Plan：目标、假设、样本、对照、时间线。
- Do：按计划执行，记录偏离。
- Check：用预设判据检查，不事后改判据。
- Act：成立则固化，不成立则修正下一轮。

**写法**：计划末尾写“第 1 次检查点（日期）看什么指标；若不成立，备选方案是什么”。

## 二、写实验记录

### 6. ALCOA+：数据完整性的九个检查

| 原则 | 记录动作 |
|---|---|
| Attributable | 写清谁做、谁记、哪台仪器 |
| Legible | 字迹/格式可读，不用铅笔；更正按划改留痕 |
| Contemporaneous | 当场记录，不靠回忆补 |
| Original | 保留原始文件，不覆盖、不裁剪原图 |
| Accurate | 数值、单位、稀释、统计与原始数据一致 |
| Complete | 失败、异常、重复、弃用数据都保留 |
| Consistent | 日期、编号、单位、命名统一 |
| Enduring | 纸质防潮防火，电子双备份 |
| Available | 归档可检索，毕业/离职可交接 |

**写法**：定稿前逐项打勾；任何“后来才想起来”的参数，标明补记时间和来源。

### 7. GLP：记录规范的老底子

- 数据直接、及时、准确、清晰地记录，并由记录人签名/日期。
- 更正不遮盖原记录：划改、写原因、签名、日期。
- 研究计划、原始数据、标本、最终报告一起归档，索引可检索。
- 电子记录要有审计轨迹，修改可追溯到人、时间、原因。

**写法**：不要把“划改”做成“重抄一页”；重抄会丢掉原始痕迹。

### 8. IMRaD / 沙漏结构：记录和报告的骨架

- Introduction：为什么做（背景、缺口、目的）。
- Methods：怎么做（材料、步骤、参数，能复现）。
- Results：看到什么（现象、数值、图、原始文件）。
- Discussion：意味着什么（解释、限制、下一步）。

沙漏：引言从宽到窄，方法最窄，结果展开，讨论再放宽。实验记录可对应“目的—材料方法—结果—讨论思考”。

**写法**：每一段先问“这段回答 I/M/R/D 哪一个问题”，答不上就删或挪。

### 9. Gopen & Swan：句子让读者省力

- **topic position**（句首）：放旧信息、主语、上下文，让读者知道“这句在说谁”。
- **stress position**（句末）：放新信息、结论、强调点。
- 主语尽量靠近谓语，别把长从句塞在中间。

**写法**：结果句把“变化/差异”放句末；讨论句把“最可能原因”放句末，不要埋在括号里。

### 10. MEAL：一段只讲一件事

- **M**ain idea：段首一句主张。
- **E**vidence：数据、图、文献、原始文件。
- **A**nalysis：解释证据为什么支持主张，别让证据“自己说话”。
- **L**ink：回到本节问题，或引出下一步。

**写法**：“结果”段以现象开头，接数值/图，再接一句“说明对照成立/不成立”；“讨论”段以原因开头，接证据，再接下一步。

## 三、分析结果与讨论

### 11. PDSA：把“下一步”写成下一轮计划

PDCA 的变体：Plan（计划）—Do（执行）—Study（学习）—Act（固化/修正）。讨论里的“下次改进”要能直接变成下一轮 Plan，而不是“注意一点”。

**写法**：下一步写“改什么参数、预期看到什么、如果仍失败查什么”，三条以内。

### 12. 5 Whys + Ishikawa：找可改变的原因

- 5 Whys：对现象连续问“为什么”，直到原因是可以改变的操作/材料/设计。
- Ishikawa 鱼骨六类：人、机、料、法、测、环（Man、Machine、Material、Method、Measurement、Environment）。

**写法**：讨论先写“最可能的技术原因”，再写支持证据和排除证据；不要一上来归因于“生物学差异”。

### 13. FAIR：数据要能被别人再用

- Findable：唯一编号、描述性文件名、可检索。
- Accessible：有访问路径和权限说明。
- Interoperable：通用格式、标准单位、必要元数据。
- Reusable：来源、处理步骤、许可证清楚。

**写法**：结果段不只写“见图”，要写原始文件名/路径；归档时附样本链和元数据。

## 四、一页检查表

**写计划**
- [ ] FINER 五项各一句话。
- [ ] PICOT 能拼成一句完整问题。
- [ ] 目标符合 SMART，有数值和日期。
- [ ] 写清随机化、独立重复 n、区组因素。
- [ ] 有检查点、判据和备选方案（PDCA）。

**写记录**
- [ ] ALCOA+ 九项过一遍。
- [ ] 更正有划改、原因、签名、日期。
- [ ] 记录能对应 IMRaD 四问。
- [ ] 关键句把新信息放在 stress position。
- [ ] 每段符合 MEAL，不把结果和讨论混写。

**写讨论**
- [ ] 现象、对照、原因、证据、漏步、下一步齐全。
- [ ] 5 Whys 追到可改变的原因。
- [ ] 下一步能直接变成 PDCA 的下一轮 Plan。
- [ ] 原始数据符合 FAIR，能找到、能打开、能追溯。

## 五、两套老框架（可选）

前面的框架大多是英文方法学文献里的。中文实验科学有自己的工作传统，其中两套至今好用：一套管“一轮工作怎么走”，一套管“设计要检查什么”。它们和前面的框架有重叠，不必同时用；选一套当主轴，另一套补漏。

### 14. 五段工作法：计划—实验工作—实验记录—实验结果—小结

| 阶段 | 要做的事 | 常见缺口 |
|---|---|---|
| 计划 | 日计划、周计划写在记录本上；每天收工前检查完成情况，写次日安排 | 计划只存在脑子里，周末想不起来做过什么 |
| 实验工作 | 材料、条件、环境三样先固定；程序严格有序 | 换批试剂不记录，结果无法复现 |
| 实验记录 | 日期、目的、材料方法、结果（图贴进本子）、讨论、心得 | 只写“结果见附图”，图在哪、哪一档曝光都没写 |
| 实验结果 | 先看仪器适用范围，再读数据；有效数字与测定精度匹配 | 三位有效数字的测定给出六位小数 |
| 小结 | 每周小结、阶段小结；组会汇报；重要结果先自我质疑 | 一路往前做，问题攒到毕业前才处理 |

这套框架里最值得借的是“可重复性”的尺度：足球 3:2 是赢，实验 3:2 只能算失败；比较满意的结果至少 3:0，2:0 勉强可以接受，1:0 不能算过关。也就是说，同一处理要多次独立重复都指向同一结论，才值得往下走。

### 15. 实验设计六原则

| 原则 | 含义 | 落地动作 |
|---|---|---|
| 随机 | 处理分配到实验单元要随机 | 用随机数字表或软件分组，不按孔位顺序 |
| 对照 | 没有对照就看不出处理的作用 | 空白、溶剂、阴性、阳性、sham，按需要设置 |
| 重复 | 相同条件下多次独立重复 | 生物学重复 ≥3，技术复孔单独说明 |
| 平衡 | 批次、性别、代次、孔位等变异要均衡分布 | 用区组设计，避免一批全是对照、一批全是处理 |
| 弹性 | 时间表留空档 | 每周留半天缓冲，给返工和等试剂 |
| 最经济 | 在现有条件下选产出/投入比最高的方案 | 先小规模预实验，再决定是否放大 |

前三条和 Fisher 三原则基本重合；后三条更偏项目管理，容易被忽略，却决定了计划能不能执行完。

### 16. 失败归因五类

| 类别 | 典型表现 | 先查什么 |
|---|---|---|
| 心理与习惯 | 侥幸心理、粗心、缺乏整体实验概念 | 操作清单、双人复核、把步骤写全 |
| 操作 | 离心配平、吸液不准、超净台操作、PCR 仪设置 | 仪器使用记录、当天同批其他人的结果 |
| 试剂 | 试剂过期、配错、污染、批次差异 | 批号、配制日期、开封时间、阳性对照 |
| 背景知识 | 方法原理不清、照搬别人的条件 | 原始文献、说明书、方法学综述 |
| 安全 | 未戴手套、废液混倒、超低温冰箱操作 | 安全规程、现场交接 |

归因时先落到“可以改变的那一项”。把失败归为“生物学差异”或“运气不好”，下一次还会失败。

## 六、来源

| 理论 | 来源 | 链接 |
|---|---|---|
| IMRaD | ICMJE, *Recommendations for the Conduct, Reporting, Editing, and Publication of Scholarly Work in Medical Journals* | https://www.icmje.org/recommendations/browse/manuscript-preparation/preparing-for-submission.html |
| FINER | *Back to the basics: guidance for formulating good research questions*, PMC11129835 | https://pmc.ncbi.nlm.nih.gov/articles/PMC11129835/ |
| PICO/PICOT | U.S. National Library of Medicine, *Using PubMed in Evidence-Based Practice* | https://www.nlm.nih.gov/oet/ed/pubmed/pubmed_in_ebp/02-100.html |
| SMART | U.S. Office of Personnel Management, *SMART/SMART-Q Goals* | https://www.opm.gov/policy-data-oversight/training-and-development/reference-materials/online-courses/linking-and-developing-measurable-ses-results/content/common/cw/data/OPM_LD_SMART_or_SMARTQ_Goals.pdf |
| Fisher 三原则 | *The “completely randomised” and the “randomised block” are the only experimental designs suitable for widespread use in pre-clinical research*, Scientific Reports, 2020 | https://www.nature.com/articles/s41598-020-74538-3 |
| ALCOA+ | WHO, *Guideline on data integrity*（TRS 1033, Annex 4） | WHO 官方出版物，检索 “TRS 1033 Annex 4” |
| GLP | OECD, *Principles of Good Laboratory Practice* | https://legalinstruments.oecd.org/public/doc/263/788cb400-2e79-40ff-b8bb-e7d25caccbb8.htm |
| Gopen & Swan | *The Science of Scientific Writing*, American Scientist, 1990 | https://www.karlin.mff.cuni.cz/~kulich/vyuka/projsem/rady/Gopen.and.Swan.original.highlight.pdf |
| MEAL | Duke University Writing Program, *Paragraphing: The MEAL Plan* | https://wrp.duke.edu/sites/wrp.duke.edu/files/documents/meal-plan-2-1%20%5BUpdated%20Oct%2026%5D.pdf |
| PDCA/PDSA | ASQ, *Plan-Do-Check-Act (PDCA) Cycle* | https://asq.org/quality-resources/pdca-cycle |
| 5 Whys / Ishikawa | WHO, *Problem analysis approaches* | https://cdn-dev-cms.who.int/media-dev/docs/default-source/wash-documents/burden-of-disease/wash-ntd/problem-analysis-approaches.pdf |
| FAIR | GO FAIR, *FAIR Principles* | https://www.go-fair.org/fair-principles/ |
| 五段工作法 | 邹承鲁《我的科学之路》，公开文集与访谈 | 检索篇名与作者即可，本文件只作要点转述 |
| 实验设计六原则、失败归因 | 研究生实验设计与技能类公开讲义，匿名化后整理 | 本技能内部整理，不附原文、不指向具体机构 |

本文件为原创整理，按 CC BY 4.0 授权；只概括理论要点，未复制来源全文。引用时保留理论名称和来源，具体规范以原文/现行机构要求为准。
