# 1. Molecular Biology and Gene Expression

**Scope.** The physical basis of inheritance, the gene concept, information flow, and the design of prokaryotic and eukaryotic expression systems.

## 1.1 DNA as the genetic material

Three classical experiments established the conclusion:

- **Pneumococcal transformation (Griffith, 1928).** Heat-killed virulent bacteria converted an avirulent strain into a virulent one, demonstrating a transferable “transforming principle.”
- **Nature of the principle (Avery, 1944).** DNase abolished transformation; protease did not. The principle was DNA.
- **Phage infection (Hershey–Chase, 1952).** ³²P-labeled DNA entered the bacterial cell; ³⁵S-labeled protein remained outside.

Tobacco mosaic virus reconstitution showed that RNA can also carry genetic information. The general statement is therefore “nucleic acid is the genetic material,” not “DNA is the only genetic material.”

## 1.2 DNA replication

- **Semiconservative:** each daughter duplex retains one parental strand (Meselson–Stahl, 1958).
- **Semi-discontinuous:** the leading strand is synthesized continuously; the lagging strand is synthesized as Okazaki fragments.
- **Bidirectional:** replication forks move outward from an origin.
- **RNA primer required:** DNA polymerases cannot initiate de novo; RNA polymerase can.
- **Fidelity:** base pairing, 3′→5′ exonuclease proofreading, and mismatch repair.
- **End replication problem:** linear chromosomes shorten at each cycle unless telomerase extends the 3′ overhang. Telomerase is a reverse transcriptase carrying its own RNA template.

DNA methylation patterns are restored after replication by maintenance methyltransferases. This is the basis of “sequence unchanged, state inherited” epigenetic memory.

## 1.3 The gene concept

- **One gene–one enzyme (Beadle–Tatum).** Mutants of *Neurospora* defined genes through metabolic steps.
- **Cistron and complementation (Benzer, T4 rII).** A gene is a functional unit defined by cis–trans tests; it is internally recombinable, not an indivisible bead.
- **Split genes (Roberts–Sharp, 1977).** Eukaryotic genes contain introns and are processed by splicing.
- **Flanking elements:** promoter, enhancer, silencer, terminator, insulator/boundary.
- **Overlapping genes and RNA genes.** A gene need not encode a protein; “one gene–one protein” is a special case.

## 1.4 Information flow

- **Transcription.** Bacterial RNA polymerase holoenzyme uses a σ factor to recognize the promoter and releases σ after initiation. Eukaryotes use RNA polymerase I, II, and III for rRNA, mRNA, and small RNAs.
- **Processing.** 5′ cap, 3′ polyadenylation, splicing.
- **Reverse transcription.** RNA → DNA by reverse transcriptase; used by telomerase, retrotransposons, and some viruses.
- **Genetic code.** Degenerate; synonymous codons and codon bias; wobble pairing at the third position.
- **Translation.** Initiation, elongation, termination; aminoacyl-tRNA synthetases enforce amino acid–tRNA correspondence; the ribosome proofreads.
- **Post-translational modification.** Signal-peptide removal, glycosylation, phosphorylation, acetylation, lipidation, proteolytic cleavage. Inteins self-splice and can be used as purification tags.
- **Prions.** Protein conformational states can template their own propagation. This complicates, but does not overturn, the central dogma: information flow is dominated by nucleic acid → protein, with extensive regulation at every step.

## 1.5 Regulation of gene expression

Regulation is hierarchical and combinatorial: chromatin state → transcription initiation → RNA processing → export and stability → translation → post-translational modification → protein degradation.

### Prokaryotic regulation

- **Operon logic.** The *lac* operon combines negative control (LacI) with positive control (CAP–cAMP). Glucose lowers cAMP, so lactose alone does not fully induce the operon (catabolite repression).
- **Attenuation.** In the *trp* operon, tryptophan availability changes ribosome movement through the leader peptide, selecting between the 2–3 and 3–4 RNA hairpins and thus between continuation and termination.
- **Other layers.** Alternative σ factors, antisense RNA, ribosome-binding-site masking, mRNA stability, rare codons, and riboswitches.
- **Riboswitches.** An aptamer domain binds a metabolite; the expression platform changes conformation and controls transcription termination, translation initiation, or splicing. Examples include TPP, FMN, SAM, B12, lysine, glycine, purine, and the *glmS* ribozyme. Advantages: no protein factor required, fast, and cis-acting.

### Eukaryotic regulation

- **Chromatin.** Nucleosome (146 bp DNA plus a histone octamer), histone modification, chromatin remodeling, DNA methylation, insulators, and topological domains.
- **Transcription.** Cis-elements (promoter, enhancer, silencer) and trans-factors (transcription factors, coactivators/corepressors, Mediator); enhancer–promoter contacts.
- **Occupancy methods.** ChIP and CUT&Tag for protein–DNA interactions; yeast two-hybrid for protein–protein interactions.
- **Post-transcriptional control.** Alternative splicing (exon skipping, alternative 5′/3′ sites, mutually exclusive exons, intron retention), RNA editing (A→I, C→U, guide-RNA-directed insertions/deletions), mRNA stability, miRNA and RNA-binding proteins.
- **Post-translational control.** Phosphorylation, glycosylation, ubiquitination, cleavage.
- **Example.** *Drosophila* sex determination is a cascade: X:A ratio → Sxl → Tra → Dsx. Regulation is layered across transcription, splicing, and translation.

## 1.6 Prokaryotic expression systems

**Advantages:** fast growth, low cost, high yield (target protein can exceed 80% of total protein), mature genetic tools.

**Limits:** no complex eukaryotic glycosylation; inclusion bodies; endotoxin; rare codons; proteolysis.

### Vector elements

Replicon (copy number), selection marker, promoter, terminator, ribosome-binding site, multiple cloning site, fusion tag. Copy number and yield are not linearly related: very high copy number increases metabolic burden and reduces stability.

### Common promoters

| Promoter | Properties | Induction |
|---|---|---|
| *lac*, *tac*, *trc* | Mature; low basal expression | IPTG |
| λP_L/P_R | Strong | Temperature-sensitive repressor cI857 |
| T7 | Highly specific and strong; pET-style vectors | IPTG-induced T7 RNA polymerase in DE3 hosts |

### Host engineering

Protease deficiency (*lon*, *ompT*), rare-codon supplementation, disulfide-bond formation (*trxB*, *gor*), chaperone co-expression, and stress resistance.

### Expression formats

Inclusion bodies, fusion proteins, oligomers, genome-integrated cassettes, periplasmic or extracellular secretion.

Inclusion bodies are not simply waste: they protect against proteolysis and are easy to separate, but they require solubilization and refolding, and correct folding must be demonstrated functionally.

### Eight ways to improve solubility

1. Lower induction temperature and inducer concentration.
2. Co-express chaperones or foldases.
3. Fuse a soluble partner (GST, Trx, MBP, SUMO).
4. Direct the protein to the periplasm with a signal peptide.
5. Optimize codons.
6. Use a protease-deficient host.
7. Optimize medium and additives.
8. Adjust induction timing and duration.

### Other bacterial hosts

- **Bacillus subtilis:** Gram-positive, no endotoxin, strong secretion; plasmids are often unstable, so integration or engineered vectors are used.
- **Streptomyces:** suited to secondary metabolites and secreted eukaryotic proteins; strong promoters and integrating vectors are common.

## 1.7 Eukaryotic expression systems

| System | Strengths | Limits | Typical use |
|---|---|---|---|
| *Saccharomyces cerevisiae* | Safe, complete genetic tools, low cost | High-mannose glycans; limited secretion | Vaccine antigens, enzymes, membrane proteins |
| *Pichia pastoris* | Strong AOX1 promoter; high-density fermentation; high secreted yield | Methanol induction; non-human glycosylation | Industrial enzymes, antibody fragments |
| Baculovirus–insect cells | Strong promoters; near-higher-eukaryote processing; high yield | Virus stability, cost, cycle time | Membrane proteins, complexes |
| Mammalian cells | Most human-like glycosylation | Cost, time, contamination risk | Antibodies, complex glycoproteins |
| Plant/algal systems | Scalable, low cost, safety | Different glycosylation; downstream purification | Oral vaccines, industrial enzymes |

### Yeast

- Vectors: autonomous replication (ARS/2μ), integrating, centromeric, and yeast artificial chromosomes; selection by auxotrophy or dominant resistance.
- *P. pastoris*: AOX1 is methanol-inducible; Mut⁺ grows fast, MutS grows slowly but requires less methanol; integrating vectors and multicopy screening; a signal peptide determines secretion; typical culture at pH 3–8, 28–30 °C, high dissolved oxygen.
- *S. cerevisiae*: 2μ plasmid and Gal/Lac induction; high-mannose glycans are the main difference from human proteins.

### Baculovirus

Transfer vector + parental virus + insect cells; polyhedrin or p10 promoter; recombinant virus selection. Suited to large proteins and multi-subunit complexes.

### Mammalian cells

- **CHO:** industrial workhorse; stable pools/clones; DHFR or GS selection; suspension, serum-free.
- **HEK293:** fast transient production; early screening and viral vectors.
- Expression cassette: CMV or EF1α promoter, poly(A), intron, selection marker; transfection by PEI, lipid, or electroporation; stable integration.
- Yield improvements: vector design, integration site, gene amplification, anti-apoptosis engineering, medium and perfusion optimization.

### Choosing a system

Decide in this order: (1) required post-translational modification, (2) required yield and scale, (3) acceptable cost and timeline, (4) regulatory and safety constraints. A bacterial system is usually wrong for a glycosylated human receptor; a mammalian system is usually wasteful for a protease that needs no modification.
