"""P2/§13 pre-registered meta-regression + H4b descriptive correlation + pool homogeneity.

All CONFIRMATORY (pre-registered, OSF locked osf.io/7z6rc):
  - §13 meta-regression: logit-removal ~ RF-screened top moderators, multilevel
    (random intercept / paper), Bonferroni across formal moderator tests.
  - H4b: rigor vs removal as a DESCRIPTIVE Spearman rho (pre-registered as descriptive,
    independent of the SEM; H4b table row).
Plus a homogeneity-quantification block (this is the substantive reframe: the pool is too
methodologically uniform to support a powered causal test — itself a P4/P5 finding).

IMPLEMENTATION NOTES (documented for the deviation log, NOT a hypothesis change):
  - The pre-registered model is metafor::rma.mv with known logit sampling variances + CR2
    cluster-robust SEs. R is unavailable here, so we approximate with a statsmodels
    multilevel model (random intercept per paper), which captures the same within-paper
    non-independence. Point estimates / signs / significance of moderators are the
    inferential target; the CR2 refinement (R/clubSandwich) is a robustness add for the
    R-equipped final run. Reported variance for the forest layer is derived from removal
    proportion + imputed n (§15 sensitivity #6: n=1 default), since uncertainty_value is
    reported in 0/166 outcomes (a P4 finding in itself).

Reads:
    data/gold_standard/extraction/extraction_paper_v2.csv
    data/gold_standard/extraction/extraction_outcome_v2.csv
Writes:
    data/extracted/p2_metareg_h4b.json

Run:
    python scripts/p2_metareg_h4b.py
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance

import warnings
warnings.simplefilter("ignore")

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "data" / "gold_standard" / "extraction" / "extraction_paper_v2.csv"
OUTC = ROOT / "data" / "gold_standard" / "extraction" / "extraction_outcome_v2.csv"
OUT = ROOT / "data" / "extracted" / "p2_metareg_h4b.json"

SCALE_MAP = {"bench": 0, "pilot": 1, "large": 2}
VALIDATES_MAP = {"no": 0, "partial": 1, "yes": 2}
RNG = 20260531


def norm(v):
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


def zscore(s):
    sd = s.std(ddof=0)
    return (s - s.mean()) / sd if sd > 1e-12 else s * 0.0


def build():
    with PAPER.open() as f:
        papers = [r for r in csv.DictReader(f)]
    pool = [r for r in papers if norm(r["pool_status"]) in ("HIGH", "CONTINGENT")]
    pool_ids = {norm(r["paper_id"]) for r in pool}

    pinfo = {}
    for r in pool:
        pid = norm(r["paper_id"])
        rigor = np.nansum([to_num(r[c]) for c in (
            "R1_reports_uncertainty", "R2_n_replicates_geq_3", "R3_controls_included",
            "R4_long_term_geq_30d", "R5_field_validation_or_real_water")])
        if norm(r["paired_field_validation"]).lower() == "yes":
            val = "yes"
        elif any(norm(r[c]).lower() == "yes" for c in
                 ("real_groundwater_used", "real_soil_or_sediment_used", "field_parameters_used")):
            val = "partial"
        else:
            val = "no"
        pinfo[pid] = {
            "year": to_num(r["year"]),
            "scale_class": SCALE_MAP.get(norm(r["scale_class"]).lower(), np.nan),
            "claims": 1.0 if norm(r["field_relevance_claimed"]).lower() == "yes" else 0.0,
            "validates": VALIDATES_MAP.get(val, np.nan),
            "rigor": rigor,
            "study_duration_days": to_num(r["study_duration_days"]),
            "primary_cluster": norm(r["primary_cluster"]),
        }

    with OUTC.open() as f:
        outs = [r for r in csv.DictReader(f)]
    rows = []
    for o in outs:
        pid = norm(o["paper_id"])
        if pid not in pool_ids or norm(o["poolable_proportion"]).lower() != "yes":
            continue
        rp = to_num(o["removal_pct"])
        if np.isnan(rp):
            continue
        d = {"paper_id": pid, "removal_pct": rp, "removal_logit": logit(rp / 100.0),
             "is_primary": norm(o["is_primary"]).lower() == "yes",
             "init_conc": to_num(o["initial_concentration_mgL"]),
             "meas_days": to_num(o["measurement_time_days"]),
             "n_replicates": to_num(o["n_replicates"])}
        d.update(pinfo[pid])
        rows.append(d)
    odf = pd.DataFrame(rows)
    odf["log_init_conc"] = np.log10(odf["init_conc"].where(odf["init_conc"] > 0))
    odf["log_meas_days"] = np.log10(odf["meas_days"].where(odf["meas_days"] > 0))
    odf["log_duration"] = np.log10(odf["study_duration_days"].where(odf["study_duration_days"] > 0))
    pdf = pd.DataFrame([{**{"paper_id": k}, **v} for k, v in pinfo.items()])
    return pdf, odf


def rf_screen(odf):
    """RF permutation importance pre-screen (§12.1) on candidate moderators."""
    cands = ["rigor", "scale_class", "year", "validates", "log_init_conc",
             "log_meas_days", "log_duration"]
    sub = odf[["removal_logit"] + cands].dropna()
    if len(sub) < 20:
        return cands, {"note": f"only {len(sub)} complete rows; RF on available", "n": len(sub)}
    X, y = sub[cands].values, sub["removal_logit"].values
    rf = RandomForestRegressor(n_estimators=500, random_state=RNG, oob_score=True)
    rf.fit(X, y)
    pi = permutation_importance(rf, X, y, n_repeats=50, random_state=RNG)
    imp = sorted(zip(cands, pi.importances_mean, pi.importances_std),
                 key=lambda t: t[1], reverse=True)
    ranked = [{"moderator": m, "perm_importance": round(float(v), 4), "sd": round(float(s), 4)}
              for m, v, s in imp]
    top = [m for m, v, s in imp if v > 0][:6] or [imp[0][0]]
    return top, {"ranked": ranked, "oob_r2": round(float(rf.oob_score_), 4), "n": len(sub)}


def heterogeneity(odf, n_impute=3):
    """Quantify between-study heterogeneity (tau^2, I^2, Cochran's Q) on the
    logit-removal scale.

    HONESTY CONSTRAINT: 0/166 outcomes report SD/SE/CI, so the within-study
    sampling variance MUST be imputed. We use the binomial-on-logit variance
    v_i = 1/(n*p) + 1/(n*(1-p)) with n = imputed replicate count (default 3,
    the only value any pooled study reports; 27/166 state n=3, 139 are silent).
    tau^2/I^2/Q are therefore conditional on that imputation; main() runs a
    sensitivity band over n in {2,3,5,10}. These are NOT to be reported as a
    single hard number, only as a band with the imputation stated.

    Two estimands:
      - DerSimonian-Laird random-effects tau^2 + I^2 + Q on the per-outcome
        logit effects (classic two-level heterogeneity).
      - A 3-level variance decomposition (paper vs residual/outcome random
        intercepts) via statsmodels, reporting the share of total random
        variance sitting BETWEEN papers vs WITHIN papers (between-outcome).
    """
    sub = odf[["removal_pct", "removal_logit", "paper_id", "n_replicates"]].dropna(
        subset=["removal_pct", "removal_logit", "paper_id"]).copy()
    p = (sub["removal_pct"].clip(0.1, 99.9) / 100.0).values
    n = np.where(sub["n_replicates"].notna() & (sub["n_replicates"].values >= 1),
                 sub["n_replicates"].values, float(n_impute))
    # sampling variance of a logit-proportion under a binomial with n observations
    vi = 1.0 / (n * p) + 1.0 / (n * (1.0 - p))
    yi = sub["removal_logit"].values
    k = len(yi)
    wi = 1.0 / vi
    ybar = np.sum(wi * yi) / np.sum(wi)
    Q = float(np.sum(wi * (yi - ybar) ** 2))
    dfree = k - 1
    C = float(np.sum(wi) - np.sum(wi ** 2) / np.sum(wi))
    tau2 = max(0.0, (Q - dfree) / C) if C > 0 else 0.0
    I2 = max(0.0, (Q - dfree) / Q) * 100 if Q > 0 else 0.0
    Qp = float(stats.chi2.sf(Q, dfree)) if dfree > 0 else None
    # typical within-study variance (Higgins) for an interpretable I^2 denominator
    v_typical = float((k - 1) * np.sum(wi) / (np.sum(wi) ** 2 - np.sum(wi ** 2)))

    # 3-level decomposition: variance between papers vs within-paper (between-outcome)
    decomp = {}
    try:
        z = sub.copy()
        md = smf.mixedlm("removal_logit ~ 1", z, groups=z["paper_id"])
        mf = md.fit(reml=True, method="lbfgs")
        var_paper = float(np.asarray(mf.cov_re).ravel()[0])
        var_resid = float(mf.scale)
        tot = var_paper + var_resid
        decomp = {
            "var_between_papers": round(var_paper, 4),
            "var_within_paper_between_outcomes": round(var_resid, 4),
            "icc_paper": round(var_paper / tot, 4) if tot > 0 else None,
            "pct_variance_between_papers": round(100 * var_paper / tot, 1) if tot > 0 else None,
            "_note": "intercept-only multilevel decomposition on logit-removal; "
                     "needs NO sampling-variance imputation (unlike tau^2/I^2/Q above)",
        }
    except Exception as e:  # pragma: no cover - solver edge case
        decomp = {"_error": str(e)}

    return {
        "k_outcomes": k,
        "n_imputed_for_vi": n_impute,
        "Q": round(Q, 3), "df": dfree, "Q_p": round(Qp, 4) if Qp is not None else None,
        "tau2_logit": round(tau2, 4),
        "I2_pct": round(I2, 1),
        "typical_within_var": round(v_typical, 4),
        "pooled_logit_mean": round(ybar, 4),
        "variance_decomposition": decomp,
        "_caveat": "tau^2/I^2/Q are CONDITIONAL on imputed n (0/166 outcomes report "
                   "SD/SE/CI); interpret only with the sensitivity band in "
                   "'heterogeneity_sensitivity'. The variance_decomposition block is "
                   "imputation-free and is the preferred heterogeneity summary.",
    }


def metareg(odf, mods):
    """Multilevel meta-regression: removal_logit ~ mods, random intercept per paper."""
    usable = [m for m in mods if odf[m].notna().sum() >= 20 and odf[m].nunique() >= 2]
    sub = odf[["removal_logit", "paper_id"] + usable].dropna()
    z = sub.copy()
    for c in ["removal_logit"] + usable:
        z[c] = zscore(z[c])
    md = smf.mixedlm("removal_logit ~ " + " + ".join(usable), z, groups=z["paper_id"])
    mf = md.fit(reml=True, method="lbfgs")
    m = len(usable)
    bonf = 0.05 / m
    out = {}
    for x in usable:
        coef, se, p = float(mf.params[x]), float(mf.bse[x]), float(mf.pvalues[x])
        lo, hi = coef - 1.96 * se, coef + 1.96 * se
        out[x] = {"std_coef": round(coef, 4), "se": round(se, 4), "p": round(p, 4),
                  "ci95": [round(lo, 4), round(hi, 4)],
                  "sig_uncorrected": p < 0.05,
                  "sig_bonferroni": p < bonf}
    return {"n_obs": int(sub.shape[0]), "n_papers": int(sub["paper_id"].nunique()),
            "moderators_tested": usable, "bonferroni_alpha": round(bonf, 4),
            "estimator": "REML multilevel (random intercept/paper); approximates pre-registered rma.mv+CR2",
            "paths": out}


def h4b(odf, pdf):
    """H4b: rigor vs removal as DESCRIPTIVE Spearman (pre-registered as descriptive)."""
    prim = odf[odf["is_primary"]].groupby("paper_id").first()
    if len(prim) < 10:
        prim = odf.groupby("paper_id").agg(removal_pct=("removal_pct", "mean"),
                                           rigor=("rigor", "first"))
    merged = prim.reset_index()[["paper_id", "removal_pct", "rigor"]].dropna()
    rho, p = stats.spearmanr(merged["rigor"], merged["removal_pct"])
    r, pr = stats.pearsonr(merged["rigor"], merged["removal_pct"])
    return {"n_papers": int(len(merged)),
            "spearman_rho": round(float(rho), 4), "spearman_p": round(float(p), 4),
            "pearson_r": round(float(r), 4), "pearson_p": round(float(pr), 4),
            "direction": "negative" if rho < 0 else "positive",
            "H4b_supported": bool(rho < 0 and p < 0.05),
            "interpretation": "descriptive only; pre-registered as Spearman rho<0, p<0.05"}


def homogeneity(pdf, odf):
    """Quantify methodological homogeneity of the pool (the substantive reframe)."""
    def entropy(series):
        vc = series.dropna().value_counts(normalize=True)
        return float(-(vc * np.log2(vc)).sum()) if len(vc) else 0.0

    def shannon_max(k):
        return math.log2(k) if k > 1 else 1.0

    out = {}
    # categorical predictors: entropy + dominant share
    for col, k in [("scale_class", 3), ("validates", 3), ("claims", 2)]:
        s = pdf[col].dropna()
        vc = s.value_counts()
        dom = vc.iloc[0] / len(s) if len(s) else np.nan
        out[col] = {"n_unique": int(s.nunique()),
                    "entropy_bits": round(entropy(s), 3),
                    "entropy_normalized": round(entropy(s) / shannon_max(k), 3),
                    "dominant_value_share": round(float(dom), 3),
                    "dist": {str(int(k_)): int(v_) for k_, v_ in vc.sort_index().items()}}
    # rigor: ceiling + range restriction
    rg = pdf["rigor"].dropna()
    out["rigor"] = {"mean": round(float(rg.mean()), 3), "sd": round(float(rg.std(ddof=0)), 3),
                    "min": float(rg.min()), "max_observed": float(rg.max()), "max_possible": 5,
                    "pct_at_or_below_2": round(float((rg <= 2).mean()) * 100, 1),
                    "n_unique": int(rg.nunique()),
                    "ceiling_unused": f"max observed {int(rg.max())} of 5"}
    # removal: CV + ceiling pile-up
    rm = odf.groupby("paper_id")["removal_pct"].mean().dropna()
    out["removal_pct"] = {"mean": round(float(rm.mean()), 2), "sd": round(float(rm.std(ddof=0)), 2),
                          "cv": round(float(rm.std(ddof=0) / rm.mean()), 3) if rm.mean() else None,
                          "pct_ge_90": round(float((rm >= 90).mean()) * 100, 1),
                          "pct_ge_99": round(float((rm >= 99).mean()) * 100, 1)}
    out["_summary"] = ("Pool is methodologically homogeneous: claims constant (100% yes), "
                       "scale + validates dominated by one cell, rigor ceiling-compressed (<=3 of 5), "
                       "removal piled near ceiling. Low predictor variance is why no causal path is "
                       "estimable with power; this homogeneity is itself the P4/P5 finding.")
    return out


def main():
    pdf, odf = build()
    top, rf_info = rf_screen(odf)
    het = heterogeneity(odf, n_impute=3)
    het_band = {f"n={ni}": {k: heterogeneity(odf, n_impute=ni)[k]
                            for k in ("tau2_logit", "I2_pct", "Q", "Q_p")}
                for ni in (2, 3, 5, 10)}
    result = {
        "metric": "P2/§13 meta-regression + H4b descriptive + homogeneity (confirmatory, post OSF lock)",
        "n_pool_papers": int(len(pdf)),
        "n_poolable_outcomes": int(len(odf)),
        "uncertainty_reported_n": 0,
        "_uncertainty_note": "0/166 outcomes report a usable numeric uncertainty value (8 outcomes name SD as the dispersion type but transcribe no number; the rest are silent). A P4/R1 finding; forest + heterogeneity variance is therefore imputed (n per §15 #6).",
        "rf_prescreen": rf_info,
        "rf_top_moderators": top,
        "heterogeneity": het,
        "heterogeneity_sensitivity": het_band,
        "meta_regression": metareg(odf, top),
        "h4b_descriptive": h4b(odf, pdf),
        "homogeneity": homogeneity(pdf, odf),
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 72)
    print(f"P2 / §13 META-REGRESSION + H4b  (pool {len(pdf)}, poolable outcomes {len(odf)})")
    print("=" * 72)
    print(f"\nRF pre-screen (OOB R2={rf_info.get('oob_r2')}, n={rf_info.get('n')}):")
    for r in rf_info.get("ranked", []):
        print(f"    {r['moderator']:16} imp={r['perm_importance']:+.4f} (sd {r['sd']:.4f})")
    mr = result["meta_regression"]
    print(f"\nMeta-regression (REML multilevel, n_obs={mr['n_obs']}, papers={mr['n_papers']}, "
          f"Bonferroni alpha={mr['bonferroni_alpha']}):")
    for x, v in mr["paths"].items():
        flag = "**BONF-SIG**" if v["sig_bonferroni"] else ("*uncorr-sig*" if v["sig_uncorrected"] else "")
        print(f"    {x:16} beta={v['std_coef']:+.3f} p={v['p']:.4f} CI{v['ci95']} {flag}")
    h = result["h4b_descriptive"]
    print(f"\nH4b descriptive (n={h['n_papers']}): Spearman rho={h['spearman_rho']:+.3f} p={h['spearman_p']:.4f} "
          f"({h['direction']}) -> H4b supported? {h['H4b_supported']}")
    hh = result["heterogeneity"]
    vd = hh["variance_decomposition"]
    print(f"\nHETEROGENEITY (logit scale, k={hh['k_outcomes']}, n_imputed={hh['n_imputed_for_vi']}):")
    print(f"    Q={hh['Q']} (df={hh['df']}, p={hh['Q_p']})  tau2={hh['tau2_logit']}  I2={hh['I2_pct']}%  [CONDITIONAL on imputed n]")
    print(f"    sensitivity band I2: " + ", ".join(f"{kk}:{vv['I2_pct']}%" for kk, vv in result['heterogeneity_sensitivity'].items()))
    print(f"    imputation-free decomposition: {vd.get('pct_variance_between_papers')}% variance BETWEEN papers (ICC={vd.get('icc_paper')})")
    hg = result["homogeneity"]
    print("\nHOMOGENEITY (the reframe):")
    print(f"    claims: {hg['claims']['dominant_value_share']*100:.0f}% one value (entropy_norm={hg['claims']['entropy_normalized']})")
    print(f"    scale_class: dominant {hg['scale_class']['dominant_value_share']*100:.0f}%, entropy_norm={hg['scale_class']['entropy_normalized']}")
    print(f"    validates: dominant {hg['validates']['dominant_value_share']*100:.0f}%, entropy_norm={hg['validates']['entropy_normalized']}")
    print(f"    rigor: mean={hg['rigor']['mean']}/5, {hg['rigor']['ceiling_unused']}, {hg['rigor']['pct_at_or_below_2']}% <=2")
    print(f"    removal: mean={hg['removal_pct']['mean']}% CV={hg['removal_pct']['cv']}, {hg['removal_pct']['pct_ge_90']}% >=90%")
    print(f"\nWrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
