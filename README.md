# Sandbox-Based Groundwater Research Credibility Audit

This Zenodo record contains the data, analysis outputs, figure files, and reproducibility scripts supporting the manuscript *Auditing Sandbox-Based Groundwater Research from Field Claims to Field Validation*.

## Dataset Summary

The study audits 123 sandbox-based groundwater papers and a 45-paper quantitative pool to evaluate how field-relevance claims are matched by field validation, field-realism benchmarks, and methodological reporting. The archive is designed to reproduce the reported corpus counts, validation rates, field-realism audit, methodological-rigor summaries, meta-regression diagnostics, structural-model diagnostics, and manuscript figures. Raw publisher PDFs and publisher-derived full-text Markdown files are not redistributed.

## Repository Contents

| Path | Description |
|---|---|
| `corpus_123.csv` | Public corpus metadata for the 123 included papers, including DOI, source category, topic cluster, quantitative-pool inclusion label, and contaminant class. |
| `pool_paper_level.csv` | Paper-level coded fields for the quantitative-pool audit, including apparatus scale, duration, water matrix, field-relevance grade, validation tier, and rigor dimensions. |
| `pool_outcome_level.csv` | Outcome-level extraction table for sandbox remediation outcomes, including the 166 poolable outcome rows used in the quantitative diagnostics. |
| `statistics_summary.json` | Manuscript truth table and single source for the headline counts, percentages, denominators, and diagnostic statistics. |
| `analysis_results/` | JSON outputs for the claim-validation audit, realism audit, concentration-realism audit, meta-regression diagnostics, structural-model diagnostics, inter-rater reliability, and validation reports. |
| `figures/` | Main and supporting figures as PNG files, plus editable draw.io sources for schematic figures where available. |
| `scripts/` | Reproducibility scripts for the analyses, figure generation, validation checks, and Zenodo package preparation. |
| `DATA_DICTIONARY.md` | Field definitions and mappings from dataset codes to the natural-language terms used in the manuscript. |
| `requirements.txt` | Minimal Python package list for running the analysis and plotting scripts. |
| `LICENSE_data.txt` | Data license. |
| `LICENSE_code.txt` | Code license. |

## Key Files for Reuse

Most readers should start with `corpus_123.csv`, `pool_paper_level.csv`, `pool_outcome_level.csv`, and `DATA_DICTIONARY.md`. To verify manuscript numbers, use `statistics_summary.json` together with `scripts/validate_manuscript.py`. To inspect the audit decisions directly, use the files in `analysis_results/`, especially `p3_claim_validation.json`, `p3_realism_audit.json`, `p3_concentration_realism.json`, `p2_metareg_h4b.json`, and `p5_sem_result.json`.

## Reproducing Checks and Figures

Install the minimal Python dependencies:

```bash
pip install -r requirements.txt
```

Run the manuscript-number validator:

```bash
python3 scripts/validate_manuscript.py
```

Regenerate selected figures from the packaged data and analysis outputs:

```bash
python3 scripts/plot_fig1_design_space.py
python3 scripts/plot_fig2_claim_sankey.py
python3 scripts/plot_fig3_realism.py
python3 scripts/plot_fig5_rigor.py
python3 scripts/plot_figS3_sem_path.py
python3 scripts/plot_figS4_rf_importance.py
```

The schematic figures were prepared from draw.io sources. Their editable files are included where available, but reproducing the exact draw.io export may require a local draw.io installation or compatible renderer.

## Pre-registration and Provenance

The hypotheses, coding scheme, and analysis plan were pre-registered on the Open Science Framework before outcome coding: osf.io/7z6rc. The registration is under embargo until 2026-10-01; an anonymized view-only link can be provided during peer review.

Corpus screening, claim grading, and objective-field extraction used a documented three-model voting workflow. The archive includes validation summaries, inter-rater reliability reports, and model provenance outputs. Hosted model versions may change over time; therefore, the packaged results preserve the returned model identifiers and audit outputs needed to verify the published verdicts.

## Copyright and Redistribution Notes

This archive does not include raw PDFs, publisher figures, publisher tables, OCR zip files, or full-text Markdown converted from copyrighted articles. The public package includes bibliographic metadata, extracted coding fields, derived numeric outcomes, analysis outputs, and original scripts/figures created for the manuscript.

## Recommended Citation

Zenodo DOI: `[ZENODO DOI TO BE INSERTED]`

Please cite both the manuscript and this Zenodo record when reusing the data or scripts.
