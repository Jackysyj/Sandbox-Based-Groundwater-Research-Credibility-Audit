# Data Dictionary

Internal short codes in the dataset map to the natural-language terms used in
the manuscript and figures. The manuscript text and figures use natural
language throughout; the codes live only in the data files below.

## Files

- `corpus_123.csv` — all 123 included papers (PRISMA-screened). One row/paper.
- `pool_paper_level.csv` — hand-coded paper-level fields (scale, geometry, water
  type, duration, the five rigor dimensions, field-relevance grade, pool_status).
  57 rows: the 45-paper quantitative pool (pool_status HIGH or CONTINGENT) plus
  12 hand-coded UNLIKELY papers retained for transparency. Filter to
  HIGH + CONTINGENT to reproduce the pool.
- `pool_outcome_level.csv` — quantitative outcomes nested within the pool
  (166 poolable proportions plus non-poolable rows). One row/outcome.
- `statistics_summary.json` — the manuscript truth table; every number in the
  paper and figures is read from here.
- `analysis_results/` — claim-validation, realism, rigor/meta-regression, and
  structural-model outputs.
- `figures/` — the published figures (PNG).
- `scripts/` — analysis, plotting, and validation code.

## Code map

### Field-relevance (claim) grade  — column `field_relevance_level`
| code | manuscript term |
|---|---|
| L0 | disclaimer of field generalization |
| L1 | future-work gesture |
| L2 | generic relevance assertion |
| L3 | decision-grade claim |
| L_none | no codable field claim |

### Thematic cluster — column `primary_cluster`
| code | manuscript term |
|---|---|
| C1 | NAPL |
| C2 | remediation |
| C3 | coastal intrusion |
| C4 | inversion |
| C5 | transport |
| C6 | thermal |

### Rigor dimensions — columns `R1_..` through `R5_..` (each 0/1)
| code | manuscript term |
|---|---|
| R1 | reports uncertainty (SD, SE, or CI) |
| R2 | replicates >= 3 |
| R3 | experimental controls included |
| R4 | long-term operation >= 30 days |
| R5 | field validation or real groundwater |

### Pre-registered hypotheses (Methods / OSF)
| code | manuscript term |
|---|---|
| H2 | scale-effect hypothesis |
| H4b | rigor-removal hypothesis |
| H5 | structural-model hypothesis |

### Pool-status tier — column `pool_status`
| code | meaning |
|---|---|
| HIGH | extractable numeric sandbox outcome (in pool) |
| CONTINGENT | qualitative remediation outcome (in pool) |
| UNLIKELY | no usable sandbox outcome (excluded from pool) |
