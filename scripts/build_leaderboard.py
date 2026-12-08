#!/usr/bin/env python3
"""Build leaderboard_data.json from per-model report files in reports/.

Each file in reports/ is one model's evaluation report. Reports in the
website's native schema (info / clustering / classification) are passed
through unchanged; reports in the benchmark codebase's full-report format
are converted by an adapter. The output is the single JSON file the
leaderboard page fetches.

Run from anywhere:  python3 scripts/build_leaderboard.py
Exit code is nonzero on any malformed report, so CI fails loudly instead
of publishing a broken leaderboard.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT / "reports"
OUT_PATH = ROOT / "leaderboard_data.json"

# Metric blocks the website's tables render. Every entry must provide all
# of them (use "-" for a metric a model genuinely lacks).
CLUSTERING_METHODS = {"kmeans": ("nmi", "ari", "f1"), "ward": ("nmi", "ari", "f1")}
CLASSIFIER_METRICS = ("accuracy", "recall", "precision", "f1")
CLASSIFIERS = ("mlp", "knn", "logistic", "rf")

DEFAULT_ORDER = 500  # reports without an explicit info.order sort after curated rows


def adapt_native(report):
    """Report already in the website schema: pass through."""
    return report


def adapt_benchmark_report(report):
    """Adapter for the benchmark codebase's full JSON report format.

    TODO: implement once the report format is finalized. Map the full
    report onto the website schema:
        {
          "info": {"name", "size", "date", "type", "link"?, "order"?},
          "clustering": {"kmeans": {nmi, ari, f1}, "ward": {...}},
          "classification": {"mlp": {accuracy, recall, precision, f1},
                              "knn": ..., "logistic": ..., "rf": ...}
        }
    """
    raise ValueError(
        "benchmark full-report format not implemented yet; "
        f"got top-level keys {sorted(report.keys())}"
    )


def adapt(report):
    if {"info", "clustering", "classification"} <= report.keys():
        return adapt_native(report)
    return adapt_benchmark_report(report)


def validate(entry, path):
    errors = []
    info = entry.get("info", {})
    if not info.get("name"):
        errors.append("info.name is missing or empty")
    if info.get("type") not in ("baseline", "tsfm"):
        errors.append(f"info.type must be 'baseline' or 'tsfm', got {info.get('type')!r}")
    for method, metrics in CLUSTERING_METHODS.items():
        block = entry.get("clustering", {}).get(method, {})
        for m in metrics:
            if m not in block:
                errors.append(f"clustering.{method}.{m} is missing")
    for clf in CLASSIFIERS:
        block = entry.get("classification", {}).get(clf, {})
        for m in CLASSIFIER_METRICS:
            if m not in block:
                errors.append(f"classification.{clf}.{m} is missing")
    for e in errors:
        print(f"{path.name}: {e}", file=sys.stderr)
    return not errors


def main():
    report_paths = sorted(REPORTS_DIR.glob("*.json"))
    if not report_paths:
        sys.exit(f"no report files found in {REPORTS_DIR}")

    entries, ok = [], True
    for path in report_paths:
        try:
            report = json.loads(path.read_text())
            entry = adapt(report)
        except (json.JSONDecodeError, ValueError) as e:
            print(f"{path.name}: {e}", file=sys.stderr)
            ok = False
            continue
        if validate(entry, path):
            entries.append(entry)
        else:
            ok = False

    if not ok:
        sys.exit("leaderboard build failed; leaderboard_data.json left unchanged")

    entries.sort(key=lambda e: (e["info"].get("order", DEFAULT_ORDER), e["info"]["name"].lower()))
    OUT_PATH.write_text(json.dumps({"leaderboardData": entries}, indent=2) + "\n")
    print(f"wrote {OUT_PATH.relative_to(ROOT)} with {len(entries)} models")


if __name__ == "__main__":
    main()
