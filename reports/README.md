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

2. **Benchmark full-report format** (`schema_version: "1.0"`, see
   `scripts/fixtures/results.schema.json` and `sample_report.json`): the
   raw result JSON emitted by the main benchmark codebase can be dropped
   here as-is. The adapter
   (`scripts/build_leaderboard.py::adapt_benchmark_report`):
   - uses the **test-split means** when `use_test` is true, else validation;
   - maps `classification.random-forest → rf`, `macro_* → recall/precision/f1`
     (shown as percentages, 1 dp), `clustering matched_f1 → f1` (percent,
     2 dp), `nmi`/`ari` as 4-dp fractions;
   - renders evaluations the report lacks (e.g. `clustering.ward`) as `-`;
     `ood.*` evaluations are ignored until the leaderboard grows an OOD
     section;
   - only publishes runs with status `completed` or `partial`;
   - row name is `"<model.name> (<model.version>)"`. An optional top-level
     `"site_info"` object in the report overrides `info` fields
     (`name`, `size`, `date`, `type`, `link`, `order`).

   If several reports share one model name, the latest `finished_at` wins.

   Test a report without publishing:
   `python3 scripts/build_leaderboard.py --dry-run path/to/results.json`

Malformed or incomplete reports fail the build loudly (nonzero exit, CI
red) and `leaderboard_data.json` is left untouched, so a bad report can
never blank the public leaderboard.
