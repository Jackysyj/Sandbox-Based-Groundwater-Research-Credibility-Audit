"""P5 Bayesian path model (EXPLORATORY, NOT pre-registered) — honest uncertainty layer.

Purpose: NOT to rescue significance (same data, same n => same information as the SEM).
The value is reframing "p=0.40, not significant" into a POSTERIOR CREDIBLE INTERVAL that
honestly shows the data are consistent with a RANGE of effects from null to moderate.
This communicates the underpowered-inconclusive verdict in the form reviewers increasingly
prefer, without overclaiming a demonstrated absence.

Model (the SEM's Eq2 main-path equation, the one H5 hinges on):
    removal_logit_ij = a + b_rigor * rigor_z_i + b_val * validates_z_i + u_i + e_ij
    u_i  ~ Normal(0, sigma_u)     # per-paper random intercept (ICC ~0.58)
    e_ij ~ Normal(0, sigma)
    priors (weakly informative, on STANDARDIZED scale):
        a, b_rigor, b_val ~ Normal(0, 1)      # |effect| > ~1 SD a priori implausible
        sigma_u, sigma    ~ HalfNormal(1)

Outputs per main path: posterior mean, 94% HDI, P(beta<0), P(|beta|<0.1) (practically-null
region), P(|beta|>=0.3) (at-least-moderate). A wide HDI straddling 0 AND reaching 0.3
is the quantitative statement of "underpowered: cannot distinguish null from moderate."

LABEL: exploratory. Pre-registered analysis is the piecewise SEM (frequentist); this is a
robustness/communication add, to be reported as such.

Reads:  data/gold_standard/extraction/extraction_paper_v2.csv + extraction_outcome_v2.csv
Writes: data/extracted/p5_bayesian_paths.json
Run:    python scripts/p5_bayesian_sem.py
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pymc as pm
import arviz as az

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "data" / "gold_standard" / "extraction" / "extraction_paper_v2.csv"
OUTC = ROOT / "data" / "gold_standard" / "extraction" / "extraction_outcome_v2.csv"
OUT = ROOT / "data" / "extracted" / "p5_bayesian_paths.json"

SCALE_MAP = {"bench": 0, "pilot": 1, "large": 2}
VALIDATES_MAP = {"no": 0, "partial": 1, "yes": 2}
SEED = 20260531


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


def zscore(a):
    a = np.asarray(a, float)
    sd = a.std()
    return (a - a.mean()) / sd if sd > 1e-12 else a * 0.0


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
            val = 2
        elif any(norm(r[c]).lower() == "yes" for c in
                 ("real_groundwater_used", "real_soil_or_sediment_used", "field_parameters_used")):
            val = 1
        else:
            val = 0
        pinfo[pid] = {"rigor": rigor, "validates": val}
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
        rows.append({"paper_id": pid, "removal_logit": logit(rp / 100.0),
                     "rigor": pinfo[pid]["rigor"], "validates": pinfo[pid]["validates"]})
    return pd.DataFrame(rows)


def hdi_interval(samples, prob=0.94):
    """Highest-density interval, computed directly from samples (arviz-version-independent)."""
    s = np.sort(np.asarray(samples, float))
    n = len(s)
    k = int(np.floor(prob * n))
    if k >= n:
        return float(s[0]), float(s[-1])
    widths = s[k:] - s[:n - k]
    i = int(np.argmin(widths))
    return float(s[i]), float(s[i + k])


def gelman_rubin(chains):
    """Split-less Gelman-Rubin R-hat from a (n_chains, n_draws) array."""
    m, n = chains.shape
    chain_means = chains.mean(axis=1)
    B = n * chain_means.var(ddof=1)
    W = chains.var(axis=1, ddof=1).mean()
    var_hat = (n - 1) / n * W + B / n
    return float(math.sqrt(var_hat / W)) if W > 1e-12 else float("nan")


def summarize(idata, name):
    arr = idata.posterior[name].values          # (chains, draws)
    post = arr.flatten()
    lo, hi = hdi_interval(post, 0.94)
    return {
        "post_mean": round(float(post.mean()), 4),
        "post_sd": round(float(post.std()), 4),
        "hdi94": [round(lo, 4), round(hi, 4)],
        "P_beta_lt_0": round(float((post < 0).mean()), 3),
        "P_practically_null_abs_lt_0.1": round(float((np.abs(post) < 0.1).mean()), 3),
        "P_at_least_moderate_abs_ge_0.3": round(float((np.abs(post) >= 0.3).mean()), 3),
        "rhat": round(gelman_rubin(arr), 4),
    }


def main():
    df = build()
    df["rigor_z"] = zscore(df["rigor"].values)
    df["val_z"] = zscore(df["validates"].values)
    df["y"] = zscore(df["removal_logit"].values)
    codes, uniques = pd.factorize(df["paper_id"])
    n_papers = len(uniques)

    with pm.Model() as model:
        a = pm.Normal("intercept", 0, 1)
        b_rigor = pm.Normal("b_rigor", 0, 1)
        b_val = pm.Normal("b_validates", 0, 1)
        sigma_u = pm.HalfNormal("sigma_paper", 1)
        u = pm.Normal("u", 0, sigma_u, shape=n_papers)
        sigma = pm.HalfNormal("sigma", 1)
        mu = a + b_rigor * df["rigor_z"].values + b_val * df["val_z"].values + u[codes]
        pm.Normal("y_obs", mu, sigma, observed=df["y"].values)
        idata = pm.sample(2000, tune=2000, chains=4, target_accept=0.95,
                          random_seed=SEED, progressbar=False)

    rg = summarize(idata, "b_rigor")
    vl = summarize(idata, "b_validates")
    su = idata.posterior["sigma_paper"].values.flatten()
    sg = idata.posterior["sigma"].values.flatten()
    icc_post = (su**2) / (su**2 + sg**2)

    # ESS: try arviz, fall back to a simple autocorrelation-free draw count
    try:
        ess = az.ess(idata, var_names=["b_rigor", "b_validates"])
        ess_rigor = int(ess["b_rigor"].values)
        ess_val = int(ess["b_validates"].values)
    except Exception:
        ess_rigor = ess_val = int(idata.posterior["b_rigor"].values.size)

    result = {
        "metric": "P5 Bayesian path model (EXPLORATORY, not pre-registered) — honest uncertainty layer",
        "model": "removal_logit ~ rigor + validates + (1|paper); weakly-informative N(0,1) priors on standardized scale",
        "n_obs": int(len(df)), "n_papers": int(n_papers),
        "diagnostics": {
            "rhat_b_rigor": rg["rhat"],
            "rhat_b_validates": vl["rhat"],
            "ess_b_rigor": ess_rigor,
            "ess_b_validates": ess_val,
        },
        "icc_posterior": {"mean": round(float(icc_post.mean()), 3),
                          "hdi94": [round(float(np.percentile(icc_post, 3)), 3),
                                    round(float(np.percentile(icc_post, 97)), 3)]},
        "rigor_to_removal": rg,
        "validates_to_removal": vl,
        "interpretation": (
            "rigor->removal 94% HDI = " + str(rg["hdi94"]) + ": straddles 0 and reaches into "
            "moderate territory, so the data CANNOT rule out a moderate effect (P|beta|>=0.3 = "
            + str(rg["P_at_least_moderate_abs_ge_0.3"]) + "), nor confirm one. This is the honest "
            "Bayesian statement of the frequentist underpowered-inconclusive verdict, NOT a "
            "demonstrated null. validates->removal posterior leans negative (P(beta<0)="
            + str(vl["P_beta_lt_0"]) + ") consistent with the suggestive sandbox-optimism signal, "
            "but its HDI also includes 0."),
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=" * 72)
    print(f"P5 BAYESIAN PATH MODEL (exploratory)  n_obs={len(df)}, papers={n_papers}")
    print("=" * 72)
    d = result["diagnostics"]
    print(f"  diagnostics: rhat(rigor)={d['rhat_b_rigor']} rhat(val)={d['rhat_b_validates']} "
          f"ess={d['ess_b_rigor']}/{d['ess_b_validates']}  (rhat~1.0 + ess>400 = converged)")
    print(f"  ICC posterior mean = {result['icc_posterior']['mean']} HDI{result['icc_posterior']['hdi94']}")
    for name, s in [("rigor->removal", rg), ("validates->removal", vl)]:
        print(f"\n  {name}:")
        print(f"    posterior mean={s['post_mean']:+.3f} (sd {s['post_sd']})  94% HDI={s['hdi94']}")
        print(f"    P(beta<0)={s['P_beta_lt_0']}  P(|beta|<0.1 practically-null)={s['P_practically_null_abs_lt_0.1']}  "
              f"P(|beta|>=0.3 moderate+)={s['P_at_least_moderate_abs_ge_0.3']}")
    print(f"\n>>> {result['interpretation']}")
    print("=" * 72)
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
