# 3. Cell Metabolism and Metabolic Engineering

**Scope.** How cells allocate carbon and energy, how flux is controlled, and how metabolism can be redesigned for production.

## 3.1 Five classes of metabolic reaction

1. **Transport:** uptake of nutrients and excretion of products.
2. **Energy generation:** ATP and reducing equivalents.
3. **Biosynthesis:** building blocks, amino acids, nucleotides, lipids.
4. **Polymerization:** DNA, RNA, proteins, polysaccharides.
5. **Assembly:** membranes, ribosomes, cell wall, organelles.

Energy and biosynthesis compete. Fast growth favors energy-efficient pathways; product formation often requires redirecting carbon and reducing power away from biomass.

## 3.2 Nutrients and precursors

Carbon source, nitrogen source, energy source, minerals, trace elements, and vitamins. The C/N ratio shifts the balance between growth and product formation. Energy is spent on biomass, maintenance, and byproducts; stress increases maintenance demand.

Twelve precursor metabolites feed biosynthesis: glucose-6-phosphate, fructose-6-phosphate, ribose-5-phosphate, erythrose-4-phosphate, glyceraldehyde-3-phosphate, 3-phosphoglycerate, phosphoenolpyruvate, pyruvate, acetyl-CoA, α-ketoglutarate, succinyl-CoA, and oxaloacetate. These generate roughly 75–100 building blocks.

## 3.3 Central carbon metabolism

| Pathway | Net yield / stoichiometry | Main output |
|---|---|---|
| EMP (glycolysis) | 2 ATP, 2 NADH per glucose | Pyruvate, ATP |
| Pentose phosphate | 2 NADPH per glucose-6-phosphate oxidized; no direct ATP/NADH | NADPH, ribose-5-phosphate, erythrose-4-phosphate |
| Entner–Doudoroff | 1 ATP, 1 NADH, 1 NADPH per glucose | Pyruvate, glyceraldehyde-3-phosphate |

- **TCA cycle:** energy and precursors (α-ketoglutarate, oxaloacetate). Anaplerotic reactions (pyruvate carboxylase, PEP carboxylase, glyoxylate shunt) replenish oxaloacetate.
- **Fermentation:** under anaerobiosis, NADH is reoxidized by reducing endogenous metabolites (lactate, ethanol). ATP comes only from substrate-level phosphorylation, so the yield is low.
- **Flux distribution** depends on growth rate, product redox state, and NADPH demand. For products with a high NADPH requirement, pentose-phosphate flux can exceed EMP flux.

## 3.4 Enzyme kinetics and regulation

- **Michaelis–Menten:** \(v = V_{max}[S]/(K_m+[S])\). \(K_m\) is the substrate concentration at half-maximal velocity; for a simple Michaelis–Menten enzyme it is often used as an inverse index of apparent affinity, but it is not the binding dissociation constant \(K_d\). \(V_{max}/K_m\) is not a general cross-enzyme efficiency metric; use \(k_{cat}/K_m\) only when substrate, conditions, and mechanism are comparable, and state the limits.
- **Inhibition:** competitive (increases apparent \(K_m\)), noncompetitive (lowers \(V_{max}\)), uncompetitive (lowers both), irreversible (covalent inactivation).
- **Allosteric regulation:** fast, non-covalent, no amplification.
- **Covalent modification:** phosphorylation, adenylylation; amplifies signals.
- **Zymogen activation and feedback inhibition:** common control points.
- **Expression control:** induction/repression, operons, riboswitches, RBS masking, mRNA stability, translation rate, proteolysis.
- **Global control:** energy charge (ATP), redox charge (NADH/NADPH), two-component systems.

## 3.5 Metabolic control analysis

Metabolic control analysis (MCA) quantifies how much each enzyme controls flux. The central result: control is distributed across many enzymes; there is usually no single “rate-limiting enzyme.” The enzyme with the largest flux-control coefficient is the best first target, but the coefficient depends on the network state.

Practical implications:

- Overexpressing an enzyme with a small control coefficient changes flux little.
- Blocking a competing branch can increase the supply of precursor more effectively than pushing a downstream step.
- Cofactor and redox balances can become controlling even when carbon flux is adequate.

## 3.6 Metabolic engineering

**Definition.** Targeted modification of metabolic networks with recombinant DNA to improve flux, titer, yield, or cell performance.

**Design strategies:**

1. Enhance a bottleneck step.
2. Block or reduce competing branches.
3. Remove feedback inhibition.
4. Extend a pathway to a new product.
5. Introduce a whole gene cluster.
6. Build a new route.
7. Apply dynamic regulation (sensor–actuator circuits).
8. Optimize the chassis and cofactor supply.

**Methods:** ¹³C metabolic flux analysis, transcriptomics/proteomics/metabolomics, genome-scale models and flux balance analysis, CRISPRi/a, adaptive laboratory evolution, reverse metabolic engineering, and machine-learning-assisted design.

**Representative products:** 1,3-propanediol, succinate, artemisinin precursors, 1-butanol.

**Boundaries:** enzyme overexpression causes burden; cofactor imbalance stalls pathways; intermediates can be toxic; growth and production compete; laboratory titer does not guarantee industrial yield.

## 3.7 A design checklist

- What is the theoretical maximum yield from the carbon source?
- Which cofactors are required, and can the cell regenerate them?
- Which competing branches consume the precursor?
- Is the pathway thermodynamically feasible?
- Does the product inhibit growth or export?
- Can the pathway be divided into modules and debugged separately?
- Is the phenotype stable without selection?
- What is the simplest experiment that distinguishes carbon limitation from redox limitation?
