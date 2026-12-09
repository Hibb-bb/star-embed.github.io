// StarEmbed leaderboard renderer.
// Reads leaderboard_data.json and renders one metric family (clustering /
// classification) and one method at a time, selected via pill tabs.

(function () {
  var MODEL_CARD_FALLBACK = {
    'Hand-crafted Features': 'static/model_card/hand-crafted-features/',
    'Chronos-tiny': 'static/model_card/chronos/',
    'Chronos-Bolt-tiny': 'static/model_card/chronos-bolt-tiny/',
    'Moirai-small': 'static/model_card/moirai-small/',
    'Astromer-1': 'static/model_card/astromer-1/',
    'Astromer-2': 'static/model_card/astromer-2/',
    'Random Embeddings': 'static/model_card/random-embeddings/'
  };

  var FAMILIES = {
    clustering: {
      label: 'Clustering',
      methods: { kmeans: 'K-Means', ward: 'Ward' },
      metrics: [
        { key: 'nmi', label: 'NMI' },
        { key: 'ari', label: 'ARI' },
        { key: 'f1', label: 'F1', bar: true }
      ],
      note: 'Unsupervised clustering of embeddings; matched F1 shown as bars (percent), NMI and ARI as fractions.'
    },
    classification: {
      label: 'Classification',
      methods: { mlp: 'MLP', knn: 'k-NN', logistic: 'Logistic', rf: 'Random Forest' },
      metrics: [
        { key: 'accuracy', label: 'Acc' },
        { key: 'recall', label: 'Rec' },
        { key: 'precision', label: 'Prec' },
        { key: 'f1', label: 'F1', bar: true }
      ],
      note: 'Variable-star classification on frozen embeddings; all metrics in percent.'
    }
  };

  var state = { family: 'clustering', method: 'kmeans', sortKey: 'f1', dir: -1, data: null };

  function num(v) {
    var parsed = parseFloat(v);
    return isNaN(parsed) ? null : parsed;
  }

  function metricValue(model, metricKey) {
    var block = model[state.family][state.method] || {};
    return block[metricKey];
  }

  function cardHref(model) {
    return model.info.card || MODEL_CARD_FALLBACK[model.info.name] || null;
  }

  function renderPills() {
    var famRow = document.getElementById('family-pills');
    var methodRow = document.getElementById('method-pills');
    famRow.innerHTML = Object.keys(FAMILIES).map(function (f) {
      return '<button class="pill' + (f === state.family ? ' active' : '') + '" data-family="' + f + '">' + FAMILIES[f].label + '</button>';
    }).join('');
    var methods = FAMILIES[state.family].methods;
    methodRow.innerHTML = Object.keys(methods).map(function (m) {
      return '<button class="pill' + (m === state.method ? ' active' : '') + '" data-method="' + m + '">' + methods[m] + '</button>';
    }).join('');
    famRow.querySelectorAll('.pill').forEach(function (p) {
      p.addEventListener('click', function () {
        state.family = p.getAttribute('data-family');
        state.method = Object.keys(FAMILIES[state.family].methods)[0];
        state.sortKey = 'f1';
        state.dir = -1;
        render();
      });
    });
    methodRow.querySelectorAll('.pill').forEach(function (p) {
      p.addEventListener('click', function () {
        state.method = p.getAttribute('data-method');
        render();
      });
    });
  }

  function render() {
    renderPills();
    var family = FAMILIES[state.family];
    document.getElementById('table-note').textContent = family.note;

    var models = state.data.slice();

    // sort: numeric by selected metric (nulls last), name sorts alphabetically
    models.sort(function (a, b) {
      if (state.sortKey === 'name') {
        return state.dir * a.info.name.localeCompare(b.info.name);
      }
      var va = num(metricValue(a, state.sortKey));
      var vb = num(metricValue(b, state.sortKey));
      if (va === null && vb === null) return 0;
      if (va === null) return 1;
      if (vb === null) return -1;
      return state.dir * (va - vb);
    });

    // best / second-best per metric column (over numeric values only)
    var ranks = {};
    family.metrics.forEach(function (m) {
      var values = models
        .map(function (model) { return num(metricValue(model, m.key)); })
        .filter(function (v) { return v !== null; })
        .sort(function (a, b) { return b - a; });
      ranks[m.key] = values.filter(function (v, i) { return values.indexOf(v) === i; });
    });

    var head = '<tr>'
      + '<th class="col-rank">#</th>'
      + '<th class="col-name sortable" data-sort="name">Model' + arrow('name') + '</th>'
      + '<th>Size</th><th>Date</th>'
      + family.metrics.map(function (m) {
          return '<th class="sortable" data-sort="' + m.key + '">' + m.label + arrow(m.key) + '</th>';
        }).join('')
      + '</tr>';

    var body = models.map(function (model, i) {
      var isBaseline = model.info.type === 'baseline';
      var href = cardHref(model);
      var name = href
        ? '<a class="model-link" href="' + href + '">' + model.info.name + '</a>'
        : '<span class="model-link">' + model.info.name + '</span>';
      if (isBaseline) name += '<span class="baseline-tag">baseline</span>';

      var cells = family.metrics.map(function (m) {
        var raw = metricValue(model, m.key);
        var value = num(raw);
        var cls = '';
        if (value !== null) {
          var r = ranks[m.key].indexOf(value);
          if (r === 0) cls = ' class="best"';
          else if (r === 1) cls = ' class="second"';
        }
        if (m.bar) {
          var width = value === null ? 0 : Math.max(0, Math.min(100, value));
          return '<td' + cls + '><span class="score-cell">'
            + '<span class="score-bar-track"><span class="score-bar" style="width:' + width + '%"></span></span>'
            + '<span class="score-num">' + (raw == null ? '-' : raw) + '</span>'
            + '</span></td>';
        }
        return '<td' + cls + '>' + (raw == null ? '-' : raw) + '</td>';
      }).join('');

      return '<tr class="' + (isBaseline ? 'baseline' : 'tsfm') + '">'
        + '<td class="col-rank">' + (i + 1) + '</td>'
        + '<td class="col-name">' + name + '</td>'
        + '<td>' + (model.info.size || '-') + '</td>'
        + '<td>' + (model.info.date || '-') + '</td>'
        + cells + '</tr>';
    }).join('');

    var table = document.getElementById('leaderboard-table');
    table.innerHTML = '<thead>' + head + '</thead><tbody>' + body + '</tbody>';
    table.querySelectorAll('th.sortable').forEach(function (th) {
      th.addEventListener('click', function () {
        var key = th.getAttribute('data-sort');
        if (state.sortKey === key) {
          state.dir = -state.dir;
        } else {
          state.sortKey = key;
          state.dir = key === 'name' ? 1 : -1;
        }
        render();
      });
    });
  }

  function arrow(key) {
    if (state.sortKey !== key) return '';
    return ' <span class="arrow">' + (state.dir === -1 ? '↓' : '↑') + '</span>';
  }

  document.addEventListener('DOMContentLoaded', function () {
    fetch('./leaderboard_data.json')
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.json();
      })
      .then(function (json) {
        state.data = json.leaderboardData;
        document.getElementById('model-count').textContent = state.data.length;
        render();
      })
      .catch(function (e) {
        document.getElementById('leaderboard-table').innerHTML =
          '<tbody><tr><td>Error loading leaderboard: ' + e.message + '</td></tr></tbody>';
      });
  });
})();
