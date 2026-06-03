"""P3 concentration-realism analysis (EXPLORATORY, not pre-registered).

Question: do sandbox initial contaminant concentrations reflect realistic contaminated-site
field concentrations, or are they set far above (or below) what real plumes contain?

Two benchmarks per contaminant (data/reference/contaminant_benchmarks.json):
  - mcl_mgL: regulatory drinking-water/standard. Exceeding it is EXPECTED and CORRECT for a
    remediation study (it simulates a contaminated plume), so MCL ratio is reported only as a
    reference point, NEVER as a critique (avoids the "criticising a benchtop apparatus for not
    being a field study" rebuttal).
  - realistic_plume_max_mgL: upper bound of a realistic DISSOLVED contaminated-site plume. A
    sandbox concentration ABOVE this is the candidate field-relevance gap: the experiment runs
    at a concentration exceeding even heavily-contaminated real plumes.

CRITICAL design choice: concentration is a PAPER-LEVEL choice, so the unit of analysis is
paper x contaminant_specific (NOT the 107 outcome rows, which over-count papers that report
many conditions at one concentration). We take the MEDIAN initial concentration per
(paper, contaminant) cell.

Ties to §13: reported removal is dominated by initial concentration (RF importance 0.566).
So if the headline removal numbers are governed by an experimental knob (concentration) that
is itself sometimes set above realistic field plumes, the reported removal is doubly
disconnected from field reality. (We do NOT claim a specific inflation direction; §13 beta is
weak/negative. The point is field-relevance of the experimental setup, not removal inflation.)

Reads:
    data/gold_standard/extraction/extraction_paper_v2.csv
    data/gold_standard/extraction/extraction_outcome_v2.csv
    data/reference/contaminant_benchmarks.json
Writes:
    data/extracted/p3_concentration_realism.json

Run:
    python scripts/p3_concentration_realism.py
"""
from __future__ import annotations

import csv
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "data" / "gold_standard" / "extraction" / "extraction_paper_v2.csv"
OUTC = ROOT / "data" / "gold_standard" / "extraction" / "extraction_outcome_v2.csv"
BENCH = ROOT / "data" / "reference" / "contaminant_benchmarks.json"
OUT = ROOT / "data" / "extracted" / "p3_concentration_realism.json"


def norm(v):
    return str(v if v is not None else "").strip().strip('"')


def tonum(v):
    s = norm(v)
    if s.lower() in ("", "na", "null", "nan"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def main():
    bench = json.loads(BENCH.read_text())["benchmarks"]
    with PAPER.open() as f:
        papers = {norm(r["paper_id"]): r for r in csv.DictReader(f)}
    pool_ids = {pid for pid, r in papers.items() if norm(r["pool_status"]) in ("HIGH", "CONTINGENT")}
    with OUTC.open() as f:
        outs = [r for r in csv.DictReader(f)]

    # paper x contaminant_specific cell -> list of (conc, removal)
    cell = defaultdict(list)
    for o in outs:
        pid = norm(o["paper_id"])
        if pid not in pool_ids or norm(o["poolable_proportion"]).lower() != "yes":
            continue
        if norm(o["removal_pct"]) in ("", "NA", "na"):
            continue
        c = tonum(o["initial_concentration_mgL"])
        if c is None:
            continue
        spec = norm(o["contaminant_specific"])
        cell[(pid, spec)].append((c, tonum(o["removal_pct"])))

    rows = []
    for (pid, spec), vals in cell.items():
        concs = [v[0] for v in vals]
        rems = [v[1] for v in vals if v[1] is not None]
        b = bench.get(spec)
        conc_med = st.median(concs)
        rec = {
            "paper_id": pid, "contaminant": spec,
            "n_conditions": len(vals),
            "conc_median_mgL": round(conc_med, 4),
            "conc_range_mgL": [round(min(concs), 4), round(max(concs), 4)],
            "removal_median_pct": round(st.median(rems), 2) if rems else None,
            "benchmarked": b is not None,
        }
        if b:
            rec["class"] = b["class"]
            rec["mcl_mgL"] = b["mcl_mgL"]
            rec["realistic_plume_max_mgL"] = b["realistic_plume_max_mgL"]
            rec["context"] = b["context"]
            if b["mcl_mgL"]:
                rec["x_above_mcl"] = round(conc_med / b["mcl_mgL"], 1)
            if b["realistic_plume_max_mgL"]:
                rec["x_vs_plume_max"] = round(conc_med / b["realistic_plume_max_mgL"], 2)
                rec["exceeds_realistic_plume"] = conc_med > b["realistic_plume_max_mgL"]
        rows.append(rec)

    rows.sort(key=lambda r: (-(r.get("x_vs_plume_max") or 0)))

    benched = [r for r in rows if r["benchmarked"] and r.get("realistic_plume_max_mgL")]
    n_cells = len(benched)
    n_exceed = sum(1 for r in benched if r.get("exceeds_realistic_plume"))
    n_papers = len({r["paper_id"] for r in benched})
    exceed_papers = {r["paper_id"] for r in benched if r.get("exceeds_realistic_plume")}

    # MCL ratios (reference only)
    mcl_ratios = [r["x_above_mcl"] for r in benched if r.get("x_above_mcl")]

    result = {
        "metric": "P3 concentration-realism (EXPLORATORY, not pre-registered)",
        "_unit": "paper x contaminant_specific cell (median conc per cell), NOT outcome rows",
        "_benchmarks_source": "data/reference/contaminant_benchmarks.json (USGS/USEPA/peer-reviewed, retrieved 2026-05-31)",
        "n_benchmarked_cells": n_cells,
        "n_benchmarked_papers": n_papers,
        "exceeds_realistic_plume": {
            "n_cells": n_exceed,
            "pct_cells": round(100 * n_exceed / n_cells, 1) if n_cells else None,
            "n_papers": len(exceed_papers),
            "pct_papers": round(100 * len(exceed_papers) / n_papers, 1) if n_papers else None,
            "paper_contaminant": [f"{r['paper_id']}/{r['contaminant']} "
                                  f"({r['conc_median_mgL']} mg/L, {r['x_vs_plume_max']}x plume max)"
                                  for r in benched if r.get("exceeds_realistic_plume")],
        },
        "mcl_reference_only": {
            "_note": "exceeding MCL is EXPECTED for a remediation study; reported as reference, NOT a critique",
            "median_x_above_mcl": round(st.median(mcl_ratios), 1) if mcl_ratios else None,
            "range_x_above_mcl": [round(min(mcl_ratios), 1), round(max(mcl_ratios), 1)] if mcl_ratios else None,
        },
        "cells": rows,
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 78)
    print("P3 CONCENTRATION-REALISM (exploratory)")
    print("=" * 78)
    print(f"  unit = paper x contaminant cell; {n_cells} benchmarked cells across {n_papers} papers")
    print(f"\n  EXCEEDS realistic dissolved-plume max: {n_exceed}/{n_cells} cells "
          f"({result['exceeds_realistic_plume']['pct_cells']}%), "
          f"{len(exceed_papers)}/{n_papers} papers ({result['exceeds_realistic_plume']['pct_papers']}%)")
    for s in result["exceeds_realistic_plume"]["paper_contaminant"]:
        print(f"      ! {s}")
    print(f"\n  vs MCL (reference only, NOT a critique): median {result['mcl_reference_only']['median_x_above_mcl']}x, "
          f"range {result['mcl_reference_only']['range_x_above_mcl']}x")
    print(f"\n  all benchmarked cells (sorted by x vs plume max):")
    print(f"    {'paper/contaminant':30} {'conc med':>10} {'plume max':>10} {'x_plume':>8} {'x_MCL':>9}")
    for r in benched:
        flag = " EXCEEDS" if r.get("exceeds_realistic_plume") else ""
        print(f"    {r['paper_id']+'/'+r['contaminant'][:22]:30} {r['conc_median_mgL']:>10.4g} "
              f"{r['realistic_plume_max_mgL']:>10.4g} {r.get('x_vs_plume_max',0):>8.2f} "
              f"{r.get('x_above_mcl',0):>9.0f}{flag}")
    print(f"\nWrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
