(() => {
  const routes = new Map([
    ["overview", "overview.html"],
    ["orbital-map", "orbital-map.html"],
    ["object-catalog", "object-catalog.html"],
    ["conjunction-analysis", "conjunction-analysis.html"],
    ["ai-risk-assessment", "ai-risk-assessment.html"],
    ["historical-events", "historical-events.html"],
    ["analytics-reports", "analytics-reports.html"],
    ["analytics-and-reports", "analytics-reports.html"],
    ["system-monitoring", "system-monitoring.html"],
    ["settings", "settings.html"],
  ]);
  const activeClasses = [
    "bg-surface-container-high", "text-primary", "border-l-2",
    "border-primary-container", "font-headline-sm", "font-semibold",
  ];

  async function mountGlobalNavigation() {
    if (window.self !== window.top) return;
    const placeholder = document.querySelector("body > aside[data-global-navigation]");
    const headerPlaceholder = document.querySelector("body > .pl-64 > header[data-global-top-navigation]");
    if (!placeholder && !headerPlaceholder) return;
    try {
      const mounts = [];
      if (placeholder) mounts.push(fetch("./components/global-navigation.html", { headers: { Accept: "text/html" } }).then(async (response) => {
        if (!response.ok) throw new Error(`Sidebar component request failed (${response.status})`);
        const source = new DOMParser().parseFromString(await response.text(), "text/html");
        const navigation = source.querySelector("aside");
        if (!navigation) throw new Error("Shared sidebar component is missing its aside element");
        placeholder.replaceWith(document.importNode(navigation, true));
      }));
      if (headerPlaceholder) mounts.push(fetch("./components/global-top-navigation.html", { headers: { Accept: "text/html" } }).then(async (response) => {
        if (!response.ok) throw new Error(`Top navigation component request failed (${response.status})`);
        const source = new DOMParser().parseFromString(await response.text(), "text/html");
        const header = source.querySelector("header");
        if (!header) throw new Error("Shared top navigation component is missing its header element");
        const title = header.querySelector("[data-global-page-title]");
        if (title) title.textContent = headerPlaceholder.dataset.pageTitle || title.textContent;
        headerPlaceholder.replaceWith(document.importNode(header, true));
      }));
      await Promise.all(mounts);
    } catch (error) {
      console.error("Unable to load shared navigation components", error);
    }
  }

  function buttonLabel(button) {
    const clone = button.cloneNode(true);
    clone.querySelectorAll(".material-symbols-outlined, .material-symbols-rounded").forEach((icon) => icon.remove());
    const iconFallback = button.querySelector(".material-symbols-outlined, .material-symbols-rounded")?.innerText || "";
    return (clone.innerText.trim() || button.getAttribute("aria-label") || button.getAttribute("title") || iconFallback).replace(/\s+/g, " ").trim().toLowerCase();
  }

  function showLocalStatus(message) {
    let status = document.getElementById("app-action-status");
    if (!status) {
      status = document.createElement("div");
      status.id = "app-action-status";
      status.setAttribute("role", "status");
      status.className = "fixed bottom-4 right-4 z-[100] rounded border border-primary-container bg-surface-container-high px-4 py-3 text-body-sm text-on-surface shadow-lg";
      document.body.append(status);
    }
    status.textContent = message;
    status.hidden = false;
    clearTimeout(status._hideTimer);
    status._hideTimer = setTimeout(() => { status.hidden = true; }, 4200);
  }

  function setActiveNavigation(page) {
    const filename = String(page || "overview.html").split(/[?#]/)[0].split("/").pop();
    document.querySelectorAll("#app-primary-navigation nav a[data-path]").forEach((link) => {
      const selected = routes.get(link.dataset.path) === filename;
      link.className = selected
        ? "flex items-center gap-space-sm px-space-sm py-2 rounded-r transition-all bg-surface-container-high text-primary border-l-2 border-primary-container font-headline-sm font-semibold"
        : "flex items-center gap-space-sm px-space-sm py-2 rounded-r text-on-surface-variant font-body-md text-body-md hover:bg-surface-container hover:text-on-surface transition-all";
      if (selected) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }

  function connectNavigation() {
    const routeFrame = document.getElementById("app-route-content");
    const current = routeFrame && window.DebrisAppShell?.currentRoute
      ? window.DebrisAppShell.currentRoute.split("/").pop()
      : location.pathname.split("/").pop() || "overview.html";
    const nav = document.querySelector("aside nav");
    const navigationItems = [
      ["overview", "Overview", "grid_view"],
      ["orbital-map", "Orbital Map", "public"],
      ["object-catalog", "Object Catalog", "deployed_code"],
      ["conjunction-analysis", "Conjunction Analysis", "crisis_alert"],
      ["ai-risk-assessment", "AI Risk Assessment", "model_training"],
      ["historical-events", "Historical Events", "history"],
      ["analytics-reports", "Analytics & Reports", "insights"],
      ["system-monitoring", "System Monitoring", "tune"],
      ["settings", "Settings", "settings"],
    ];
    if (nav) {
      nav.className = "space-y-1 px-space-xs";
      nav.innerHTML = navigationItems.map(([key, label, icon]) => {
        const selected = routes.get(key) === current;
        const href = document.body.dataset.appShell === "true" ? window.DebrisAppShell?.pageUrl(`pages/${routes.get(key)}`) || `pages/${routes.get(key)}` : routes.get(key);
        const classes = selected
          ? "flex items-center gap-space-sm px-space-sm py-2 rounded-r transition-all bg-surface-container-high text-primary border-l-2 border-primary-container font-headline-sm font-semibold"
          : "flex items-center gap-space-sm px-space-sm py-2 rounded-r text-on-surface-variant font-body-md text-body-md hover:bg-surface-container hover:text-on-surface transition-all";
        const target = document.body.dataset.appShell === "true" ? ' target="route-content"' : "";
        return `<a class="${classes}" data-path="${key}" href="${href}"${target}${selected ? ' aria-current="page"' : ""}><span class="material-symbols-outlined text-[18px]" aria-hidden="true">${icon}</span><span>${label}</span></a>`;
      }).join("");
    }
    if (document.body.dataset.appShell === "true") setActiveNavigation(current);

    document.querySelectorAll('a[href="#"]').forEach((link) => {
      const label = link.textContent.replace(/\s+/g, " ").trim().toLowerCase();
      if (label.includes("open conjunction assessment") || label.includes("view encounters")) {
        link.href = "conjunction-analysis.html";
      } else if (label.includes("evaluate target orbit")) {
        link.href = "ai-risk-assessment.html";
      }
    });

    const notification = [...document.querySelectorAll("header button")].find((button) => /notifications/i.test(button.getAttribute("aria-label") || button.innerText));
    notification?.addEventListener("click", () => showLocalStatus("Notifications unavailable: no frontend notification feed is connected."));
  }

  function initializeAppShell() {
    if (document.body.dataset.appShell !== "true") return;
    const frame = document.getElementById("app-route-content");
    const script = [...document.scripts].find((item) => /(?:^|\/)app\.js(?:\?|$)/.test(item.src));
    if (!frame || !script) return;
    const root = new URL("./", script.src);
    const allowed = new Set([...routes.values()]);
    const normalize = (candidate) => {
      try {
        const url = new URL(candidate, root);
        const prefix = `${root.pathname}pages/`;
        if (url.origin !== location.origin || !url.pathname.startsWith(prefix)) return null;
        const file = url.pathname.slice(prefix.length);
        if (!allowed.has(file)) return null;
        return `pages/${file}${url.search}${url.hash}`;
      } catch { return null; }
    };
    const pageUrl = (route) => new URL(route, root).href;
    const initial = normalize(new URLSearchParams(location.search).get("page") || "pages/overview.html") || "pages/overview.html";
    const shell = window.DebrisAppShell = {
      root,
      currentRoute: initial,
      pageUrl,
      navigate(candidate, addHistory = true) {
        const route = normalize(candidate);
        if (!route) return false;
        const destination = pageUrl(route);
        if (route === this.currentRoute && frame.contentWindow.location.href === destination) return true;
        this.currentRoute = route;
        if (addHistory) history.pushState({ appRoute: route }, "", destination);
        frame.contentWindow.location.replace(destination);
        return true;
      },
    };

    const updateShellForFrame = () => {
      let route = normalize(frame.contentWindow.location.href);
      if (!route) return;
      shell.currentRoute = route;
      setActiveNavigation(route);
      const pageTitle = frame.contentDocument?.querySelector("header[data-global-top-navigation]")?.dataset.pageTitle;
      const crumb = document.querySelector("[data-global-page-title]");
      if (crumb && pageTitle) crumb.textContent = pageTitle;
      history.replaceState({ ...(history.state || {}), appRoute: route }, "", pageUrl(route));
      applyGlobalSearch();
    };
    const applyGlobalSearch = () => {
      const query = (document.querySelector("header input[type='text']")?.value || "").trim().toLowerCase();
      const page = frame.contentDocument;
      if (!page) return;
      page.querySelectorAll("main table tbody tr").forEach((row) => {
        row.hidden = row.dataset.appCategoryHidden === "true" || Boolean(query && !row.textContent.toLowerCase().includes(query));
      });
      page.querySelectorAll("main [data-searchable]").forEach((card) => {
        card.hidden = Boolean(query && !card.textContent.toLowerCase().includes(query));
      });
    };
    window.addEventListener("debris:app-search", applyGlobalSearch);
    document.querySelector("header input[type='text']")?.addEventListener("input", applyGlobalSearch);
    frame.addEventListener("load", () => {
      updateShellForFrame();
      frame.contentWindow.addEventListener("debris:data-change", applyGlobalSearch);
    });
    document.addEventListener("click", (event) => {
      const link = event.target.closest?.("#app-primary-navigation nav a[data-path]");
      if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      shell.navigate(link.href, true);
    });
    window.addEventListener("message", (event) => {
      if (event.origin !== location.origin || event.source !== frame.contentWindow || event.data?.type !== "debris:navigate") return;
      shell.navigate(event.data.route, true);
    });
    window.addEventListener("popstate", (event) => {
      if (event.state?.appRoute) shell.navigate(event.state.appRoute, false);
      else if (location.pathname.startsWith(`${root.pathname}pages/`)) shell.navigate(`${location.pathname.slice(root.pathname.length)}${location.search}${location.hash}`, false);
    });
    frame.src = pageUrl(initial);
  }

  function connectEmbeddedRouteLinks() {
    if (window.self === window.top) return;
    document.addEventListener("click", (event) => {
      const link = event.target.closest?.("a[href]");
      if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || link.target === "_blank" || link.hasAttribute("download")) return;
      const destination = new URL(link.href, location.href);
      if (destination.origin !== location.origin || !destination.pathname.includes("/pages/")) return;
      const route = `${destination.pathname.replace(/^.*?\/(pages\/)/, "$1")}${destination.search}${destination.hash}`;
      event.preventDefault();
      window.parent.postMessage({ type: "debris:navigate", route }, location.origin);
    }, true);
  }

  function connectResponsiveLayout() {
    if (window.self !== window.top) {
      if (!document.getElementById("app-embedded-layout")) {
        const style = document.createElement("style");
        style.id = "app-embedded-layout";
        style.textContent = `@media (min-width:768px) and (max-width:1023px){body>.pl-64>main{overflow-x:auto}}@media(max-width:767px){body>.pl-64{padding-left:0!important}body>.pl-64>main{width:100%;overflow-x:auto}}`;
        document.head.append(style);
      }
      return;
    }
    const shell = document.querySelector("body > .pl-64");
    const sidebar = document.querySelector("body > aside");
    const header = shell?.querySelector("header");
    const titleGroup = header?.firstElementChild;
    if (!shell || !sidebar || !header || !titleGroup) return;

    sidebar.id ||= "app-primary-navigation";
    const pageTitle = titleGroup.lastElementChild;
    if (pageTitle?.tagName === "SPAN") pageTitle.classList.add("app-page-crumb");
    const searchWrap = header.querySelector("input[type='text']")?.parentElement;
    if (searchWrap) searchWrap.classList.add("app-header-search");

    if (!titleGroup.querySelector("[data-app-menu-toggle]")) {
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.dataset.appMenuToggle = "true";
      toggle.setAttribute("aria-controls", sidebar.id);
      toggle.setAttribute("aria-expanded", "false");
      toggle.setAttribute("aria-label", "Open navigation");
      toggle.className = "hidden items-center justify-center p-1 text-on-surface-variant hover:text-on-surface transition-colors";
      toggle.innerHTML = '<span class="material-symbols-outlined text-[20px]" aria-hidden="true">menu</span>';
      titleGroup.prepend(toggle);

      toggle.addEventListener("click", () => {
        const open = sidebar.dataset.mobileOpen !== "true";
        sidebar.dataset.mobileOpen = String(open);
        toggle.setAttribute("aria-expanded", String(open));
        toggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
        toggle.querySelector("span").textContent = open ? "close" : "menu";
      });

      document.addEventListener("click", (event) => {
        if (sidebar.dataset.mobileOpen !== "true") return;
        if (sidebar.contains(event.target) || toggle.contains(event.target)) return;
        sidebar.dataset.mobileOpen = "false";
        toggle.setAttribute("aria-expanded", "false");
        toggle.setAttribute("aria-label", "Open navigation");
        toggle.querySelector("span").textContent = "menu";
      });

      document.addEventListener("keydown", (event) => {
        if (event.key !== "Escape" || sidebar.dataset.mobileOpen !== "true") return;
        sidebar.dataset.mobileOpen = "false";
        toggle.setAttribute("aria-expanded", "false");
        toggle.setAttribute("aria-label", "Open navigation");
        toggle.querySelector("span").textContent = "menu";
      });
    }

    if (!document.getElementById("app-responsive-layout")) {
      const style = document.createElement("style");
      style.id = "app-responsive-layout";
      style.textContent = `
        @media (min-width: 768px) and (max-width: 1023px) {
          body > .pl-64 > main { overflow-x: auto; }
        }
        @media (max-width: 767px) {
          body > aside { transform: translateX(-100%); transition: transform 180ms ease; }
          body > aside[data-mobile-open="true"] { transform: translateX(0); }
          body > .pl-64 { padding-left: 0 !important; }
          body > .pl-64 > header { left: 0 !important; padding-left: 12px; padding-right: 12px; }
          body > .pl-64 > header > div:first-child { min-width: 0; flex: 1 1 auto; overflow: hidden; }
          body > .pl-64 > header .app-page-crumb { display: none; }
          body > .pl-64 > header .app-header-search { width: clamp(96px, 30vw, 150px); }
          body > .pl-64 > header > div:last-child { min-width: 0; flex: 0 1 auto; gap: 8px; }
          body > .pl-64 > main { width: 100%; overflow-x: auto; }
          [data-app-menu-toggle] { display: inline-flex !important; flex: 0 0 auto; }
        }
      `;
      document.head.append(style);
    }
  }

  function applyTableFilter(rows, matches) {
    const queries = [...document.querySelectorAll('header input[type="text"], main input[type="text"][placeholder*="Search"]')]
      .map((input) => input.value.trim().toLowerCase()).filter(Boolean);
    rows.forEach((row) => {
      const categoryHidden = !matches(row);
      row.dataset.appCategoryHidden = String(categoryHidden);
      row.hidden = categoryHidden || queries.some((query) => !row.textContent.toLowerCase().includes(query));
    });
  }

  function connectSearch() {
    const searches = [...document.querySelectorAll('header input[type="text"], main input[type="text"][placeholder*="Search"]')];
    if (!searches.length) return;
    const applySearch = () => {
      const queries = searches.map((search) => search.value.trim().toLowerCase()).filter(Boolean);
      document.querySelectorAll("main table tbody tr").forEach((row) => {
        row.hidden = row.dataset.appCategoryHidden === "true" || queries.some((query) => !row.textContent.toLowerCase().includes(query));
      });
      document.querySelectorAll("main [data-searchable]").forEach((card) => {
        card.hidden = queries.some((query) => !card.textContent.toLowerCase().includes(query));
      });
    };
    searches.forEach((search) => search.addEventListener("input", applySearch));
  }

  function connectDownloads() {
    document.querySelectorAll("button").forEach((button) => {
      if (button.dataset.appDownloadBound) return;
      const label = buttonLabel(button);
      const isExport = /export|download|batch tle|query api/.test(label);
      if (!isExport) return;
      button.dataset.appDownloadBound = "true";
      button.addEventListener("click", () => {
        if (/pdf|print preview/.test(label)) {
          window.print();
          return;
        }
        if (/tle/.test(label)) {
          showLocalStatus("TLE export is unavailable: no selected-object TLE data is connected to this page.");
          return;
        }
        if (/ephemeris schedule/.test(label)) {
          showLocalStatus("Ephemeris schedule export is unavailable: no schedule data service is connected.");
          return;
        }
        if (/export cdm|query api/.test(label)) {
          showLocalStatus("This export requires a connected CDM/API data service, which is unavailable. No file was generated.");
          return;
        }
        if (location.pathname.endsWith("settings.html") && /ccsds json/.test(label)) {
          const fields = [...document.querySelectorAll("main input:not([readonly]), main select")];
          const settings = Object.fromEntries(fields.map((field, index) => [field.id || field.name || `field-${index}`, field.type === "checkbox" ? field.checked : field.value]));
          const blob = new Blob([JSON.stringify(settings, null, 2)], { type: "application/json;charset=utf-8" });
          const url = URL.createObjectURL(blob);
          const anchor = document.createElement("a");
          anchor.href = url;
          anchor.download = "debris-ai-settings-draft.json";
          anchor.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          return;
        }
        if (label.trim() === "download" && location.pathname.endsWith("historical-events.html")) {
          const row = button.closest("tr");
          if (!row) return showLocalStatus("No historical event row is available to export.");
          const values = [...row.querySelectorAll("th,td")].map((cell) => cell.innerText.trim());
          const csv = values.map((value) => `"${value.replace(/"/g, '""')}"`).join(",");
          const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
          const url = URL.createObjectURL(blob);
          const anchor = document.createElement("a");
          anchor.href = url;
          anchor.download = `historical-event-${values[0].replace(/[^a-z0-9-]/gi, "")}.csv`;
          anchor.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          return;
        }
        const table = document.querySelector("main table");
        const rows = table ? [...table.querySelectorAll("tr")].filter((row) => !row.hidden) : [];
        const headers = rows[0] ? [...rows[0].querySelectorAll("th,td")].map((cell) => cell.innerText.trim()) : [];
        const records = rows.slice(1).map((row) => [...row.querySelectorAll("th,td")].map((cell) => cell.innerText.trim()));
        if (!records.length) {
          showLocalStatus("Export unavailable: this page has no loaded table data to export.");
          return;
        }
        let content = [headers, ...records].map((row) => row.map((cell) => `"${cell.replace(/"/g, '""')}"`).join(",")).join("\r\n");
        let mime = "text/csv;charset=utf-8";
        let extension = "csv";
        if (/json|api/.test(label)) {
          content = JSON.stringify(records.map((row) => Object.fromEntries(row.map((value, index) => [headers[index] || `field_${index + 1}`, value]))), null, 2);
          mime = "application/json;charset=utf-8";
          extension = "json";
        } else if (/latex/.test(label)) {
          content = `\\begin{tabular}{${headers.map(() => "l").join("")}}\n${[headers, ...records].map((row) => row.map((cell) => cell.replace(/[&%$#_{}]/g, "\\$&")).join(" & ")).join(" \\\\\n")}\n\\end{tabular}`;
          mime = "application/x-tex;charset=utf-8";
          extension = "tex";
        }
        const blob = new Blob([content], { type: mime });
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = `${location.pathname.split("/").pop().replace(".html", "")}-export.${extension}`;
        anchor.click();
        URL.revokeObjectURL(url);
      });
    });
  }

  function connectFallbackControls() {
    const page = location.pathname.split("/").pop();
    const announce = (message) => {
      let status = document.getElementById("app-action-status");
      if (!status) {
        status = document.createElement("div");
        status.id = "app-action-status";
        status.setAttribute("role", "status");
        status.className = "fixed bottom-4 right-4 z-[100] rounded border border-primary-container bg-surface-container-high px-4 py-3 text-body-sm text-on-surface shadow-lg";
        document.body.append(status);
      }
      status.textContent = message;
      status.hidden = false;
      clearTimeout(status._hideTimer);
      status._hideTimer = setTimeout(() => { status.hidden = true; }, 3200);
    };
    const buttons = [...document.querySelectorAll("main button")];

    if (page === "settings.html") {
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        const sectionName = label.replace(/^(security|public|biotech|sensors|notifications_active)\s+/, "");
        if (/^(collision avoidance & risk thresholds|monitored fleet constellations|astrodynamic propagation engine|sensor tasking & ssn api|operator alert matrix)$/.test(sectionName)) {
          button.addEventListener("click", () => {
            const target = [...document.querySelectorAll("main h2, main h3, main [data-section-title]")].find((item) => item.innerText.toLowerCase().includes(sectionName));
            target?.scrollIntoView({ behavior: "smooth", block: "start" });
          });
        } else if (/register fleet profile|edit parameters|nasa cara baseline/.test(label)) {
          button.addEventListener("click", () => announce("Fleet profile changes require a backend configuration service, which is not connected. No operational settings were changed."));
        } else if (label.includes("copy webhook endpoint") || (button.title || "").toLowerCase().includes("copy webhook endpoint")) {
          button.addEventListener("click", async () => {
            const endpoint = button.parentElement?.querySelector("input[readonly]")?.value;
            if (!endpoint) return announce("No webhook endpoint is available to copy.");
            try { await navigator.clipboard.writeText(endpoint); announce("Webhook endpoint copied to the clipboard."); }
            catch { announce("Clipboard access is unavailable in this browser."); }
          });
        }
      });
    }

    if (page === "conjunction-analysis.html") {
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (/refresh cdm catalog/.test(label)) button.addEventListener("click", async () => {
          const service = window.DebrisData?.services?.conjunctions;
          const result = await service?.load();
          announce(result ? "Conjunction assessment data refreshed." : "No conjunction data returned. The page remains in its unavailable or empty state.");
        });
      });
    }

    if (page === "orbital-map.html") {
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (/^(play|pause)$/.test(label)) {
          button.addEventListener("click", () => announce("Playback unavailable: no ephemeris time-series is connected to animate this view."));
        } else if (/^live now$/.test(label)) {
          button.addEventListener("click", () => announce("Live epoch unavailable: this view contains a static demonstration state."));
        } else if (/^(eci \(j2000\)|ecef \(wgs84\)|ric \/ hill)$/.test(label)) {
          button.addEventListener("click", () => {
            button.parentElement.querySelectorAll("button").forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
            announce(`Coordinate frame selection recorded locally. This static demonstration view has no connected frame renderer.`);
          });
        } else if (/^(all leo|starlink|debris cloud|3 conjunctions|geo belt)$/.test(label)) {
          button.addEventListener("click", () => {
            button.parentElement.querySelectorAll("button").forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
            announce(`${button.innerText.trim()} filter selected locally. The displayed demonstration scene is unchanged.`);
          });
        } else if (/^(reset|lock target|polar|encounter)$/.test(label)) {
          button.addEventListener("click", () => {
            const state = button.getAttribute("aria-pressed") !== "true";
            button.setAttribute("aria-pressed", String(state));
            if (label === "reset") announce("Orbital camera reset to its reference orientation.");
            else announce(`${button.innerText.trim()} ${state ? "enabled" : "disabled"}.`);
          });
        }
      });
      document.querySelectorAll('main input[type="checkbox"], main input[type="range"]').forEach((input) => {
        input.addEventListener("input", () => {
          const label = input.closest("label")?.innerText.replace(/\s+/g, " ").trim();
          if (label) announce(`${label}: ${input.type === "checkbox" ? (input.checked ? "on" : "off") : `${input.value}%`}.`);
        });
      });
    }

    if (page === "object-catalog.html") {
      const localSearch = document.getElementById("catalogSearch");
      const rows = () => [...document.querySelectorAll("main tbody tr[data-api-record]")];
      const filterRows = (query) => rows().forEach((row) => { row.hidden = query && !row.innerText.toLowerCase().includes(query.toLowerCase()); });
      localSearch?.addEventListener("input", () => filterRows(localSearch.value.trim()));
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (label === "esc: clear") button.addEventListener("click", () => { if (localSearch) { localSearch.value = ""; filterRows(""); localSearch.focus(); } });
        if (label.includes("copy tle")) button.addEventListener("click", async () => {
          const tle = button.parentElement?.parentElement?.querySelector(".select-all")?.innerText.trim();
          if (!tle) return announce("No TLE text is available in the selected object details.");
          try { await navigator.clipboard.writeText(tle); announce("Displayed TLE text copied to the clipboard."); }
          catch { announce("Clipboard access is unavailable in this browser."); }
        });
        if (/^(all \(|active satellites|tracked debris|rocket bodies|defunct)/.test(label)) {
          button.addEventListener("click", () => {
            buttons.filter((item) => /^(all \(|active satellites|tracked debris|rocket bodies|defunct)/i.test(buttonLabel(item))).forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
            const key = label.startsWith("active") ? "active" : label.startsWith("tracked") ? "debris" : label.startsWith("rocket") ? "rocket" : label.startsWith("defunct") ? "defunct" : "";
            filterRows(key);
          });
        }
        if (label.includes("live sgp4 overlay")) button.addEventListener("click", () => {
          const enabled = button.getAttribute("aria-pressed") !== "true";
          button.setAttribute("aria-pressed", String(enabled));
          button.innerText = `Live SGP4 Overlay: ${enabled ? "ON" : "OFF"}`;
        });
      });
      document.querySelector("main tbody")?.addEventListener("click", (event) => {
        const row = event.target.closest("tr[data-api-record]");
        if (!row) return;
        rows().forEach((item) => item.removeAttribute("aria-selected"));
        row.setAttribute("aria-selected", "true");
        const detail = document.querySelector("main aside, main [data-object-details]");
        if (detail) detail.dataset.selectedObject = row.innerText.trim();
        window.dispatchEvent(new CustomEvent("debris:catalog-object-selected", { detail: { noradId: row.dataset.noradId || row.querySelector("[data-norad-id]")?.dataset.noradId } }));
      });
    }

    if (page === "historical-events.html") {
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (!/^(all historical events|catastrophic collisions|asat interceptions|battery\/propellant ruptures|anomalous fragments)/.test(label)) return;
        button.addEventListener("click", () => {
          const key = label.startsWith("catastrophic") ? "collision" : label.startsWith("asat") ? "asat interception" : label.startsWith("battery") ? "rupture" : label.startsWith("anomalous") ? "fragment" : "";
          applyTableFilter([...document.querySelectorAll("main table tbody tr[data-api-record]")], (row) => !key || row.innerText.toLowerCase().includes(key));
          buttons.filter((item) => /^(all historical events|catastrophic collisions|asat interceptions|battery\/propellant ruptures|anomalous fragments)/i.test(buttonLabel(item))).forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
          announce(`Showing loaded events matching ${key || "all categories"}.`);
        });
      });
    }

    if (page === "overview.html") {
      document.getElementById("refreshSyncBtn")?.addEventListener("click", async () => {
        const services = window.DebrisData?.services;
        if (!services) return announce("Data service is unavailable.");
        await Promise.all([services.tracking.load(), services.conjunctions.load()]);
        announce("Configured tracking and conjunction data refreshed.");
      });
      const rangeMenuBtn = document.getElementById("rangeMenuBtn");
      const rangeHours = [72, 24, 168];
      let rangeIndex = 0;
      rangeMenuBtn?.addEventListener("click", async () => {
        rangeIndex = (rangeIndex + 1) % rangeHours.length;
        const hours = rangeHours[rangeIndex];
        const label = document.getElementById("currentRangeText");
        if (label) label.textContent = hours === 24 ? "Next 24 Hours [Urgent TCA]" : hours === 168 ? "Next 7 Days [Extended]" : "Next 72 Hours [TCA Window]";
        await window.DebrisData?.services.conjunctions.load({ query: { lookaheadHours: hours } });
        announce(`Requested conjunction data for the next ${hours} hours from the configured service.`);
      });
    }

    if (page === "system-monitoring.html") {
      buttons.filter((button) => /new tracking task/i.test(button.innerText)).forEach((button) => button.addEventListener("click", () => announce("Tracking task unavailable: no sensor tasking service is connected. No task was submitted.")));
      let paused = false;
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (label === "clear") button.addEventListener("click", () => {
          const log = button.closest("section")?.querySelector("pre, [data-log-feed]") || document.querySelector("main pre, main [data-log-feed]");
          if (log) log.replaceChildren();
          else announce("Terminal output cleared.");
        });
        if (label === "pause") button.addEventListener("click", () => {
          paused = !paused;
          button.innerText = paused ? "RESUME" : "PAUSE";
          button.setAttribute("aria-pressed", String(paused));
          announce(paused ? "Live telemetry feed paused." : "Live telemetry feed resumed.");
        });
      });
    }

    if (page === "system-monitoring.html") {
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (!/^(all \(\d+\)|radar \(\d+\)|optical \(\d+\)|space-based \(\d+\))$/.test(label)) return;
        button.addEventListener("click", () => {
          const key = label.startsWith("radar") ? "radar" : label.startsWith("optical") ? "optical" : label.startsWith("space-based") ? "space-based" : "";
          applyTableFilter([...document.querySelectorAll("main table tbody tr[data-api-record]")], (entry) => {
            const modality = (entry.cells[1]?.innerText || entry.innerText).toLowerCase();
            return !key || (key === "radar" ? (modality.includes("radar") || modality.includes("an/fps")) : modality.includes(key));
          });
          buttons.filter((item) => /^(ALL \(\d+\)|RADAR \(\d+\)|OPTICAL \(\d+\)|SPACE-BASED \(\d+\))$/i.test(buttonLabel(item))).forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
          announce(`Showing loaded ${key || "all"} sensor stations.`);
        });
      });
    }

    if (page === "conjunction-analysis.html") {
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (/^(ric|eci|vnb|orbit node nadir|v-rel view)$/.test(label)) {
          button.addEventListener("click", () => {
            button.parentElement.querySelectorAll("button").forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
            announce(`Conjunction view set to ${button.innerText.trim()}.`);
          });
        } else if (label === "filter" || label.endsWith(" filter")) {
          button.addEventListener("click", () => {
            const input = [...document.querySelectorAll('main input[type="text"]')].find((item) => item.value);
            const threshold = Number(input?.value);
            const rows = [...document.querySelectorAll("main table tbody tr")];
            if (!input || !Number.isFinite(threshold) || threshold < 0) {
              announce("Enter a non-negative miss-distance threshold to filter the loaded encounters.");
              input?.focus();
              return;
            }
            applyTableFilter(rows, (row) => {
              const distanceText = row.cells[4]?.innerText || "";
              const distance = Number(distanceText.replace(/[^0-9.]/g, ""));
              return !Number.isFinite(distance) || distance <= threshold;
            });
            window.dispatchEvent(new CustomEvent("debris:conjunction-filter"));
            announce(`Showing loaded encounters at or below ${threshold} km.`);
          });
        } else if (/^restart_alt$|reset filters/.test(label)) {
          button.addEventListener("click", () => {
            const input = [...document.querySelectorAll('main input[type="text"]')].find((item) => item.value);
            if (input) input.value = input.defaultValue || "5.0";
            applyTableFilter([...document.querySelectorAll("main table tbody tr")], () => true);
            window.dispatchEvent(new CustomEvent("debris:conjunction-filter"));
            announce("Conjunction filters reset. Results update when assessment data is available.");
          });
        } else if (/run sgp4 screening/.test(label)) {
          button.addEventListener("click", async () => {
            const services = window.DebrisData?.services;
            if (!services) return announce("Screening unavailable: the data client is not ready.");
            const [events, propagation] = await Promise.all([services.conjunctions.load(), services.propagation.load()]);
            announce(events || propagation ? "Configured assessment data refreshed." : "Screening unavailable: no configured SGP4 or conjunction data source returned results.");
          });
        } else if (/simulate cam burn|uplink burn vector/.test(label)) {
          button.addEventListener("click", () => announce("Maneuver calculation unavailable: no validated propagation or maneuver service is connected."));
        }
      });
    }

    if (page === "ai-risk-assessment.html") {
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (/^(all \(|critical tier|watch \(|high uncertainty)/.test(label)) {
          button.addEventListener("click", () => {
            buttons.filter((item) => /^(all \(|critical tier|watch \(|high uncertainty)/i.test(buttonLabel(item))).forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
            const key = label.startsWith("critical") ? "critical" : label.startsWith("watch") ? "watch" : label.startsWith("high uncertainty") ? "uncertainty" : "";
            applyTableFilter([...document.querySelectorAll("main table tbody tr")], (row) => {
              const text = row.innerText.toLowerCase();
              return key === "critical" ? text.includes("critical") : key === "watch" ? text.includes("watch") : key === "uncertainty" ? (text.includes("uncertainty") || text.includes("ood") || text.includes("proxy")) : true;
            });
            announce(`${button.innerText.trim()} risk results selected.`);
          });
        } else if (/run inference batch/.test(label)) {
          button.addEventListener("click", () => {
            announce("Inference unavailable: no model inference service is connected. Displayed risk values are unchanged.");
          });
        } else if (/simulate cam burn/.test(label)) {
          button.addEventListener("click", () => announce("Maneuver calculation unavailable: no validated propagation or maneuver service is connected."));
        } else if (/task radar sensor|priority tracking|ephemeris refresh/.test(label)) {
          button.addEventListener("click", () => announce("Operator tasking unavailable: no sensor or ephemeris service is connected. No task was submitted."));
        } else if (/model diagnostics|evaluation report/.test(label)) {
          button.addEventListener("click", () => window.print());
        }
      });
    }

    if (page === "orbital-map.html") {
      buttons.forEach((button) => {
        const label = buttonLabel(button);
        if (/^[+-]\d+x$/.test(label)) {
          button.addEventListener("click", () => {
            button.parentElement.querySelectorAll("button").forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
            announce(`Orbital playback speed set to ${button.innerText.trim()}.`);
          });
        } else if (/simulate .*burn/.test(label)) {
          button.addEventListener("click", () => announce("Maneuver calculation unavailable: no validated propagation or maneuver service is connected."));
        } else if (/cdm logs/.test(label)) {
          button.addEventListener("click", () => {
            const log = [...document.querySelectorAll("main h2, main h3")].find((heading) => /log/i.test(heading.innerText));
            log?.scrollIntoView({ behavior: "smooth", block: "center" });
            announce("Showing the available conjunction and telemetry log section.");
          });
        } else if (/^(close|close panel|×|x)$/.test(label)) {
          button.addEventListener("click", () => {
            const panel = button.closest("aside") || button.closest("[data-object-details]") || button.parentElement?.parentElement;
            if (panel) panel.hidden = true;
          });
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", async () => {
    await mountGlobalNavigation();
    initializeAppShell();
    connectNavigation();
    connectResponsiveLayout();
    connectSearch();
    connectEmbeddedRouteLinks();
    connectDownloads();
    connectFallbackControls();
  });
})();
