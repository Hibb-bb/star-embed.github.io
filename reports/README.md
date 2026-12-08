# Model evaluation reports

One JSON file per evaluated model. `scripts/build_leaderboard.py` aggregates
every `*.json` in this directory into `leaderboard_data.json`, which the
leaderboard page fetches. The *Update leaderboard* GitHub Actions workflow
runs the build on every push that touches this directory (plus a daily cron
and manual dispatch), commits the result if it changed, and redeploys the
site — so adding a model to the live leaderboard is just committing one
file here.

## Accepted formats

1. **Website-native schema** (what the files here use today):

```json
{
  "info": {
    "name": "Chronos-tiny",
    "size": "8M",
    "date": "[03-2024]",
    "type": "tsfm",
    "link": "https://huggingface.co/amazon/chronos-t5-tiny",
    "order": 20
  },
  "clustering": {
    "kmeans": { "nmi": "0.2432", "ari": "0.159", "f1": "40.1" },
    "ward":   { "nmi": "...",    "ari": "...",   "f1": "..." }
  },
  "classification": {
    "mlp":      { "accuracy": "...", "recall": "...", "precision": "...", "f1": "..." },
    "knn":      { "...": "..." },
    "logistic": { "...": "..." },
    "rf":       { "...": "..." }
  }
}
```

- `type` is `"tsfm"` or `"baseline"` (baselines get distinct row styling).
- `order` is optional and only controls default row order (ascending;
  reports without it sort after all curated rows, alphabetically). Users
  can re-sort by any column in the browser regardless.
- Metric values are strings, formatted exactly as they should display.

2. **Benchmark full-report format**: the raw report emitted by the main
   benchmark codebase. The adapter lives in
   `scripts/build_leaderboard.py::adapt_benchmark_report` and is a stub
   until that format is finalized — drop a sample report here and
   implement the mapping there.

Malformed or incomplete reports fail the build loudly (nonzero exit, CI
red) and `leaderboard_data.json` is left untouched, so a bad report can
never blank the public leaderboard.
