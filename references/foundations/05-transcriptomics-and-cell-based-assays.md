# 5. Transcriptomics and Cell-Based Assays

**Scope.** Design choices that determine whether an omics or cell-based experiment can answer its question, and the controls needed to avoid common false conclusions.

## 5.1 Transcriptome experiment design

### Library and sequencing choices

- **Bulk, single-cell, or spatial.** Bulk gives average expression; single-cell resolves cell states; spatial preserves location. Choose according to the question, not the newest platform.
- **poly(A) selection** for intact eukaryotic mRNA; **rRNA depletion** for degraded samples, prokaryotes, and noncoding RNA.
- **Single-end vs paired-end.** Splicing, fusion detection, and isoform analysis benefit from paired-end reads.
- **Strandedness.** Required for antisense transcripts and reliable isoform assignment.
- **Read length.** Longer reads help assembly and splicing; short reads are adequate for differential expression.

### Replication and depth

- Three biological replicates is a common minimum, not a guarantee of power for small effects. Detection depends on effect size, expression level, dispersion, library depth, and the test used; report power or precision for the specific design rather than assuming a fixed detection rate.
- More biological replicates improve precision across the expression range; deeper sequencing mainly helps low-expression genes, with diminishing returns that depend on library complexity and the question.
- Technical replicates do not substitute for biological replicates.

### Batch effects

Sources: time, platform, reagent lot, operator, incubator, plate position.

Detection: PCA, sample-correlation heatmaps, boxplots, and density plots.

Correction: mean centering, Z-score standardization, ComBat or ComBat-seq; better still, include batch in the statistical model. Design the experiment so batch is not completely confounded with treatment. No algorithm can recover a contrast that was never measured.

### Analysis pipeline

1. **QC:** FastQC; adapter and quality trimming.
2. **Alignment:** STAR or HISAT2, with splice-aware settings.
3. **Quantification:** featureCounts, RSEM, or Salmon.
4. **Normalization:** RPKM/FPKM/TPM for visualization; DESeq2 size factors for count-based differential expression.
5. **Differential expression:** DESeq2 or edgeR (negative-binomial models) or limma-voom (linear models with precision weights).
6. **Structure:** PCA, clustering, correlation.
7. **Function:** GO, KEGG, GSEA.
8. **Specialized analysis:** alternative splicing, alternative polyadenylation, alternative promoters, small RNA, fusion genes.

### Common errors

- Treating technical replicates as biological replicates (pseudoreplication).
- Testing differential expression on RPKM/FPKM values instead of raw counts.
- Choosing thresholds after seeing the data, or trying methods until something is significant.
- Ignoring batch, outliers, or sample-swap checks.
- Treating a cluster as a validated cell type without markers and orthogonal validation.
- Reporting p values without effect sizes or confidence intervals.

## 5.2 Molecular assay design

### Cloning and construct validation

Confirm reading frame, signal peptide, tag position, restriction sites, and junction sequence. A correct digest does not prove the construct; sequence both junctions and the insert.

### qPCR

- Primer efficiency 90–110%; single melt peak; no primer dimers.
- Validate reference genes under the experimental conditions; use more than one if possible.
- At least three biological replicates; report MIQE items (RNA quality, reverse transcription, efficiency, normalization).
- Technical replicates reduce pipetting noise but do not increase biological n.

### Western blot

- Load within the linear range; include a loading control; run at least three independent experiments.
- Quantify bands from unsaturated exposures; do not select the most attractive blot.
- Validate antibodies with knockout/knockdown or a positive-control tissue when available.

### Reporter assays

Normalize to an internal control; run parallel constructs and at least two independent experiments. A single reporter ratio is sensitive to transfection, viability, and plate position.

## 5.3 Macromolecular modification and abundance

Modification is heterogeneous: a site may carry zero, one, or multiple modifications, and an antibody may recognize both modified and unmodified forms. Confirm with enzyme treatment, mass spectrometry, or isotopic labeling.

Separate abundance from modification stoichiometry. A constant total protein with a changed phospho-fraction is a different mechanism from a fall in total protein.

## 5.4 Cell proliferation

| Assay | What it measures | Caveat |
|---|---|---|
| CCK-8/WST-1 | Metabolic activity | Not absolute cell number; affected by metabolism and viability |
| EdU | DNA synthesis | Labels S-phase cells; not a full proliferation history |
| CFSE dilution | Division history | Dye loss can be affected by efflux and phototoxicity |
| Colony formation | Clonogenic potential | Long assay; plating efficiency matters |
| Real-time impedance | Attachment and proliferation | Sensitive to morphology and matrix |

Use at least two orthogonal assays. A drug that changes metabolism or attachment can produce a false “proliferation” signal in a metabolic assay.

## 5.5 Autophagy

- LC3-II abundance alone is ambiguous: it can reflect increased initiation or blocked degradation.
- Use flux inhibitors (chloroquine, bafilomycin) to distinguish “more autophagosomes” from “blocked turnover.”
- mRFP-GFP-LC3 distinguishes autophagosomes (both fluorophores) from autolysosomes (GFP quenched by acidic pH).
- Electron microscopy provides structural evidence.
- p62/SQSTM1 helps interpret cargo turnover, but p62 transcription is also regulated.

## 5.6 Cell death

| Mode | Core readouts | Notes |
|---|---|---|
| Apoptosis | Annexin V/PI, caspase cleavage, DNA fragmentation | Membrane asymmetry is an early event |
| Necrosis | PI uptake without caspase activation | Morphology and loss of membrane integrity |
| Pyroptosis | GSDMD cleavage, IL-1β release, membrane pores | Inflammatory; gasdermin-dependent |
| Ferroptosis | Lipid peroxidation, GPX4/GSH loss | Iron-dependent; distinct from apoptosis |

No single marker defines a death mode. Use at least two independent readouts plus a rescue experiment (inhibitor, gene knockout, or antioxidant) where possible.

## 5.7 General design rules for cell assays

- Define the experimental unit: well, dish, animal, or donor. Do not treat cells from one donor as independent biological replicates across donors.
- Randomize plate position and blinding where observer bias is possible.
- Include vehicle and positive controls on the same plate.
- Separate technical from biological replication in the analysis.
- Report passage number, medium, serum lot, and mycoplasma status when they could affect the result.
- Predefine the primary endpoint and the analysis plan; exploratory endpoints should be labeled as such.
