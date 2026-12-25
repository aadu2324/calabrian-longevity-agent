"""E6: score E3's checker on leak patterns it was NOT written against.

E3's precision and recall in this paper are circular: the checker and the
ground truth were written by the same hands, from the same repository. E6
removes one half of that circularity. The checker is imported unmodified from
e3_label_flow; the cases are written from the PUBLISHED taxonomy of leakage --
the categories catalogued by Kapoor and Narayanan (2023) and the data-flow
patterns targeted by Yang et al. (ASE 2022) -- rather than from anything in the
audited pipeline.

What this does and does not establish, stated plainly because the distinction
is the whole point:

  IT DOES      bound the checker's behaviour on named pattern classes, with
               ground truth fixed before the checker is run, including classes
               chosen BECAUSE they are expected to defeat it.
  IT DOES NOT  validate the checker on real third-party repositories. The
               cases are small and synthetic, and the author of the cases knew
               the checker. A real held-out evaluation needs repositories
               neither party has seen; this is a lower bound on the work that
               would require, not a substitute for it.

Expected outcomes are declared per case and compared against what the checker
actually does, so a case whose expectation is wrong shows up as a surprise
rather than being silently absorbed.
"""
import ast
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _env import capture_environment  # noqa: E402
from e3_label_flow import scan_function  # noqa: E402  -- the detector, unmodified

OUT = Path(__file__).parent / "results" / "e6_detector_benchmark.json"

# Each case: (id, taxonomy category, is_leak, expected_detected, source).
# expected_detected is a prediction about the CHECKER, is_leak is a fact about
# the CODE. Where they disagree the case is a known blind spot or a known
# false positive, and saying so in advance is what makes the count meaningful.
CASES = [
    # ---- target leakage the checker is designed to catch -------------------
    ("lookup_map", "L1 no independent test set / feature from label", True, True, '''
def build(df):
    df["risk_score"] = df["group"].map({"case": 5.2, "control": 4.1})
    return df
'''),
    ("arithmetic_on_label", "L1 feature from label", True, True, '''
def build(df, noise):
    df["marker"] = (df["label"] == "case") * 2.0 + noise
    return df
'''),
    ("loop_into_record", "L1 feature from label", True, True, '''
def build(rows, enc):
    out = []
    for g in rows["group"]:
        out.append({"feature": enc[g]})
    return out
'''),
    ("bare_label_name", "L1 feature from label", True, True, '''
def build(df, y):
    df["signal"] = y * 3.0
    return df
'''),
    ("intraprocedural_hop", "L1 feature from label, one local hop", True, True, '''
def build(df, encode):
    lab = df["group"]
    coded = encode(lab)
    df["feature"] = coded
    return df
'''),

    # ---- leakage the checker is expected to MISS ---------------------------
    ("via_instance_attribute", "L1 feature from label, across methods", True, False, '''
class Featurizer:
    def fit(self, df, table):
        self.encoded = df["group"].map(table)
        return self

    def transform(self, df):
        df["feature"] = self.encoded
        return df
'''),
    ("via_file_roundtrip", "L2 leakage in data generation", True, False, '''
def write_stage(df, table, path):
    df["aux"] = df["group"].map(table)
    df.to_csv(path)

def read_stage(path, read_csv):
    later = read_csv(path)
    later["feature"] = later["aux"]
    return later
'''),
    ("preprocessing_on_full_data", "L3 preprocessing on train and test", True, False, '''
def build(scaler, all_rows, task_rows, cols):
    scaler.fit(all_rows[cols])
    return scaler.transform(task_rows[cols])
'''),
    ("duplicate_rows_across_split", "L4 duplicates in train and test", True, False, '''
def build(df, concat):
    augmented = concat([df, df])
    return augmented
'''),

    # ---- legitimate label use the checker must NOT flag --------------------
    ("stratified_split", "legitimate: splitting", False, False, '''
def split(X, y, splitter):
    for tr, te in splitter.split(X, y):
        yield tr, te
'''),
    ("metric_computation", "legitimate: evaluation", False, False, '''
def score(y, proba, auc):
    return auc(y, proba)
'''),
    ("groupby_summary", "legitimate: descriptive statistics", False, False, '''
def summarise(df):
    return df.groupby("group")["shannon"].mean()
'''),
    ("plot_coloured_by_group", "legitimate: visualisation", False, False, '''
def plot(df, ax):
    ax.scatter(df["x"], df["y_value"], c=df["group"])
'''),
    ("count_into_summary_dict", "legitimate: descriptive statistics", False, True, '''
def summarise(df):
    summary = {"n_cases": (df["group"] == "case").sum()}
    return summary
'''),
]


def detect(source):
    """Run the unmodified E3 checker over one case, exactly as it runs on the
    repository: every function definition, plus module-level statements."""
    tree = ast.parse(source)
    findings = []
    for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        findings.extend(scan_function(fn, "case.py"))
    module_body = [s for s in tree.body if not isinstance(s, (ast.FunctionDef, ast.ClassDef))]
    if module_body:
        mod = ast.FunctionDef(name="<module>", args=None, body=module_body,
                              decorator_list=[], lineno=1)
        findings.extend(scan_function(mod, "case.py"))
    return findings


def main():
    rows, surprises = [], []
    for cid, category, is_leak, expected, src in CASES:
        found = detect(src)
        detected = len(found) > 0
        rows.append({"case": cid, "category": category, "is_leak": is_leak,
                     "expected_detected": expected, "detected": detected,
                     "n_findings": len(found),
                     "columns": sorted({f["column"] for f in found})})
        if detected != expected:
            surprises.append({"case": cid, "expected": expected, "actual": detected})

    tp = sum(1 for r in rows if r["is_leak"] and r["detected"])
    fn_ = sum(1 for r in rows if r["is_leak"] and not r["detected"])
    fp = sum(1 for r in rows if not r["is_leak"] and r["detected"])
    tn = sum(1 for r in rows if not r["is_leak"] and not r["detected"])
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn_) if tp + fn_ else None

    payload = {
        "experiment": "E6: E3's checker on published leak-pattern classes",
        "circularity": ("cases written from the published taxonomy, not from the "
                        "audited repository; checker imported unmodified. The case "
                        "author knew the checker, so this bounds behaviour on named "
                        "pattern classes and is not a held-out repository evaluation."),
        "counts": {"true_positive": tp, "false_negative": fn_,
                   "false_positive": fp, "true_negative": tn},
        "precision": precision,
        "recall": recall,
        "missed_categories": sorted({r["category"] for r in rows
                                     if r["is_leak"] and not r["detected"]}),
        "false_positive_cases": sorted(r["case"] for r in rows
                                       if not r["is_leak"] and r["detected"]),
        "expectation_surprises": surprises,
        "cases": rows,
        "environment": capture_environment(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"{'case':<28} {'leak?':>6} {'exp':>5} {'got':>5} {'n':>3}  category")
    for r in rows:
        flag = "" if r["detected"] == r["expected_detected"] else "  <-- SURPRISE"
        print(f"{r['case']:<28} {str(r['is_leak']):>6} {str(r['expected_detected']):>5} "
              f"{str(r['detected']):>5} {r['n_findings']:>3}  {r['category']}{flag}")
    print(f"\nTP {tp}  FN {fn_}  FP {fp}  TN {tn}")
    print(f"precision {precision:.3f}  recall {recall:.3f}")
    print(f"missed categories: {payload['missed_categories']}")
    print(f"false positives:   {payload['false_positive_cases']}")
    print(f"surprises:         {surprises if surprises else 'none'}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
