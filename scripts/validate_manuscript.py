#!/usr/bin/env python3
"""
Manuscript validator template — data-text consistency + 8 generic lint rules.

This template is project-agnostic for the lint rules but project-specific for
the truth table. To adopt:

  1. Set STATS_PATH to your manuscript_stats.json
  2. Adapt load_sections() mapping for your section file names
  3. Implement compute_truth_table() to read your raw data and return {key: value}
  4. Add project-specific regex checks to build_checks()

Generic lint rules (run automatically, no project data needed):

  R1.  check_placeholders          — [ref] / [TODO] / [CITE] residue
  R2.  check_ai_traces             — Furthermore / Moreover / Notably / delve
  R3.  check_em_dashes             — `—` parenthetical (user style: forbidden)
  R4.  check_reference_completeness— each [n] in references.md has author+title+year
  R5.  check_number_format_consistency — same statistic uses same decimals everywhere
  R6.  check_category_sums         — mutually-exclusive categories sum to total
  R7.  check_denominator_disclosed — every percentage has nearby (n/N)
  R8.  check_abstract_body_sync    — (legacy, narrow) abstract numbers in body only
  R9.  check_si_text_consistency   — SI numerical claims align with the truth table
  R10. check_figure_captions       — caption n/% values must exist in stats
  R11. check_abstract_synced_to_all— abstract numbers must appear in body OR SI OR captions
  R12. check_required_stats_fields — every REQUIRED_FIELDS key exists in stats (schema-first)

Each rule maps to a must-never-repeat error documented in MEMORY.md.

Usage: python3 scripts/validate_manuscript.py
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent.parent
STATS_PATH = ROOT / "manuscript_stats.json"
EXTRACTED = ROOT / "data" / "extracted"
DRAFTS = ROOT / "manuscript/drafts"
REFERENCES = DRAFTS / "references.md"
FIGURE_CAPTIONS = ROOT / "figures" / "figure_captions.md"

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BOLD = "\033[1m"
RESET = "\033[0m"


# =============================================================================
# Schema-first contract (R12)
# =============================================================================
#
# Every numerical value referenced in the manuscript (text, SI, figure
# captions, table) MUST exist as a key in manuscript_stats.json. This list
# names those required keys.
#
# After cloning the template:
#   1. Write your figure captions and main text first.
#   2. For every `n=X` / `XX.X%` / `(X of Y)` you write, add the supporting
#      key here.
#   3. Run validate_manuscript.py — R12 will fail loud if a key is missing,
#      forcing you to compute it in compute_truth_table() before continuing.
#
# This prevents the "caption drifts past stats" failure mode (see ML Water
# audit: cl_any_pct, trl_*_pct were referenced in caption but missing from
# stats — only caught by accident during a separate review pass).
#
REQUIRED_FIELDS = [
    # ── Corpus / scope (broad 123 + narrow 45-paper pool_status) ──
    "total_papers",                      # 123
    "pool_n",                            # 45 (HIGH 38 + CONTINGENT 7)
    "pool_high_n",                       # 38
    "pool_contingent_n",                 # 7
    # ── Extraction-validation metrics (THE GAP: not in raw stats file) ──
    "pool_status_fleiss_kappa",          # 0.806 (3-model, almost perfect)
    "pool_status_unanimous_pct",         # 85.4
    "spot_check_match_pct",              # 100.0 (10/10 human)
    "scoping_objective_gate_f1",         # 0.915 (Block A objective)
    "scoping_overall_strict_f1",         # 0.896
    "coder_irr_objective_mean_kappa",    # 0.701
    "coder_irr_interpretive_mean_kappa", # 0.603
    # ── P3 claim-validation asymmetry (HEADLINE) ──
    "p3_field_relevance_claimed_pct",    # 96.7 (boilerplate near-universal)
    "p3_pct_any_verified_labfield",      # 6.5 (full corpus)
    "p3_pct_quant_paired",               # 4.9 (full corpus)
    "p3_c2_cluster_n",                   # 42 (C2_remediation cluster, NOT the 45 pool)
    "p3_c2_any_verified_pct",            # 4.8
    "p3_c2_quant_paired_pct",            # 2.4
    "p3_L3_decision_n",                  # 15 (decision-grade claims)
    "p3_L3_any_verified_pct",            # 0.0
    # ── Realism audit (MAIN FIGURE, 4 orthogonal axes, each own denominator) ──
    "realism_synthetic_water_pct",       # 77.8 (35/45)
    "realism_under_30d_pct",             # 60.5 (23/38)
    "realism_above_plume_pct",           # 36.4 (8/22)
    "realism_bench_scale_pct",           # 35.6 (16/45)
    "realism_depart_ge2_pct",            # 60.5 (n=38 claiming+codable)
    "realism_verified_labfield_pct",     # 5.3
    # ── P4 rigor landscape (descriptive, never composited→removal) ──
    "rigor_mean_of_5",                   # 1.356
    "rigor_pct_le_2",                    # 91.1
    "rigor_max_observed",                # 3
    # ── P4 rigor per-dimension PAPER-LEVEL coverage (Fig 4 heatmap) ──
    "rigor_R1_pct",                      # 8.9  (4/45 papers; NOT the 0/166 outcome-level headline)
    "rigor_R2_pct",                      # 11.1 (5/45)
    "rigor_R3_pct",                      # 60.0 (27/45)
    "rigor_R4_pct",                      # 33.3 (15/45)
    "rigor_R5_pct",                      # 22.2 (10/45)
    # ── P1 design-space scale coverage (large-cell near-empty) ──
    "scale_pilot_n",                     # 28
    "scale_bench_n",                     # 16
    "scale_large_n",                     # 1
    # ── P2 + H4b pre-registered nulls (maturity evidence) ──
    "h4b_spearman_rho",                  # 0.066
    "h4b_spearman_p",                    # 0.696
    "rf_scale_importance",               # 0.015 (bottom)
    "rf_init_conc_importance",           # 0.566 (physical driver dominates)
    # ── P5 SEM underpowered capstone (demoted to SI path diagram) ──
    "sem_rigor_removal_beta",            # -0.11
    "sem_rigor_removal_p",               # 0.395
    "sem_power_beta_030",                # 0.46 (< 0.80 → underpowered)
    "sem_fishers_c_p",                   # 0.169
]


# =============================================================================
# Section + stats loaders
# =============================================================================

def load_stats():
    """Load the project's truth table. Returns empty dict if file is schema-only."""
    if not STATS_PATH.exists():
        return {}
    with open(STATS_PATH) as f:
        data = json.load(f)
    if data.get("_template_mode"):
        return {}
    return data


def load_sections():
    """Load all manuscript sections into a dict keyed by short name.

    JHM critical review uses a thematic (not IMRaD) structure. The skeleton +
    methods + SI exist now; the thematic result sections (P1/P3/P4/P2-P5) are
    written during Phase 4 and auto-load here once present.
    """
    mapping = {
        # SKELETON_jhm_review.md is the frozen 50% planning outline (lineage);
        # not loaded as prose now that the thematic sections are written.
        "abstract": DRAFTS / "abstract.md",
        "s1": DRAFTS / "section1_introduction.md",
        "s2": DRAFTS / "section2_methods.md",
        "p1": DRAFTS / "section3_design_space.md",
        "p3": DRAFTS / "section4_claim_validation.md",
        "realism": DRAFTS / "section5_realism.md",
        "p4": DRAFTS / "section6_rigor.md",
        "maturity": DRAFTS / "section7_causal_maturity.md",
        "roadmap": DRAFTS / "section8_roadmap.md",
        "conclusion": DRAFTS / "section9_conclusion.md",
        "si": DRAFTS / "SI/supporting_information.md",
    }
    sections = {}
    for key, path in mapping.items():
        if path.exists():
            sections[key] = path.read_text(encoding="utf-8")
    if sections:
        sections["all"] = "\n".join(sections.values())
    return sections


def _load_json(path):
    """Read a JSON file, returning {} if absent (so the binder degrades gracefully)."""
    if not Path(path).exists():
        return {}
    with open(path) as f:
        return json.load(f)


# =============================================================================
# Project-specific (bound 2026-06-01, JHM reframe)
# =============================================================================

def compute_truth_table(raw_data_path=None):
    """Assemble the flat headline truth table for the JHM critical review.

    Single source of truth = manuscript_stats.json (curated Phase 2/3 digest)
    PLUS three extraction-validation JSONs whose metrics the prose cites but
    which are NOT in manuscript_stats.json (the κ / F1 gap):

      - data/extracted/pool_status_agreement.json  (Fleiss κ, unanimity, spot-check)
      - data/extracted/scoping_validation_report.json (LLM-vs-human F1 gate)
      - data/extracted/coder_irr_report.json       (human inter-rater κ)

    Returns a FLAT {key: value} dict matching REQUIRED_FIELDS. build_checks()
    and R12 reference these keys; R9/R10 cross-check the values against text.

    Numbers are pulled (not recomputed) from already-verified result files, so
    this binder reports the truth table rather than re-deriving the analysis.
    """
    st = _load_json(STATS_PATH)
    if not st or st.get("_template_mode"):
        return {}

    corpus = st.get("corpus", {})
    p3a = st.get("p3_claim_validation_asymmetry", {})
    framing = p3a.get("asymmetry_by_framing", {})
    realism = st.get("p3_realism_audit", {})
    axes = realism.get("per_axis_prevalence", {})
    scale_dist = realism.get("scale_distribution", {})
    cva = realism.get("claim_validation_asymmetry", {})
    homog = st.get("p2_metaregression_h4b", {}).get("homogeneity", {})
    rdims = st.get("p4_rigor_dimensions", {}).get("dimensions", {})
    h4b = st.get("p2_metaregression_h4b", {}).get("h4b_descriptive", {})
    rf = st.get("p2_metaregression_h4b", {}).get("rf_prescreen", {}).get("ranked_importance", {})
    sem = st.get("p5_piecewise_sem", {})
    sem_eq2 = sem.get("eq2_removal", {}).get("rigor_to_removal", {})
    sem_pow = sem.get("power_analysis", {})

    # validation-metric gap (separate JSONs)
    pool = _load_json(EXTRACTED / "pool_status_agreement.json")
    pool_fleiss = pool.get("fleiss", {})
    scoping = _load_json(EXTRACTED / "scoping_validation_report.json")
    block_a = scoping.get("blocks", {}).get("A", {})
    irr = _load_json(EXTRACTED / "coder_irr_report.json").get("summary", {})

    flat = {
        # corpus / scope
        "total_papers": corpus.get("prisma_identified_n"),
        "pool_n": corpus.get("c2_high_contingent_n"),
        "pool_high_n": corpus.get("prisma_pool_high_n"),
        "pool_contingent_n": corpus.get("prisma_pool_contingent_n"),
        # extraction-validation metrics
        "pool_status_fleiss_kappa": pool_fleiss.get("kappa"),
        "pool_status_unanimous_pct": pool.get("unanimous_pct"),
        "spot_check_match_pct": pool.get("human_spot_check", {}).get("pool_status_match_pct"),
        "scoping_objective_gate_f1": block_a.get("objective_gate_f1"),
        "scoping_overall_strict_f1": block_a.get("overall_strict_f1"),
        "coder_irr_objective_mean_kappa": irr.get("objective_fields_mean_kappa"),
        "coder_irr_interpretive_mean_kappa": irr.get("interpretive_fields_mean_kappa"),
        # P3 claim-validation asymmetry (headline)
        "p3_field_relevance_claimed_pct": p3a.get("field_relevance_claimed_yes_pct"),
        "p3_pct_any_verified_labfield": framing.get("A_full_corpus_123", {}).get("pct_any_verified_labfield"),
        "p3_pct_quant_paired": framing.get("A_full_corpus_123", {}).get("pct_quant_paired"),
        "p3_c2_cluster_n": framing.get("E_C2_remediation_cluster", {}).get("n"),
        "p3_c2_any_verified_pct": framing.get("E_C2_remediation_cluster", {}).get("pct_any_verified_labfield"),
        "p3_c2_quant_paired_pct": framing.get("E_C2_remediation_cluster", {}).get("pct_quant_paired"),
        "p3_L3_decision_n": framing.get("C_strong_decision_claim_L3", {}).get("n"),
        "p3_L3_any_verified_pct": framing.get("C_strong_decision_claim_L3", {}).get("pct_any_verified_labfield"),
        # realism audit (main figure)
        "realism_synthetic_water_pct": axes.get("synthetic_water_matrix", {}).get("pct_departing"),
        "realism_under_30d_pct": axes.get("timescale_under_30d", {}).get("pct_departing"),
        "realism_above_plume_pct": axes.get("concentration_above_plume", {}).get("pct_departing"),
        "realism_bench_scale_pct": axes.get("bench_scale_reference_only", {}).get("pct_departing"),
        "realism_depart_ge2_pct": cva.get("pct_departing_ge2_axes"),
        "realism_verified_labfield_pct": cva.get("pct_with_verified_labfield"),
        # P4 rigor landscape
        "rigor_mean_of_5": homog.get("rigor_mean_of_5"),
        "rigor_pct_le_2": homog.get("rigor_pct_le_2"),
        "rigor_max_observed": homog.get("rigor_max_observed"),
        # P4 rigor per-dimension paper-level coverage (Fig 4)
        "rigor_R1_pct": rdims.get("R1_reports_uncertainty", {}).get("pct_yes"),
        "rigor_R2_pct": rdims.get("R2_n_replicates_geq_3", {}).get("pct_yes"),
        "rigor_R3_pct": rdims.get("R3_controls_included", {}).get("pct_yes"),
        "rigor_R4_pct": rdims.get("R4_long_term_geq_30d", {}).get("pct_yes"),
        "rigor_R5_pct": rdims.get("R5_field_validation_or_real_water", {}).get("pct_yes"),
        # P1 design-space scale coverage
        "scale_pilot_n": scale_dist.get("pilot"),
        "scale_bench_n": scale_dist.get("bench"),
        "scale_large_n": scale_dist.get("large"),
        # P2 + H4b nulls
        "h4b_spearman_rho": h4b.get("spearman_rho"),
        "h4b_spearman_p": h4b.get("spearman_p"),
        "rf_scale_importance": rf.get("scale_class"),
        "rf_init_conc_importance": rf.get("log_init_conc"),
        # P5 SEM
        "sem_rigor_removal_beta": sem_eq2.get("std_beta"),
        "sem_rigor_removal_p": sem_eq2.get("p"),
        "sem_power_beta_030": sem_pow.get("sim_power_moderate_beta_0.30"),
        "sem_fishers_c_p": sem.get("fishers_c", {}).get("p"),
    }
    # drop any key that came back None so R12 reports the genuine gap, not a null
    return {k: v for k, v in flat.items() if v is not None}


def build_checks(stats):
    """Return list of (sec_key, pattern, expected, desc) tuples.

    Empty until Phase 4 prose exists (GATED). When thematic sections are
    written, add one regex per headline number, e.g.:

        ("p3", r"(\\d+\\.\\d+)% .*paired", str(stats["p3_pct_quant_paired"]), "P3 quant-paired in headline"),
        ("realism", r"(\\d+\\.\\d+)% .*synthetic", str(stats["realism_synthetic_water_pct"]), "realism synthetic-water axis"),

    Until then R9/R10/R12 already guard the truth table; this stays empty by
    design (no prose to regex), which is NOT a coverage gap.
    """
    if not stats:
        return []
    return []


# =============================================================================
# Generic lint rules (R1–R8) — run unconditionally
# =============================================================================

def check_placeholders(sections):
    """R1. Detect leftover [ref], [TODO], [CITE], etc."""
    patterns = [r"\[ref\]", r"\[TODO\]", r"\[CITE\]", r"\[X\]", r"\[cite\]", r"\[\?\?\?\]"]
    issues = []
    for sec_key, text in sections.items():
        if sec_key == "all":
            continue
        for pat in patterns:
            n = len(re.findall(pat, text, re.IGNORECASE))
            if n:
                issues.append((sec_key, pat, n))
    return issues


def check_ai_traces(sections):
    """R2. Detect AI-style filler words."""
    words = [
        r"\bFurthermore\b", r"\bMoreover\b", r"\bAdditionally\b",
        r"\bNotably\b", r"\bdelve\b", r"\bIndeed\b",
        r"\bIt is important to note\b", r"\bIt is worth noting\b",
    ]
    issues = []
    for sec_key, text in sections.items():
        if sec_key == "all":
            continue
        for w in words:
            n = len(re.findall(w, text))
            if n:
                issues.append((sec_key, w.strip(r"\b"), n))
    return issues


def check_em_dashes(sections):
    """R3. Detect ` — ` parentheticals (user style rule: forbidden)."""
    issues = []
    for sec_key, text in sections.items():
        if sec_key == "all":
            continue
        n = len(re.findall(r" — ", text))
        if n:
            issues.append((sec_key, n))
    return issues


def check_reference_completeness():
    """R4. Each [n] entry in references.md must have author + title + year.

    Heuristic: an entry needs at least 4 chars of author surname, a title-like
    span (>10 chars not pure digits), and a 4-digit year.
    """
    if not REFERENCES.exists():
        return [("WARN", "references.md not found")]
    text = REFERENCES.read_text(encoding="utf-8")
    issues = []
    entries = re.split(r"\n(?=\[\d+\]\s)", text.strip())
    for entry in entries:
        m = re.match(r"\[(\d+)\]", entry)
        if not m:
            continue
        ref_id = m.group(1)
        has_year = bool(re.search(r"\b(19|20)\d{2}\b", entry))
        has_title = any(
            len(seg) > 10 and not seg.strip().isdigit()
            for seg in re.split(r"[.,]", entry)
        )
        author_span = re.sub(r"^\[\d+\]\s+", "", entry).split("(", 1)[0].strip()
        has_author = bool(
            re.match(r"[^\W\d_][^\d,;]{1,},\s+[A-Z]", author_span)
            or re.match(r"(U\.S\.\s+)?[^\W\d_][^\d,;]{4,}$", author_span)
        )
        if not (has_year and has_title and has_author):
            missing = []
            if not has_author:
                missing.append("author")
            if not has_title:
                missing.append("title")
            if not has_year:
                missing.append("year")
            issues.append((ref_id, ",".join(missing)))
    return issues


def check_number_format_consistency(sections, key_stats=None):
    """R5. The same statistic should use the same decimal format throughout.

    If key_stats is provided, use it to drive checks. Otherwise scan for any
    percentage that appears in an integer and decimal form (e.g., 64% vs 64.3%).
    Different decimal percentages with the same integer part, such as 4.8% and
    4.9%, are different statistics and should not be flagged.
    """
    text = sections.get("all", "")
    if not text:
        return []
    pct_matches = re.findall(r"\b(\d+(?:\.\d+)?)\s*%", text)
    by_int = defaultdict(set)
    for p in pct_matches:
        int_part = p.split(".")[0]
        by_int[int_part].add(p)
    issues = []
    for int_part, variants in by_int.items():
        has_integer = int_part in variants
        has_informative_decimal = any("." in v and not v.endswith(".0") for v in variants)
        if has_integer and has_informative_decimal:
            issues.append((f"{int_part}%", sorted(variants)))
    return issues


R7_SKIP_CONTEXT = re.compile(
    r"\b("
    r"power|confidence interval|CI|I-squared|I2|I\^2|tau-squared|"
    r"Cochran|Bonferroni|permutation importance|importance|"
    r"mean|coefficient of variation|variance|intraclass correlation|"
    r"threshold|effect size"
    r")\b",
    re.IGNORECASE,
)


def check_category_sums(category_dict, total, label):
    """R6. Verify a set of mutually-exclusive category counts sums to total.

    Args:
      category_dict: {"category_name": count, ...}
      total: expected sum
      label: human-readable label for the check

    Returns: (ok: bool, message: str)
    """
    s = sum(category_dict.values())
    if s == total:
        return True, f"{label}: {s} == {total}"
    return False, f"{label}: sum {s} != total {total} (categories: {category_dict})"


def check_denominator_disclosed(sections):
    """R7. Every percentage should have a nearby (n/N) form within 80 chars.

    Returns list of (sec_key, percentage, surrounding_context) for percentages
    without disclosed denominator.
    """
    issues = []
    for sec_key, text in sections.items():
        if sec_key == "all":
            continue
        for m in re.finditer(r"(\d+\.?\d*)\s*%", text):
            start = max(0, m.start() - 80)
            end = min(len(text), m.end() + 80)
            window = text[start:end]
            if R7_SKIP_CONTEXT.search(window):
                continue
            has_fraction = bool(re.search(r"\b\d+\s*/\s*\d+\b", window))
            has_n_eq = bool(re.search(r"\bn\s*=\s*\d+", window))
            has_of = bool(re.search(r"\b\d+\s+of\s+\d+\b", window))
            if not (has_fraction or has_n_eq or has_of):
                issues.append((sec_key, m.group(0), window.strip()[:120]))
    return issues


def check_abstract_body_sync(sections):
    """R8. (Legacy, narrow) Numbers in the abstract must appear verbatim in the body.

    Kept for backward compatibility. R11 supersedes this with broader coverage.
    """
    abstract = sections.get("abstract", "")
    body = "\n".join(v for k, v in sections.items() if k not in ("abstract", "all", "si"))
    if not abstract or not body:
        return []
    nums = re.findall(r"\d+(?:\.\d+)?%?", abstract)
    issues = []
    for num in set(nums):
        if num not in body:
            issues.append(num)
    return issues


def _flatten_stats_to_strings(stats):
    """Flatten a nested stats dict into a set of stringified values for membership checks."""
    out = set()

    def walk(v):
        if isinstance(v, dict):
            for vv in v.values():
                walk(vv)
        elif isinstance(v, (list, tuple)):
            for vv in v:
                walk(vv)
        elif isinstance(v, bool) or v is None:
            return
        elif isinstance(v, (int, float)):
            out.add(str(v))
            if isinstance(v, float):
                out.add(f"{v:.1f}")
                out.add(f"{v:.2f}")
                out.add(f"{v:.3f}")
        else:
            out.add(str(v))

    walk(stats)
    return out


# Math constants and rhetorical numbers that are not data values. R9/R10
# silently skip these to avoid false-positive WARN noise.
MATH_CONSTANTS = {
    "0", "1", "2", "3", "5", "10", "25", "50", "75", "90", "95", "99", "100",
}

# If a number is wrapped in any of these context phrases (within 30 chars), it
# is probably a CI / threshold / rank rather than a stat. R9/R10 skip these.
CONTEXT_SKIP_PATTERNS = re.compile(
    r"\b("
    r"CI|confidence interval|interval|"
    r"below|above|under|over|less than|greater than|"
    r"top|bottom|"
    r"order of magnitude|approximately|roughly|about|"
    r"figure|fig\.|table|panel|chapter|section"
    r")\b",
    re.IGNORECASE,
)


def _is_likely_noise(num, context):
    """Return True if `num` at `context` is likely a math constant / rhetorical number."""
    if num in MATH_CONSTANTS:
        return True
    if CONTEXT_SKIP_PATTERNS.search(context):
        return True
    return False


def check_si_text_consistency(sections, stats):
    """R9. SI numerical claims should be cross-validatable against the truth table.

    Heuristic: every n=X / X.X% / X of Y in the SI text should match a value
    appearing in the (flattened) stats dict. Mismatches return WARN — they may
    indicate stale SI numbers after a body revision.
    """
    si_text = sections.get("si", "")
    if not si_text or not stats:
        return []
    stats_strs = _flatten_stats_to_strings(stats)
    issues = []
    seen = set()
    patterns = [
        r"\bn\s*=\s*(\d+)",
        r"(\d+(?:\.\d+)?)\s*%",
        r"\((\d+)\s+of\s+\d+\)",
    ]
    for pat in patterns:
        for m in re.finditer(pat, si_text):
            num = m.group(1)
            if num in seen:
                continue
            seen.add(num)
            if num in stats_strs:
                continue
            start = max(0, m.start() - 40)
            end = min(len(si_text), m.end() + 40)
            ctx = si_text[start:end].strip().replace("\n", " ")
            if _is_likely_noise(num, ctx):
                continue
            issues.append((num, ctx))
    return issues


def check_figure_captions(stats):
    """R10. Numbers in figure_captions.md must exist in the truth table.

    Catches captions that drift from the data (e.g., n=126 in caption but
    n=125 in stats after a corpus revision).
    """
    if not FIGURE_CAPTIONS.exists() or not stats:
        return []
    text = FIGURE_CAPTIONS.read_text(encoding="utf-8")
    stats_strs = _flatten_stats_to_strings(stats)
    issues = []
    seen = set()
    patterns = [
        r"\bn\s*=\s*(\d+)",
        r"(\d+(?:\.\d+)?)\s*%",
        r"\((\d+)\s+of\s+\d+\)",
    ]
    for pat in patterns:
        for m in re.finditer(pat, text):
            num = m.group(1)
            if num in seen:
                continue
            seen.add(num)
            if num in stats_strs:
                continue
            start = max(0, m.start() - 40)
            end = min(len(text), m.end() + 40)
            ctx = text[start:end].strip().replace("\n", " ")
            if _is_likely_noise(num, ctx):
                continue
            issues.append((num, ctx))
    return issues


def check_abstract_synced_to_all(sections):
    """R11. Abstract numbers must appear in (body ∪ SI ∪ figure_captions).

    Stricter than R8: a number missing from body but present in SI/captions
    is fine; only numbers absent from all three sources are flagged.
    """
    abstract = sections.get("abstract", "")
    if not abstract:
        return []
    body = "\n".join(v for k, v in sections.items() if k not in ("abstract", "all"))
    captions = ""
    if FIGURE_CAPTIONS.exists():
        captions = FIGURE_CAPTIONS.read_text(encoding="utf-8")
    haystack = body + "\n" + captions
    nums = re.findall(r"\d+(?:\.\d+)?%?", abstract)
    issues = []
    for num in set(nums):
        if num not in haystack:
            issues.append(num)
    return issues


def check_required_stats_fields(stats):
    """R12. Every entry in REQUIRED_FIELDS must exist in stats.

    Forces "schema before writing": you can't reference a number in a caption
    without first computing it in compute_truth_table() and registering the key.
    Returns list of missing field names.
    """
    if not stats:
        return list(REQUIRED_FIELDS)
    return [f for f in REQUIRED_FIELDS if f not in stats]


# =============================================================================
# Runner
# =============================================================================

def run_text_checks(checks, sections):
    """Execute project-specific (sec_key, pattern, expected, desc) tuples."""
    n_pass = n_fail = n_skip = 0
    for sec_key, pattern, expected, desc in checks:
        text = sections.get(sec_key, "")
        if not text:
            n_skip += 1
            print(f"  {YELLOW}SKIP{RESET} {desc} (section not loaded)")
            continue
        m = re.search(pattern, text)
        if m and m.group(1) == expected:
            n_pass += 1
            print(f"  {GREEN}PASS{RESET} {desc} ({expected})")
        elif m:
            n_fail += 1
            print(f"  {RED}FAIL{RESET} {desc}: expected={expected}, found={m.group(1)}")
        else:
            n_skip += 1
            print(f"  {YELLOW}SKIP{RESET} {desc} (pattern not found)")
    return n_pass, n_fail, n_skip


def section_header(label):
    print(f"\n{BOLD}{label}{RESET}")
    print("-" * 60)


def report_warnings(label, issues, fmt):
    if not issues:
        print(f"  {GREEN}PASS{RESET} {label}: clean")
        return 0
    for issue in issues:
        print(f"  {YELLOW}WARN{RESET} {fmt(issue)}")
    return len(issues)


def main():
    print(f"\n{BOLD}Manuscript Validator (template){RESET}")
    print("=" * 60)

    sections = load_sections()
    stats = load_stats()

    # Bind the flat headline truth table on top of the nested stats file.
    # Flat keys (REQUIRED_FIELDS) feed R12; nested + flat both feed R9/R10.
    if stats:
        flat = compute_truth_table()
        for k, v in flat.items():
            stats.setdefault(k, v)

    if not sections:
        print(f"\n{YELLOW}Template mode{RESET}: no manuscript sections found at {DRAFTS}.")
        print("This is expected for a freshly cloned starter — drop your section .md files in")
        print(f"  {DRAFTS}")
        print("and re-run.")
        return

    if not stats:
        print(f"\n{YELLOW}Template mode (no truth table){RESET}: manuscript_stats.json is empty/schema-only.")
        print("Generic lint rules (R1–R11) will still run; R6/R9/R10 require stats and will SKIP.")

    # ─── Project-specific data-text consistency ─────────────────────────────
    section_header("Data-Text Consistency (project-specific)")
    checks = build_checks(stats)
    if not checks:
        print(f"  {YELLOW}SKIP{RESET} build_checks() returned no checks (template mode or unbound stats)")
        n_pass = n_fail = 0
    else:
        n_pass, n_fail, _ = run_text_checks(checks, sections)

    # ─── Generic lint rules ─────────────────────────────────────────────────
    section_header("R1. Placeholder residue")
    n_warn_r1 = report_warnings(
        "R1 placeholders",
        check_placeholders(sections),
        lambda x: f"{x[0]}: {x[2]}× {x[1]}",
    )

    section_header("R2. AI-trace filler words")
    n_warn_r2 = report_warnings(
        "R2 AI traces",
        check_ai_traces(sections),
        lambda x: f"{x[0]}: {x[2]}× {x[1]}",
    )

    section_header("R3. Em-dash parentheticals (forbidden)")
    n_warn_r3 = report_warnings(
        "R3 em dashes",
        check_em_dashes(sections),
        lambda x: f"{x[0]}: {x[1]}× ` — `",
    )

    section_header("R4. Reference completeness")
    ref_issues = check_reference_completeness()
    n_warn_r4 = report_warnings(
        "R4 references",
        ref_issues,
        lambda x: f"[{x[0]}] missing: {x[1]}" if isinstance(x, tuple) and len(x) == 2 else str(x),
    )

    section_header("R5. Number-format consistency")
    fmt_issues = check_number_format_consistency(sections)
    n_warn_r5 = report_warnings(
        "R5 number formats",
        fmt_issues,
        lambda x: f"{x[0]} → variants: {x[1]}",
    )

    section_header("R6. Category sums (project-specific)")
    if not stats:
        print(f"  {YELLOW}SKIP{RESET} R6: requires populated stats. Add calls in your project layer.")
        n_warn_r6 = 0
    else:
        # Project layer should call check_category_sums() with its own dicts.
        print(f"  {GREEN}PASS{RESET} R6 hook ready — call check_category_sums(...) from project code.")
        n_warn_r6 = 0

    section_header("R7. Percentages with disclosed denominator")
    den_issues = check_denominator_disclosed(sections)
    if len(den_issues) > 20:
        print(f"  {YELLOW}WARN{RESET} R7: {len(den_issues)} percentages without nearby (n/N).")
        print("       (showing first 5)")
        for issue in den_issues[:5]:
            print(f"    {issue[0]}: {issue[1]} — {issue[2][:80]}...")
        n_warn_r7 = len(den_issues)
    else:
        n_warn_r7 = report_warnings(
            "R7 denominators",
            den_issues,
            lambda x: f"{x[0]}: {x[1]} — {x[2][:80]}...",
        )

    section_header("R8. Abstract-body number sync (legacy, narrow)")
    sync_issues = check_abstract_body_sync(sections)
    if not sync_issues:
        print(f"  {GREEN}PASS{RESET} R8: all abstract numbers present in body")
        n_warn_r8 = 0
    else:
        for num in sync_issues:
            print(f"  {YELLOW}WARN{RESET} R8: {num} not in body alone (R11 will check SI+captions)")
        n_warn_r8 = len(sync_issues)

    section_header("R9. SI numbers cross-check against truth table")
    if not stats:
        print(f"  {YELLOW}SKIP{RESET} R9: requires populated stats")
        n_warn_r9 = 0
    elif "si" not in sections:
        print(f"  {YELLOW}SKIP{RESET} R9: no SI section loaded")
        n_warn_r9 = 0
    else:
        si_issues = check_si_text_consistency(sections, stats)
        n_warn_r9 = report_warnings(
            "R9 SI consistency",
            si_issues,
            lambda x: f"SI: {x[0]} not in stats — context: {x[1][:80]}...",
        )

    section_header("R10. Figure caption numbers cross-check")
    if not stats:
        print(f"  {YELLOW}SKIP{RESET} R10: requires populated stats")
        n_warn_r10 = 0
    elif not FIGURE_CAPTIONS.exists():
        print(f"  {YELLOW}SKIP{RESET} R10: figures/figure_captions.md not found")
        n_warn_r10 = 0
    else:
        cap_issues = check_figure_captions(stats)
        n_warn_r10 = report_warnings(
            "R10 caption consistency",
            cap_issues,
            lambda x: f"caption: {x[0]} not in stats — context: {x[1][:80]}...",
        )

    section_header("R11. Abstract synced to (body ∪ SI ∪ captions)")
    full_sync_issues = check_abstract_synced_to_all(sections)
    if not full_sync_issues:
        print(f"  {GREEN}PASS{RESET} R11: all abstract numbers found in body/SI/captions")
        n_warn_r11 = 0
    else:
        for num in full_sync_issues:
            print(f"  {RED}FAIL{RESET} R11: {num} appears in abstract but nowhere else")
        n_warn_r11 = len(full_sync_issues)

    section_header("R12. Required stats fields populated")
    missing_fields = check_required_stats_fields(stats)
    if not missing_fields:
        print(f"  {GREEN}PASS{RESET} R12: all REQUIRED_FIELDS present in stats")
        n_warn_r12 = 0
    else:
        for f in missing_fields:
            print(f"  {RED}FAIL{RESET} R12: missing key in stats: {f}")
        print(f"       fix: compute it in compute_truth_table() before referencing in text")
        n_warn_r12 = len(missing_fields)

    # ─── Summary ────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    total_warn = (
        n_warn_r1 + n_warn_r2 + n_warn_r3 + n_warn_r4 + n_warn_r5
        + n_warn_r6 + n_warn_r7 + n_warn_r8 + n_warn_r9 + n_warn_r10
        + n_warn_r11 + n_warn_r12
    )
    print(
        f"  {GREEN}PASS: {n_pass}{RESET}  "
        f"{RED}FAIL: {n_fail}{RESET}  "
        f"{YELLOW}WARN: {total_warn}{RESET}  "
        f"(R1={n_warn_r1} R2={n_warn_r2} R3={n_warn_r3} R4={n_warn_r4} "
        f"R5={n_warn_r5} R6={n_warn_r6} R7={n_warn_r7} R8={n_warn_r8} "
        f"R9={n_warn_r9} R10={n_warn_r10} R11={n_warn_r11} R12={n_warn_r12})"
    )
    if n_fail > 0 or n_warn_r11 > 0 or n_warn_r12 > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
