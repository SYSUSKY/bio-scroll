# 4. Experimental Design and Statistics

**Scope.** How to separate treatment effects from noise, choose a design, analyze it correctly, and report the result without overstatement.

## 4.1 Biological experiments are variable by nature

Typical features: large individual variation, small samples, long cycles, destructive sampling, and imperfectly controlled conditions.

**Three principles:**

1. **Randomization.** Assign treatments to experimental units by a random mechanism, not by cage order, plate position, or convenience.
2. **Replication.** Use independent biological replicates. Technical replicates measure assay precision, not biological reproducibility.
3. **Local control (blocking).** Group units that share a known source of variation, so that variation is removed from the error term.

**Controls.** Blank, vehicle, negative, positive, and sham controls answer different questions. Without a concurrent control, a change cannot be attributed to the treatment.

## 4.2 Sources of error

- **Random error:** unavoidable; reduced by replication and good design.
- **Systematic error:** calibration drift, batch effects, observer bias; controlled by calibration, blinding, and randomization.
- **Gross error:** mislabeling, calculation mistakes, contaminated reagents; controlled by checklists and independent review.

**Sample size** is determined by the expected effect size, standard deviation, α, and power. A post hoc power calculation cannot rescue a study that was underpowered by design.

## 4.3 Common designs

| Design | Use when | Variation partitioned | Notes |
|---|---|---|---|
| Completely randomized | Units are homogeneous | Treatment + error | Error inflates when units differ |
| Randomized block | A known block effect exists (time, litter, batch) | Treatment + block + error | Keep blocks homogeneous; if a block cannot hold all treatments, use an incomplete block design |
| Latin square | Two gradients (rows and columns) | Row + column + treatment + error | Assumes no interaction; k×k |
| Balanced incomplete block | A block cannot hold all treatments | Treatment (adjusted) + block + error | Parameters rv = bk and λ; use adjusted means |
| Split-plot | One factor is hard to change, another is easy | Main plot + subplot, two error strata | Main-factor test has lower power |
| Orthogonal array | Many factors, screening main effects/interactions | Factors + error | Choose the table and confounding structure deliberately |
| Paired | Matched units or before/after | Pair + treatment | Equivalent to a two-level block |
| Factorial | Interactions are of interest | Main effects + interaction + error | Number of combinations grows exponentially |

Blocking removes known variation from the error term. Split-plot designs are common in field, fermentation, and process experiments: the hard-to-change factor is the main plot, the easy-to-change factor is the subplot, and the two error strata must not be pooled.

## 4.4 ANOVA

**Assumptions:** normality, homogeneity of variance, independence.

**Transformations when assumptions fail:**

- Counts: square root.
- Multiplicative or right-skewed data: logarithm.
- Proportions: arcsine square root.

Partition the total sum of squares and degrees of freedom into treatment, block, and error. The F ratio is treatment mean square divided by the appropriate error mean square. Fixed and random models use different error terms; choosing the wrong one is a common source of false significance.

## 4.5 Multiple comparisons

- **LSD:** least stringent; no strong family-wise control.
- **SSR (Duncan):** stepwise range test; not a fixed-alpha procedure, and its stringency depends on the number of means and the step.
- **q (studentized range):** Tukey’s HSD uses the studentized range for family-wise control in the balanced all-pairwise case.

Do not rank procedures by a single fixed order. Choose based on the contrasts you need and the error rate you intend to control; report the procedure and adjusted p values.

Only compare the contrasts that answer the question. A significant omnibus F test does not justify every pairwise comparison. Report adjusted p values, effect sizes, and confidence intervals, not only significance letters.

**Letter display:** means sharing a letter are not significantly different. The letters must correspond to the actual test, not to visual separation.

## 4.6 Missing data and covariates

- **One missing value** in a randomized block design can be estimated; subtract one degree of freedom from the total and error.
- **Several missing values:** use a mixed model or multiple imputation; complete-case deletion can bias the result when missingness is not MCAR. State the missingness assumption and report how many units were excluded.

**ANCOVA:** include a continuous covariate (for example, baseline weight) to adjust treatment means and reduce error. The key assumption is homogeneity of within-group regression slopes. If slopes differ, a common-slope ANCOVA is invalid; report the interaction or fit separate slopes.

## 4.7 Regression and correlation

- **Simple linear regression:** least squares; \(R^2\) is the proportion of variance explained; the F test evaluates the overall model.
- **Diagnostics:** residual plots for linearity, equal variance, and outliers; influence statistics for leverage points.
- **Prediction interval** is wider than the confidence interval for the mean. Extrapolation beyond the observed range is unsupported.
- **Linearizable nonlinear models:** exponential (ln y), logarithmic (log x), power (log y vs log x), hyperbola (1/y vs 1/x), logistic (logit). Back-transformation introduces bias; report it.
- **Multiple regression:** each coefficient is the effect of one predictor holding the others constant. Check collinearity (VIF). Stepwise selection is exploratory and unstable; it is not a causal method.
- **Correlation:** Pearson measures linear association and is sensitive to outliers; its usual significance test assumes approximate bivariate normality, especially at small n. If linearity or normality is doubtful, use Spearman, permutation, or bootstrap. Partial correlation removes the influence of a third variable. Correlation is not causation; \(r^2\) is shared variance, not proof of mechanism.

## 4.8 Reporting

- Table titles above; figure captions below.
- Every figure should state n, error type (SD or SEM), test, and significance threshold.
- Bar charts start at zero. Avoid dual axes that create false crossings.
- Report effect sizes and confidence intervals, not only p values.
- Statistical significance is not biological importance.
- For field or multi-site trials, report site, year, and genotype × environment interaction; a single site cannot be generalized.

## 4.9 Design review checklist

- What is the experimental unit, and is treatment assigned at that level?
- Are replicates biological or technical?
- Is any batch or position confounded with treatment?
- Is the sample size justified by a power calculation?
- Are the analysis model and the design matched?
- Were outliers defined before analysis, and handled by a prespecified rule?
- Does the figure show the variability the reader needs to judge the claim?
