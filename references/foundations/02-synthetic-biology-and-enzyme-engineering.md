# 2. Synthetic Biology and Enzyme Engineering

**Scope.** Principles of modular genetic construction, genome-scale synthesis, minimal genomes, and the design of enzyme catalysts.

## 2.1 What synthetic biology adds

Synthetic biology applies engineering logic to biological systems: standardized parts, modular devices, predictable composition, and iterative design–build–test–learn cycles.

- **Hierarchy:** part → device → system.
- **Two routes:** top-down (simplify an existing genome) and bottom-up (build from defined components).
- **Core tension:** biological parts are context-dependent. A promoter characterized in one host, copy number, or growth phase may behave differently elsewhere.

## 2.2 Genome synthesis milestones

- **Syn1.0 (2010).** A chemically synthesized *Mycoplasma mycoides* genome was transplanted into a recipient cell, producing a cell controlled by the synthetic genome. Genome size: about 1.08 Mb.
- **Syn3.0 (2016).** Iterative design–build–test reduced the genome to 531 kb and 473 genes; 149 genes (about one-third) have no assigned function.
- **Syn61.** An *E. coli* genome recoded to use 61 codons (TCG/TCA/TAG replaced), growing about 1.6× slower. The freed codons can be reassigned to non-canonical amino acids.
- **Sc2.0.** Synthetic yeast chromosomes, used to study eukaryotic genome design, stability, and rearrangement.

The lesson is not that “smaller is better.” It is that a genome can be treated as an editable object, and that viability depends on a network of functions, not on a gene count.

## 2.3 DNA assembly

| Method | Principle | Strengths | Limits |
|---|---|---|---|
| BioBrick | Standardized restriction sites and ligation | Simple, composable | Leaves a scar |
| Overlap-extension PCR | Complementary overlap primers | No vector required; 1–2 kb | Error-prone at longer lengths |
| Gibson | 20–40 bp overlaps; exonuclease, polymerase, ligase | Scarless, multi-fragment | Requires careful overlap design |
| Golden Gate | Type IIS enzyme generates 4-nt overhangs | One-pot, multi-fragment, directional | Internal sites must be removed |
| TAR cloning | Yeast homologous recombination | Large fragments, complex libraries | Yeast handling; recombination junctions need validation |

Assembly quality control: junction sequencing, restriction digest, colony PCR across both junctions, and full-length sequencing for large constructs. A correct digest pattern does not prove the sequence.

## 2.4 Genetic circuits

- **Toggle switch:** mutual repression creates bistability.
- **Repressilator:** delayed negative feedback creates oscillation.
- **Quorum sensing:** LuxI/LuxR–AHL couples population density to gene expression.
- **Pulse generator, edge detector, logic gates:** composed from promoters, repressors, and degradation tags.

Design constraints: promoter and RBS strength, copy number, host burden, context effects, and mutational escape. A circuit that works in a plasmid-based batch culture may fail after genome integration or scale-up.

## 2.5 Cell-free systems

Cell extracts plus energy sources, amino acids, and cofactors synthesize protein from DNA or mRNA templates.

**Advantages:** avoid toxicity to the host; fast; direct control of reaction conditions; easy sampling; suitable for high-throughput screening, ribosome display, and mRNA display.

**Limits:** cost, batch variability, limited duration, and lack of full cellular homeostasis.

## 2.6 Applications and their boundaries

- **Artemisinin precursor.** Engineered *E. coli* produced about 24 mg/L amorphadiene; engineered yeast reached about 153 mg/L. Further gains came from pathway balancing, enzyme engineering, and fermentation.
- **1-Butanol.** Modular pathway assembly from different sources reached about 4.65 g/L. Key constraints: product toxicity, stereochemistry, and NADH balance.
- **Other products.** 1,3-propanediol, succinate, amino acids, carotenoids, and biofuels.

Boundaries: laboratory titer is not industrial titer; downstream recovery, strain stability, and feedstock cost often decide feasibility.

## 2.7 Enzyme engineering

### Choosing a starting enzyme

Sources: UniProt, BRENDA, KEGG, CAZy; sequence and domain alignment; sequence-similarity networks (SSN); CATH domain clustering.

Prioritize by: cultivability of the source, soluble expression, substrate promiscuity, thermostability, cofactor requirements, and available structural information.

Substrate promiscuity is double-edged: it enables non-natural substrates but also produces side reactions and consumes precursors.

### Directed evolution

Cycle: choose parent → build library → express → screen or select → recover winners → iterate.

Mutagenesis methods: error-prone PCR, site-saturation mutagenesis, DNA shuffling, staggered extension PCR (StEP), and targeted in vivo diversification such as TADR.

The binding constraint is screening throughput, not library size. A library of 10⁶ variants is useless if only 10² can be assayed.

### Semi-rational and rational design

- **Semi-rational:** CAST (combinatorial active-site saturation), ISM (iterative saturation mutagenesis).
- **Rational:** homology, substrate pocket, interaction networks, dynamics, and computational modeling (Rosetta, molecular dynamics, AlphaFold).
- **De novo design:** scaffold generation, pocket design, sequence optimization. Deep-learning-designed luciferases such as LuxSit show that de novo catalysis is possible, but success rates remain low and experimental validation remains essential.

## 2.8 Minimal genomes

**Definition.** The gene set required for life in a defined, nutrient-rich, unstressed environment. It is condition-dependent; there is no universal minimal gene set for all species.

**Natural small genomes.** *Mycoplasma genitalium*: about 580 kb and 480 genes. *Carsonella ruddii*: about 160 kb, but highly host-dependent and not free-living.

**Strategies.** Top-down deletion of nonessential regions, prophages, and genomic islands; bottom-up chemical synthesis plus transplantation.

**Essential-gene methods.** Single-gene knockouts, comparative genomics, Tn-Seq (saturated transposon mutagenesis plus sequencing), CRISPRi (about 379 essential genes in *E. coli*), and CRISPR-dCas9 interference/activation.

**Syn3.0.** 531 kb, 473 genes; a substantial fraction has no known function. “Minimal” does not mean “fully understood.”

**Syn61.** Whole-genome recoding to 61 codons; provides a chassis for non-canonical amino acids and genetic isolation.

**Caveats.** Over-minimization reduces robustness and adaptability. “Essential” changes with medium, host background, and compensatory pathways. Minimal genomes are platforms for understanding, not automatically superior production hosts.
