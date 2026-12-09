#!/usr/bin/env python3
"""Generate static/model_card/<slug>/index.html from cards.json.

Per-model content lives in static/model_card/cards.json; benchmark numbers
are read from reports/<report>.json so the cards stay in sync with the
leaderboard. Rerun after editing either:  python3 scripts/build_model_cards.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "static" / "model_card" / "cards.json"
REPORTS = ROOT / "reports"

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{title} — StarEmbed Model Card</title>
    <link rel="icon" href="/static/images/star_logos/milky2.jpg">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:wght@400;600;700&family=Inter:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="/static/css/site.css">
    <script src="/static/js/header-loader.js"></script>
    <style>
      .card-header {{ padding: 3rem 0 1.5rem 0; }}
      .card-links {{ display: flex; gap: 0.6rem; flex-wrap: wrap; margin-top: 1.5rem; }}
      .card-grid {{ display: grid; grid-template-columns: 1.8fr 1fr; gap: 3rem; margin-top: 2.5rem; }}
      @media (max-width: 760px) {{ .card-grid {{ grid-template-columns: 1fr; }} }}
      .feature-list {{ list-style: none; padding: 0; margin: 1rem 0 0 0; }}
      .feature-list li {{ padding: 0.7rem 0; border-bottom: 1px solid var(--hairline-soft); color: var(--ink-soft); font-size: 0.95rem; }}
      .feature-list li:last-child {{ border-bottom: none; }}
      .detail-list {{ list-style: none; padding: 0; margin: 1rem 0 0 0; }}
      .detail-list li {{ display: flex; justify-content: space-between; gap: 1rem; padding: 0.55rem 0; border-bottom: 1px solid var(--hairline-soft); font-size: 0.9rem; }}
      .detail-list li:last-child {{ border-bottom: none; }}
      .detail-list .label {{ color: var(--ink-soft); font-weight: 500; }}
      .detail-list .value {{ font-family: var(--mono); font-size: 0.78rem; color: var(--muted); text-align: right; }}
      .metrics-tables {{ display: grid; grid-template-columns: 1fr 1fr; gap: 2.5rem; margin-top: 1.5rem; }}
      @media (max-width: 760px) {{ .metrics-tables {{ grid-template-columns: 1fr; }} }}
      .umap-figure {{ display: flex; align-items: flex-start; justify-content: center; gap: 1.5rem; flex-wrap: wrap; margin-top: 1.5rem; }}
      .umap-figure .scatter {{ flex: 1 1 420px; max-width: 640px; }}
      .umap-figure .legend {{ flex: 0 0 150px; }}
      .umap-figure img {{ width: 100%; height: auto; }}
      .fig-caption {{ font-size: 0.85rem; color: var(--muted); margin-top: 1rem; }}
    </style>
  </head>
  <body>
    <div id="header-container"></div>

    <div class="wrap">
      <div class="card-header">
        <div class="kicker"><a href="/leaderboard.html">Leaderboard</a> / Model Card</div>
        <h1 class="display">{title}</h1>
        <span class="tag-chip">{tag}</span>
        <div class="card-links">{links}</div>
      </div>

      <div class="card-grid">
        <div>
          <div class="kicker">Overview</div>
          <div class="prose"><p>{overview}</p></div>
          {features_block}
        </div>
        <div>
          <div class="kicker">Technical Details</div>
          <ul class="detail-list">{details}</ul>
        </div>
      </div>

      {metrics_section}

      <hr class="rule">
      <div class="kicker">Class-wise Embeddings</div>
      <h2 class="section-title">UMAP of {title} embeddings</h2>
      <div class="figure-panel">
        <div class="umap-figure">
          <div class="scatter"><img src="/static/model_card/umap/{umap}" alt="{title} UMAP visualization"></div>
          <div class="legend"><img src="/static/model_card/umap/legend.png" alt="Class legend"></div>
        </div>
        <p class="fig-caption">
          Each point is one light-curve embedding projected with UMAP; colors indicate
          variable-star classes. Explore embeddings interactively in the
          <a href="/interactive.html">Embedding Explorer</a>.
        </p>
      </div>
    </div>

    <div id="footer-container"></div>
  </body>
</html>
"""

METRICS_SECTION = """<hr class="rule">
      <div class="kicker">Benchmark Results</div>
      <h2 class="section-title">StarEmbed scores</h2>
      <div class="metrics-tables">
        <div>
          <table class="data-table">
            <caption style="caption-side: top; font-family: var(--mono); font-size: 0.7rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); text-align: left; padding-bottom: 0.75rem;">Clustering</caption>
            <thead><tr><th class="col-name">Method</th><th>NMI</th><th>ARI</th><th>F1</th></tr></thead>
            <tbody>{clustering_rows}</tbody>
          </table>
        </div>
        <div>
          <table class="data-table">
            <caption style="caption-side: top; font-family: var(--mono); font-size: 0.7rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); text-align: left; padding-bottom: 0.75rem;">Classification</caption>
            <thead><tr><th class="col-name">Classifier</th><th>Acc</th><th>Rec</th><th>Prec</th><th>F1</th></tr></thead>
            <tbody>{classification_rows}</tbody>
          </table>
        </div>
      </div>
      <p style="font-size: 0.85rem; color: var(--muted); margin-top: 1rem;">
        Full comparison against all models on the <a href="/leaderboard.html">leaderboard</a>.
      </p>"""

CLUSTER_LABELS = {"kmeans": "K-Means", "ward": "Ward"}
CLF_LABELS = {"mlp": "MLP", "knn": "k-NN", "logistic": "Logistic", "rf": "Random Forest"}


def metrics_section(report_slug):
    path = REPORTS / f"{report_slug}.json"
    if not path.exists():
        return ""
    entry = json.loads(path.read_text())
    clustering_rows = "".join(
        f'<tr><td class="col-name">{label}</td>'
        f'<td>{entry["clustering"][key]["nmi"]}</td>'
        f'<td>{entry["clustering"][key]["ari"]}</td>'
        f'<td>{entry["clustering"][key]["f1"]}</td></tr>'
        for key, label in CLUSTER_LABELS.items()
    )
    classification_rows = "".join(
        f'<tr><td class="col-name">{label}</td>'
        f'<td>{entry["classification"][key]["accuracy"]}</td>'
        f'<td>{entry["classification"][key]["recall"]}</td>'
        f'<td>{entry["classification"][key]["precision"]}</td>'
        f'<td>{entry["classification"][key]["f1"]}</td></tr>'
        for key, label in CLF_LABELS.items()
    )
    return METRICS_SECTION.format(
        clustering_rows=clustering_rows, classification_rows=classification_rows
    )


def main():
    cards = json.loads(CARDS.read_text())
    for slug, card in cards.items():
        links = "".join(
            f'<a class="btn-link{" primary" if i == 0 else ""}" href="{l["href"]}" target="_blank">{l["label"]}</a>'
            for i, l in enumerate(card["links"])
        )
        details = "".join(
            f'<li><span class="label">{k}</span><span class="value">{v}</span></li>'
            for k, v in card["details"]
        )
        if card["features"]:
            features_block = (
                '<ul class="feature-list">'
                + "".join(f"<li>{f}</li>" for f in card["features"])
                + "</ul>"
            )
        else:
            features_block = ""
        html = TEMPLATE.format(
            title=card["title"],
            tag=card["tag"],
            links=links,
            overview=card["overview"] or "",
            features_block=features_block,
            details=details,
            metrics_section=metrics_section(card.get("report") or ""),
            umap=card["umap"],
        )
        out = ROOT / "static" / "model_card" / slug / "index.html"
        out.write_text(html)
        print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
