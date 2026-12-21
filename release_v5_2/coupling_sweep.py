"""coupling_sweep.py - coupled-capability sensitivity analysis for Section 3.5 / Table S9.

Extends the nonredundancy() population of run_simulations.py by driving the four
generator parameters (p, g, m, s) from a shared latent capability through a
Gaussian copula, so every parameter keeps its original uniform marginal while
the pairwise latent correlation r takes the values 0, .3, .6, .9.

Each agent is administered twice with independent seeds (replicates A and B).
Reliability is the A-B correlation across agents (parallel forms, full length).
Predictability is the cross-validated R^2 of each metric from the other four,
all measured in replicate A. Unique reliable variance is gap = rel - R^2.

Prespecified redundancy criterion: a metric is practically redundant at a given
coupling level when the upper 95% bootstrap bound of its gap is below 0.10.
This is predictive redundancy within the simulated population only; it does not
bear on the formal nonrecoverability result (Proposition 4).

Output: results/coupling_sweep.json. No existing file is modified.
"""
from __future__ import annotations
import json, os, sys, time, warnings
import numpy as np
from scipy.stats import norm, spearmanr, pearsonr
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.preprocessing import SplineTransformer, PolynomialFeatures, StandardScaler
from sklearn.pipeline import make_pipeline, FeatureUnion
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import KFold, cross_val_predict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine_v2 import SimConfig, run_sim, make_spec

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
SEED = 42
PARAM_SEED = SEED + 9_000_000
RUN_SEED = SEED + 9_500_000
LEVELS = [0.0, 0.3, 0.6, 0.9]
N_AGENTS = 2000
B_REL = 1000
B_GAP = 200
FOLDS = 10
THRESH = 0.10
NAMES = ["B_min", "V_eff", "C2", "R", "U"]
PNAMES = ["p", "g", "m", "s"]
RANGES = [(0.30, 0.98), (0.0, 1.0), (0.0, 0.8), (-0.3, 1.0)]


def draw_params(r, n, rng):
    theta = rng.standard_normal(n)
    eps = rng.standard_normal((n, 4))
    z = np.sqrt(r) * theta[:, None] + np.sqrt(1.0 - r) * eps
    u = norm.cdf(z)
    lo = np.array([a for a, _ in RANGES]); hi = np.array([b for _, b in RANGES])
    return lo + (hi - lo) * u


def agent_spec(p, g, m, s, cfg):
    base_a = 0.25
    ah = float(np.clip(base_a + 0.5 * s, 0, 1)); ae = float(np.clip(base_a - 0.2 * s, 0, 1))
    return make_spec("compositional", p_single=p, p_train=p, p_heldout=1 / cfg.K + g * (p - 1 / cfg.K),
                     repair_policy=(1 - m, m, 0.0, 0.0), abstain_hard=ah, abstain_easy=ae)


def metrics(res):
    return [res.b_min, res.veff[0.80], res.c2, res.r, res.u]


def models():
    lin = make_pipeline(StandardScaler(), LinearRegression())
    feats = FeatureUnion([("spline", SplineTransformer(n_knots=5, degree=3)),
                          ("pairwise", PolynomialFeatures(degree=2, interaction_only=True, include_bias=False))])
    spl = make_pipeline(StandardScaler(), feats, RidgeCV(alphas=np.logspace(-3, 3, 13)))
    return {"linear": lin, "spline_interaction": spl}


def cv_r2(model, X, y, seed):
    kf = KFold(FOLDS, shuffle=True, random_state=seed)
    pred = cross_val_predict(model, X, y, cv=kf)
    return 1.0 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)


def best_r2(X, y, seed):
    out = {k: float(cv_r2(m, X, y, seed)) for k, m in models().items()}
    return max(out.values()), out


def analyse(A, B, seed):
    res = {}
    rng = np.random.default_rng(seed)
    n = len(A)
    for k, name in enumerate(NAMES):
        others = [j for j in range(5) if j != k]
        X, y = A[:, others], A[:, k]
        rel = float(pearsonr(A[:, k], B[:, k])[0])
        r2, per_model = best_r2(X, y, seed)
        hgb = float(cv_r2(HistGradientBoostingRegressor(random_state=seed), X, y, seed))
        rel_bs = []
        for _ in range(B_REL):
            idx = rng.integers(0, n, n)
            rel_bs.append(pearsonr(A[idx, k], B[idx, k])[0])
        gap_bs = []
        for b in range(B_GAP):
            idx = rng.integers(0, n, n)
            rb = pearsonr(A[idx, k], B[idx, k])[0]
            r2b, _ = best_r2(X[idx], y[idx], seed + b + 1)
            gap_bs.append(rb - r2b)
        gap = rel - r2
        lo, hi = np.percentile(gap_bs, [2.5, 97.5])
        res[name] = dict(reliability=rel, reliability_ci=[float(x) for x in np.percentile(rel_bs, [2.5, 97.5])],
                         r2_best=r2, r2_by_model=per_model, r2_gradient_boosting=hgb,
                         gap=float(gap), gap_ci=[float(lo), float(hi)],
                         redundant=bool(hi < THRESH))
    return res


def main():
    t0 = time.time()
    cfg = SimConfig()
    prng = np.random.default_rng(PARAM_SEED)
    out = dict(design=dict(levels=LEVELS, n_agents=N_AGENTS, replicates=2, allocation=cfg.allocation(),
                           copula="z_k = sqrt(r)*theta + sqrt(1-r)*eps_k; parameter = lo + (hi-lo)*Phi(z_k)",
                           ranges=dict(zip(PNAMES, RANGES)), folds=FOLDS, b_reliability=B_REL, b_gap=B_GAP,
                           redundancy_rule="upper 95% bound of (reliability - best CV R^2) < 0.10",
                           seeds=dict(param=PARAM_SEED, run=RUN_SEED)),
               levels={})
    for li, r in enumerate(LEVELS):
        P = draw_params(r, N_AGENTS, prng)
        A, B = [], []
        for i in range(N_AGENTS):
            spec = agent_spec(*P[i], cfg)
            sa = RUN_SEED + li * 10_000_000 + 2 * i
            A.append(metrics(run_sim(spec, cfg, sa)))
            B.append(metrics(run_sim(spec, cfg, sa + 1)))
        A = np.array(A, float); B = np.array(B, float)
        ok = ~(np.isnan(A).any(1) | np.isnan(B).any(1))
        A, B, Pk = A[ok], B[ok], P[ok]
        prho = spearmanr(Pk).correlation
        mrho = spearmanr(A).correlation
        lvl = dict(n_used=int(ok.sum()), n_dropped_nan=int((~ok).sum()),
                   param_spearman=np.round(prho, 4).tolist(), metric_spearman=np.round(mrho, 4).tolist(),
                   param_marginal_means=dict(zip(PNAMES, np.round(Pk.mean(0), 4).tolist())),
                   metrics=analyse(A, B, SEED + li))
        out["levels"][str(r)] = lvl
        print(f"r={r}: n={lvl['n_used']}  ({time.time() - t0:.0f}s)")
        for name in NAMES:
            m = lvl["metrics"][name]
            print(f"  {name:6s} rel={m['reliability']:.3f}  R2={m['r2_best']:.3f}  gap={m['gap']:.3f} "
                  f"[{m['gap_ci'][0]:.3f},{m['gap_ci'][1]:.3f}]  redundant={m['redundant']}")
    out["seconds"] = time.time() - t0
    with open(os.path.join(OUT, "coupling_sweep.json"), "w") as f:
        json.dump(out, f, indent=1)
    print("  -> results/coupling_sweep.json")


if __name__ == "__main__":
    warnings.filterwarnings("ignore")
    main()
