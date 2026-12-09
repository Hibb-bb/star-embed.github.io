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


# Benchmark full-report format (results.schema.json, schema_version 1.0):
# evaluation key -> (website section, website key)
EVALUATOR_MAP = {
    "classification.mlp": ("classification", "mlp"),
    "classification.knn": ("classification", "knn"),
    "classification.logistic": ("classification", "logistic"),
    "classification.random-forest": ("classification", "rf"),
    "classification.rf": ("classification", "rf"),
    "clustering.kmeans": ("clustering", "kmeans"),
    "clustering.ward": ("clustering", "ward"),
    # "ood.*" evaluations exist in reports but have no leaderboard column yet.
}
# report metric name -> (website metric name, display format)
CLASSIFICATION_METRIC_MAP = {
    "accuracy": ("accuracy", "pct1"),
    "macro_recall": ("recall", "pct1"),
    "macro_precision": ("precision", "pct1"),
    "macro_f1": ("f1", "pct1"),
}
CLUSTERING_METRIC_MAP = {
    "nmi": ("nmi", "frac4"),
    "ari": ("ari", "frac4"),
    "matched_f1": ("f1", "pct2"),
}


def _fmt(x, kind):
    if x is None:
        return "-"
    if kind == "frac4":
        return f"{x:.4f}"
    if kind == "pct1":
        return f"{100 * x:.1f}"
    return f"{100 * x:.2f}"  # pct2


def adapt_benchmark_report(report):
    """Map the benchmark codebase's full result JSON onto the website schema.

    Uses the test-split means when use_test is true, validation otherwise.
    Evaluations the report lacks render as "-". The report may carry an
    optional "site_info" object (size, date, type, link, order, name) that
    overrides the defaults derived from "model".
    """
    if report.get("schema_version") != "1.0" or "evaluations" not in report:
        raise ValueError(
            f"unrecognized report format (top-level keys {sorted(report.keys())})"
        )
    if report.get("status") not in ("completed", "partial"):
        raise ValueError(f"run status is {report.get('status')!r}; not publishable")

    split = "test" if report.get("use_test") else "validation"
    model = report.get("model", {})
    name = model.get("name", "unnamed")
    if model.get("version"):
        name = f"{name} ({model['version']})"

    entry = {
        "info": {"name": name, "size": "-", "date": "-", "type": "tsfm"},
        "clustering": {m: {"nmi": "-", "ari": "-", "f1": "-"} for m in CLUSTERING_METHODS},
        "classification": {
            c: {m: "-" for m in CLASSIFIER_METRICS} for c in CLASSIFIERS
        },
    }
    entry["info"].update(report.get("site_info", {}))

    for key, (section, site_key) in EVALUATOR_MAP.items():
        evaluation = report["evaluations"].get(key)
        if not evaluation or evaluation.get("status") != "completed":
            continue
        metric_map = (
            CLUSTERING_METRIC_MAP if section == "clustering" else CLASSIFICATION_METRIC_MAP
        )
        split_metrics = evaluation.get("metrics", {}).get(split, {})
        for report_metric, (site_metric, kind) in metric_map.items():
            value = split_metrics.get(report_metric, {}).get("mean")
            if value is not None:
                entry[section][site_key][site_metric] = _fmt(value, kind)

    return entry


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


def main(argv):
    dry_run = "--dry-run" in argv
    extra_paths = [Path(a) for a in argv if not a.startswith("--")]
    report_paths = sorted(REPORTS_DIR.glob("*.json")) + extra_paths
    if not report_paths:
        sys.exit(f"no report files found in {REPORTS_DIR}")

    # One leaderboard row per model name; among duplicates the report with
    # the latest finished_at wins (native-schema files carry no timestamp
    # and sort first, so a fresh benchmark report replaces a curated row).
    by_name, ok = {}, True
    for path in report_paths:
        try:
            report = json.loads(path.read_text())
            entry = adapt(report)
        except (json.JSONDecodeError, ValueError) as e:
            print(f"{path.name}: {e}", file=sys.stderr)
            ok = False
            continue
        if not validate(entry, path):
            ok = False
            continue
        name = entry["info"]["name"]
        stamp = report.get("finished_at", "")
        if name not in by_name or stamp >= by_name[name][0]:
            by_name[name] = (stamp, entry)

    if not ok:
        sys.exit("leaderboard build failed; leaderboard_data.json left unchanged")

    entries = [entry for _, entry in by_name.values()]
    entries.sort(key=lambda e: (e["info"].get("order", DEFAULT_ORDER), e["info"]["name"].lower()))
    payload = json.dumps({"leaderboardData": entries}, indent=2) + "\n"
    if dry_run:
        print(payload)
        print(f"dry run: {len(entries)} models, output not written", file=sys.stderr)
    else:
        OUT_PATH.write_text(payload)
        print(f"wrote {OUT_PATH.relative_to(ROOT)} with {len(entries)} models")


if __name__ == "__main__":
    main(sys.argv[1:])
