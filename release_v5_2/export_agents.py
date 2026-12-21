import json, sys, numpy as np
from scipy.stats import pearsonr
import coupling_sweep as cs
from engine_v2 import SimConfig, run_sim
cfg = SimConfig()
prng = np.random.default_rng(cs.PARAM_SEED)
rows = []
summ = json.load(open("results/coupling_sweep.json"))
for li, r in enumerate(cs.LEVELS):
    P = cs.draw_params(r, cs.N_AGENTS, prng)
    A = []; B = []
    for i in range(cs.N_AGENTS):
        spec = cs.agent_spec(*P[i], cfg)
        sa = cs.RUN_SEED + li * 10_000_000 + 2 * i
        a = cs.metrics(run_sim(spec, cfg, sa)); b = cs.metrics(run_sim(spec, cfg, sa + 1))
        A.append(a); B.append(b)
        rows.append([r, i + 1, sa, sa + 1, *P[i].tolist(), *a, *b])
    A = np.array(A); B = np.array(B)
    for k, n in enumerate(cs.NAMES):
        rel = pearsonr(A[:, k], B[:, k])[0]
        assert abs(rel - summ["levels"][str(r)]["metrics"][n]["reliability"]) < 1e-12, (r, n)
json.dump(rows, open("results/coupling_sweep_agents.json", "w"))
print("rows", len(rows), "reliabilities match saved results")
