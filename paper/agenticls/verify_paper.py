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
# The pooled counts were deliberately removed: a total over the delta grid is a
# statement about the grid, not about leakage. Assert they are GONE.
check("E2 pooled count '63 of 120' is absent from the paper",
      f"{sig} of {leaked}" not in tex)
check("E2 pooled count 'misses 16 of those 63' is absent from the paper",
      f"misses {miss} of those {sig}" not in tex)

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
# The text now states the src/ count (14) plus "the two entry-point scripts";
# the total it implies is checked against files_scanned further down.
check("E3 no longer states 16 as the src/ file count",
      "16 Python files" not in tex)
check(f"E3 findings count {len(e3['findings'])} stated in text",
      f"it reports {len(e3['findings'])} findings" in tex)

# E3 line count claim must equal the real file length.
#
# The earlier version of this block only checked that the right number appeared
# somewhere and that one known-stale value ("85-line") did not. That is the
# paper's own thesis turned on the verifier: a check is only as wide as what it
# re-reads. It passed while the related-work paragraph still said "93 lines",
# because that number is written with a space rather than a hyphen and so
# matched neither pattern. Enumerate every line-count claim in the paper
# instead, in either form, and require all of them to equal the real length.
e3_lines = len((PAPER / "experiments" / "e3_label_flow.py").read_text(encoding="utf-8").splitlines())
claimed_lines = [int(n) for n in re.findall(r"(\d+)[-\s]lines?\b", tex)]
check(f"the paper states a line count for the checker ({e3_lines} lines)",
      bool(claimed_lines), f"{len(claimed_lines)} claims found")
wrong_lines = sorted({n for n in claimed_lines if n != e3_lines})
check("every line-count claim in the paper matches the real file length",
      not wrong_lines,
      f"file has {e3_lines}; paper also claims " + ", ".join(map(str, wrong_lines))
      if wrong_lines else f"{len(claimed_lines)} claims, all {e3_lines}")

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

# ----------------------------------------------------------------- E4 scope
e4 = json.loads((res / "e4_pipeline_permutation.json").read_text())
check("e4 result file records an environment",
      isinstance(e4.get("environment"), dict) and "packages" in e4["environment"])


def cell(mean, sd):
    return f"${mean:.3f}\\pm{sd:.3f}$"


for row, label in (("full (as published)", "full"),
                   ("drop label lookup (MDS, ILS)", "drop"),
                   ("diversity only", "div")):
    r = e4[row]
    for scope in ("model_scoped", "pipeline_scoped"):
        s = r[scope]
        c = cell(s["perm_auc_mean"], s["perm_auc_std"])
        check(f"E4 {label} {scope} null {c} in Table 5", c in tex, c)
    # p-values as printed in the table, to 3 dp
    for scope, want in (("model_scoped", None), ("pipeline_scoped", None)):
        p = r[scope]["perm_p_value"]
        check(f"E4 {label} {scope} p={p:.3f} in text or table",
              f"{p:.3f}" in tex or f"{p:.2f}" in tex, f"{p:.3f}")

# The headline scope claim: the full feature set must flip from rejecting to not
full4 = e4["full (as published)"]
check("E4 full: model-scoped rejects at 0.05",
      full4["model_scoped"]["perm_p_value"] <= 0.05)
check("E4 full: pipeline-scoped does NOT reject at 0.05",
      full4["pipeline_scoped"]["perm_p_value"] > 0.05)
check("E4 full: pipeline null is lifted above 0.6",
      full4["pipeline_scoped"]["perm_auc_mean"] > 0.6)
drop4 = e4["drop label lookup (MDS, ILS)"]
check("E4 drop: the two scopes agree (lift ~ 0), i.e. route 2 is invisible upstream",
      abs(drop4["null_lift_pipeline_minus_model"]) < 1e-12)
check("paper states the 0.901 lifted null", "0.901" in tex)
check("paper no longer claims structural undetectability",
      "structurally unable" not in tex)
check("paper no longer claims the diagnostics were correctly implemented",
      "all three diagnostics are correctly implemented" not in tex)
check("paper names the third (preprocessing) leak route",
      "scaling fitted outside the task" in tex.lower() or "MinMaxScaler" in tex)

# ------------------------------------------------------- E2 per-delta screen
rows2 = e2["replicates"]
thr = e2["config"]["screen_threshold"]
fires = {}
for delta in e2["config"]["deltas"]:
    sub = [r for r in rows2 if r["delta"] == delta]
    fires[delta] = (sum(1 for r in sub if r["max_single_auc"] >= thr), len(sub))
for delta in (1.5, 2.0, 2.75, 4.0):
    k, n = fires[delta]
    check(f"E2 screen {k}/{n} at delta={delta} stated in text",
          f"{k}/{n} at $\\delta={delta:g}$" in tex or f"{k}/{n}" in tex, f"{k}/{n}")
check("E2 screen never fires below delta=1",
      all(fires[d][0] == 0 for d in (0.0, 0.5, 1.0)))

# ------------------------------------------------- audited-repo derived facts
repo = PAPER.parents[1] / "calabrian-longevity-agent"
n_src = len(list((repo / "src").rglob("*.py")))
n_run = len(list(repo.glob("run_*.py")))
check(f"E3 scan claim: {n_src} src files stated in text",
      f"{n_src} Python files" in tex, f"src has {n_src}")
check(f"E3 scanned total {n_src + n_run} equals files_scanned {e3['files_scanned']}",
      n_src + n_run == e3["files_scanned"])

check("Rampelli attribution now carries a citation", "rampelli2015" in cited)

# ------------------------------------------------------------- E5 scaler scope
e5 = json.loads((res / "e5_scaler_scope.json").read_text())
check("e5 result file records an environment",
      isinstance(e5.get("environment"), dict) and "packages" in e5["environment"])
check("E5 precondition: scaler saw 36 rows, 13 outside the task",
      e5["n_rows_seen_by_published_scaler"] == 36 and e5["n_rows_outside_the_task"] == 13)

disp = e5["feature_displacement_36row_vs_23row"]
for col, claim in (("ils_mds", "0.512"), ("ILS", "0.195")):
    v = disp[col]["max_abs"]
    check(f"E5 displacement {col} max|d|={v:.3f} stated as {claim}",
          f"{v:.3f}" == claim and claim in tex, f"{v:.6f}")
check("E5: the taxon term is unaffected by the scaler frame",
      disp["ils_taxa"]["max_abs"] == 0.0)

# The headline E5 claim: all three protocols agree to 4 dp on every subset.
for name, r in e5["protocols"].items():
    a, b, c = (r["A_as_published_36row_scaling"], r["B_task_rows_only_23row_scaling"],
               r["C_scaler_inside_the_fold"])
    check(f"E5 tree model: A=B=C to 4 dp on '{name}'",
          round(a, 4) == round(b, 4) == round(c, 4), f"{a:.4f}/{b:.4f}/{c:.4f}")
    check(f"E5 '{name}' reports no changed conclusion", r["conclusion_changed"] is False)
check("E5 agrees with E1 on the unleaked subset",
      round(e5["protocols"]["diversity only"]["A_as_published_36row_scaling"], 4)
      == round(e1["diversity only"]["cv_auc"], 4))

# The scale-sensitive counter-demonstration, which is what makes the defect real
lr = e5["protocols"]["diversity only"]["scale_sensitive::logistic regression"]
for key, claim in (("A_as_published_36row_scaling", "0.341"),
                   ("B_task_rows_only_23row_scaling", "0.326"),
                   ("C_scaler_inside_the_fold", "0.311")):
    check(f"E5 logistic regression {key[0]}={claim} stated in text",
          f"{lr[key]:.3f}" == claim and claim in tex, f"{lr[key]:.4f}")
knn = e5["protocols"]["drop label lookup (MDS, ILS)"]["scale_sensitive::k-NN (k=5)"]
check("E5 k-NN drops once the scaler moves inside the fold",
      knn["C_scaler_inside_the_fold"] < knn["A_as_published_36row_scaling"],
      f"{knn['A_as_published_36row_scaling']:.4f} -> {knn['C_scaler_inside_the_fold']:.4f}")
check("paper states the scaler moves no reported number",
      "It moves no reported number" in tex)
check("paper no longer calls Table 1 an unclean evaluation",
      "not a clean evaluation" not in tex)

# -------------------------------------------- artifact index paths must exist
# The appendix states that every path resolves from the repository root. A
# paper arguing that reviewers must read the code cannot ship an index that
# points nowhere, so each entry is checked against the working tree.
repo_root = PAPER.parents[1]
idx_tex = tex_raw.split("label{app:artifacts}")[1].split("end{tabular}")[0]
idx_paths = [m.replace("\\_", "_") for m in re.findall(r"\\texttt\{([^}]+)\}", idx_tex)
             if "/" in m and not m.endswith("/")]
check(f"artifact index lists {len(idx_paths)} paths", len(idx_paths) >= 20, str(len(idx_paths)))
absent = [q for q in idx_paths if not (repo_root / q).exists()]
check("every path in the artifact index exists in the repository",
      not absent, "missing: " + ", ".join(absent) if absent else "all present")
check("the index states both repository prefixes",
      "calabrian-longevity-agent/}" in tex and "paper/agenticls/}" in tex)
check("paper no longer promises supplementary material", "supplementary" not in tex.lower())

# ------------------------------------------------------- E6 detector benchmark
e6 = json.loads((res / "e6_detector_benchmark.json").read_text())
check("e6 result file records an environment",
      isinstance(e6.get("environment"), dict) and "packages" in e6["environment"])
c6 = e6["counts"]
n_leak = c6["true_positive"] + c6["false_negative"]
n_ok = c6["false_positive"] + c6["true_negative"]
check(f"E6 detects {c6['true_positive']} of {n_leak} leaks, as stated",
      f"{c6['true_positive']} of {n_leak}" in tex or
      f"{c6['true_positive']} of the {n_leak}" in tex, f"{c6['true_positive']}/{n_leak}")
check(f"E6 flags {c6['false_positive']} of {n_ok} legitimate uses, as stated",
      f"{c6['false_positive']} of {n_ok}" in tex, f"{c6['false_positive']}/{n_ok}")
check("E6 case total stated as fourteen", n_leak + n_ok == 14 and "ourteen cases" in tex)
check("E6 records the residual circularity", "author knew the checker" in e6["circularity"])
check("paper admits the remaining circularity",
      "author knew the checker" in tex)
check("E6 found the call-argument blind spot",
      not next(r for r in e6["cases"] if r["case"] == "loop_into_record")["detected"])
check("paper reports the call-argument blind spot", 'out.append(' in tex)
check("E6 misses the preprocessing class, i.e. E5's own leak",
      not next(r for r in e6["cases"] if r["case"] == "preprocessing_on_full_data")["detected"])
check("E3's docstring no longer overclaims dict coverage",
      "NOT inspected" in (PAPER / "experiments" / "e3_label_flow.py").read_text(encoding="utf-8"))
n_lines = len((PAPER / "experiments" / "e3_label_flow.py").read_text(encoding="utf-8").splitlines())
check(f"E3 is {n_lines} lines, as stated in the paper", f"{n_lines}-line" in tex, f"{n_lines}")

# ------------------------------------------- E2 at B=1000: resolution control
e2k = json.loads((res / "e2_leakage_sweep_b1000.json").read_text())
check("E2 B=1000 run has 1000 permutations and the same 20 replicates",
      e2k["config"]["n_perm"] == 1000 and e2k["config"]["replicates"] == 20)
idx = lambda d: {(dd, i): r for dd in d["config"]["deltas"]
                 for i, r in enumerate([x for x in d["replicates"] if x["delta"] == dd])}
A, Bk = idx(e2), idx(e2k)
check("E2: all CV AUCs bit-identical across B=100 and B=1000",
      all(A[k]["cv_auc"] == Bk[k]["cv_auc"] for k in A), f"{len(A)} replicates")
check("E2: all single-feature maxima bit-identical across the two runs",
      all(A[k]["max_single_auc"] == Bk[k]["max_single_auc"] for k in A))
alpha = e2["config"]["alpha"]
flips = [k for k in A if (A[k]["perm_p"] <= alpha) != (Bk[k]["perm_p"] <= alpha)]
check(f"E2: {len(flips)} of {len(A)} verdicts flip at B=1000, as stated",
      f"{len(flips)} of {len(A)}" in tex, f"{len(flips)}/{len(A)}")
per_delta_shift = max(
    abs(sum(1 for r in e2["replicates"] if r["delta"] == d and r["perm_p"] <= alpha)
        - sum(1 for r in e2k["replicates"] if r["delta"] == d and r["perm_p"] <= alpha))
    for d in e2["config"]["deltas"])
check("E2: no per-delta count moves by more than one, as stated",
      per_delta_shift <= 1, f"max shift {per_delta_shift}")
check("paper reports the B=1000 control", "B=1000" in tex or "B{=}1000" in tex)

# --------------------------------------------- arXiv metadata must not drift
meta_path = PAPER / "arxiv-metadata.txt"
meta = meta_path.read_text(encoding="utf-8")
meta_flat = re.sub(r"\s+", " ", meta)
n_tab = tex_raw.count("\\begin{table}")
n_fig = tex_raw.count("\\begin{figure}")
check(f"metadata states {n_fig} figures, matching main.tex",
      f"{n_fig} figures" in meta, f"{n_fig}")
check(f"metadata states {n_tab} tables, matching main.tex",
      f"{n_tab} tables" in meta, f"{n_tab}")
m_abs = re.search(r"ABSTRACT  \((\d+) characters[^\n]*\n=+\n\n(.*?)\n\n=+", meta, re.S)
check("metadata abstract block is present and parseable", m_abs is not None)
if m_abs:
    stated, body = int(m_abs.group(1)), " ".join(m_abs.group(2).split())
    check(f"metadata abstract is {len(body)} chars, as stated", len(body) == stated,
          f"stated {stated}, actual {len(body)}")
    check("metadata abstract is within arXiv's 1920-character limit", len(body) <= 1920,
          str(len(body)))
    check("metadata abstract has no split hyphenation from line wrapping",
          "cross- validated" not in body and "multi- omics" not in body)
    tex_abs = " ".join(re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex_raw, re.S)
                       .group(1).split())
    for frag in ("99-line", "0.901", "modest-looking leaks"):
        check(f"abstract and metadata agree on '{frag}'",
              (frag in tex_abs) == (frag in body), frag)

# ------------------------------- code availability must name the public repo
# The paper argues that a leak of this kind is only visible by reading the
# code, so "available on request" would undercut its own thesis. These checks
# hold the named build to the public URL, and hold the anonymous build to not
# leaking it. Deliberately offline: the verifier must not depend on network.
front = (PAPER / "arxiv_front.tex").read_text(encoding="utf-8")
front_flat = re.sub(r"\s+", " ", front)
REPO_URL = "https://github.com/aadu2324/calabrian-longevity-agent"
check("arXiv front matter publishes the repository URL", REPO_URL in front_flat)
check("arXiv front matter no longer defers to the corresponding author",
      "corresponding author on request" not in front_flat)
check("arXiv front matter points at the history-rewrite record",
      "HISTORY-REWRITE.md" in front_flat)
check("arXiv metadata comments carry the same repository URL", REPO_URL in meta_flat)
rewrite_doc = PAPER.parents[1] / "HISTORY-REWRITE.md"
check("the cited history-rewrite record exists in this working tree",
      rewrite_doc.exists(), str(rewrite_doc))
if rewrite_doc.exists():
    rw = rewrite_doc.read_text(encoding="utf-8")
    # Every git_commit recorded in a result file must appear in the mapping
    # table, or a reader checking provenance hits an identifier that resolves
    # to nothing with no explanation.
    # git_commit lives under "environment", not at the top level. Reading the
    # wrong path yields an empty set and an assertion that can never fail, so
    # the count is asserted too.
    recorded = sorted({json.loads(p.read_text()).get("environment", {}).get("git_commit")
                       for p in res.glob("*.json")} - {None})
    check("result files record a provenance commit at all", len(recorded) >= 5,
          f"{len(recorded)} distinct")
    missing = [c for c in recorded if c not in rw]
    check("every recorded git_commit is mapped in HISTORY-REWRITE.md",
          not missing, ", ".join(c[:10] for c in missing))
check("the anonymous build still withholds the repository",
      "withheld here for anonymity" in tex_raw)

print()
print(f"{'ALL CHECKS PASS' if not fails else str(len(fails)) + ' CHECK(S) FAILED'}")
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
