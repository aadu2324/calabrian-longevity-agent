"""Independent verification of the AgenticLS paper: citations and claims.

Deliberately re-derives everything from main.tex, references.bib, main.bbl and
the result JSONs. Nothing is compared against a literal copied from the code
that produced it.
"""
import json
import re
import sys
from pathlib import Path

PAPER = Path(__file__).resolve().parent
tex_raw = (PAPER / "main.tex").read_text(encoding="utf-8")
# Normalise whitespace: LaTeX hard-wraps source lines, so a phrase that renders
# on one line in the PDF can straddle a newline here. Substring tests against
# the raw text silently fail on exactly the claims we most want to check.
tex = re.sub(r"\s+", " ", tex_raw)
bib = (PAPER / "references.bib").read_text(encoding="utf-8")
bbl_path = PAPER / "main.bbl"
bbl = bbl_path.read_text(encoding="utf-8") if bbl_path.exists() else ""

fails = []
def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{detail}]" if detail and not ok else ""))
    if not ok:
        fails.append(name)

# ---------------------------------------------------------------- citations
cited = set()
for m in re.finditer(r"\\cite[a-zA-Z]*\s*(?:\[[^\]]*\])*\s*\{([^}]*)\}", tex):
    for k in m.group(1).split(","):
        if k.strip():
            cited.add(k.strip())
defined = set(re.findall(r"^@\w+\{([^,]+),", bib, re.M))

print(f"-- citations: {len(cited)} cited, {len(defined)} defined in bib")
missing = sorted(cited - defined)
check("every cited key is defined in references.bib", not missing, str(missing))

if bbl:
    in_bbl = set(re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}", bbl))
    not_in_bbl = sorted(cited - in_bbl)
    check("every cited key resolved into main.bbl", not not_in_bbl, str(not_in_bbl))
    check(f"bbl entry count equals cited count ({len(in_bbl)} vs {len(cited)})",
          len(in_bbl) == len(cited), f"bbl={len(in_bbl)} cited={len(cited)}")

orphans = sorted(defined - cited)
print(f"-- uncited bib entries ({len(orphans)}): {orphans}")

# the five added for Related Work must all actually be cited
for key in ("luo2025automate", "paul2026reproducible", "yang2022leakage",
            "korkmaz2026bioleak", "vangala2025dependency"):
    check(f"new citation used in text: {key}", key in cited)

# ------------------------------------------------------------------- claims
res = PAPER / "experiments" / "results"
e0 = json.loads((res / "e0_reexecute.json").read_text())
e1 = json.loads((res / "e1_ablation.json").read_text())
e2 = json.loads((res / "e2_leakage_sweep.json").read_text())
e3 = json.loads((res / "e3_label_flow.json").read_text())

# E0: paper claims every artifact reproduces exactly
all_match = all(v["match"] for v in e0["files"].values())
all_zero = all(v["max_abs_diff"] == 0.0 for v in e0["files"].values())
check("E0 artifact claim: all five files match", all_match)
check("E0 artifact claim: all max_abs_diff are 0.0", all_zero)
check("E0 text says 'reproduces every artifact exactly'",
      "reproduces every artifact exactly" in tex)

# E2: counts quoted in abstract and body must come from the artifact
joint = e2["joint"]
leaked = sum(x["n"] for x in joint if x["delta"] > 0)
sig = sum(x["perm_sig"] for x in joint if x["delta"] > 0)
miss = sum(x["perm_sig_screen_silent"] for x in joint if x["delta"] > 0)
print(f"-- E2 recomputed from replicates: leaked={leaked} sig={sig} screen_silent={miss}")
check(f"E2 '{sig} of {leaked}' appears in text", f"{sig} of {leaked}" in tex)
check(f"E2 'misses {miss} of those {sig}' appears in text",
      f"misses {miss} of those {sig}" in tex)

# recompute the joint counts straight from the replicate rows, not the summary
rows = e2["replicates"]
alpha = e2["config"]["alpha"]
thr = e2["config"]["screen_threshold"]
rec_sig = sum(1 for r in rows if r["delta"] > 0 and r["perm_p"] <= alpha)
rec_miss = sum(1 for r in rows if r["delta"] > 0 and r["perm_p"] <= alpha
               and r["max_single_auc"] < thr)
check(f"E2 sig recomputed from raw replicates == {sig}", rec_sig == sig, f"{rec_sig}")
check(f"E2 screen-silent recomputed from raw replicates == {miss}", rec_miss == miss, f"{rec_miss}")

# E2 at the audited strength: paper says 20/20 validated, screen fires 17/20
at275 = [r for r in rows if r["delta"] == 2.75]
v275 = sum(1 for r in at275 if r["perm_p"] <= alpha)
s275 = sum(1 for r in at275 if r["max_single_auc"] >= thr)
check("E2 at delta=2.75 validates 20/20", v275 == 20 and len(at275) == 20, f"{v275}/{len(at275)}")
check("E2 at delta=2.75 screen fires 17/20", s275 == 17, f"{s275}/20")
check("text states 'fires on 17/20'", "17/20" in tex)

# E3: files scanned and findings
check(f"E3 files_scanned {e3['files_scanned']} stated in text",
      f"{e3['files_scanned']} Python files" in tex)
check(f"E3 findings count {len(e3['findings'])} stated in text",
      f"it reports {len(e3['findings'])} findings" in tex)

# E3 line count claim must equal the real file length
e3_lines = len((PAPER / "experiments" / "e3_label_flow.py").read_text(encoding="utf-8").splitlines())
check(f"E3 line-count claim matches file ({e3_lines} lines)",
      f"{e3_lines}-line" in tex, f"file has {e3_lines} lines")
check("no stale 85-line claim", "85-line" not in tex)

# E1 table cells must match the artifact to 3 dp
def r3(x):
    return f"{x:.3f}"
for row, label in (("full (as published)", "full"),
                   ("drop label lookup (MDS, ILS)", "drop"),
                   ("diversity only", "div")):
    v = e1[row]
    cell = f"${r3(v['perm_auc_mean'])}\\pm{r3(v['perm_auc_std'])}$"
    check(f"E1 {label} perm cell {cell} in table", cell in tex, cell)

# environment blocks present in every result file
for name, d in (("e0", e0), ("e1", e1), ("e2", e2), ("e3", e3)):
    env = d.get("environment")
    check(f"{name} result file records an environment", isinstance(env, dict) and "packages" in env)

# every version number the paper states must match the recorded environment
env = e2["environment"]
stated = {
    "Python 3.12.7": env["python"] == "3.12.7",
    "NumPy 1.26.4": env["packages"]["numpy"] == "1.26.4",
    "pandas 2.2.3": env["packages"]["pandas"] == "2.2.3",
    "scipy 1.16.0": env["packages"]["scipy"] == "1.16.0",
    "scikit-learn 1.8.0": env["packages"]["scikit-learn"] == "1.8.0",
    "statsmodels 0.14.6": env["packages"]["statsmodels"] == "0.14.6",
    "shap 0.51.0": env["packages"]["shap"] == "0.51.0",
}
for s, ok_env in stated.items():
    check(f"measured env claim '{s}': in text and matches artifact",
          s in tex and ok_env, f"in_text={s in tex} matches={ok_env}")

# pins quoted in the paper must match requirements.txt
reqs = (PAPER.parents[1] / "calabrian-longevity-agent" / "requirements.txt").read_text(encoding="utf-8")
pins = dict(re.findall(r"^([A-Za-z0-9_.\-]+)==([0-9][^\s]*)$", reqs, re.M))
for pkg, ver in (("numpy", "1.26.4"), ("pandas", "2.2.2"), ("scipy", "1.13.0"),
                 ("scikit-learn", "1.4.2"), ("statsmodels", "0.14.2"), ("shap", "0.45.1")):
    check(f"pin quoted for {pkg} {ver} matches requirements.txt",
          pins.get(pkg) == ver and ver in tex, f"req={pins.get(pkg)} in_text={ver in tex}")

print()
print(f"{'ALL CHECKS PASS' if not fails else str(len(fails)) + ' CHECK(S) FAILED'}")
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
