"""E3: a minimal static label-flow check, run on the audited repository.

Intraprocedural taint analysis over the Python AST. A value is tainted if it
reads a label: a name in LABEL_NAMES, or a subscript/attribute whose key is a
label column (e.g. df["group"], df.group). Taint propagates through assignment
and for-loop targets. A finding is a write of a tainted value into a data column
or record field (df["x"] = ..., row["x"] = ...) whose key is not itself a
label column, or into a dict literal ON THE RIGHT-HAND SIDE OF AN ASSIGNMENT
({"x": ...}). A dict literal built inside a call argument, as in
out.append({"x": enc[g]}), is NOT inspected -- E6 found this blind spot by
testing the checker on patterns it was not written against, and it is reported
rather than patched, because the committed finding set in this paper's results
was produced by the checker as it stands. Findings are printed for manual
classification.

Run from the pipeline repository root:  python ../paper/agenticls/experiments/e3_label_flow.py
"""
import ast
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _env import capture_environment  # noqa: E402

LABEL_NAMES = {"group", "groups", "age_group", "label", "labels", "y"}
LABEL_KEYS = {"group", "age_group", "label"}
OUT = Path(__file__).parent / "results" / "e3_label_flow.json"


def str_key(node):
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
        return node.slice.value if isinstance(node.slice.value, str) else None
    return None


def reads_label(node, tainted):
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and (sub.id in LABEL_NAMES or sub.id in tainted):
            return True
        if str_key(sub) in LABEL_KEYS:
            return True
        if isinstance(sub, ast.Attribute) and sub.attr in LABEL_KEYS:
            return True
    return False


def target_names(target):
    return {n.id for n in ast.walk(target) if isinstance(n, ast.Name)}


def scan_function(fn, path):
    tainted, findings = set(), []
    for node in ast.walk(fn):
        if isinstance(node, ast.For) and reads_label(node.iter, tainted):
            tainted |= target_names(node.target)
        if not isinstance(node, (ast.Assign, ast.AugAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if not reads_label(node.value, tainted):
            continue
        for t in targets:
            if isinstance(t, ast.Name):
                tainted.add(t.id)
            key = str_key(t)
            if isinstance(t, ast.Subscript) and key not in LABEL_KEYS:
                findings.append({"file": path, "line": node.lineno, "function": fn.name,
                                 "column": key or ast.unparse(t.slice)})
        if isinstance(node.value, ast.Dict):
            for k, v in zip(node.value.keys, node.value.values):
                if isinstance(k, ast.Constant) and k.value not in LABEL_KEYS and reads_label(v, tainted):
                    findings.append({"file": path, "line": v.lineno, "function": fn.name, "column": k.value})
    return findings


def main():
    files = sorted(Path("src").rglob("*.py")) + sorted(Path(".").glob("run_*.py"))
    findings = []
    for f in files:
        # encoding is explicit: Path.read_text() defaults to the locale codec,
        # which cannot decode this repository's UTF-8 sources on a cp1252 host.
        tree = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
        for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.Module))):
            if isinstance(fn, ast.Module):
                fn = ast.FunctionDef(name="<module>", args=None, body=[
                    s for s in tree.body if not isinstance(s, (ast.FunctionDef, ast.ClassDef))],
                    decorator_list=[], lineno=1)
            # as_posix() keeps findings host-independent: str() emits backslashes
            # on Windows, which makes the artifact differ from run to run by OS.
            findings.extend(scan_function(fn, f.as_posix()))
    unique = {(x["file"], x["line"], x["column"]): x for x in findings}
    result = {"environment": capture_environment(), "files_scanned": len(files), "findings": list(unique.values())}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
