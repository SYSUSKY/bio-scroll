# 限制酶末端保护碱基

PCR 产物直接酶切，最常见的失败不是酶失活，而是识别位点离 DNA 末端太近：酶在溶液中要同时抓住位点两侧的骨架才能稳定结合，侧翼不够时结合变弱、切割变慢，表现为“位点序列明明对，就是切不开”。在引物 5′ 端、识别位点之外加几个碱基，就是保护碱基。

保护碱基不属于识别序列，不参与配对，作用只是把位点从末端“托”进双链内部。加几个因酶而异，加什么序列多数酶不挑。

## 一、记这几条

1. **默认加 6 bp。** NEB 现行建议：两侧各 6 bp 即可高效切割；未列出的酶按这条执行。这 6 个碱基不必特异，避开回文、避免形成引物二聚体和发夹即可。
2. **Type IIS 与 Golden Gate 也按 6 bp。** BsaI、BsmBI、BbsI、Esp3I、SapI 这类酶在纯切割实验里 1 bp 就能切，但 Golden Gate 组装要求最大活性，NEB 建议统一加到 6 bp；PaqCI 建议 6–8 bp。
3. **少数酶 6 bp 仍不够。** AccI 需要位点外至少 13 bp；NotI、XbaI、SpeI 在 5 bp 内达不到高效切割，做末端酶切时优先换酶，而不是继续加碱基。
4. **两端都要加。** 只在插入片段一端加，另一端的效率仍然低；双酶切时两个位点外侧都要留足。
5. **加碱基不是万能。** 加够仍切不动时，先把片段 TA 克隆进 T 载体，用载体提供的侧翼序列再切，比反复优化酶切省时间。

## 二、现行表：不同酶需要几位

NEB 现行方法：5′ 端 FAM 标记的寡核苷酸，10 U 酶/1 pmol 底物，推荐温度下 60 min，TBE 丙烯酰胺胶荧光检测。表中数值是“离末端多少 bp 时切割达到 50%–100%（+++）”。

| 最少侧翼碱基（5′ 端） | 酶 |
|---|---|
| 1 bp | AleI-v2、ApaI、AscI、BbsI-HF、BmtI-HF、BsaI-HF v2、BsmBI-v2、BsrGI-HF、BsiWI-HF、DdeI、DraIII-HF、Esp3I、HpaI、MseI、PacI、PciI、PmeI、PvuI-HF、SacII、SapI、Sau3AI、SfiI、SmaI、SphI、StuI、XmaI |
| 2 bp | AgeI-HF、AluI、BglII、BsiWI、BssHII、BstZ17I-HF、EagI-HF、KpnI-HF、NlaIII、PstI、PstI-HF、RsaI、SbfI-HF、ScaI-HF、SspI-HF、StyI-HF |
| 3 bp | AvrII、BamHI、BamHI-HF、BclI-HF、FseI、HindIII、HindIII-HF、MfeI-HF、MluI-HF、NcoI、NcoI-HF、NdeI、NheI-HF、NsiI、SacI-HF、SalI、SalI-HF、SphI-HF |
| 4 bp | ClaI、EcoRI-HF、PvuII、PvuII-HF、XhoI |
| 5 bp | AciI、EcoRI、EcoRV、EcoRV-HF、NspI |
| 5 bp 仍不足 | AccI（需 13 bp）、NotI/NotI-HF、SpeI-HF、XbaI；DpnI 超过 2 bp 未测；PaqCI 按 6–8 bp |

常用酶的位点与所需碱基放在一起看：

| 酶 | 识别序列 | 5′ 保护碱基 | 备注 |
|---|---|---|---|
| EcoRI | GAATTC | 5 bp（HF 4 bp） | 末端酶切偏慢，优先用 HF |
| BamHI | GGATCC | 3 bp | 1 bp 时 0–20%，2 bp 时 20–50% |
| HindIII | AAGCTT | 3 bp | 1 bp 完全不切 |
| XhoI | CTCGAG | 4 bp | 3 bp 时 20–50% |
| SalI | GTCGAC | 3 bp | 1 bp 完全不切 |
| NotI | GCGGCCGC | 5 bp 内不足 | 28 bp 侧翼 2 h 才 25%，末端切优先换酶 |
| XbaI | TCTAGA | 5 bp 内不足 | 加到 14 bp 有 75%，长侧翼才高效 |
| SpeI | ACTAGT | 5 bp 内不足 | 与 XbaI 类似，末端切不划算 |
| NdeI | CATATG | 3 bp | 18 bp 侧翼仍 0%，20 bp 才 75% |
| NcoI | CCATGG | 3 bp | 1 bp 完全不切 |
| KpnI | GGTACC | 2 bp（HF） | 1 bp 仅 0–20% |
| SacI | GAGCTC | 3 bp（HF） | 1 bp 基本不切（旧表 8 bp 寡核苷酸 2 h 为 10%） |
| SmaI | CCCGGG | 1 bp | 但 6 bp 寡核苷酸两端无侧翼时 20 h 仅 10% |
| PstI | CTGCAG | 2 bp | 部分长侧翼构象反而切不动 |
| BglII | AGATCT | 2 bp | 12 bp 寡核苷酸因构象效率反降 |
| MluI | ACGCGT | 3 bp（HF） | 10 bp 寡核苷酸 2 h 仅 25% |
| NheI | GCTAGC | 3 bp（HF） | 10 bp 寡核苷酸 2 h 仅 10% |
| AgeI | ACCGGT | 2 bp（HF） | |
| EcoRV | GATATC | 5 bp | 平端酶对侧翼更敏感 |
| ClaI | ATCGAT | 4 bp | 3 bp 仅 0–20% |
| AscI | GGCGCGCC | 1 bp | 8 bp 寡核苷酸即可 >90% |
| PacI | TTAATTAA | 1 bp | 10 bp 寡核苷酸 20 h 仅 25% |
| PmeI | GTTTAAAC | 1 bp（现行表） | 旧表 24 bp 才 75%，方法不同，以现行表为准 |
| BsaI | GGTCTC | 1 bp，Golden Gate 用 6 bp | Type IIS |
| BsmBI | CGTCTC | 1 bp，Golden Gate 用 6 bp | Type IIS |
| AccI | GTMKAC | 13 bp | 8/10/12 bp 侧翼 20 h 均不切 |

## 三、引物怎么加

5′ 端的顺序是：`保护碱基 + 识别序列 + 基因特异序列`。

以 BamHI 为例，引物 5′ 端写成 `CGCGGATCC` + 18–22 nt 特异序列；反向引物同理，只是识别序列换成另一个酶。XhoI 用 `CCCGCTCGAG`，HindIII 用 `CCCAAGCTT`，EcoRI 用 `CGCGGGAATTC`（5 bp 保护碱基）。

设计时同时满足：

- 保护碱基选 GC 为主，避开与识别序列形成的回文，避免 3′ 端互补造成引物二聚体。
- 加了位点和保护碱基后重新算 Tm，退火温度按基因特异区算，不按全长算。
- 检查新加的碱基有没有意外造出第二个位点，尤其是载体上已有的位点。
- 双酶切选缓冲液兼容、温度一致的一对酶；缓冲液不兼容时先低盐酶切、纯化后再高盐酶切。
- 两个位点相距很近（小于 10 bp）时，即使各自加了保护碱基也可能互相干扰，优先拉开距离或换酶。

## 四、加够碱基还是切不动

| 现象 | 先查 | 处理 |
|---|---|---|
| 环状质粒切不开 | 位点是否被 dam/dcm 甲基化、缓冲液、甘油 | 换 dam⁻ 宿主、换配套缓冲液、酶体积 ≤10% |
| PCR 产物切不开、质粒能切开 | 侧翼碱基数、产物末端 | 按上表加足；换酶；TA 克隆后再切 |
| 只切一刀 | 双酶切缓冲液、位点重叠 | 分步酶切、纯化后换缓冲液 |
| 出现额外条带 | 星活性 | 降酶量、缩短时间、换缓冲液 |
| 切了但连接失败 | 末端类型、胶回收残留 | 确认粘端/平端匹配、重做胶回收 |

## 五、附录：NEB 旧表原始数据

旧方法：0.1 A260 单位寡核苷酸用 T4 PNK 和 γ-³²P ATP 标记，1 µg 5′ 标记底物加 20 U 酶，20 °C 反应，2 h 与 20 h 取样，20% PAGE（7 M 尿素）分离，放射自显影目视估计切割率。识别位点位于序列中部，两侧碱基随机。表中“链长”含识别序列。

| 酶 | 寡核苷酸 | 链长 | 2 h | 20 h |
|---|---|---|---|---|
| AccI | GGTCGACC | 8 | 0 | 0 |
| AccI | CGGTCGACCG | 10 | 0 | 0 |
| AccI | CCGGTCGACCGG | 12 | 0 | 0 |
| AflIII | CACATGTG | 8 | 0 | 0 |
| AflIII | CCACATGTGG | 10 | >90 | >90 |
| AflIII | CCCACATGTGGG | 12 | >90 | >90 |
| AscI | GGCGCGCC | 8 | >90 | >90 |
| AscI | AGGCGCGCCT | 10 | >90 | >90 |
| AscI | TTGGCGCGCCAA | 12 | >90 | >90 |
| AvaI | CCCCGGGG | 8 | 50 | >90 |
| AvaI | CCCCCGGGGG | 10 | >90 | >90 |
| AvaI | TCCCCCGGGGGA | 12 | >90 | >90 |
| BamHI | CGGATCCG | 8 | 10 | 25 |
| BamHI | CGGGATCCCG | 10 | >90 | >90 |
| BamHI | CGCGGATCCGCG | 12 | >90 | >90 |
| BglII | CAGATCTG | 8 | 0 | 0 |
| BglII | GAAGATCTTC | 10 | 75 | >90 |
| BglII | GGAAGATCTTCC | 12 | 25 | >90 |
| BssHII | GGCGCGCC | 8 | 0 | 0 |
| BssHII | AGGCGCGCCT | 10 | 0 | 0 |
| BssHII | TTGGCGCGCCAA | 12 | 50 | >90 |
| BstEII | GGGT(A/T)ACCC | 9 | 0 | 10 |
| BstXI | AACTGCAGAACCAATGCATTGG | 22 | 0 | 0 |
| BstXI | AAAACTGCAGCCAATGCATTGGAA | 24 | 25 | 50 |
| BstXI | CTGCAGAACCAATGCATTGGATGCAT | 27 | 25 | >90 |
| ClaI | CATCGATG | 8 | 0 | 0 |
| ClaI | GATCGATC | 8 | 0 | 0 |
| ClaI | CCATCGATGG | 10 | >90 | >90 |
| ClaI | CCCATCGATGGG | 12 | 50 | 50 |
| EcoRI | GGAATTCC | 8 | >90 | >90 |
| EcoRI | CGGAATTCCG | 10 | >90 | >90 |
| EcoRI | CCGGAATTCCGG | 12 | >90 | >90 |
| HaeIII | GGGGCCCC | 8 | >90 | >90 |
| HaeIII | AGCGGCCGCT | 10 | >90 | >90 |
| HaeIII | TTGCGGCCGCAA | 12 | >90 | >90 |
| HindIII | CAAGCTTG | 8 | 0 | 0 |
| HindIII | CCAAGCTTGG | 10 | 0 | 0 |
| HindIII | CCCAAGCTTGGG | 12 | 10 | 75 |
| KpnI | GGGTACCC | 8 | 0 | 0 |
| KpnI | GGGGTACCCC | 10 | >90 | >90 |
| KpnI | CGGGGTACCCCG | 12 | >90 | >90 |
| MluI | GACGCGTC | 8 | 0 | 0 |
| MluI | CGACGCGTCG | 10 | 25 | 50 |
| NcoI | CCCATGGG | 8 | 0 | 0 |
| NcoI | CATGCCATGGCATG | 14 | 50 | 75 |
| NdeI | CCATATGG | 8 | 0 | 0 |
| NdeI | CCCATATGGG | 10 | 0 | 0 |
| NdeI | CGCCATATGGCG | 12 | 0 | 0 |
| NdeI | GGGTTTCATATGAAACCC | 18 | 0 | 0 |
| NdeI | GGAATTCCATATGGAATTCC | 20 | 75 | >90 |
| NdeI | GGGAATTCCATATGGAATTCCC | 22 | 75 | >90 |
| NheI | GGCTAGCC | 8 | 0 | 0 |
| NheI | CGGCTAGCCG | 10 | 10 | 25 |
| NheI | CTAGCTAGCTAG | 12 | 10 | 50 |
| NotI | TTGCGGCCGCAA | 12 | 0 | 0 |
| NotI | ATTTGCGGCCGCTTTA | 16 | 10 | 10 |
| NotI | AAATATGCGGCCGCTATAAA | 20 | 10 | 10 |
| NotI | ATAAGAATGCGGCCGCTAAACTAT | 24 | 25 | 90 |
| NotI | AAGGAAAAAAGCGGCCGCAAAAGGAAAA | 28 | 25 | >90 |
| NsiI | TGCATGCATGCA | 12 | 10 | >90 |
| NsiI | CCAATGCATTGGTTCTGCAGTT | 22 | >90 | >90 |
| PacI | TTAATTAA | 8 | 0 | 0 |
| PacI | GTTAATTAAC | 10 | 0 | 25 |
| PacI | CCTTAATTAAGG | 12 | 0 | >90 |
| PmeI | GTTTAAAC | 8 | 0 | 0 |
| PmeI | GGTTTAAACC | 10 | 0 | 25 |
| PmeI | GGGTTTAAACCC | 12 | 0 | 50 |
| PmeI | AGCTTTGTTTAAACGGCGCGCCGG | 24 | 75 | >90 |
| PstI | GCTGCAGC | 8 | 0 | 0 |
| PstI | TGCACTGCAGTGCA | 14 | 10 | 10 |
| PstI | AACTGCAGAACCAATGCATTGG | 22 | >90 | >90 |
| PstI | AAAACTGCAGCCAATGCATTGGAA | 24 | >90 | >90 |
| PstI | CTGCAGAACCAATGCATTGGATGCAT | 26 | 0 | 0 |
| PvuI | CCGATCGG | 8 | 0 | 0 |
| PvuI | ATCGATCGAT | 10 | 10 | 25 |
| PvuI | TCGCGATCGCGA | 12 | 0 | 10 |
| SacI | CGAGCTCG | 8 | 10 | 10 |
| SacII | GCCGCGGC | 8 | 0 | 0 |
| SacII | TCCCCGCGGGGA | 12 | 50 | >90 |
| SalI | GTCGACGTCAAAAGGCCATAGCGGCCGC | 28 | 0 | 0 |
| SalI | GCGTCGACGTCTTGGCCATAGCGGCCGCGG | 30 | 10 | 50 |
| SalI | ACGCGTCGACGTCGGCCATAGCGGCCGCGGAA | 32 | 10 | 75 |
| ScaI | GAGTACTC | 8 | 10 | 25 |
| ScaI | AAAAGTACTTTT | 12 | 75 | 75 |
| SmaI | CCCGGG | 6 | 0 | 10 |
| SmaI | CCCCGGGG | 8 | 0 | 10 |
| SmaI | CCCCCGGGGG | 10 | 10 | 50 |
| SmaI | TCCCCCGGGGGA | 12 | >90 | >90 |
| SpeI | GACTAGTC | 8 | 10 | >90 |
| SpeI | GGACTAGTCC | 10 | 10 | >90 |
| SpeI | CGGACTAGTCCG | 12 | 0 | 50 |
| SpeI | CTAGACTAGTCTAG | 14 | 0 | 50 |
| SphI | GGCATGCC | 8 | 0 | 0 |
| SphI | CATGCATGCATG | 12 | 0 | 25 |
| SphI | ACATGCATGCATGT | 14 | 10 | 50 |
| StuI | AAGGCCTT | 8 | >90 | >90 |
| StuI | GAAGGCCTTC | 10 | >90 | >90 |
| StuI | AAAAGGCCTTTT | 12 | >90 | >90 |
| XbaI | CTCTAGAG | 8 | 0 | 0 |
| XbaI | GCTCTAGAGC | 10 | >90 | >90 |
| XbaI | TGCTCTAGAGCA | 12 | 75 | >90 |
| XbaI | CTAGTCTAGACTAG | 14 | 75 | >90 |
| XhoI | CCTCGAGG | 8 | 0 | 0 |
| XhoI | CCCTCGAGGG | 10 | 10 | 25 |
| XhoI | CCGCTCGAGCGG | 12 | 10 | 75 |
| XmaI | CCCCGGGG | 8 | 0 | 0 |
| XmaI | CCCCCGGGGG | 10 | 25 | 75 |
| XmaI | CCCCCCGGGGGG | 12 | 50 | >90 |
| XmaI | TCCCCCCGGGGGGA | 14 | >90 | >90 |

旧表里几处反直觉的结果，原因多半在寡核苷酸自身构象而不是酶：BglII 12 bp 比 10 bp 差、PstI 26 bp 完全不切、SmaI 无侧翼的 6 bp 几乎不切。这也是现行方法改用“一端固定、另一端补 12 bp”设计的原因。

## 六、核对与再查

- 现行表：NEB, *Cleavage Close to the End of DNA Fragments*，https://www.neb.com/en-us/tools-and-resources/usage-guidelines/cleavage-close-to-the-end-of-dna-fragments
- 旧表：NEB, *Cleavage Close to the End of DNA Fragments (oligonucleotides)*，https://www.neb.com/en-us/-/media/nebus/files/chart-image/cleavage_olignucleotides_old.pdf
- 星活性条件：NEB, *Star Activity*，https://www.neb.com/en-us/tools-and-resources/usage-guidelines/star-activity
- 具体酶的缓冲液、温度、甲基化敏感性和热失活条件查该酶的产品页；同一酶不同版本（HF、v2）数据可能不同，以当前批次的说明书为准。

相关文件：酶切体系与连接见 `molecular-cloning.md`，引物设计见 `pcr-variants.md`，片段回收见 `electrophoresis.md`。
