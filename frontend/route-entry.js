(() => {
  if (window.self !== window.top) return;
  const page = location.pathname.split("/").pop();
  const routes = new Set([
    "overview.html", "orbital-map.html", "object-catalog.html", "conjunction-analysis.html",
    "ai-risk-assessment.html", "historical-events.html", "analytics-reports.html",
    "system-monitoring.html", "settings.html",
  ]);
  if (!routes.has(page)) return;
  const shell = new URL("../index.html", location.href);
  shell.searchParams.set("page", `pages/${page}${location.search}${location.hash}`);
  location.replace(shell.href);
})();
