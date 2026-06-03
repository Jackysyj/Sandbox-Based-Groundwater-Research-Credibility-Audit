"""P3 multi-axis experimental-realism audit (EXPLORATORY, not pre-registered).

Question: when a sandbox paper claims field / real-site relevance, how far does its
experimental SETUP sit from field reality on the dimensions that are independently
measurable from the corpus? We audit FOUR orthogonal axes, each reported on its own
disclosed denominator. We deliberately do NOT collapse them into a single composite
"realism score" and rank papers by it (the composite-rigor-score paradigm was the
exact thing an ES&T editor rejected on a sister project: a composite index correlated
to R^2 does not establish anything causal). Here the axes are DESCRIPTIVE field-setup
choices, never a quality grade, and we never regress them on removal.

The four axes (each on the 45-paper pool_status pool, HIGH/CONTINGENT, 100% human-coded):
  1. CONCENTRATION  - initial conc above a realistic dissolved-plume upper bound.
                      Source: p3_concentration_realism.json (paper x contaminant; a paper
                      is flagged if ANY benchmarked contaminant cell exceeds its plume max).
                      Benchmarkable subset only -> smaller denominator, disclosed.
  2. TIMESCALE      - main run < 30 days. Field ISCO/PRB/pump-and-treat operate 2-10+ years
                      (decades at complex sites; NRC 2013: 50-100 y for the hardest plumes).
                      A days-to-weeks sandbox cannot observe the rebound / tailing /
                      back-diffusion / reagent-longevity that GOVERN the field outcome.
                      30 d == the R4 long-term threshold already in the rigor codebook.
  3. WATER MATRIX   - synthetic water (DI / tap), i.e. real_groundwater_used == no. Real
                      groundwater carries competing ions, NOM, alkalinity and microbial
                      communities that scavenge oxidant / shift kinetics; synthetic matrices
                      remove that competition.
  4. SCALE          - bench-scale apparatus (longest internal dimension sub-field). Reported
                      as the full bench/pilot/large distribution; bench is the clear
                      departure, but we note even "large" sandboxes (<~5 m) are orders of
                      magnitude below a real plume (tens-hundreds of m).

Punchline (the claim-validation asymmetry, ties to p3_claim_validation.py):
  96.7% of the broad corpus CLAIM field relevance and these pool papers depart from field
  reality on multiple independent axes at once, yet only the 8 audited-kept papers
  (4.8% of the C2 remediation cluster) provide ANY verified lab-field evidence and 2.4%
  a quantitative paired comparison. The setup is field-flavoured; the validation is not.

Reads:
    data/gold_standard/extraction/extraction_paper_v2.csv
    data/extracted/p3_concentration_realism.json
    manuscript_stats.json   (p3_lab_field_audit verified-kept ids)
Writes:
    data/extracted/p3_realism_audit.json

Run:
    python scripts/p3_realism_audit.py
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "data" / "gold_standard" / "extraction" / "extraction_paper_v2.csv"
CONC = ROOT / "data" / "extracted" / "p3_concentration_realism.json"
STATS = ROOT / "manuscript_stats.json"
OUT = ROOT / "data" / "extracted" / "p3_realism_audit.json"

TIMESCALE_THRESHOLD_DAYS = 30.0  # R4 long-term threshold


def norm(v) -> str:
    return str(v if v is not None else "").strip().strip('"')


def low(v) -> str:
    return norm(v).lower()


def tonum(v):
    s = low(v)
    if s in ("", "na", "null", "nan"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def main() -> None:
    with PAPER.open() as f:
        papers = {norm(r["paper_id"]): r for r in csv.DictReader(f)}
    pool = {pid: r for pid, r in papers.items()
            if low(r.get("pool_status")) in ("high", "contingent")}

    # paper-level concentration flag: any benchmarked cell exceeds realistic plume
    conc = json.loads(CONC.read_text())
    conc_flagged = set()
    conc_benchmarked = set()
    for cell in conc.get("cells", []):
        if cell.get("benchmarked"):
            conc_benchmarked.add(cell["paper_id"])
            if cell.get("exceeds_realistic_plume"):
                conc_flagged.add(cell["paper_id"])

    # verified lab-field validation (human-audited)
    stats = json.loads(STATS.read_text())
    p3 = stats["p3_lab_field_audit"]
    kept = set(p3["kept_paper_ids"])
    quant_kept = set(p3["kept_quantitative_paired_paper_ids"])

    N = len(pool)
    rows = []
    for pid, r in pool.items():
        dur = tonum(r.get("study_duration_days"))
        rg = low(r.get("real_groundwater_used"))
        scale = low(r.get("scale_class"))
        claimed = low(r.get("field_relevance_claimed")) == "yes"

        rec = {
            "paper_id": pid,
            "primary_cluster": norm(r.get("primary_cluster")),
            "experiment_role": low(r.get("experiment_role")),
            "field_relevance_claimed": claimed,
            # axis 1: concentration
            "conc_benchmarked": pid in conc_benchmarked,
            "conc_exceeds_plume": pid in conc_flagged,
            # axis 2: timescale
            "duration_days": dur,
            "timescale_short": (dur is not None and dur < TIMESCALE_THRESHOLD_DAYS),
            "timescale_codable": dur is not None,
            # axis 3: water matrix
            "real_groundwater_used": rg,
            "synthetic_water": (rg == "no"),
            "water_codable": rg in ("yes", "no"),
            # axis 4: scale
            "scale_class": scale,
            "bench_scale": (scale == "bench"),
            "scale_codable": scale in ("bench", "pilot", "large"),
            # validation
            "verified_labfield": pid in kept,
            "verified_quant_paired": pid in quant_kept,
        }
        rows.append(rec)

    # ---- per-axis prevalence, each on its own disclosed denominator
    def prevalence(flag_key, codable_key):
        cod = [r for r in rows if r[codable_key]]
        n = len(cod)
        k = sum(1 for r in cod if r[flag_key])
        return {"n_codable": n, "n_departing": k,
                "pct_departing": round(100 * k / n, 1) if n else None}

    axes = {
        "concentration_above_plume": prevalence("conc_exceeds_plume", "conc_benchmarked"),
        "timescale_under_30d": prevalence("timescale_short", "timescale_codable"),
        "synthetic_water_matrix": prevalence("synthetic_water", "water_codable"),
        "bench_scale": prevalence("bench_scale", "scale_codable"),
    }
    scale_dist = Counter(r["scale_class"] for r in rows if r["scale_codable"])
    water_dist = Counter(r["real_groundwater_used"] for r in rows if r["water_codable"])

    # ---- DESCRIPTIVE multi-axis co-occurrence on the 3 near-complete axes
    # (timescale, water, scale). NOT a quality score, never regressed on removal.
    three = [r for r in rows if r["timescale_codable"] and r["water_codable"] and r["scale_codable"]]
    for r in three:
        r["_n_departed_3axis"] = int(r["timescale_short"]) + int(r["synthetic_water"]) + int(r["bench_scale"])
    cooc3 = Counter(r["_n_departed_3axis"] for r in three)

    # 4-axis co-occurrence on the (smaller) benchmarkable + fully-codable subset
    four = [r for r in three if r["conc_benchmarked"]]
    for r in four:
        r["_n_departed_4axis"] = r["_n_departed_3axis"] + int(r["conc_exceeds_plume"])
    cooc4 = Counter(r["_n_departed_4axis"] for r in four)

    # ---- the asymmetry: among papers CLAIMING field relevance, multi-axis departure
    # vs verified validation. Restrict to the 3-axis-complete set for a constant denom.
    claim3 = [r for r in three if r["field_relevance_claimed"]]
    nc = len(claim3)
    asymmetry = {
        "denominator_note": "pool papers claiming field relevance AND codable on all 3 "
                            "near-complete axes (timescale, water, scale)",
        "n_claiming_and_codable": nc,
        "n_departing_ge1_axis": sum(1 for r in claim3 if r["_n_departed_3axis"] >= 1),
        "n_departing_ge2_axes": sum(1 for r in claim3 if r["_n_departed_3axis"] >= 2),
        "n_departing_all3_axes": sum(1 for r in claim3 if r["_n_departed_3axis"] == 3),
        "pct_departing_ge2_axes": round(100 * sum(1 for r in claim3 if r["_n_departed_3axis"] >= 2) / nc, 1) if nc else None,
        "n_with_verified_labfield": sum(1 for r in claim3 if r["verified_labfield"]),
        "n_with_verified_quant_paired": sum(1 for r in claim3 if r["verified_quant_paired"]),
        "pct_with_verified_labfield": round(100 * sum(1 for r in claim3 if r["verified_labfield"]) / nc, 1) if nc else None,
    }

    report = {
        "metric": "P3 multi-axis experimental-realism audit (EXPLORATORY, not pre-registered)",
        "_design_note": "Four ORTHOGONAL field-setup axes, each on its own disclosed denominator. "
                        "NOT a composite quality score; never regressed on removal. Co-occurrence "
                        "counts are descriptive ('how many lab-convenience choices stack up'), not a "
                        "rigor grade. Avoids the composite-rigor-score paradigm rejected by ES&T.",
        "_timescale_benchmark": "Field ISCO reaction weeks-months; full ISCO/ISCR/PRB/pump-and-treat "
                                "2-10+ years, decades at complex sites (NRC 2013: 50-100 y hardest plumes). "
                                "Sources: FRTR ERD/ISCR matrices; Guo & Brusseau 2017; NRC 2013.",
        "n_pool_papers": N,
        "per_axis_prevalence": axes,
        "scale_distribution": dict(scale_dist),
        "water_matrix_distribution": dict(water_dist),
        "multi_axis_cooccurrence_3axis": {
            "_axes": ["timescale_under_30d", "synthetic_water_matrix", "bench_scale"],
            "n_codable_all3": len(three),
            "distribution_n_axes_departed": {str(k): cooc3.get(k, 0) for k in range(4)},
        },
        "multi_axis_cooccurrence_4axis": {
            "_axes": ["concentration_above_plume", "timescale_under_30d", "synthetic_water_matrix", "bench_scale"],
            "_note": "benchmarkable + fully-codable subset only (smaller denom)",
            "n_codable_all4": len(four),
            "distribution_n_axes_departed": {str(k): cooc4.get(k, 0) for k in range(5)},
        },
        "claim_validation_asymmetry": asymmetry,
        "paper_level_flags": sorted(rows, key=lambda r: r["paper_id"]),
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- console
    print(f"P3 multi-axis realism audit, pool N={N}\n")
    print("PER-AXIS PREVALENCE (each on its own disclosed denominator):")
    for name, a in axes.items():
        print(f"  {name:26} {a['n_departing']:2}/{a['n_codable']:2}  = {a['pct_departing']}%")
    print(f"\n  scale distribution : {dict(scale_dist)}")
    print(f"  real_gw_used dist  : {dict(water_dist)}")
    print(f"\n3-AXIS co-occurrence (timescale, water, scale), n_codable={len(three)}:")
    for k in range(4):
        print(f"  departed on {k} axes : {cooc3.get(k,0)}")
    print(f"\n4-AXIS co-occurrence (+concentration), n_codable={len(four)}:")
    for k in range(5):
        print(f"  departed on {k} axes : {cooc4.get(k,0)}")
    print(f"\nCLAIM-VALIDATION ASYMMETRY (claiming field relevance, 3-axis-codable, n={nc}):")
    print(f"  depart >=2 axes      : {asymmetry['n_departing_ge2_axes']} ({asymmetry['pct_departing_ge2_axes']}%)")
    print(f"  verified lab-field   : {asymmetry['n_with_verified_labfield']} ({asymmetry['pct_with_verified_labfield']}%)")
    print(f"  verified quant-paired: {asymmetry['n_with_verified_quant_paired']}")
    print(f"\nWrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
