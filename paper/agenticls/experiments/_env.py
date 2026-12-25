"""Record the environment an experiment actually ran in.

The pipeline audited in this paper pinned its dependencies in requirements.txt
but never recorded what it ran under, so no committed result file can be tied to
an interpreter or library version. That gap is one of the provenance failures
the paper reports; this module closes it for the paper's own experiments.

Every experiment script writes capture_environment() into its result JSON under
the "environment" key, so each artifact carries its own provenance.
"""

from __future__ import annotations

import importlib.metadata as importlib_metadata
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Libraries whose versions can change a numeric result. Keep this list explicit
# rather than dumping the whole environment: a full pip freeze is noise that
# makes real differences between runs hard to see.
TRACKED_PACKAGES = (
    "numpy",
    "pandas",
    "scipy",
    "scikit-learn",
    "statsmodels",
    "shap",
    "joblib",
    "xgboost",
)

REPO_ROOT = Path(__file__).resolve().parents[3]


def _package_version(name: str) -> str:
    """Installed version of ``name``, or "absent" when it is not installed."""
    try:
        return importlib_metadata.version(name)
    except importlib_metadata.PackageNotFoundError:
        return "absent"


def _git_commit() -> str:
    """Current commit of the repository, or a reason it could not be read.

    Never raises: a missing git, a detached worktree or a non-repository must
    degrade to a recorded reason, not take an experiment down with it.
    """
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"unavailable: {type(exc).__name__}"
    if completed.returncode != 0:
        return "unavailable: git rev-parse failed"
    return completed.stdout.strip() or "unavailable: empty output"


def _git_is_dirty() -> bool | str:
    """Whether the working tree has uncommitted changes.

    A dirty tree means the commit recorded above does not fully describe the
    code that produced the result, so the flag travels with it.
    """
    try:
        completed = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"unavailable: {type(exc).__name__}"
    if completed.returncode != 0:
        return "unavailable: git status failed"
    return bool(completed.stdout.strip())


def capture_environment() -> dict[str, object]:
    """The environment this process is running in, as a JSON-serialisable dict.

    Measured at call time. Nothing here is hand-entered, so a result file can
    never disagree with the environment that produced it.
    """
    return {
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "packages": {name: _package_version(name) for name in TRACKED_PACKAGES},
        "git_commit": _git_commit(),
        "git_dirty": _git_is_dirty(),
    }


if __name__ == "__main__":
    import json

    json.dump(capture_environment(), sys.stdout, indent=2)
    sys.stdout.write("\n")
