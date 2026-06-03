"""Score LLM scoping extraction against human gold standard.

Block B (12 non-C2): stratified validation of LLM vs human paper sheet.
    - OBJECTIVE fields (factual / derived values): strict per-field F1, GATE >=0.80.
      (Re-anchored from 0.85 to 0.80 in OSF deviation log when C2 quantitative coding
      moved to 100% manual; the LLM scoping layer now feeds only descriptive landscape
      statistics, not the forest plot / SEM. See protocol §16, §18.)
    - INTERPRETIVE fields (author rationale + extractor graded judgment): agreement
      reported only, NOT gated. This is an a-priori semantic split (see INTERPRETIVE
      below), declared in the OSF protocol; it is NOT a post-hoc field-drop to clear
      the gate. The same report-only treatment is already applied to all of Block C.
Block C (45 C2):      human-vs-LLM agreement (Cohen's kappa / pct) on the same fields.

Reads:
    data/extracted/scoping_llm_v1.json            (LLM output, from extract_scoping_c2.py)
    data/gold_standard/extraction/extraction_paper_v2.csv  (human truth, blocks B+C)
Writes:
    data/extracted/scoping_validation_report.json

Field comparison rules (strict):
  categorical (scale_class, geometry, ... R1-R5)  -> exact match
  numeric (year, length/width/height_cm, study_duration_days) -> tolerance
  list (monitoring_methods)                        -> set-overlap F1 (Jaccard-style)
  derived (field_relevance_level)                  -> exact

F1 here = micro-averaged agreement across (paper x field) cells in a field group:
matches / total comparable cells. NA-vs-NA counts as match; NA-vs-value as miss.

Run:
    python scripts/score_scoping_f1.py
    python scripts/score_scoping_f1.py --block B   # gate only
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LLM_JSON = PROJECT_ROOT / "data" / "extracted" / "scoping_llm_v1.json"
PAPER_SHEET = PROJECT_ROOT / "data" / "gold_standard" / "extraction" / "extraction_paper_v2.csv"
# Block A census re-code worksheet (human truth for the 66-paper target-population
# validation). Human truth here is SEPARATE from PAPER_SHEET; Block A papers are also
# is_c2=="no", so they must NOT be selected by the is_c2 filter (that would fold them
# into the Block B gated number). They are scored only via --block A, reading truth here.
BLOCK_A_SHEET = PROJECT_ROOT / "data" / "gold_standard" / "scoping_spotcheck" / "block_a_spotcheck.csv"
OUT = PROJECT_ROOT / "data" / "extracted" / "scoping_validation_report.json"

GREEN = "\033[92m"; RED = "\033[91m"; YELLOW = "\033[93m"; RESET = "\033[0m"

CATEGORICAL = [
    "scale_class", "scale_class_basis", "geometry", "porous_medium", "duration_basis",
    "water_type", "field_relevance_claimed", "real_groundwater_used",
    "real_soil_or_sediment_used", "field_parameters_used", "paired_field_validation",
    "field_relevance_level", "experiment_role", "contaminant_phase", "control_type",
    "R1_reports_uncertainty", "R2_n_replicates_geq_3", "R3_controls_included",
    "R4_long_term_geq_30d", "R5_field_validation_or_real_water",
]
NUMERIC = {"year": 0, "length_cm": 0.10, "width_cm": 0.10, "height_cm": 0.10,
           "study_duration_days": 0.10}  # value = relative tolerance (0 = exact)
LIST_FIELDS = ["monitoring_methods"]

# A-PRIORI semantic split (declared in OSF protocol, NOT a post-hoc gate hack).
# INTERPRETIVE = fields requiring inference of author *rationale* or an extractor's
# *graded judgment* (e.g. why a duration was chosen, what role the experiment plays,
# a 3-level relevance grade). Two independent humans would disagree on these too, so
# they are reported as agreement statistics only and excluded from the pass/fail gate
# (mirroring how all of Block C is treated). Everything else is an OBJECTIVE value
# extractable verbatim or by a fixed derivation rule, and IS gated at >=0.80.
INTERPRETIVE = {
    "experiment_role", "duration_basis", "scale_class_basis",
    "field_relevance_level",
}

# ORDINAL interpretive fields: an off-by-one disagreement is partial agreement, so
# exact-match under-states it. Scored by linear weighted agreement = 1 - dist/(L-1),
# the proportion-agreement analogue of linearly-weighted Cohen's kappa (Cohen 1968).
# Order is weakest -> strongest; 'none' is rank 0, a REAL level (not missing truth).
ORDINAL_LEVELS = {
    "field_relevance_level": ["none", "claim_only", "real_materials",
                              "parameterized", "paired_validation"],
}

# Zero-human-variance diagnostic: in the 12-paper non-C2 set every human control_type
# is 'none' (these descriptive/transport studies ran no remediation control). With no
# human variance, percent-agreement and kappa do not measure inter-coder agreement;
# they measure how often the LLM *invents* a control. So control_type is reported as a
# standalone diagnostic (LLM control false-positive rate), NOT folded into the
# interpretive agreement mean.
DIAGNOSTIC_FIELDS = {"control_type"}


def norm(v) -> str:
    return str(v if v is not None else "").strip().lower()


def is_na(v) -> bool:
    # Used for NUMERIC internal comparisons only: there 'none' genuinely means missing.
    return norm(v) in ("", "na", "none", "null")


def is_no_truth(v) -> bool:
    """Human cell has NO ground truth -> exclude from scoring. Distinct from is_na:
    'none' is a REAL categorical level for field_relevance_level / control_type, so it
    must NOT be treated as missing here (the prior is_na bug silently dropped 14 real
    cells: 2 field_relevance_level + all 12 control_type)."""
    return norm(v) in ("", "na", "null", "nan")


def cmp_categorical(h, l) -> bool:
    return norm(h) == norm(l)


def cmp_numeric(h, l, tol) -> bool | None:
    if is_na(h) and is_na(l):
        return True
    if is_na(h) or is_na(l):
        return False
    try:
        hv, lv = float(h), float(l)
    except ValueError:
        return norm(h) == norm(l)
    if tol == 0:
        return abs(hv - lv) < 1e-9
    denom = abs(hv) if abs(hv) > 1e-9 else 1.0
    return abs(hv - lv) / denom <= tol


def to_set(v) -> set[str]:
    if isinstance(v, list):
        items = v
    else:
        items = re.split(r"[;,]", str(v or ""))
    return {norm(x) for x in items if norm(x) and norm(x) != "na"}


def cmp_list(h, l) -> float:
    hs, ls = to_set(h), to_set(l)
    if not hs and not ls:
        return 1.0
    if not hs or not ls:
        return 0.0
    inter = len(hs & ls)
    prec = inter / len(ls) if ls else 0
    rec = inter / len(hs) if hs else 0
    return 0.0 if (prec + rec) == 0 else 2 * prec * rec / (prec + rec)


def ordinal_credit(h, l, levels) -> tuple[float, bool]:
    """Linear weighted agreement for an ordinal field: 1 - dist/(L-1).
    Off-by-one earns partial credit; a value off the ladder falls back to exact-only.
    Returns (credit, exact_match)."""
    nh, nl = norm(h), norm(l)
    exact = nh == nl
    try:
        dist = abs(levels.index(nh) - levels.index(nl))
        return 1.0 - dist / (len(levels) - 1), exact
    except ValueError:
        return (1.0 if exact else 0.0), exact


def get_llm_field(rec: dict, field: str):
    """Read the voted value (3-model) from a scoping_llm_v1 result record.
    Falls back to legacy single-model 'parsed' if present."""
    if not isinstance(rec, dict):
        return None
    voted = rec.get("voted")
    if isinstance(voted, dict):
        return voted.get(field)
    parsed = rec.get("parsed")
    if isinstance(parsed, dict):
        return parsed.get(field)
    return None


def score_block(block_label, paper_human, llm_by_pid, pids):
    """Return per-field stats + overall.

    Cells where the HUMAN value is NA/blank are EXCLUDED from F1 (no ground truth
    to validate against — e.g. rigor R1-R5 are NA for non-C2 papers by the field
    contract). Such cells are counted separately as `llm_value_where_human_na`
    (informational, not penalised). This prevents the NA-vs-0 artifact from
    sinking the gate.
    """
    field_hits = defaultdict(float)       # weighted credit (ordinal) or 0/1 (exact)
    field_exact = defaultdict(float)      # always exact-match count, for transparency
    field_total = defaultdict(int)
    list_scores = defaultdict(list)
    na_no_truth = defaultdict(int)        # human truly blank -> excluded
    llm_filled_when_na = defaultdict(int)  # human blank but LLM produced a value
    diagnostic = {}                        # zero-variance fields (e.g. control_type)
    per_paper = {}
    for pid in pids:
        h = paper_human.get(pid)
        lrec = llm_by_pid.get(pid)
        has_llm = lrec and (isinstance(lrec.get("voted"), dict) or isinstance(lrec.get("parsed"), dict))
        if not h or not has_llm:
            per_paper[pid] = {"scored": False, "reason": "missing human or llm voted/parsed"}
            continue
        pp = {}
        for f in CATEGORICAL:
            hv = h.get(f)
            if is_no_truth(hv):                    # human cell genuinely blank -> skip
                na_no_truth[f] += 1
                if not is_no_truth(get_llm_field(lrec, f)):
                    llm_filled_when_na[f] += 1
                continue
            lv_ = get_llm_field(lrec, f)
            if f in DIAGNOSTIC_FIELDS:             # zero-variance: tally separately
                d = diagnostic.setdefault(f, {"n": 0, "exact": 0, "llm_values": {}})
                d["n"] += 1
                d["exact"] += 1 if cmp_categorical(hv, lv_) else 0
                d["llm_values"][norm(lv_)] = d["llm_values"].get(norm(lv_), 0) + 1
                pp[f] = {"human": norm(hv), "llm": norm(lv_)}
                continue
            if f in ORDINAL_LEVELS:                # ordinal: weighted + exact
                cred, exact = ordinal_credit(hv, lv_, ORDINAL_LEVELS[f])
                field_hits[f] += cred; field_exact[f] += 1 if exact else 0
                field_total[f] += 1; pp[f] = round(cred, 2)
                continue
            ok = cmp_categorical(hv, lv_)
            field_hits[f] += ok; field_exact[f] += 1 if ok else 0
            field_total[f] += 1; pp[f] = ok
        for f, tol in NUMERIC.items():
            hv = h.get(f)
            if is_na(hv):
                na_no_truth[f] += 1
                if not is_na(get_llm_field(lrec, f)):
                    llm_filled_when_na[f] += 1
                continue
            ok = cmp_numeric(hv, get_llm_field(lrec, f), tol)
            field_hits[f] += 1.0 if ok else 0.0
            field_exact[f] += 1.0 if ok else 0.0
            field_total[f] += 1; pp[f] = ok
        for f in LIST_FIELDS:
            hv = h.get(f)
            if is_no_truth(hv):
                na_no_truth[f] += 1
                continue
            sc = cmp_list(hv, get_llm_field(lrec, f))
            list_scores[f].append(sc); pp[f] = round(sc, 2)
        per_paper[pid] = {"scored": True, "fields": pp}

    field_f1 = {}
    for f in CATEGORICAL + list(NUMERIC):
        if field_total[f]:
            field_f1[f] = round(field_hits[f] / field_total[f], 3)
    for f in LIST_FIELDS:
        if list_scores[f]:
            field_f1[f] = round(sum(list_scores[f]) / len(list_scores[f]), 3)

    # overall micro F1 across categorical+numeric cells; lists averaged in separately
    cat_num_hits = sum(field_hits[f] for f in CATEGORICAL + list(NUMERIC))
    cat_num_total = sum(field_total[f] for f in CATEGORICAL + list(NUMERIC))
    micro = round(cat_num_hits / cat_num_total, 3) if cat_num_total else 0.0
    list_mean = round(sum(s for f in LIST_FIELDS for s in list_scores[f]) /
                      max(sum(len(list_scores[f]) for f in LIST_FIELDS), 1), 3)
    overall = round((cat_num_hits + sum(s for f in LIST_FIELDS for s in list_scores[f])) /
                    max(cat_num_total + sum(len(list_scores[f]) for f in LIST_FIELDS), 1), 3)

    # --- stratified split: OBJECTIVE (gated) vs INTERPRETIVE (report-only) ---
    # DIAGNOSTIC_FIELDS (zero human variance) are in neither; reported standalone.
    def is_obj(f):
        return f not in INTERPRETIVE and f not in DIAGNOSTIC_FIELDS
    obj_hits = sum(field_hits[f] for f in CATEGORICAL + list(NUMERIC) if is_obj(f))
    obj_total = sum(field_total[f] for f in CATEGORICAL + list(NUMERIC) if is_obj(f))
    obj_list_scores = [s for f in LIST_FIELDS if is_obj(f) for s in list_scores[f]]
    obj_hits += sum(obj_list_scores); obj_total += len(obj_list_scores)
    # interpretive: weighted (ordinal-aware) and exact, same denominator
    int_w = sum(field_hits[f] for f in CATEGORICAL + list(NUMERIC) if f in INTERPRETIVE)
    int_e = sum(field_exact[f] for f in CATEGORICAL + list(NUMERIC) if f in INTERPRETIVE)
    int_total = sum(field_total[f] for f in CATEGORICAL + list(NUMERIC) if f in INTERPRETIVE)
    objective_f1 = round(obj_hits / obj_total, 3) if obj_total else 0.0
    interpretive_weighted = round(int_w / int_total, 3) if int_total else None
    interpretive_exact = round(int_e / int_total, 3) if int_total else None

    # per-field detail for interpretive fields (weighted vs exact, n)
    interpretive_detail = {}
    for f in sorted(INTERPRETIVE):
        if field_total[f]:
            interpretive_detail[f] = {
                "n": field_total[f],
                "exact": round(field_exact[f] / field_total[f], 3),
                "weighted": round(field_hits[f] / field_total[f], 3),
                "ordinal": f in ORDINAL_LEVELS,
            }

    return {
        "block": block_label,
        "n_scored": sum(1 for v in per_paper.values() if v.get("scored")),
        "n_total": len(pids),
        "objective_gate_f1": objective_f1,
        "objective_n_cells": obj_total,
        "interpretive_weighted": interpretive_weighted,
        "interpretive_exact": interpretive_exact,
        "interpretive_n_cells": int_total,
        "interpretive_fields": sorted(INTERPRETIVE),
        "interpretive_detail": interpretive_detail,
        "diagnostic_fields": diagnostic,
        "overall_strict_f1": overall,  # legacy combined metric (informational)
        "categorical_numeric_micro_f1": micro,
        "list_mean_f1": list_mean,
        "per_field_f1": dict(sorted(field_f1.items(), key=lambda x: x[1])),
        "fields_excluded_human_na": dict(sorted(na_no_truth.items(), key=lambda x: -x[1])),
        "llm_filled_when_human_na": dict(sorted(llm_filled_when_na.items(), key=lambda x: -x[1])),
        "per_paper": per_paper,
    }


def _print_gated_block(label, r, gate, n_desc):
    """Shared printer for a gated block (B or A): objective gate + full-field + interpretive."""
    gate_pass = r["objective_gate_f1"] >= gate
    col = GREEN if gate_pass else RED
    print(f"{col}{label} ({n_desc}): OBJECTIVE gate F1 = {r['objective_gate_f1']} "
          f"(gate {gate}, {r['objective_n_cells']} cells) -> "
          f"{'PASS' if gate_pass else 'FAIL'}{RESET} [scored {r['n_scored']}/{r['n_total']}]")
    # full-field strict F1 reported beside gated (anti-cherry-pick transparency)
    print(f"  full-field strict F1 (all fields, incl. interpretive) = {r['overall_strict_f1']}  "
          f"<- report THIS beside the gated number")
    print(f"  {YELLOW}interpretive agreement (report-only, {r['interpretive_n_cells']} cells, "
          f"{r['interpretive_fields']}): weighted = {r['interpretive_weighted']}, "
          f"exact = {r['interpretive_exact']}{RESET}")
    for f, d in r["interpretive_detail"].items():
        tag = " [ordinal, linear-weighted]" if d["ordinal"] else ""
        print(f"      {f}: exact={d['exact']} weighted={d['weighted']} (n={d['n']}){tag}")
    for f, d in r["diagnostic_fields"].items():
        fp = d["n"] - d["exact"]
        print(f"  {YELLOW}diagnostic {f} (zero human variance, NOT in mean): "
              f"{d['exact']}/{d['n']} match; LLM invented a value in {fp}/{d['n']} "
              f"-> {d['llm_values']}{RESET}")
    worst = [(f, v) for f, v in r["per_field_f1"].items() if f not in INTERPRETIVE][:6]
    print(f"  weakest OBJECTIVE fields: {worst}")
    return gate_pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--block", choices=["A", "B", "C", "both"], default="both")
    ap.add_argument("--gate", type=float, default=0.80)
    ap.add_argument("--sheet", default=None,
                    help="[--block A only] override the human-truth worksheet filename "
                         "(in data/gold_standard/scoping_spotcheck/). Use "
                         "block_a_blind_recheck.csv for the unbiased second-coder F1; "
                         "default is the non-blind census block_a_spotcheck.csv.")
    args = ap.parse_args()

    if not LLM_JSON.exists():
        sys.exit(f"missing {LLM_JSON}; run extract_scoping_c2.py first")
    llm = json.loads(LLM_JSON.read_text(encoding="utf-8"))
    llm_by_pid = {r["paper_id"]: r for r in llm.get("results", [])}
    human = {r["paper_id"]: r for r in csv.DictReader(open(PAPER_SHEET, newline=""))}
    pidsB = sorted(p for p, r in human.items() if r["is_c2"] == "no")
    pidsC = sorted(p for p, r in human.items() if r["is_c2"] == "yes")

    report = {"model_id": llm.get("model_id"), "gate": args.gate, "blocks": {}}

    if args.block == "A":
        # Block A = full 66-paper census re-code (target-population validation).
        # Human truth from the census worksheet, NOT PAPER_SHEET; LLM from block==A.
        sheet = BLOCK_A_SHEET if not args.sheet else BLOCK_A_SHEET.parent / args.sheet
        is_blind = args.sheet and "blind" in args.sheet
        if not sheet.exists():
            sys.exit(f"missing {sheet}; generate it with "
                     f"sample_block_a_spotcheck.py (--census or --blind-recheck), "
                     f"then have it human-coded.")
        a_human = {r["paper_id"]: r for r in csv.DictReader(open(sheet, newline=""))}
        # only score papers the human has actually coded (non-blank objective fields)
        def coded(r):
            return any(str(r.get(f, "")).strip() not in ("", "NA") for f in
                       ("scale_class", "geometry", "year"))
        pidsA = sorted(p for p, r in a_human.items() if coded(r))
        a_llm = {p: r for p, r in llm_by_pid.items() if r.get("block") == "A"}
        if not pidsA:
            sys.exit(f"{YELLOW}Block A worksheet exists but is not yet human-coded "
                     f"(0 papers with filled objective fields). Code it first.{RESET}")
        missing_llm = [p for p in pidsA if p not in a_llm]
        if missing_llm:
            print(f"{YELLOW}note: {len(missing_llm)} coded papers have no block==A LLM "
                  f"extraction yet (extraction incomplete): {missing_llm[:8]}"
                  f"{'...' if len(missing_llm) > 8 else ''}{RESET}")
        ra = score_block("A_population_census", a_human, a_llm, pidsA)
        report["blocks"]["A"] = ra
        ra["sheet"] = str(sheet.name)
        ra["blind"] = bool(is_blind)
        label = ("Block A blind re-check (second coder, UNBIASED)" if is_blind
                 else "Block A census (NON-BLIND verification, not validation)")
        report["A_gate_pass"] = _print_gated_block(
            label, ra, args.gate, f"{len(pidsA)} coded")
        if not is_blind:
            print(f"  {YELLOW}WARNING: this sheet is the non-blind census; its F1 is a "
                  f"verification-agreement (anchored), NOT validation. Use "
                  f"--sheet block_a_blind_recheck.csv for the unbiased number.{RESET}")
        OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote {OUT.relative_to(PROJECT_ROOT)}")
        if not report["A_gate_pass"]:
            sys.exit(3)
        return

    if args.block in ("B", "both"):
        rb = score_block("B_validation", human, llm_by_pid, pidsB)
        report["blocks"]["B"] = rb
        report["B_gate_pass"] = _print_gated_block("Block B (12 non-C2)", rb, args.gate, "12 non-C2")

    if args.block in ("C", "both"):
        rc = score_block("C_agreement", human, llm_by_pid, pidsC)
        report["blocks"]["C"] = rc
        print(f"{YELLOW}Block C (45 C2 human-vs-LLM agreement): overall = {rc['overall_strict_f1']}{RESET} "
              f"[scored {rc['n_scored']}/{rc['n_total']}] (human is truth; this is a transparency stat)")

    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(PROJECT_ROOT)}")
    if args.block in ("B", "both") and not report.get("B_gate_pass"):
        print(f"{RED}OBJECTIVE F1 gate FAILED — refine the scoping prompt or escalate "
              f"voting before adopting the scoping layer.{RESET}")
        sys.exit(3)


if __name__ == "__main__":
    main()
