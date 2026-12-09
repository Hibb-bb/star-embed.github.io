// Injects the shared site nav (header.html) into #header-container and the
// shared footer (footer.html) into #footer-container. Paths are root-absolute
// so pages at any depth can use them. Set data-nav on <body> (e.g.
// <body data-nav="leaderboard">) to highlight the current nav link.
document.addEventListener('DOMContentLoaded', function () {
  function inject(url, containerId, after) {
    var container = document.getElementById(containerId);
    if (!container) return;
    fetch(url)
      .then(function (response) { return response.text(); })
      .then(function (html) {
        container.innerHTML = html;
        if (after) after(container);
      })
      .catch(function (error) { console.error('Error loading ' + url + ':', error); });
  }

  inject('/header.html', 'header-container', function () {
    var current = document.body.getAttribute('data-nav');
    if (!current) return;
    var link = document.querySelector('.site-nav a[data-nav="' + current + '"]');
    if (link) link.classList.add('active');
  });
  inject('/footer.html', 'footer-container');
});
