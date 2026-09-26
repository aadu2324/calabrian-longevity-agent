"""Plot E2 from experiments/results/e2_leakage_sweep.json (no new statistics)."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
d = json.loads((HERE / "results" / "e2_leakage_sweep.json").read_text())
s = d["summary"]
x = [r["delta"] for r in s]
fig, ax = plt.subplots(figsize=(4.6, 2.6))
ax.plot(x, [r["frac_perm_significant"] for r in s], "o-", color="#1f5fa8", label="permutation test significant ($p\\leq0.05$)")
ax.plot(x, [r["frac_screen_fires"] for r in s], "s--", color="#c2410c", label="single-feature screen fires (AUC$\\geq$0.95)")
ax.plot(x, [r["mean_cv_auc"] for r in s], "^:", color="#555555", label="mean CV AUC")
ax.axvline(2.75, color="#999999", lw=0.8)
ax.text(2.8, 0.05, "audited\nleak", fontsize=7, color="#555555")
ax.set_xlabel("leakage strength $\\delta$ (feature $=\\delta y+\\mathcal{N}(0,1)$)", fontsize=8)
ax.set_ylabel("fraction / AUC", fontsize=8)
ax.set_ylim(-0.03, 1.05)
ax.tick_params(labelsize=7)
ax.legend(fontsize=6.5, frameon=False, loc="upper left")
fig.tight_layout()
fig.savefig(HERE.parent / "figures" / "e2_sweep.pdf", metadata={"Creator": None, "Producer": None})
