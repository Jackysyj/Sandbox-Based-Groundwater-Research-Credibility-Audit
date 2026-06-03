#!/usr/bin/env python3
"""
Zenodo data-package builder for the sandbox-groundwater credibility audit.

Assembles a flat, citable archive from the project's authoritative data,
analysis outputs, scripts, and figures. Run from anywhere:

    python3 scripts/prepare_zenodo.py

Output: data/zenodo/  (overwritten on each run)

Design notes
------------
- Three data layers are exported as CSV: the 123-paper corpus (from the
  scoping JSON), the 45-paper hand-coded paper-level table, and the
  outcome-level table.
- The manuscript truth table (manuscript_stats.json) ships as
  statistics_summary.json; every number in the paper is read from it.
- Analysis result JSONs (claim-validation, realism, rigor/meta-regression,
  SEM) ship under analysis_results/.
- Only reproduction-relevant scripts are copied (plotting, analysis,
  validation), not one-off scratch/build utilities.
- A DATA_DICTIONARY.md bridges the dataset's short codes (L0-L3, C1-C6,
  R1-R5, pool_status) to the natural-language terms used in the manuscript.
- No secrets: model_availability stores env-var NAMES, never key values.
"""

import csv
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).parent.parent
ZENODO = ROOT / "data" / "zenodo"

SCOPING = ROOT / "data" / "extracted" / "scoping_full_v1.json"
PAPER_CSV = ROOT / "data" / "gold_standard" / "extraction" / "extraction_paper_v2.csv"
OUTCOME_CSV = ROOT / "data" / "gold_standard" / "extraction" / "extraction_outcome_v2.csv"
STATS = ROOT / "manuscript_stats.json"

ANALYSIS_JSONS = [
    "p3_claim_validation.json", "p3_realism_audit.json", "p3_concentration_realism.json",
    "p2_metareg_h4b.json", "p5_piecewise_sem.json", "p5_sem_result.json",
    "p5_bayesian_paths.json", "pool_status_agreement.json", "coder_irr_report.json",
    "scoping_validation_report.json", "spot_check_report.json", "model_availability.json",
]

INCLUDE_SCRIPTS = [
    "plot_config.py", "validate_manuscript.py", "prepare_zenodo.py",
    "score_scoping_f1.py",
    "p2_metareg_h4b.py", "p3_claim_validation.py", "p3_realism_audit.py",
    "p3_concentration_realism.py", "p5_piecewise_sem.py", "p5_bayesian_sem.py",
    "plot_fig1_design_space.py", "plot_fig2_claim_sankey.py", "plot_fig3_realism.py",
    "plot_fig5_rigor.py", "plot_fig6_roadmap_schematic.py",
    "plot_figS1_prisma.py", "plot_figS2_journal_tier.py", "plot_figS3_sem_path.py",
    "plot_figS4_rf_importance.py", "plot_graphical_abstract.py",
]

# draw.io vector sources for the three schematic figures (fig1 overview,
# fig6 roadmap, figS5 extraction workflow); rendered to PNG via tools/drawio/export.sh
DRAWIO_SOURCES = [
    "fig0_workflow.drawio", "fig6_roadmap_schematic.drawio",
    "figS5_extraction_workflow.drawio",
]

def export_corpus_csv(dest):
    """Flatten the 123-paper scoping JSON into a corpus CSV."""
    papers = json.loads(SCOPING.read_text())["papers"]
    rows = []
    for p in papers:
        blk = p.get("pool_status_block", {}) or {}
        sec = p.get("secondary_clusters", "")
        if isinstance(sec, list):
            sec = ";".join(str(x) for x in sec)
        rows.append({
            "paper_id": p.get("paper_id", ""),
            "doi": p.get("doi", ""),
            "source_category": p.get("source_category", ""),
            "primary_cluster": p.get("primary_cluster", ""),
            "secondary_clusters": sec or "",
            "pool_status": blk.get("pool_status", ""),
            "contaminant_class": blk.get("contaminant_class", ""),
        })
    fields = ["paper_id", "doi", "source_category", "primary_cluster",
              "secondary_clusters", "pool_status", "contaminant_class"]
    with open(dest, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"  corpus_123.csv: {len(rows)} rows")


def copy_csv(src, dest, label):
    if src.exists():
        shutil.copy2(src, dest)
        n = sum(1 for _ in open(src)) - 1
        print(f"  {dest.name}: {n} rows ({label})")
    else:
        print(f"  WARN: missing {src}")

def write_data_dictionary(dest):
    dest.write_text("""# Data Dictionary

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
""", encoding="utf-8")
    print(f"  {dest.name}")


def write_readme(dest):
    dest.write_text("""# Sandbox-Based Groundwater Research Credibility Audit — Data Package

Data, code, and figures supporting the manuscript
*Auditing Sandbox-Based Groundwater Research from Field Claims to Field Validation.*

## Contents

| Path | Description |
|---|---|
| `corpus_123.csv` | 123-paper corpus (PRISMA-screened), with cluster and pool_status |
| `pool_paper_level.csv` | 45-paper quantitative pool, hand-coded paper-level fields |
| `pool_outcome_level.csv` | outcome-level table (166 poolable outcomes + others) |
| `statistics_summary.json` | manuscript truth table (single source of every reported number) |
| `analysis_results/` | claim-validation, realism, rigor/meta-regression, SEM outputs |
| `figures/` | published figures (PNG) |
| `scripts/` | analysis, plotting, and validation code |
| `DATA_DICTIONARY.md` | field definitions and code -> natural-language map |
| `LICENSE_data.txt` | CC-BY-4.0 (data) |
| `LICENSE_code.txt` | MIT (code) |

## Reproducing the reported numbers and figures

```bash
pip install -r requirements.txt   # numpy, pandas, matplotlib, scipy, statsmodels
python3 scripts/validate_manuscript.py   # checks figures/captions against statistics_summary.json
python3 scripts/plot_fig2_claim_sankey.py   # regenerates a figure
```

## Language-model provenance

Corpus screening, claim grading, and objective-field extraction used a
three-model voting scheme (qwen3.7-max, deepseek-v4-pro, gemini-3.1-pro-preview,
queried May 2026). `analysis_results/model_availability.json` records the
provider-returned model identifiers and call metadata. The file stores
environment-variable NAMES only, never key values.

## Pre-registration

Hypotheses and analysis plan: OSF osf.io/7z6rc (embargo until 2026-10-01).

## Citation

DOI to be assigned on Zenodo upload; insert the recommended citation here after
the DOI is minted.
""", encoding="utf-8")
    print(f"  {dest.name}")


def write_licenses(zdir):
    (zdir / "LICENSE_data.txt").write_text(
        "The data files in this archive are released under the Creative Commons "
        "Attribution 4.0 International License (CC-BY-4.0).\n"
        "https://creativecommons.org/licenses/by/4.0/\n", encoding="utf-8")
    (zdir / "LICENSE_code.txt").write_text(
        "The scripts in this archive are released under the MIT License.\n\n"
        "Permission is hereby granted, free of charge, to any person obtaining a "
        "copy of this software and associated documentation files, to deal in the "
        "software without restriction, including the rights to use, copy, modify, "
        "merge, publish, and distribute it, subject to the inclusion of this notice.\n",
        encoding="utf-8")
    print("  LICENSE_data.txt, LICENSE_code.txt")


def main():
    if ZENODO.exists():
        shutil.rmtree(ZENODO)
    ZENODO.mkdir(parents=True)
    (ZENODO / "analysis_results").mkdir()
    (ZENODO / "figures").mkdir()
    (ZENODO / "scripts").mkdir()

    print("Data layers:")
    export_corpus_csv(ZENODO / "corpus_123.csv")
    copy_csv(PAPER_CSV, ZENODO / "pool_paper_level.csv", "45-paper pool, paper-level")
    copy_csv(OUTCOME_CSV, ZENODO / "pool_outcome_level.csv", "outcome-level")
    if STATS.exists():
        shutil.copy2(STATS, ZENODO / "statistics_summary.json")
        print("  statistics_summary.json (truth table)")

    print("Analysis results:")
    extracted = ROOT / "data" / "extracted"
    n_a = 0
    for name in ANALYSIS_JSONS:
        src = extracted / name
        if src.exists():
            shutil.copy2(src, ZENODO / "analysis_results" / name)
            n_a += 1
    print(f"  {n_a}/{len(ANALYSIS_JSONS)} analysis JSONs")

    print("Figures:")
    n_f = 0
    for png in sorted((ROOT / "figures").glob("*.png")):
        shutil.copy2(png, ZENODO / "figures" / png.name)
        n_f += 1
    for dw in DRAWIO_SOURCES:
        src = ROOT / "figures" / dw
        if src.exists():
            shutil.copy2(src, ZENODO / "figures" / dw)
            n_f += 1
    print(f"  {n_f} figures (incl. .drawio sources)")

    print("Scripts:")
    n_s = 0
    for name in INCLUDE_SCRIPTS:
        src = ROOT / "scripts" / name
        if src.exists():
            shutil.copy2(src, ZENODO / "scripts" / name)
            n_s += 1
    print(f"  {n_s}/{len(INCLUDE_SCRIPTS)} scripts")

    print("Docs:")
    write_data_dictionary(ZENODO / "DATA_DICTIONARY.md")
    write_readme(ZENODO / "README.md")
    write_licenses(ZENODO)
    (ZENODO / "requirements.txt").write_text(
        "numpy\npandas\nmatplotlib\nscipy\nstatsmodels\n", encoding="utf-8")
    print("  requirements.txt")

    print(f"\nDone. Zenodo package at: {ZENODO}")


if __name__ == "__main__":
    main()
