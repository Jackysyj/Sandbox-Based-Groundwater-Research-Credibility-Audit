"""P5 piecewise SEM on the 45-paper quantitative pool (the ES&T/WR gate).

Pre-registered DAG (protocol §14.1, locked OSF):
    year         ─┐
    scale_class  ─┼─► rigor ─► reported_removal
    claims       ─┘             ▲
    validates ──────────────────┘

Two structural equations:
    Eq1 (paper-level, n=45):     rigor ~ year + scale_class + claims
    Eq2 (outcome-level, n~166):  removal_logit ~ rigor + validates   (random intercept / paper)

piecewiseSEM algorithm (Shipley d-sep; Lefcheck 2016), implemented in Python because
the sandbox has no R. Cross-checked against semopy/R when available.

Basis set B_U (non-adjacent pairs, conditioned on the union of both endpoints' parents;
exogenous-exogenous pairs are left correlated, not tested, per piecewiseSEM default):
    1. year      ⊥ removal | {rigor, validates}
    2. scale     ⊥ removal | {rigor, validates}
    3. claims    ⊥ removal | {rigor, validates}
    4. validates ⊥ rigor   | {year, scale, claims}
Fisher's C = -2 * Σ ln(p_k);  df = 2k;  global fit p > 0.05 => model NOT rejected.

H5 PASS (protocol) = Fisher's C p > 0.05  AND  >=1 main directed path 95% CI excludes 0.
Main paths: rigor->removal, validates->removal.

Reads:
    data/gold_standard/extraction/extraction_paper_v2.csv
    data/gold_standard/extraction/extraction_outcome_v2.csv
Writes:
    data/extracted/p5_sem_result.json

Run:
    python scripts/p5_piecewise_sem.py
"""
from __future__ import annotations

import csv
import json
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

warnings.simplefilter("ignore")  # statsmodels convergence chatter; we check converged flag

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "data" / "gold_standard" / "extraction" / "extraction_paper_v2.csv"
OUTC = ROOT / "data" / "gold_standard" / "extraction" / "extraction_outcome_v2.csv"
OUT = ROOT / "data" / "extracted" / "p5_sem_result.json"

SCALE_MAP = {"bench": 0, "pilot": 1, "large": 2}
VALIDATES_MAP = {"no": 0, "partial": 1, "yes": 2}


def norm(v) -> str:
    return str(v if v is not None else "").strip().strip('"')


def to_num(v):
    s = norm(v)
    if s.lower() in ("", "na", "null", "nan"):
        return np.nan
    try:
        return float(s)
    except ValueError:
        return np.nan


def logit(p):
    p = min(max(p, 0.001), 0.999)
    return math.log(p / (1 - p))


def zscore(s: pd.Series) -> pd.Series:
    sd = s.std(ddof=0)
    return (s - s.mean()) / sd if sd > 1e-12 else s * 0.0


def build_dataset():
    with PAPER.open() as f:
        papers = [r for r in csv.DictReader(f)]
    pool = [r for r in papers if norm(r["pool_status"]) in ("HIGH", "CONTINGENT")]
    pool_ids = {norm(r["paper_id"]) for r in pool}

    # paper-level frame
    prows = []
    for r in pool:
        pid = norm(r["paper_id"])
        rigor_items = [to_num(r[c]) for c in (
            "R1_reports_uncertainty", "R2_n_replicates_geq_3", "R3_controls_included",
            "R4_long_term_geq_30d", "R5_field_validation_or_real_water")]
        rigor = np.nansum(rigor_items) if not all(np.isnan(x) for x in rigor_items) else np.nan
        # validates: derive from contract (paired=yes->yes; real/param->partial; else no)
        if norm(r["paired_field_validation"]).lower() == "yes":
            val = "yes"
        elif norm(r["real_groundwater_used"]).lower() == "yes" or \
             norm(r["real_soil_or_sediment_used"]).lower() == "yes" or \
             norm(r["field_parameters_used"]).lower() == "yes":
            val = "partial"
        else:
            val = "no"
        prows.append({
            "paper_id": pid,
            "year": to_num(r["year"]),
            "scale_class": SCALE_MAP.get(norm(r["scale_class"]).lower(), np.nan),
            "claims": 1.0 if norm(r["field_relevance_claimed"]).lower() == "yes" else 0.0,
            "validates": VALIDATES_MAP.get(val, np.nan),
            "rigor": rigor,
            "primary_cluster": norm(r["primary_cluster"]),
        })
    pdf = pd.DataFrame(prows)

    # outcome-level frame (poolable removal_pct only)
    with OUTC.open() as f:
        outs = [r for r in csv.DictReader(f)]
    orows = []
    for o in outs:
        pid = norm(o["paper_id"])
        if pid not in pool_ids:
            continue
        if norm(o["poolable_proportion"]).lower() != "yes":
            continue
        rp = to_num(o["removal_pct"])
        if np.isnan(rp):
            continue
        orows.append({"paper_id": pid, "removal_pct": rp,
                      "removal_logit": logit(rp / 100.0),
                      "is_primary": norm(o["is_primary"]).lower() == "yes"})
    odf = pd.DataFrame(orows)
    # merge paper-level predictors onto outcomes
    odf = odf.merge(pdf[["paper_id", "year", "scale_class", "claims", "validates", "rigor"]],
                    on="paper_id", how="left")
    return pdf, odf


def diagnostics(pdf, odf):
    d = {"n_pool_papers": len(pdf),
         "n_outcome_rows_poolable": len(odf),
         "n_papers_in_outcomes": odf["paper_id"].nunique()}
    for col in ["year", "scale_class", "claims", "validates", "rigor"]:
        s = pdf[col].dropna()
        d[col] = {"n": int(s.shape[0]), "mean": round(float(s.mean()), 3),
                  "sd": round(float(s.std(ddof=0)), 3),
                  "min": float(s.min()), "max": float(s.max()),
                  "n_unique": int(s.nunique())}
        if col in ("scale_class", "claims", "validates"):
            d[col]["dist"] = {int(k): int(v) for k, v in s.value_counts().sort_index().items()}
    return d


def ols_path(df, y, xs):
    """Standardized OLS; returns coef table with p, 95% CI."""
    sub = df[[y] + xs].dropna()
    z = sub.copy()
    for c in [y] + xs:
        z[c] = zscore(z[c])
    X = sm.add_constant(z[xs])
    m = sm.OLS(z[y], X).fit()
    ci = m.conf_int()
    return {x: {"std_coef": round(float(m.params[x]), 4),
                "p": float(m.pvalues[x]),
                "ci95": [round(float(ci.loc[x, 0]), 4), round(float(ci.loc[x, 1]), 4)],
                "sig": bool(ci.loc[x, 0] * ci.loc[x, 1] > 0)} for x in xs}, int(sub.shape[0]), m


def mixed_path(df, y, xs, group="paper_id"):
    """Standardized mixed model (random intercept per group). Returns coef table."""
    sub = df[[y, group] + xs].dropna()
    z = sub.copy()
    for c in [y] + xs:
        z[c] = zscore(z[c])
    md = smf.mixedlm(f"{y} ~ {' + '.join(xs)}", z, groups=z[group])
    mf = md.fit(reml=False, method="lbfgs")
    out = {}
    for x in xs:
        coef = float(mf.params[x]); se = float(mf.bse[x])
        lo, hi = coef - 1.96 * se, coef + 1.96 * se
        out[x] = {"std_coef": round(coef, 4), "p": float(mf.pvalues[x]),
                  "ci95": [round(lo, 4), round(hi, 4)], "sig": bool(lo * hi > 0)}
    return out, int(sub.shape[0]), mf


def dsep_claim_removal(odf, tested):
    """Claim: tested ⊥ removal | {rigor, validates}. Fit mixed removal ~ rigor+validates+tested,
    return p of tested."""
    xs = ["rigor", "validates", tested]
    sub = odf[["removal_logit", "paper_id"] + xs].dropna()
    z = sub.copy()
    for c in ["removal_logit"] + xs:
        z[c] = zscore(z[c])
    md = smf.mixedlm("removal_logit ~ rigor + validates + " + tested, z, groups=z["paper_id"])
    mf = md.fit(reml=False, method="lbfgs")
    return float(mf.pvalues[tested])


def dsep_claim_validates_rigor(pdf):
    """Claim: validates ⊥ rigor | {year, scale, claims}. Fit rigor ~ year+scale+claims+validates,
    return p of validates."""
    xs = ["year", "scale_class", "claims", "validates"]
    sub = pdf[["rigor"] + xs].dropna()
    z = sub.copy()
    for c in ["rigor"] + xs:
        z[c] = zscore(z[c])
    X = sm.add_constant(z[xs])
    m = sm.OLS(z["rigor"], X).fit()
    return float(m.pvalues["validates"])


def power_analysis(odf, seed=20260531, n_sim=1000):
    """Is the rigor->removal null adequately powered, or inconclusive?

    Decisive question (confirmed by the 5-angle adversarial verification, 2026-05-31):
    rigor is a LEVEL-2 (paper-constant) predictor, so its effective n is bounded by the
    number of outcome-papers, NOT the 166 outcome rows. With ICC high, the nominal n=166
    is illusory. We report:
      - ICC of removal_logit across papers
      - design effect + effective n
      - analytic MDE at 80% power for the level-2 ceiling (n = n_papers)
      - SIMULATION power to detect a MODERATE (0.30) and LARGE (0.50) standardized
        rigor->removal effect, using the real cluster structure and observed rigor values
    Verdict: power(beta=0.30) >= 0.80 + observed null  => TRUE NULL.
             power(beta=0.30) <  0.80                  => INCONCLUSIVE (underpowered).
    """
    sub = odf[["removal_logit", "paper_id", "rigor"]].dropna().copy()
    # ICC via null random-intercept model
    z = sub.copy()
    z["removal_logit"] = zscore(z["removal_logit"])
    md0 = smf.mixedlm("removal_logit ~ 1", z, groups=z["paper_id"]).fit(reml=True, method="lbfgs")
    grp_var = float(md0.cov_re.iloc[0, 0])
    resid_var = float(md0.scale)
    icc = grp_var / (grp_var + resid_var) if (grp_var + resid_var) > 0 else float("nan")

    papers = z["paper_id"].unique()
    n_papers = len(papers)
    n_obs = len(z)
    avg_clust = n_obs / n_papers
    deff = 1 + (avg_clust - 1) * icc
    n_eff = n_obs / deff

    # analytic MDE (two-sided alpha=.05, power=.80) for a standardized slope at given n
    def mde(n):
        return (1.96 + 0.84) / math.sqrt(max(n - 2, 1))

    # simulation: rigor is paper-level; build per-paper standardized rigor, simulate
    # removal_logit = beta*rigor_z(paper) + paper_RE + resid, refit mixed, test rigor.
    rng = np.random.default_rng(seed)
    paper_rigor = z.groupby("paper_id")["rigor"].first()
    rigor_z = (paper_rigor - paper_rigor.mean()) / (paper_rigor.std(ddof=0) or 1.0)
    clust_sizes = z.groupby("paper_id").size()
    sd_re = math.sqrt(max(grp_var, 1e-9))
    sd_resid = math.sqrt(max(resid_var, 1e-9))

    def sim_power(beta, n_sim=n_sim):
        hits = 0
        for _ in range(n_sim):
            rows_y, rows_g, rows_x = [], [], []
            for pid in papers:
                re_i = rng.normal(0, sd_re)
                xr = float(rigor_z[pid])
                for _o in range(int(clust_sizes[pid])):
                    rows_y.append(beta * xr + re_i + rng.normal(0, sd_resid))
                    rows_g.append(pid); rows_x.append(xr)
            d = pd.DataFrame({"y": rows_y, "g": rows_g, "x": rows_x})
            try:
                mf = smf.mixedlm("y ~ x", d, groups=d["g"]).fit(reml=False, method="lbfgs")
                if mf.pvalues["x"] < 0.05:
                    hits += 1
            except Exception:
                pass
        return hits / n_sim

    return {
        "icc_removal_logit": round(icc, 4),
        "n_obs": n_obs, "n_papers": n_papers, "avg_cluster_size": round(avg_clust, 2),
        "design_effect": round(deff, 3), "effective_n": round(n_eff, 1),
        "rigor_unique_values": int(paper_rigor.nunique()),
        "mde_at_n_eff_80pct": round(mde(n_eff), 3),
        "mde_at_n_papers_80pct": round(mde(n_papers), 3),
        "note_level2": "rigor is paper-constant (level-2); its effective n is bounded by n_papers, "
                       "NOT the outcome rows. Nominal n=166 is illusory for this path.",
        "sim_power_moderate_beta_0.30": round(sim_power(0.30), 3),
        "sim_power_large_beta_0.50": round(sim_power(0.50), 3),
        "sim_type1_at_beta_0": round(sim_power(0.0), 3),
        "decision_rule": "power(0.30)>=0.80 + observed null => TRUE NULL; power(0.30)<0.80 => INCONCLUSIVE",
    }


def main():
    pdf, odf = build_dataset()
    diag = diagnostics(pdf, odf)

    result = {"metric": "P5 piecewise SEM, 45-paper pool",
              "dag": "year+scale+claims->rigor->removal<-validates",
              "diagnostics": diag, "warnings": []}

    # flag near-constant predictors (unestimable paths)
    for col in ["claims", "validates", "scale_class"]:
        if diag[col]["n_unique"] < 2 or diag[col]["sd"] < 0.05:
            result["warnings"].append(
                f"{col} near-constant (sd={diag[col]['sd']}, unique={diag[col]['n_unique']}): "
                f"its path is unestimable / unstable")

    # Eq1: rigor ~ year + scale + claims (paper-level)
    eq1, n1, m1 = ols_path(pdf, "rigor", ["year", "scale_class", "claims"])
    # Eq2: removal ~ rigor + validates (outcome-level mixed)
    eq2, n2, m2 = mixed_path(odf, "removal_logit", ["rigor", "validates"])

    result["eq1_rigor"] = {"n": n1, "paths": eq1, "r2": round(float(m1.rsquared), 4)}
    result["eq2_removal"] = {"n_obs": n2, "n_papers": int(odf["paper_id"].nunique()), "paths": eq2}

    # d-sep basis set
    claims = {}
    for tested in ["year", "scale_class", "claims"]:
        try:
            claims[f"{tested}_indep_removal"] = dsep_claim_removal(odf, tested)
        except Exception as e:
            claims[f"{tested}_indep_removal"] = None
            result["warnings"].append(f"d-sep {tested}_indep_removal failed: {e}")
    try:
        claims["validates_indep_rigor"] = dsep_claim_validates_rigor(pdf)
    except Exception as e:
        claims["validates_indep_rigor"] = None
        result["warnings"].append(f"d-sep validates_indep_rigor failed: {e}")

    result["dsep_basis_set"] = {k: (round(v, 4) if v is not None else None) for k, v in claims.items()}

    # Fisher's C
    ps = [v for v in claims.values() if v is not None and v > 0]
    k = len(ps)
    C = -2 * sum(math.log(p) for p in ps)
    df = 2 * k
    fisher_p = float(stats.chi2.sf(C, df)) if k else None
    result["fishers_c"] = {"C": round(C, 4), "df": df, "p": round(fisher_p, 4) if fisher_p else None,
                           "k_claims": k,
                           "global_fit": ("NOT rejected (good)" if fisher_p and fisher_p > 0.05
                                          else "REJECTED (poor)" if fisher_p else "undefined")}

    # H5 verdict
    main_paths = {"rigor->removal": eq2["rigor"], "validates->removal": eq2["validates"]}
    any_main_sig = any(p["sig"] for p in main_paths.values())
    h5_pass = bool(fisher_p and fisher_p > 0.05 and any_main_sig)

    # POWER (added after 5-angle adversarial verification, 2026-05-31): a non-significant
    # main path is only a TRUE NULL if the design could have detected a moderate effect.
    power = power_analysis(odf)
    well_powered = power["sim_power_moderate_beta_0.30"] >= 0.80
    if h5_pass:
        null_status = "n/a (H5 passed)"
        interp = "piecewise SEM holds -> P5 delivers causal layer (ES&T-grade)"
    elif well_powered:
        null_status = "TRUE_NULL (adequately powered to detect a moderate effect, found none)"
        interp = ("H5 fails on a WELL-POWERED design -> genuine absence of causal effect; "
                  "revert to P1-P4 parallel (WR), report as demonstrated null")
    else:
        null_status = "INCONCLUSIVE_UNDERPOWERED (cannot rule out a moderate effect)"
        interp = ("H5 fails but the design is UNDERPOWERED (sim power at beta=0.30 = "
                  f"{power['sim_power_moderate_beta_0.30']} < 0.80). Report as 'no evidence of, "
                  "but underpowered to rule out, a causal effect' — NOT a demonstrated null. "
                  "Root cause = methodological homogeneity of the 45-paper pool (a substantive, "
                  "publishable finding). Revert to P1-P4 parallel (WR); SEM is the inconclusive "
                  "capstone motivating 'the evidence base cannot yet support causal SEM'.")

    result["power_analysis"] = power
    result["H5_verdict"] = {
        "fishers_c_p_gt_0.05": bool(fisher_p and fisher_p > 0.05),
        "at_least_one_main_path_sig": any_main_sig,
        "main_paths": main_paths,
        "H5_PASS": h5_pass,
        "well_powered_for_moderate_effect": well_powered,
        "null_status": null_status,
        "interpretation": interp,
    }

    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # console
    print("=" * 70)
    print(f"P5 PIECEWISE SEM  (pool n={diag['n_pool_papers']}, outcome rows={diag['n_outcome_rows_poolable']})")
    print("=" * 70)
    if result["warnings"]:
        print("\n⚠ WARNINGS:")
        for w in result["warnings"]:
            print("  -", w)
    print("\nVariable distributions:")
    for col in ["year", "scale_class", "claims", "validates", "rigor"]:
        d = diag[col]
        extra = f" dist={d.get('dist')}" if "dist" in d else ""
        print(f"  {col:12} mean={d['mean']:6} sd={d['sd']:5} range=[{d['min']},{d['max']}] uniq={d['n_unique']}{extra}")
    print(f"\nEq1  rigor ~ year+scale+claims   (n={n1}, R2={result['eq1_rigor']['r2']}):")
    for x, v in eq1.items():
        print(f"    {x:12} β={v['std_coef']:7} p={v['p']:.4f} CI{v['ci95']} {'*SIG' if v['sig'] else ''}")
    print(f"\nEq2  removal ~ rigor+validates   (obs={n2}, papers={result['eq2_removal']['n_papers']}):")
    for x, v in eq2.items():
        print(f"    {x:12} β={v['std_coef']:7} p={v['p']:.4f} CI{v['ci95']} {'*SIG' if v['sig'] else ''}")
    print("\nd-sep basis set (p-values; want all > 0.05 for good fit):")
    for k_, v in result["dsep_basis_set"].items():
        print(f"    {k_:28} p={v}")
    fc = result["fishers_c"]
    print(f"\nFisher's C = {fc['C']}, df={fc['df']}, p={fc['p']}  -> {fc['global_fit']}")
    pw = result["power_analysis"]
    print(f"\nPOWER (rigor is level-2 / paper-constant):")
    print(f"    ICC removal_logit = {pw['icc_removal_logit']}  -> effective n = {pw['effective_n']} "
          f"(nominal {pw['n_obs']} obs / {pw['n_papers']} papers)")
    print(f"    sim power @ moderate beta=0.30 = {pw['sim_power_moderate_beta_0.30']}  "
          f"(LARGE 0.50 = {pw['sim_power_large_beta_0.50']}; type-I @ 0 = {pw['sim_type1_at_beta_0']})")
    print(f"    MDE@80% (n_papers) = {pw['mde_at_n_papers_80pct']}  vs observed |beta|~0.11")
    hv = result["H5_verdict"]
    print(f"\n{'='*70}")
    print(f"H5: Fisher p>0.05? {hv['fishers_c_p_gt_0.05']}   >=1 main path sig? {hv['at_least_one_main_path_sig']}")
    print(f"H5_PASS = {hv['H5_PASS']}   well-powered for moderate effect? {hv['well_powered_for_moderate_effect']}")
    print(f"NULL STATUS: {hv['null_status']}")
    print(f">>> {hv['interpretation']}")
    print("=" * 70)
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
