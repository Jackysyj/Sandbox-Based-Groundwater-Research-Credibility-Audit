"""P3 claim-validation asymmetry on the full 123-paper broad layer.

Two ORTHOGONAL axes (the whole point of P3):
  CLAIM axis     = how strongly a paper claims field/real-site decision relevance.
                   Graded here by a transparent rule-based first pass (lexical signals
                   on the Discussion/Conclusion evidence sentence from the P3 audit).
                   This is INTERPRETIVE (coder IRR kappa ~0.60 territory), so the
                   rule-based grade is a FIRST PASS to be cross-checked by an LLM
                   second rater + human spot-check before any number is reported as a
                   finding. It is NOT presented as validated truth on its own.
  VALIDATION axis= what lab-field evidence the paper actually provides. Uses the
                   HUMAN-VERIFIED audit outcome (cat_c_internal_audit + the manual
                   keep/reject/demote overrides recorded in manuscript_stats.json),
                   NOT the raw LLM tier. 8 kept (6 quantitative-paired + 2 qualitative).

The defensible asymmetry = among papers making a STRONG field-decision claim, what
fraction provide any verified lab-field evidence. Reporting it on the full 123 or on
"any claim" (96.7% say yes) would invite the "you criticise a benchtop apparatus for
not being a field study" rebuttal. Grading claim strength and excluding disclaimers /
pure future-work defers that attack.

Merges 3 sources into the 123-paper broad layer:
  - 45 pool papers   -> human extraction_paper_v2.csv (manually coded)
  - 12 Block B GS    -> same human sheet
  - 66 Block A       -> block_a_spotcheck.csv (human-verified census) when present,
                        else LLM voted scoping_llm_v1.json
Field-relevance ladder + claim sentences come from those sources + the P3 audit.

Reads:
    data/extracted/scoping_llm_v1.json
    data/gold_standard/extraction/extraction_paper_v2.csv
    data/gold_standard/scoping_spotcheck/block_a_spotcheck.csv
    data/extracted/cat_c_internal_audit.json
    manuscript_stats.json   (human-verified audit overrides)
Writes:
    data/extracted/p3_claim_validation.json

Run:
    python scripts/p3_claim_validation.py
"""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LLM = ROOT / "data" / "extracted" / "scoping_llm_v1.json"
HUMAN = ROOT / "data" / "gold_standard" / "extraction" / "extraction_paper_v2.csv"
CENSUS = ROOT / "data" / "gold_standard" / "scoping_spotcheck" / "block_a_spotcheck.csv"
AUDIT = ROOT / "data" / "extracted" / "cat_c_internal_audit.json"
STATS = ROOT / "manuscript_stats.json"
OUT = ROOT / "data" / "extracted" / "p3_claim_validation.json"


def norm(v) -> str:
    return str(v if v is not None else "").strip().strip('"')


def low(v) -> str:
    return norm(v).lower()


# ------------------------------------------------------------------ claim grader
# Rule-based, transparent, priority-ordered. L0 disclaimer dominates; then strong
# decision; then pure future-work; else generic. This is a FIRST PASS only.
DISCLAIMER = [
    r"not designed", r"not\s+(?:easily\s+)?scalable", r"primarily conceptual",
    r"limitations? (?:exist|for) .*?transferab", r"not practical in real",
    r"cannot be (?:directly )?(?:extrapolat|transfer|scal)", r"missing dimension",
    r"direct transferability", r"qualitative(?:ly)? only", r"not represent real",
]
# explicit real-site DECISION support (design / siting / dosing / operation / feasibility)
DECISION = [
    r"guide .*?(?:design|establish|remediation|application)", r"(?:scientific|robust).{0,20}support for the design",
    r"determine the (?:numbers?|locations?)", r"design of .*?(?:field|full)[- ]scale",
    r"field[- ]scale .*?(?:design|application|remediation|feasibility)",
    r"at (?:real|actual) sites?", r"in (?:real|actual) sites?",
    r"engineering feasibility", r"practical (?:field )?application", r"maximize economic",
    r"applied to simulate .*?field scale", r"applicability of .*?(?:in situ|PRB|remediation) system",
    r"can ful, ?ll the application requirements", r"low[- ]cost.*?in situ remediation",
    r"practical solution to enhance", r"reactive medium for field[- ]scale",
]
FUTUREWORK = [
    r"future (?:work|study|studies|research)", r"field[- ]scale study is required",
    r"further (?:investigation|study|research|assess).{0,30}(?:required|necessary|needed|warrant)",
    r"field trials? .*?(?:necessary|required|needed)", r"next step", r"prototype[- ]scale testing",
    r"more investigations?", r"should (?:be|also) (?:used|integrate|investigat)",
    r"remains? to be", r"warrant(?:ed|s)?",
]


def grade_claim(sentence: str) -> tuple[str, str]:
    """Return (level, matched_signal). Levels: L0_disclaimer, L3_decision,
    L1_futurework, L2_generic. None-tier papers (no sentence) -> L_none upstream."""
    s = low(sentence)
    if not s:
        return ("L_none", "")
    for pat in DISCLAIMER:
        if re.search(pat, s):
            return ("L0_disclaimer", pat)
    for pat in DECISION:
        if re.search(pat, s):
            return ("L3_decision", pat)
    for pat in FUTUREWORK:
        if re.search(pat, s):
            return ("L1_futurework", pat)
    return ("L2_generic", "")


# ----------------------------------------------------------- human L3 override
# The rule-based grader is a FIRST PASS. A human spot-check of all 15 rule-tagged
# L3_decision papers (2026-06-01) found 3 false positives where the DECISION regex
# fired on a sentence that is actually a caveat / future-work hedge (the lexical
# trigger "field-scale application" sits inside a limitation or "further work
# required" clause). The DECISION patterns are checked before FUTUREWORK in
# grade_claim(), so these were mis-promoted. Demoting them locks the L3 subset at
# 12 genuine decision claims, so the 0/12 headline is human-verified, not
# rule-based-pending. Each override records the reviewed sentence's true meaning.
HUMAN_L3_OVERRIDE = {
    "022": ("L1_futurework",
            "'further investigation is required to assess applicability' = future-work hedge, not a decision claim"),
    "109": ("L2_generic",
            "'field-scale efficacy could be constrained by multiple factors' = limitation caveat, not a decision claim"),
    "123": ("L2_generic",
            "'field-scale ... increasing the likelihood of concentration rebound' = limitation caveat, not a decision claim"),
}


# ------------------------------------------------------------------ load + merge
def load_merged() -> dict[str, dict]:
    # Keep the FULL llm record: primary_cluster lives at the top level, not in `voted`.
    llm_full = {r["paper_id"]: r for r in json.loads(LLM.read_text())["results"]}
    with HUMAN.open() as f:
        human = {norm(r["paper_id"]): r for r in csv.DictReader(f)}
    with CENSUS.open() as f:
        census = {norm(r["paper_id"]): r for r in csv.DictReader(f)}

    ids = sorted(set(llm_full) | set(human))
    merged = {}
    for pid in ids:
        cluster = ""  # primary_cluster: from CSV for human sources, top-level for llm
        if pid in human:                       # 45 pool + 12 GS: manual
            row, src = human[pid], "human_pool_or_gs"
            cluster = norm(row.get("primary_cluster"))
        elif pid in census:                    # 66 Block A: human-verified census
            row, src = census[pid], "human_census"
            cluster = norm(row.get("primary_cluster"))
        else:                                  # fallback: LLM voted values
            cluster = norm(llm_full[pid].get("primary_cluster"))  # top-level
            row, src = (llm_full[pid].get("voted") or {}), "llm_voted"
        merged[pid] = {
            "paper_id": pid,
            "source": src,
            "primary_cluster": cluster,
            "field_relevance_claimed": low(row.get("field_relevance_claimed")),
            "field_relevance_level": low(row.get("field_relevance_level")),
            "real_groundwater_used": low(row.get("real_groundwater_used")),
            "real_soil_or_sediment_used": low(row.get("real_soil_or_sediment_used")),
            "field_parameters_used": low(row.get("field_parameters_used")),
            "paired_field_validation": low(row.get("paired_field_validation")),
        }
    return merged


def main() -> None:
    merged = load_merged()
    audit = {r["paper_id"]: r for r in json.loads(AUDIT.read_text())["results"]}
    stats = json.loads(STATS.read_text())
    p3 = stats["p3_lab_field_audit"]

    # human-verified validation: 8 kept, of which 6 quantitative-paired
    kept = set(p3["kept_paper_ids"])
    quant_kept = set(p3["kept_quantitative_paired_paper_ids"])
    qual_kept = set(p3["kept_qualitative_paper_ids"])

    # attach claim grade (from audit evidence sentence) + verified validation
    for pid, rec in merged.items():
        a = audit.get(pid, {})
        sent = a.get("evidence_sentence") or ""
        rec["claim_sentence"] = sent.strip().replace("\n", " ")
        rec["llm_audit_tier"] = a.get("tier", "none")
        lvl, sig = grade_claim(sent)
        rec["claim_grade_rule_based"] = lvl
        rec["claim_signal"] = sig
        # human spot-check override (locks the L3 subset; 3 rule-based false positives demoted)
        if pid in HUMAN_L3_OVERRIDE and lvl == "L3_decision":
            new_lvl, reason = HUMAN_L3_OVERRIDE[pid]
            rec["claim_grade"] = new_lvl
            rec["human_override"] = {"from": "L3_decision", "to": new_lvl, "reason": reason}
        else:
            rec["claim_grade"] = lvl
        rec["verified_validation"] = (
            "quantitative_paired" if pid in quant_kept else
            "qualitative" if pid in qual_kept else
            "none")
        rec["has_verified_labfield"] = pid in kept

    N = len(merged)
    recs = list(merged.values())

    # ---- distributions
    claim_dist = Counter(r["claim_grade"] for r in recs)
    val_dist = Counter(r["verified_validation"] for r in recs)
    ladder = Counter(r["field_relevance_level"] for r in recs)

    # ---- the asymmetry under several denominators
    def rate(subset):
        sub = [r for r in recs if subset(r)]
        n = len(sub)
        any_val = sum(1 for r in sub if r["has_verified_labfield"])
        quant = sum(1 for r in sub if r["verified_validation"] == "quantitative_paired")
        return {"n_denominator": n,
                "n_any_verified_labfield": any_val,
                "pct_any_verified_labfield": round(100 * any_val / n, 1) if n else None,
                "n_quantitative_paired": quant,
                "pct_quantitative_paired": round(100 * quant / n, 1) if n else None}

    framings = {
        "A_full_corpus_123": rate(lambda r: True),
        "B_any_claim_(field_relevance_claimed=yes)": rate(lambda r: r["field_relevance_claimed"] == "yes"),
        "C_strong_decision_claim_L3": rate(lambda r: r["claim_grade"] == "L3_decision"),
        "D_decision_or_generic_L3_L2": rate(lambda r: r["claim_grade"] in ("L3_decision", "L2_generic")),
        "E_C2_remediation_cluster": rate(lambda r: r["primary_cluster"].lower() == "c2_remediation"),
        "F_C2_cluster_with_decision_claim": rate(
            lambda r: r["primary_cluster"].lower() == "c2_remediation" and r["claim_grade"] == "L3_decision"),
    }

    # claim x validation cross-tab
    cross = defaultdict(Counter)
    for r in recs:
        cross[r["claim_grade"]][r["verified_validation"]] += 1

    n_field_claimed = sum(1 for r in recs if r["field_relevance_claimed"] == "yes")
    overrides = {pid: rec["human_override"]
                 for pid, rec in merged.items() if "human_override" in rec}

    report = {
        "metric": "P3 claim-validation asymmetry, 123-paper broad layer",
        "n_papers": N,
        "axes_note": "CLAIM grade = rule-based first pass + human spot-check of all rule-tagged L3 "
                     "(2026-06-01; 3 false positives demoted, L3 subset now human-locked). "
                     "VALIDATION = human-verified audit (8 kept, 6 quant-paired).",
        "field_relevance_claimed_yes_n": n_field_claimed,
        "field_relevance_claimed_yes_pct": round(100 * n_field_claimed / N, 1),
        "_field_relevance_note": "binary field_relevance_claimed (near-universal boilerplate); "
                                 "NOT the asymmetry denominator (claim-grade L3 is). Reported for the "
                                 "'97.6% claim relevance' framing line only.",
        "claim_grade_distribution": dict(claim_dist),
        "l3_human_lock": {
            "n_rule_based_L3": sum(1 for r in recs if r["claim_grade_rule_based"] == "L3_decision"),
            "n_locked_L3": claim_dist.get("L3_decision", 0),
            "demoted": overrides,
            "_note": "all rule-tagged L3 hand-reviewed; demotions are documented false positives "
                     "(decision regex fired inside a caveat/future-work clause). 0/12 validation is "
                     "human-verified, no longer second-rater-pending.",
        },
        "verified_validation_distribution": dict(val_dist),
        "field_relevance_ladder": dict(ladder),
        "asymmetry_by_framing": framings,
        "claim_x_validation_crosstab": {k: dict(v) for k, v in cross.items()},
        "verified_kept_ids": sorted(kept),
        "verified_quant_paired_ids": sorted(quant_kept),
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- console
    print(f"P3 claim-validation asymmetry, N={N}")
    print("\nCLAIM grade (rule-based first pass):")
    for k in ["L0_disclaimer", "L1_futurework", "L2_generic", "L3_decision", "L_none"]:
        print(f"  {k:16} {claim_dist.get(k,0)}")
    print("\nVERIFIED validation (human-audited):")
    for k in ["none", "qualitative", "quantitative_paired"]:
        print(f"  {k:20} {val_dist.get(k,0)}")
    print("\nASYMMETRY by framing (denominator -> % with ANY verified lab-field / % quant-paired):")
    for name, f in framings.items():
        print(f"  {name:42} n={f['n_denominator']:3}  "
              f"any={f['pct_any_verified_labfield']}%  quant={f['pct_quantitative_paired']}%")
    print("\nclaim x validation crosstab:")
    for cg in ["L0_disclaimer", "L1_futurework", "L2_generic", "L3_decision", "L_none"]:
        row = cross.get(cg, {})
        print(f"  {cg:16} none={row.get('none',0):3} qual={row.get('qualitative',0):2} "
              f"quant={row.get('quantitative_paired',0):2}")
    print(f"\nWrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
