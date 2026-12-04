"""Golden dataset loader. One JSON file per case in backend/evals/cases (synthetic, fictional projects only)."""
import json
from pathlib import Path

EVALS_DIR = Path(__file__).resolve().parents[3] / "evals"
REQUIRED = ("id", "old", "new", "departments", "expected_changes")


def load_cases(directory=None):
    directory = Path(directory) if directory else EVALS_DIR / "cases"
    cases = []
    for path in sorted(directory.glob("*.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        missing = [k for k in REQUIRED if k not in case]
        if missing:
            raise ValueError(f"{path.name}: missing keys {missing}")
        case.setdefault("must_not_report", [])
        case.setdefault("tags", [])
        case.setdefault("injection", False)
        cases.append(case)
    if len({c["id"] for c in cases}) != len(cases):
        raise ValueError("duplicate case ids")
    return cases


def load_thresholds(path=None):
    path = Path(path) if path else EVALS_DIR / "thresholds.json"
    return json.loads(path.read_text(encoding="utf-8"))
