(() => {
  const data = window.DebrisData;
  if (!data) return;
  const page = location.pathname.split("/").pop() || "overview.html";
  const main = document.querySelector("main");
  if (!main) return;
  const states = Object.fromEntries(Object.entries(data.store.getState()).map(([name, state]) => [name, { ...state }]));
  const text = (node) => (node?.innerText || node?.textContent || "").replace(/\s+/g, " ").trim();
  const normalized = (value) => value.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const getPath = (object, path) => path.split(".").reduce((value, key) => value?.[key], object);
  const dataValueLike = (value) => /^\s*[<>≤≥≈±]?\s*-?\d[\d,]*(?:\.\d+)?(?:\s*(?:[-–—/]\s*)?-?\d[\d,]*(?:\.\d+)?)?(?:\s*[a-zA-Z%°²³/·×-]+)*\s*$/.test(value || "");
  const format = (value, original = "") => {
    if (value === null || value === undefined || value === "") return "--";
    if (typeof value === "number") {
      const suffix = original.includes("%") ? "%" : "";
      const formatted = Number.isInteger(value) ? value.toLocaleString() : Math.abs(value) > 0 && Math.abs(value) < 0.0001 ? value.toExponential(3) : value.toLocaleString(undefined, { maximumFractionDigits: 4 });
      return `${formatted}${suffix}`;
    }
    return String(value);
  };

  const tableSpec = {
    "object-catalog.html": { service: "tracking", path: "objects", columns: [null, "noradId", "name", "objectType", "regime", "inclinationDeg", "raanDeg", "eccentricity", "meanMotionRevDay", "rcsM2", "tleAgeHours", "covarianceStatus"] },
    "conjunction-analysis.html": { service: "conjunctions", path: "events", columns: ["eventId", "primaryName", "secondaryName", "tca", "missDistanceKm", "relativeVelocityKmS", "combinedHbrM", "collisionProbability", "status"] },
    "ai-risk-assessment.html": { service: "risk", path: "assessments", columns: ["eventId", ["primaryName", "secondaryName"], "riskScore", ["collisionProbability", "missDistanceKm"], "riskDriver", "tier", "covarianceStatus", "recommendedAction"] },
    "historical-events.html": { service: "historicalEvents", path: "events", columns: [["eventId", "epoch"], ["primaryName", "secondaryName"], "classification", "regime", "initialFragments", "activeRemnants", "severity", "actions"] },
    "system-monitoring.html": { service: "sensors", path: "stations", columns: [["stationId", "name"], "modality", "frequency", "activeTarget", "covarianceSigma", "status"] },
    "settings.html": { service: "settings", path: "fleets", columns: ["name", "operator", "altitudeBand", "activeAssets", "autonomyMode", "status"] },
  };
  let selectedCatalogId = null;
  const listSpec = page === "overview.html" ? { service: "conjunctions", path: "events", selector: "[data-api-list='conjunctions']" } : null;
  let conjunctionFilter = "all";
  let selectedConjunctionId = null;
  const metricRules = [
    ["total tracked fragments", "historicalEvents", "summary.totalFragments"], ["total tracked", "tracking", "summary.totalObjects"], ["active satellites", "tracking", "summary.activeSatellites"],
    ["tracked debris", "tracking", "summary.debrisObjects"], ["data integrity", "tracking", "summary.dataIntegrityPercent"],
    ["screened pairs", "conjunctions", "summary.screenedPairs"], ["close approaches", "conjunctions", "summary.closeApproaches"],
    ["critical risks", "conjunctions", "summary.criticalCount"], ["au-roc", "risk", "summary.auroc"],
    ["operator relief", "risk", "summary.operatorReliefPercent"], ["brier score", "risk", "summary.brierScore"],
    ["f1 @ red tier", "risk", "summary.f1"], ["inference latency", "inference", "summary.latencyMs"],
    ["corpus scope", "reports", "summary.totalEventsAnalyzed"], ["kinematics v rel mean", "reports", "summary.meanRelativeVelocityKmS"],
    ["hard body radius", "settings", "summary.hardBodyRadiusM"],
    ["ood monitor", "risk", "summary.inDistributionPercent"], ["total tracked fragments", "historicalEvents", "summary.totalFragments"],
    ["active remnant", "historicalEvents", "summary.activeRemnantsPercent"], ["mean orbital field age", "historicalEvents", "summary.meanOrbitalFieldAgeYears"],
    ["mean orbital lifetime", "historicalEvents", "summary.meanOrbitalLifetimeYears"], ["metric coverage score", "reports", "summary.metricCoveragePercent"],
    ["close-approach volume", "reports", "summary.closeApproachEvents"], ["relative velocity mean", "reports", "summary.meanRelativeVelocityKmS"],
    ["astrodynamic model", "reports", "summary.modelReliabilityPercent"], ["sensor grid uptime", "sensors", "summary.uptimePercent"],
    ["real-time track rate", "sensors", "summary.trackRate"], ["end-to-end ingestion latency", "ingestion", "summary.latencyMs"],
    ["covariance quality", "tracking", "summary.covarianceQualityPercent"], ["collision avoidance threshold", "settings", "summary.collisionProbabilityThreshold"],
    ["lookahead horizon", "settings", "summary.lookaheadHours"], ["stale-epoch alert", "settings", "summary.staleEpochHours"],
    ["object catalog", "tracking", "summary.totalObjects"], ["active population", "tracking", "summary.activeSatellites"], ["active payloads", "tracking", "summary.activeSatellites"],
    ["debris & fragments", "tracking", "summary.debrisObjects"], ["conjunction events", "conjunctions", "summary.totalEvents"],
    ["spent stages & defunct", "tracking", "summary.rocketBodiesAndDefunct"], ["ephemeris freshness", "tracking", "summary.ephemerisFreshnessPercent"],
    ["90-day conjunction volume", "reports", "summary.closeApproachEvents"], ["total cataloged population analyzed", "reports", "summary.totalEventsAnalyzed"],
    ["peak spatial flux zone", "historicalEvents", "summary.peakSpatialFluxObjects"], ["post-maneuver miss distance", "maneuvers", "summary.postManeuverMissDistanceKm"],
    ["propellant budget impact", "maneuvers", "summary.propellantBudgetImpactPercent"], ["hpop propagator latency", "propagation", "summary.latencyMs"],
    ["risk score", "risk", "summary.riskScore"], ["latency", "ingestion", "summary.latencyMs"],
    ["active nodes", "sensors", "summary.activeNodes"], ["nodes synchronized", "sensors", "summary.synchronizedNodes"],
  ];
  const metricBindings = [];
  function selectedConjunctionEvent() {
    const events = filteredConjunctionEvents();
    if (!Array.isArray(events) || !events.length) return null;
    return events.find((event) => String(event.eventId) === String(selectedConjunctionId)) || events[0];
  }
  function filteredConjunctionEvents() {
    const events = states.conjunctions?.data?.events;
    if (!Array.isArray(events)) return [];
    const selects = [...main.querySelectorAll("select")];
    const primaryValue = selects[1]?.value || "";
    const targetValue = selects[2]?.value || "";
    const riskValue = selects[3]?.value || "";
    const distanceInput = main.querySelector('input[type="number"], input[inputmode="decimal"], input[type="text"]');
    const threshold = Number(distanceInput?.value);
    const horizon = selects[0]?.value || "";
    return events.filter((event) => {
      const primary = event.primaryObject || {};
      const secondary = event.secondaryObject || {};
      if (primaryValue && !/^all$/i.test(primaryValue) && !/all constellation/i.test(primaryValue) && !/^data unavailable$/i.test(primaryValue) && String(primary.noradId ?? "") !== primaryValue) return false;
      if (/tracked debris only/i.test(targetValue) && !/debris|fragment/i.test(`${secondary.objectType || event.secondaryType || ""}`)) return false;
      if (/active crossers/i.test(targetValue) && !/active|payload|satellite/i.test(`${secondary.objectType || event.secondaryType || ""}`)) return false;
      if (/^critical/i.test(riskValue) && !/critical|high/i.test(String(event.tier || event.status || ""))) return false;
      if (/^warning/i.test(riskValue) && !/warning|watch|medium/i.test(String(event.tier || event.status || ""))) return false;
      if (/^low risk/i.test(riskValue) && !/low|nominal|safe/i.test(String(event.tier || event.status || ""))) return false;
      if (/covariance deficient/i.test(riskValue) && !/missing|poor|invalid|deficient/i.test(String(event.covarianceStatus || event.status || ""))) return false;
      if (Number.isFinite(threshold) && threshold >= 0 && Number.isFinite(Number(event.missDistanceKm)) && Number(event.missDistanceKm) > threshold) return false;
      const tca = Date.parse(event.tca || "");
      const deltaHours = (tca - Date.now()) / 3600000;
      if (Number.isFinite(tca) && /^Next 24 Hours/i.test(horizon) && (deltaHours < 0 || deltaHours > 24)) return false;
      if (Number.isFinite(tca) && /^Next 72 Hours/i.test(horizon) && (deltaHours < 0 || deltaHours > 72)) return false;
      if (Number.isFinite(tca) && /^Next 7 Days/i.test(horizon) && (deltaHours < 0 || deltaHours > 168)) return false;
      if (Number.isFinite(tca) && /^Archived Campaign/i.test(horizon) && deltaHours > -720) return false;
      return true;
    });
  }
  function renderConjunctionFilters() {
    if (page !== "conjunction-analysis.html") return;
    const assetLabel = [...main.querySelectorAll("label")].find((node) => /primary asset \(fleet\)/i.test(text(node)));
    const assetSelect = assetLabel?.parentElement?.querySelector("select");
    if (!assetSelect) return;
    const objects = states.tracking?.data?.objects;
    const previous = assetSelect.value;
    assetSelect.replaceChildren();
    const option = (label, value, disabled = false) => {
      const node = document.createElement("option"); node.textContent = label; node.value = value; node.disabled = disabled; return node;
    };
    if (!Array.isArray(objects) || !objects.length) {
      assetSelect.append(option("Data unavailable", "", true));
      assetSelect.append(option("All Constellation Assets", "all"));
      assetSelect.value = "";
      return;
    }
    assetSelect.append(option("All Constellation Assets", "all"));
    objects.forEach((object) => assetSelect.append(option(`${object.name || "Orbital object"} [#${object.noradId ?? "--"}]`, String(object.noradId ?? object.name ?? ""))));
    assetSelect.value = [...assetSelect.options].some((item) => item.value === previous) ? previous : "all";
  }
  function renderConjunctionDetails() {
    if (page !== "conjunction-analysis.html") return;
    const event = selectedConjunctionEvent();
    const primary = event?.primaryObject || {};
    const secondary = event?.secondaryObject || {};
    const set = (node, value, fallback = "--") => { if (node) node.textContent = value == null || value === "" ? fallback : String(value); };
    const cards = [...main.querySelectorAll("div")].filter((node) => node.classList.contains("lg:col-span-4"));
    const primaryCard = cards[0], encounterCard = cards[1], secondaryCard = cards[2];
    const banner = main.querySelector(".bg-error-container\\/40");
    const title = banner?.querySelector(".font-headline-md");
    set(title, event ? `${event.tier || event.status || "Conjunction"} // ${event.eventId || "--"}` : "No conjunction assessment data available. Connect a valid data source to view assessment results.", "No conjunction assessment data available. Connect a valid data source to view assessment results.");
    const alert = banner?.querySelector(".bg-error");
    set(alert, event ? event.tier || event.status : null, "Awaiting data");
    const bannerTca = [...(banner?.querySelectorAll("span") || [])].find((node) => text(node).startsWith("TCA:"));
    set(bannerTca, event ? `TCA: ${format(event.tca)}` : null, "TCA: --");
    set(primaryCard?.querySelector("h3"), event ? event.primaryName || primary.name : null, "Awaiting data");
    set(primaryCard?.querySelector("p"), event ? `NORAD #${primary.noradId ?? "--"} // INT DES: ${primary.intlDesignator || "--"}` : null, "NORAD #-- // INT DES: --");
    set(primaryCard?.querySelector(".mb-3 .font-telemetry-sm"), primary.noradId == null ? null : `ID: ${primary.noradId}`, "ID: --");
    const primaryValues = [...(primaryCard?.querySelectorAll(".mt-4.grid > div") || [])].map((cell) => cell.querySelector("div:last-child"));
    [
      primary.altitudeKm == null ? null : `${format(primary.altitudeKm)} km${primary.regime ? ` (${primary.regime})` : ""}`,
      event?.combinedHbrM == null ? null : `${format(event.combinedHbrM)} m radius`,
      primary.covarianceStatus || event?.primaryCovarianceStatus,
      primary.epochAge || event?.epochAge,
    ].forEach((value, index) => set(primaryValues[index], value, "--"));
    const primaryFooter = primaryCard?.querySelector(".mt-3.pt-2");
    if (primaryFooter) {
      const spans = primaryFooter.querySelectorAll("span");
      set(spans[0], primary.propulsion ? `Propulsion: ${primary.propulsion}` : null, "Propulsion: --");
      set(spans[1], primary.maneuverable == null ? null : `Maneuverable: ${primary.maneuverable ? "YES" : "NO"}`, "Maneuverable: --");
    }
    set(secondaryCard?.querySelector("h3"), event ? event.secondaryName || secondary.name : null, "Awaiting data");
    set(secondaryCard?.querySelector("p"), event ? `NORAD #${secondary.noradId ?? "--"} // INT DES: ${secondary.intlDesignator || "--"}` : null, "NORAD #-- // INT DES: --");
    set(secondaryCard?.querySelector(".mb-3 .font-telemetry-sm"), secondary.objectType ? `TYPE: ${secondary.objectType}` : null, "TYPE: --");
    const secondaryValues = [...(secondaryCard?.querySelectorAll(".mt-4.grid > div") || [])].map((cell) => cell.querySelector("div:last-child"));
    [
      secondary.perigeeKm == null && secondary.apogeeKm == null ? null : `${format(secondary.perigeeKm)} / ${format(secondary.apogeeKm)} km`,
      secondary.rcsM2 == null ? null : `${format(secondary.radiusM)} m (${format(secondary.rcsM2)} m²)`,
      secondary.covarianceStatus || event?.secondaryCovarianceStatus,
      secondary.source,
    ].forEach((value, index) => set(secondaryValues[index], value, "--"));
    const secondaryFooter = secondaryCard?.querySelector(".mt-3.pt-2");
    if (secondaryFooter) {
      const spans = secondaryFooter.querySelectorAll("span");
      set(spans[0], secondary.status ? `Payload Status: ${secondary.status}` : null, "Payload Status: --");
      set(spans[1], secondary.maneuverable == null ? null : `Maneuverability: ${secondary.maneuverable ? "Maneuverable" : "Non-maneuverable"}`, "Maneuverability: --");
    }
    if (encounterCard) {
      const headingValue = encounterCard.querySelector(".font-headline-xl span");
      set(headingValue, event?.missDistanceM ?? (event?.missDistanceKm == null ? null : Number(event.missDistanceKm) * 1000));
      const components = event?.missDistanceComponentsM || {};
      [...encounterCard.querySelectorAll(".w-full.mt-4.grid > div")].forEach((cell) => {
        const label = cell.querySelector("span")?.textContent || "";
        const key = /Radial/.test(label) ? "radialM" : /In-Track/.test(label) ? "inTrackM" : "crossTrackM";
        const value = components[key];
        set(cell.querySelector("span:last-child"), value == null ? null : `${format(value)} m`, "-- m");
      });
      const speed = [...encounterCard.querySelectorAll("strong")][0];
      const angle = [...encounterCard.querySelectorAll("strong")][1];
      set(speed, event?.relativeVelocityKmS == null ? null : `${format(event.relativeVelocityKmS)} km/s`, "-- km/s");
      set(angle, event?.collisionAngleDeg == null ? null : `${format(event.collisionAngleDeg)}°`, "--°");
    }
    const labelValues = (labels) => {
      labels.forEach(([label, value, suffix]) => {
        const node = [...main.querySelectorAll("span,div")].find((item) => item.children.length === 0 && text(item).replace(/:$/, "") === label);
        set(node?.nextElementSibling, value == null ? null : `${format(value)}${suffix || ""}`, `--${suffix || ""}`);
      });
    };
    labelValues([
      ["Calculated TCA", event?.tca], ["Combined Hard-Body Radius (HBR)", event?.combinedHbrM, " meters"],
      ["Foster Collision Probability (Pc)", event?.collisionProbability], ["Maneuver Decision Cutoff", event?.maneuverDecisionCutoff],
      ["Encounter Tilt (θ)", event?.encounterTiltDeg, "°"], ["Integration Area", event?.integrationAreaM2, " m²"],
      ["Foster Integral Pc", event?.collisionProbability], ["Monte Carlo Check", event?.monteCarloCollisionProbability],
    ]);
    const count = Array.isArray(states.conjunctions?.data?.events) ? states.conjunctions.data.events.length : null;
    const queueSummary = [...main.querySelectorAll("p")].find((node) => node.textContent.includes("No conjunction assessment data available."));
    if (queueSummary) queueSummary.textContent = event ? `${count ?? 0} conjunction events returned by the configured data source.` : "No conjunction assessment data available. Connect a valid data source to view assessment results.";
    const stream = [...main.querySelectorAll("span")].find((node) => text(node) === "UNAVAILABLE");
    if (stream && stream.closest(".bg-surface-container")) set(stream, states.conjunctions?.phase === "success" ? "DATA AVAILABLE" : "UNAVAILABLE");
    const maneuver = event ? (states.maneuvers?.data?.recommendations || []).find((item) => String(item.eventId) === String(event.eventId)) : null;
    const risk = event ? (states.risk?.data?.assessments || []).find((item) => String(item.eventId) === String(event.eventId)) : null;
    const recommendation = maneuver || risk?.recommendedAction && { strategy: risk.recommendedAction };
    const recommendationHeading = [...main.querySelectorAll("h2")].find((node) => /AI Collision Avoidance Recommendation/i.test(text(node)));
    const recommendationPanel = recommendationHeading?.closest(".p-space-lg.rounded-xl");
    if (recommendationPanel) {
      const textNodes = [...recommendationPanel.querySelectorAll("span,div,p")].filter((node) => node.children.length === 0);
      const findLabel = (label) => textNodes.find((node) => text(node).toLowerCase() === label.toLowerCase());
      const strategyLabel = findLabel("Recommended Strategy");
      set(strategyLabel?.nextElementSibling, recommendation?.strategy || recommendation?.maneuverType);
      const epochLabel = findLabel("Optimal Burn Epoch"); set(epochLabel?.nextElementSibling, recommendation?.burnEpoch);
      const deltaLabel = findLabel("Impulse Magnitude (ΔV)"); set(deltaLabel?.nextElementSibling, recommendation?.deltaVKmS == null ? null : `ΔV = ${format(recommendation.deltaVKmS)} km/s`);
      const missLabel = findLabel("Post-Maneuver Miss Distance"); set(missLabel?.nextElementSibling, recommendation?.postBurnMissDistanceKm == null ? null : `${format(recommendation.postBurnMissDistanceKm)} km`);
      const propellantLabel = findLabel("Propellant Budget Impact"); set(propellantLabel?.nextElementSibling, recommendation?.propellantBudgetImpactPercent == null ? null : `${format(recommendation.propellantBudgetImpactPercent)}%`);
    }
  }
  function conjunctionChart(payload, key) {
    if (!payload) return null;
    const direct = getPath(payload, `charts.${key}`);
    let chosen = filteredConjunctionEvents();
    if (selectedConjunctionId != null) chosen = chosen.filter((event) => String(event.eventId) === String(selectedConjunctionId));
    if (/b-plane/i.test(key)) {
      const series = chosen.map((event) => {
        const point = event.bPlanePositionKm || event.bPlanePositionM || event.encounterPlane?.positionKm || event.encounterPlane?.positionM;
        if (!point) return null;
        const x = Number(point.radialKm ?? point.radialM ?? point.x);
        const y = Number(point.crossTrackKm ?? point.crossTrackM ?? point.y);
        if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
        return { name: event.eventId || "Conjunction", color: /critical|high/i.test(String(event.tier || event.status)) ? "error" : "primary", points: [{ x, y, eventId: event.eventId }] };
      }).filter(Boolean);
      if (series.length) {
        const x = series.flatMap((item) => item.points.map((point) => point.x));
        const y = series.flatMap((item) => item.points.map((point) => point.y));
        const xSpan = Math.max(1, ...x.map((value) => Math.abs(value))) * 1.2;
        const ySpan = Math.max(1, ...y.map((value) => Math.abs(value))) * 1.2;
        return { type: "scatter", xDomain: payload.bPlaneDomainX || [-xSpan, xSpan], yDomain: payload.bPlaneDomainY || [-ySpan, ySpan], series };
      }
      if (direct) {
        if (selectedConjunctionId == null) return direct;
        const linked = (direct.series || []).filter((item) => String(item.eventId || item.name || "") === String(selectedConjunctionId));
        if (linked.length) return { ...direct, series: linked };
      }
      return null;
    }
    if (/trajectory-ric/i.test(key)) {
      const series = chosen.map((event) => {
        const positions = event.trajectoryRIC;
        if (!Array.isArray(positions)) return null;
        const points = positions.map((point) => ({ x: Number(point.radialKm), y: Number(point.inTrackKm), crossTrackKm: Number(point.crossTrackKm), eventId: event.eventId })).filter((point) => Number.isFinite(point.x) && Number.isFinite(point.y) && Number.isFinite(point.crossTrackKm));
        return points.length ? { name: event.eventId || "Conjunction trajectory", color: "secondary", points } : null;
      }).filter(Boolean);
      if (series.length) return { type: "line", series };
      if (direct) {
        if (selectedConjunctionId == null) return direct;
        const linked = (direct.series || []).filter((item) => String(item.eventId || item.name || "") === String(selectedConjunctionId));
        if (linked.length) return { ...direct, series: linked };
      }
      return null;
    }
    return direct || null;
  }
  const derivedMetric = (service, dataObject, path) => {
    const configured = dataObject ? getPath(dataObject, path) : undefined;
    if (configured !== undefined && configured !== null && configured !== "") return configured;
    if (service === "tracking" && Array.isArray(dataObject?.objects)) {
      const objects = dataObject.objects;
      if (path === "summary.totalObjects") return objects.length;
      if (path === "summary.activeSatellites") return objects.filter((object) => /active|satellite/i.test(`${object.status || ""} ${object.objectType || ""}`)).length;
      if (path === "summary.debrisObjects") return objects.filter((object) => /debris|fragment/i.test(String(object.objectType || ""))).length;
    }
    if (service === "conjunctions" && Array.isArray(dataObject?.events)) {
      if (path === "summary.totalEvents" || path === "summary.closeApproaches") return dataObject.events.length;
      if (path === "summary.criticalCount") return dataObject.events.filter((event) => /high|critical/i.test(String(event.tier || event.status || ""))).length;
    }
    return undefined;
  };
  const metricSelector = ".font-headline-xl, .font-headline-lg, .font-headline-md, .font-telemetry-lg, .font-telemetry-md, .text-headline-xl, .text-headline-lg";
  const metricNodes = [...main.querySelectorAll(metricSelector)].filter((node) => !/^H[1-6]$/.test(node.tagName) && !node.closest("button,svg") && (dataValueLike(text(node)) || text(node) === "--") && text(node).length < 32);
  for (const element of metricNodes) {
    const card = element.closest("article, section, .rounded, .rounded-lg, .rounded-xl");
    const labels = [...(card?.querySelectorAll("h2,h3,.font-label-sm,.font-label-md,.text-label-sm,.text-label-md") || [])]
      .filter((candidate) => candidate.closest("article,section,.rounded,.rounded-lg,.rounded-xl") === card)
      .map((candidate) => normalized(text(candidate)));
    const rule = metricRules.find(([label]) => labels.some((candidate) => candidate.includes(normalized(label))));
    if (rule) {
      const [label, service, path] = rule;
      element.dataset.apiMetric = `${service}:${path}`;
      element.dataset.apiOriginal = text(element);
      element.setAttribute("aria-label", `${label}: unavailable until data is connected`);
      metricBindings.push({ element, service, path });
    }
    if (!element.dataset.apiMetric) {
      element.dataset.apiOriginal = text(element);
      element.dataset.apiMetric = "unmapped";
      element.textContent = "--";
      element.setAttribute("aria-label", "Value unavailable until data is connected");
    } else element.textContent = "--";
  }
  const countBindings = [
    ["filterAll", "All", null],
    ["filterHigh", "High Priority", (event) => /high|critical/i.test(String(event.tier || event.status || ""))],
    ["filterCov", "Req Covariance", (event) => /covariance/i.test(String(event.status || event.covarianceStatus || ""))],
  ];
  function renderCounts() {
    countBindings.forEach(([id, label, filter]) => {
      const button = document.getElementById(id);
      if (!button) return;
      const events = states.conjunctions?.data?.events;
      const count = Array.isArray(events) ? (filter ? events.filter(filter).length : events.length) : null;
      button.textContent = `${label} (${count === null ? "--" : count})`;
    });
    const tracking = states.tracking?.data?.objects;
    const risk = states.risk?.data?.assessments;
    const history = states.historicalEvents?.data?.events;
    const stations = states.sensors?.data?.stations;
    const updateCountButton = (button, count) => {
      if (!button) return;
      const label = (button.textContent || "").trim().replace(/\s*\([^)]*\)\s*$/, "");
      button.textContent = `${label} (${count == null ? "--" : count})`;
    };
    if (page === "object-catalog.html") {
      main.querySelectorAll("button").forEach((button) => {
        const label = text(button).replace(/\s*\([^)]*\)\s*$/, "").toLowerCase();
        if (!/^(all|active satellites|tracked debris|rocket bodies|defunct)$/.test(label)) return;
        const count = Array.isArray(tracking) ? label === "all" ? tracking.length : tracking.filter((item) => {
          const type = `${item.objectType || ""} ${item.status || ""}`.toLowerCase();
          return label === "active satellites" ? /active|satellite/.test(type) && !/defunct/.test(type) : label === "tracked debris" ? /debris|fragment/.test(type) : label === "rocket bodies" ? /rocket|upper stage/.test(type) : /defunct/.test(type);
        }).length : null;
        updateCountButton(button, count);
      });
    }
    if (page === "ai-risk-assessment.html") {
      const button = [...main.querySelectorAll("button")].find((item) => /^All \(/i.test(text(item)));
      updateCountButton(button, Array.isArray(risk) ? risk.length : null);
    }
    if (page === "historical-events.html") {
      const button = [...main.querySelectorAll("button")].find((item) => /^All Historical Events/i.test(text(item)));
      updateCountButton(button, Array.isArray(history) ? history.length : null);
    }
    if (page === "system-monitoring.html") {
      main.querySelectorAll("button").forEach((button) => {
        const label = text(button).replace(/\s*\([^)]*\)\s*$/, "").toLowerCase();
        if (!/^(all|radar|optical|space-based)$/.test(label)) return;
        const count = Array.isArray(stations) ? label === "all" ? stations.length : stations.filter((item) => String(item.modality || "").toLowerCase().includes(label)).length : null;
        updateCountButton(button, count);
      });
    }
    if (page === "orbital-map.html") {
      const objects = states.tracking?.data?.objects;
      const byRegime = (regime) => Array.isArray(objects) ? objects.filter((object) => {
        const value = String(object.regime || "").toLowerCase();
        if (value) return value.includes(regime.toLowerCase());
        const altitude = Number(object.altitudeKm);
        return Number.isFinite(altitude) && (regime === "LEO" ? altitude < 2000 : regime === "MEO" ? altitude >= 2000 && altitude < 35786 : regime === "GEO" ? Math.abs(altitude - 35786) < 500 : false);
      }) : null;
      main.querySelectorAll('label input[type="checkbox"]').forEach((input) => {
        const label = input.closest("label");
        const title = text(label?.querySelector("span")).match(/^(LEO|MEO|GEO|HEO)/i)?.[1]?.toUpperCase();
        const countNode = [...(label?.querySelectorAll("span") || [])].find((node) => /^\d[\d,]*$/.test(text(node)) || node.className.includes("bg-surface-container-lowest"));
        if (countNode && title) countNode.textContent = byRegime(title)?.length.toLocaleString() || (byRegime(title) ? "0" : "--");
      });
      const viewport = main.querySelector("[data-api-viewport-counts]");
      if (viewport) viewport.textContent = Array.isArray(objects) ? `${objects.filter((object) => Number.isFinite(Number(object.latitudeDeg)) && Number.isFinite(Number(object.longitudeDeg))).length.toLocaleString()} / ${objects.length.toLocaleString()}` : "-- / --";
      main.querySelectorAll("[data-api-regime-stat]").forEach((node) => {
        const regimeObjects = byRegime(node.dataset.apiRegimeStat);
        const percent = regimeObjects && Array.isArray(objects) && objects.length ? regimeObjects.length / objects.length * 100 : null;
        node.textContent = regimeObjects ? `${regimeObjects.length.toLocaleString()} objects (${percent === null ? "--" : `${percent.toFixed(1)}%`})` : "-- objects (--%)";
      });
      const coverage = main.querySelector("[data-api-radar-coverage]");
      if (coverage) {
        const value = states.sensors?.data?.summary?.coveragePercent;
        coverage.textContent = value == null ? "--" : `${format(value)}%`;
      }
    }
    if (page === "overview.html") {
      const objects = states.tracking?.data?.objects;
      const panel = [...main.querySelectorAll("h3")].find((node) => /distribution by regime/i.test(text(node)))?.parentElement?.parentElement?.parentElement;
      if (panel) {
        const rows = panel.querySelectorAll(".space-y-space-sm.my-auto > div");
        rows.forEach((row) => {
          const label = text(row.querySelector("span"))?.split(/[ (]/)[0].toUpperCase();
          const matchesRegime = (object) => {
            const regime = String(object.regime || "").toLowerCase();
            if (regime) return regime.includes(label.toLowerCase());
            const altitude = Number(object.altitudeKm);
            return Number.isFinite(altitude) && (label === "LEO" ? altitude < 2000 : label === "MEO" ? altitude >= 2000 && altitude < 35786 : label === "GEO" ? Math.abs(altitude - 35786) < 500 : false);
          };
          const regimeObjects = Array.isArray(objects) ? objects.filter(matchesRegime) : null;
          const output = row.querySelector(".flex.justify-between span:last-child");
          if (output) {
            const percentage = regimeObjects && objects.length ? regimeObjects.length / objects.length * 100 : null;
            output.textContent = regimeObjects ? `${regimeObjects.length.toLocaleString()} objects (${percentage === null ? "--" : `${percentage.toFixed(1)}%`})` : "-- objects (--%)";
          }
          const categories = ["active", "defunct", "rocket", "debris"];
          row.querySelectorAll('[style*="width:"]').forEach((bar, index) => {
            const total = regimeObjects?.length || 0;
            const categoryCount = regimeObjects?.filter((object) => {
              const type = `${object.objectType || ""} ${object.status || ""}`.toLowerCase();
              return categories[index] === "active" ? /active|satellite/.test(type) && !/defunct/.test(type) : categories[index] === "defunct" ? /defunct/.test(type) : categories[index] === "rocket" ? /rocket|upper stage/.test(type) : /debris|fragment/.test(type);
            }).length;
            bar.style.width = total && regimeObjects ? `${categoryCount / total * 100}%` : "0%";
          });
        });
      }
      const objectsForKpis = Array.isArray(objects) ? objects : null;
      main.querySelectorAll("[data-object-type-count]").forEach((node) => {
        const kind = node.dataset.objectTypeCount;
        const count = objectsForKpis?.filter((object) => {
          const type = `${object.objectType || ""} ${object.status || ""}`.toLowerCase();
          return kind === "active" ? /active|satellite/.test(type) && !/defunct/.test(type) : kind === "defunct" ? /defunct/.test(type) : kind === "rocket" ? /rocket|upper stage/.test(type) : /debris|fragment/.test(type);
        }).length;
        node.textContent = objectsForKpis ? `${kind === "active" ? "Act" : kind === "defunct" ? "Def" : kind === "rocket" ? "R/B" : "Deb"}: ${count.toLocaleString()}` : `${kind === "active" ? "Act" : kind === "defunct" ? "Def" : kind === "rocket" ? "R/B" : "Deb"}: --`;
      });
    }
  }
  function renderInference() {
    const model = main.querySelector("[data-api-inference-model]");
    const status = main.querySelector("[data-api-inference-status]");
    const latency = main.querySelector("[data-api-inference-latency]");
    if (!model && !status && !latency) return;
    const state = states.inference;
    const summary = state?.data?.summary || {};
    if (model) model.textContent = summary.modelVersion || "--";
    if (latency) latency.textContent = summary.latencyMs == null ? "-- ms" : `${format(summary.latencyMs)} ms`;
    if (status) {
      const label = summary.status || (state?.phase === "loading" ? "LOADING" : state?.phase === "error" ? "ERROR" : "UNAVAILABLE");
      const dot = status.querySelector("span");
      if (dot) {
        dot.className = `w-1.5 h-1.5 rounded-full ${state?.phase === "success" ? "bg-tertiary" : state?.phase === "loading" ? "bg-secondary" : "bg-outline"}`;
        if (state?.phase !== "success") dot.classList.remove("animate-ping");
      }
      status.className = `${state?.phase === "success" ? "text-tertiary" : "text-outline"} flex items-center gap-1 font-medium`;
      status.lastChild.textContent = label;
    }
    const convergence = [...main.querySelectorAll("span,p,div")].find((node) => node.children.length === 0 && /ensemble model converged/i.test(text(node)));
    if (convergence) convergence.textContent = summary.convergenceStatus || summary.modelStatus || (state?.phase === "loading" ? "Model status loading" : state?.phase === "error" ? "Model status unavailable" : "Model status unavailable");
  }
  function renderUnavailableOperationalClaims() {
    const replacements = new Map([
      ["ALL ENGINES NOMINAL", "UNAVAILABLE"], ["HEALTHY", "UNAVAILABLE"], ["ONLINE", "UNAVAILABLE"],
      ["STABLE", "UNAVAILABLE"], ["AUTO-BURN ARMED", "UNAVAILABLE"], ["SIMULATION READY", "UNAVAILABLE"],
      ["PASSIVE PASS", "UNAVAILABLE"], ["CONVERGED SGP4/HPOP", "UNAVAILABLE"],
      ["COVARIANCE EIGENVALUES CONVERGED", "UNAVAILABLE"],
    ]);
    main.querySelectorAll("span,p,strong,small,div").forEach((node) => {
      if (node.children.length) return;
      const value = text(node);
      if (replacements.has(value.toUpperCase())) {
        node.textContent = replacements.get(value.toUpperCase());
        node.classList.remove("text-tertiary", "text-error", "bg-tertiary/15", "bg-tertiary/10", "border-tertiary/30");
        node.classList.add("text-outline");
      } else if (/^CURRENT SOLAR Kp:/i.test(value)) {
        node.textContent = "CURRENT SOLAR Kp: -- (UNAVAILABLE)";
      } else if (/^OOD SAFETY INTERLOCK:/i.test(value)) {
        node.textContent = "OOD SAFETY INTERLOCK: UNAVAILABLE";
      } else if (/^Ensemble Model Converged$/i.test(value)) {
        node.textContent = "Model status unavailable";
      } else if (/Autonomous maneuver vector calculated\./i.test(value)) {
        node.textContent = "Maneuver recommendation unavailable.";
      } else if (/^SIMULATION READY$/i.test(value)) {
        node.textContent = "UNAVAILABLE";
      }
    });
    const claimPattern = /^(?:ALL ENGINES NOMINAL|HEALTHY|ONLINE|STABLE|AUTO-BURN ARMED|SIMULATION READY|PASSIVE PASS|CONVERGED SGP4\/HPOP|COVARIANCE EIGENVALUES CONVERGED)$/i;
    const claimWalker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    while (claimWalker.nextNode()) {
      const node = claimWalker.currentNode;
      if (!claimPattern.test(node.nodeValue.trim())) continue;
      node.nodeValue = node.nodeValue.replace(node.nodeValue.trim(), "UNAVAILABLE");
      node.parentElement?.classList.remove("text-tertiary", "text-error", "bg-tertiary/15", "bg-tertiary/10", "border-tertiary/30");
      node.parentElement?.classList.add("text-outline");
    }
    if (page === "analytics-reports.html") {
      main.querySelectorAll("p,div").forEach((node) => {
        if (!/reduced nominal operator conjunction assessment workload/i.test(text(node))) return;
        if ([...node.querySelectorAll("p,div")].some((child) => child !== node && /reduced nominal operator conjunction assessment workload/i.test(text(child)))) return;
        node.textContent = "No report data available.";
      });
    }
    if (page === "settings.html") {
      main.querySelectorAll("p,span").forEach((node) => {
        if (/Increases ballistics coefficient \(BSTAR\) covariance bounds by/i.test(text(node))) node.textContent = "Settings data unavailable.";
      });
    }
  }
  function renderSettings() {
    if (page !== "settings.html") return;
    const tracking = states.tracking?.data;
    const assets = document.querySelector("[data-settings-tracked-assets]");
    const integrity = document.querySelector("[data-settings-data-integrity]");
    if (assets) {
      const count = derivedMetric("tracking", tracking, "summary.activeSatellites");
      assets.textContent = count == null ? "-- active nodes" : `${format(count)} active nodes`;
    }
    if (integrity) {
      const value = tracking ? getPath(tracking, "summary.dataIntegrityPercent") : undefined;
      integrity.textContent = value == null ? "-- Ephemeris Integrity" : `${format(value)}% Ephemeris Integrity`;
    }
    const badges = [...main.querySelectorAll("span")].filter((node) => text(node).toUpperCase() === "CONNECTED");
    badges.forEach((badge, index) => {
      const service = index === 0 ? "tracking" : "ingestion";
      const state = states[service];
      badge.textContent = state?.phase === "success" ? "AVAILABLE" : state?.phase === "error" ? "ERROR" : "UNAVAILABLE";
      badge.classList.remove("text-tertiary", "bg-tertiary/15", "border-tertiary/30");
      badge.classList.add("text-outline");
    });
    const webhook = main.querySelector('input[title*="Webhook"], input[placeholder*="Endpoint not configured"]');
    if (webhook && !webhook.value) webhook.placeholder = "Endpoint not configured";
  }

  function renderMetrics() {
    metricBindings.forEach(({ element, service, path }) => {
      const state = states[service];
      const value = derivedMetric(service, state?.data, path);
      const original = element.dataset.apiOriginal || "";
      let rendered = format(value, original);
      if (original.includes("/") && path.endsWith("auroc")) rendered = `${format(value, original)} / ${format(state?.data ? getPath(state.data, "summary.prAuc") : undefined, original)}`;
      element.textContent = rendered;
      element.title = state?.phase === "error" ? `Data request failed: ${state.error}` : state?.phase === "unavailable" ? "Data unavailable: configure this service endpoint" : "";
      element.setAttribute("aria-label", `${path.split(".").pop()}: ${element.textContent}`);
    });
  }

  const table = main.querySelector("table");
  const tableBody = table?.querySelector("tbody");
  const spec = tableSpec[page];
  if (table && tableBody && spec) {
    table.dataset.apiService = spec.service;
    table.setAttribute("aria-busy", "false");
  }

  function renderConjunctionList() {
    if (!listSpec) return;
    const container = main.querySelector(listSpec.selector);
    if (!container) return;
    const state = states[listSpec.service];
    const events = state?.data ? (getPath(state.data, listSpec.path) || []) : [];
    container.replaceChildren();
    if (!Array.isArray(events) || events.length === 0) {
      const empty = document.createElement("div");
      empty.className = "p-space-sm rounded bg-surface-container text-outline font-telemetry-sm";
      empty.textContent = state?.phase === "loading" ? "Loading conjunction data…" : state?.phase === "error" ? "Conjunction data request failed." : "No conjunction data available.";
      container.append(empty);
      return;
    }
    const visibleEvents = events.filter((event) => conjunctionFilter === "all" || (conjunctionFilter === "high" ? /high|critical/i.test(String(event.tier || event.status || "")) : /covariance/i.test(String(event.status || event.covarianceStatus || ""))));
    visibleEvents.forEach((event) => {
      const critical = /critical|high/i.test(String(event.tier || event.status || ""));
      const card = document.createElement("article");
      card.dataset.conjunctionTier = critical ? "high" : "routine";
      card.dataset.searchable = "";
      card.className = `p-space-sm rounded bg-surface-container border-l-4 ${critical ? "border-error" : "border-secondary"} shadow-sm flex flex-col gap-2`;
      const header = document.createElement("div"); header.className = "flex items-center justify-between";
      const id = document.createElement("span"); id.className = `font-headline-sm text-headline-sm ${critical ? "text-error" : "text-secondary"} font-bold tracking-tight`; id.textContent = event.eventId || "--";
      const badge = document.createElement("span"); badge.className = "px-1.5 py-0.5 rounded bg-surface-container-lowest text-on-surface-variant font-telemetry-sm text-[10px] font-bold uppercase tracking-wider"; badge.textContent = event.tier || event.status || "--";
      header.append(id, badge);
      const pair = document.createElement("div"); pair.className = "flex items-center justify-between text-on-surface font-medium font-body-sm";
      pair.textContent = `${event.primaryName || "--"}  /  ${event.secondaryName || "--"}`;
      const detail = document.createElement("div"); detail.className = "p-1.5 rounded bg-surface-container-lowest font-telemetry-sm text-telemetry-sm space-y-0.5 text-on-surface-variant";
      detail.textContent = `TCA: ${format(event.tca)} · Miss distance: ${format(event.missDistanceKm, "km")} km · Pc: ${format(event.collisionProbability)}`;
      const link = document.createElement("a"); link.href = "conjunction-analysis.html"; link.className = "text-primary font-body-sm hover:underline"; link.textContent = "Open conjunction assessment →";
      card.append(header, pair, detail, link); container.append(card);
    });
  }

  function clearDisconnectedStatusClaims() {
    document.querySelectorAll("aside span").forEach((node) => {
      if (text(node).toUpperCase() !== "ONLINE") return;
      node.classList.remove("text-tertiary"); node.classList.add("text-outline");
      node.querySelectorAll(".animate-pulse").forEach((pulse) => { pulse.classList.remove("bg-tertiary", "animate-pulse"); pulse.classList.add("bg-outline"); });
      const textNode = [...node.childNodes].find((child) => child.nodeType === Node.TEXT_NODE && child.nodeValue.trim());
      if (textNode) textNode.nodeValue = textNode.nodeValue.replace(/ONLINE/i, "UNAVAILABLE");
    });
    document.querySelectorAll("header").forEach((header) => {
      const walker = document.createTreeWalker(header, NodeFilter.SHOW_TEXT);
      const datePattern = /\b20\d{2}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}:\d{2}\s+UTC)?\b/g;
      while (walker.nextNode()) {
        datePattern.lastIndex = 0;
        if (datePattern.test(walker.currentNode.nodeValue)) walker.currentNode.nodeValue = walker.currentNode.nodeValue.replace(datePattern, "--");
      }
      header.querySelectorAll("div,span").forEach((node) => {
        if (/^(?:SYNCED|SGP4 SYNC):/i.test(text(node))) node.textContent = "DATA SYNC: UNAVAILABLE";
        if (/MODE: DEMONSTRATION DATA \(SIMULATED\)/i.test(text(node))) node.textContent = "MODE: DATA UNAVAILABLE";
      });
    });
    document.querySelectorAll("aside span").forEach((node) => {
      if (/^SIM v\d/i.test(text(node))) node.textContent = "UNAVAILABLE";
    });
    document.querySelectorAll('button[aria-label*="notification" i] .bg-error.rounded-full').forEach((node) => { node.hidden = true; node.style.display = "none"; });
    const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (/DATA MODE: DEMONSTRATION \(SIMULATED TLE\/COVARIANCE\)/i.test(node.nodeValue)) node.nodeValue = `DATA MODE: ${data.fixtureMode ? "CONTROLLED TEST FIXTURE" : "LIVE DATA UNAVAILABLE"}`;
      if (/LAST SGP4 INGEST:/i.test(node.nodeValue)) node.nodeValue = "LAST SGP4 INGEST: --";
      if (/^\s*LIVE\s*$/.test(node.nodeValue)) node.nodeValue = "UNAVAILABLE";
      node.nodeValue = node.nodeValue.replace(/\b20\d{2}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}:\d{2}\s+UTC)?\b/g, "--");
      node.nodeValue = node.nodeValue.replace(/\b\d{2}:\d{2}:\d{2}\b/g, "--");
      node.nodeValue = node.nodeValue.replace(/\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2}\b/g, "--");
      node.nodeValue = node.nodeValue.replace(/\bREADY\s*[•·]\s*\d+\s*ms\b/g, "DATA UNAVAILABLE");
    }
  }

  function clearOverviewTelemetry() {
    if (page !== "overview.html") return;
    const log = main.querySelector("[data-api-log]");
    if (log) {
      log.replaceChildren();
      const empty = document.createElement("div"); empty.className = "text-outline font-telemetry-sm py-2"; empty.textContent = "No ingestion or processing events available."; log.append(empty);
    }
    const stats = main.querySelectorAll("[data-telemetry-value]");
    stats.forEach((node) => { node.textContent = "--"; });
  }
  function neutralizeStaticOperationalData() {
    main.querySelectorAll("table tbody").forEach((body) => {
      if (body === tableBody) return;
      const table = body.closest("table");
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = table?.querySelectorAll("thead th").length || 1;
      cell.className = "py-4 px-space-sm text-center text-outline font-telemetry-sm";
      cell.textContent = "No data available.";
      row.append(cell);
      body.replaceChildren(row);
    });
    const controls = "button,option,select,input,textarea,label,h1,h2,h3,h4,h5,h6,header,nav,svg,[data-ui-constant]";
    const unsafe = /\d|#(?:CA|HE|EV)-|STARLINK|COSMOS|ONEWEB|FENGYUN|LANDSAT|IRIDIUM|NAVSTAR|TIANGONG|SENTINEL|P_col|\bPc\s*[:=]/i;
    const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const parent = node.parentElement;
      if (!parent || parent.closest(controls)) continue;
      const value = node.nodeValue;
      const named = value.replace(/\b(?:STARLINK|COSMOS|ONEWEB|FENGYUN|LANDSAT|IRIDIUM|NAVSTAR|TIANGONG|SENTINEL)(?:-[A-Z0-9]+)?\b/gi, "Orbital object");
      if (page !== "settings.html") {
        if (page === "conjunction-analysis.html") {
          node.nodeValue = named;
          continue;
        }
        node.nodeValue = named.replace(/\b\d[\d,]*(?:\.\d+)?(?:e[+-]?\d+)?/gi, "--").replace(/\+--/g, "--");
        continue;
      }
      if (!unsafe.test(value)) continue;
      node.nodeValue = named
        .replace(/#(?:CA|HE|EV)-\d{4}-\d+/gi, "#--")
        .replace(/\bP_col\s*[:=]\s*[\d.eE+-]+/gi, "P_col: --")
        .replace(/\bPc\s*[:=]\s*[\d.eE+-]+/gi, "Pc: --")
        .replace(/\b\d{4}-\d{2}-\d{2}\b|\b\d{2}:\d{2}:\d{2}\b/g, "--")
        .replace(/\b[+-]?\d[\d,]*(?:\.\d+)?(?:e[+-]?\d+)?/gi, "--")
        .replace(/\+--/g, "--");
    }
    const staticRecordName = /\b(?:STARLINK|COSMOS|ONEWEB|FENGYUN|LANDSAT|IRIDIUM|NAVSTAR|TIANGONG|SENTINEL)(?:[-\s]+[A-Z0-9]+)?\b|#(?:CA|HE|EV)-\d+/i;
    main.querySelectorAll("span,p,strong,td,small,li,h1,h2,h3,h4,h5,h6").forEach((node) => {
      if (staticRecordName.test(node.textContent || "")) node.textContent = "Data unavailable";
    });
    main.querySelectorAll("option").forEach((option) => {
      if (staticRecordName.test(option.textContent || "")) { option.textContent = "Data unavailable"; option.disabled = true; }
    });
    main.querySelectorAll("svg text").forEach((node) => {
      const value = node.textContent || "";
      if (staticRecordName.test(value) || /(?:P_col|\bPc\s*[:=]|\d[\d,.]*\s*(?:km|m|%|km\/s|m\/s))/i.test(value)) node.textContent = "--";
    });
    if (page === "ai-risk-assessment.html") {
      main.querySelectorAll("h1,h2,h3,h4,h5,h6").forEach((node) => { if (/conjunction\s+#/i.test(text(node))) node.textContent = "Conjunction details unavailable"; });
      main.querySelectorAll("p,span,div").forEach((node) => {
        if (node.children.length) return;
        if (/\b(?:ACTIVE|ARMED)\b/i.test(text(node)) && /pipeline|interlock|solar|tier/i.test(node.parentElement?.textContent || "")) node.textContent = "UNAVAILABLE";
        if (/benign noise flocks/i.test(text(node))) node.textContent = "No risk data available";
      });
    }
  }
  function renderCriticalConjunction() {
    if (page !== "overview.html") return;
    const critical = document.getElementById("criticalConjunctionIndicator");
    if (!critical) return;
    const events = states.conjunctions?.data?.events || [];
    const event = events.find((item) => /critical|high/i.test(String(item.tier || item.status || "")));
    critical.hidden = !event;
    critical.style.display = event ? "" : "none";
    if (event) {
      const value = critical.querySelector("[data-critical-value]") || critical.querySelector("span");
      if (value) value.textContent = event.collisionProbability == null ? "--" : format(event.collisionProbability);
    }
  }
  function renderTable() {
    if (!table || !tableBody || !spec) return;
    const state = states[spec.service];
    table.setAttribute("aria-busy", String(state?.phase === "loading" || state?.phase === "refreshing"));
    table.dataset.dataState = state?.phase || "unavailable";
    const rows = state?.data ? (page === "conjunction-analysis.html" ? filteredConjunctionEvents() : (getPath(state.data, spec.path) || [])) : [];
    tableBody.replaceChildren();
    if (!Array.isArray(rows) || rows.length === 0) {
      if (page === "conjunction-analysis.html") selectedConjunctionId = null;
      const row = document.createElement("tr");
      row.dataset.apiEmptyState = "true";
      const cell = document.createElement("td");
      cell.colSpan = table.querySelectorAll("thead th").length || spec.columns.length;
      cell.className = "py-4 px-space-sm text-center text-outline font-telemetry-sm";
      cell.textContent = state?.phase === "loading" ? "Loading data…" : state?.phase === "error" ? "Data request failed. Retry when the service is available." : page === "conjunction-analysis.html" ? "No conjunction events available." : state?.phase === "empty" ? "No records returned." : page === "ai-risk-assessment.html" ? "Awaiting data." : page === "analytics-reports.html" ? "No data available." : "Data unavailable. Connect the relevant API service.";
      row.append(cell);
      tableBody.append(row);
      return;
    }
    if (page === "conjunction-analysis.html" && selectedConjunctionId && !rows.some((record) => String(record.eventId) === String(selectedConjunctionId))) selectedConjunctionId = null;
    rows.forEach((record) => {
      const row = document.createElement("tr");
      row.dataset.apiRecord = "true";
      if (record?.eventId != null) row.dataset.eventId = String(record.eventId);
      if (record?.noradId != null) row.dataset.noradId = String(record.noradId);
      row.dataset.searchable = "";
      const count = table.querySelectorAll("thead th").length || spec.columns.length;
      spec.columns.slice(0, count).forEach((key) => {
        const cell = document.createElement("td");
        const value = Array.isArray(key) ? key.map((item) => record?.[item]).filter((item) => item !== undefined && item !== null && item !== "").join(" / ") : key ? record?.[key] : "";
        cell.textContent = format(value);
        row.append(cell);
      });
      tableBody.append(row);
    });
    if (page === "conjunction-analysis.html" && !tableBody.dataset.selectionBound) {
      tableBody.dataset.selectionBound = "true";
      tableBody.addEventListener("click", (event) => {
        const row = event.target.closest("tr[data-event-id]");
        if (!row) return;
        selectedConjunctionId = row.dataset.eventId;
        renderConjunctionDetails();
        renderCharts();
      });
    }
    if (page === "conjunction-analysis.html") renderConjunctionDetails();
  }

  function chartId(svg, index) {
    if (svg.dataset.apiChartKey) return svg.dataset.apiChartKey;
    const heading = svg.closest("section, article, .rounded, .bg-surface-container")?.querySelector("h2,h3") || svg.parentElement?.querySelector("h2,h3");
    const title = normalized(text(heading)) || `chart ${index + 1}`;
    return title.replace(/\s+/g, "-");
  }
  const chartDefs = {
    "ai-risk-assessment.html": ["risk", "risk"],
    "analytics-reports.html": ["reports", "reports"],
    "conjunction-analysis.html": ["conjunctions", "conjunctions"],
    "historical-events.html": ["historicalEvents", "historicalEvents", "historicalEvents"],
    "overview.html": ["conjunctions"],
    "system-monitoring.html": ["sensors", "sensors"],
  }[page] || [];
  const svgCandidates = [...main.querySelectorAll("svg")].filter((svg) => !svg.closest("nav, header, aside"));
  const charts = svgCandidates.filter((svg) => {
    if (["orbital-map.html", "system-monitoring.html"].includes(page)) return false;
    if (["ai-risk-assessment.html", "historical-events.html"].includes(page)) return svg.classList.contains("h-64");
    if (["conjunction-analysis.html", "analytics-reports.html"].includes(page)) return true;
    if (page === "overview.html") return Boolean(svg.getAttribute("viewBox") && svg.classList.contains("overflow-visible"));
    return false;
  });
  const chartBindings = [];
  charts.forEach((svg, index) => {
    const service = chartDefs[index];
    if (!service) return;
    const key = chartId(svg, index);
    svg.dataset.apiChart = key;
    svg.dataset.apiService = service;
    const host = svg.parentElement;
    if (host) {
      host.classList.add("relative");
      const note = document.createElement("div");
      note.className = "data-chart-state absolute inset-0 flex items-center justify-center text-outline font-telemetry-sm text-center pointer-events-none";
      note.dataset.chartState = key;
      note.textContent = "Data unavailable";
      note.setAttribute("role", "status");
      host.append(note);
    }
    chartBindings.push({ svg, key, service });
  });
  const progressServices = {
    "overview.html": "tracking", "orbital-map.html": "tracking", "object-catalog.html": "tracking",
    "conjunction-analysis.html": "conjunctions", "ai-risk-assessment.html": "risk",
    "historical-events.html": "historicalEvents", "analytics-reports.html": "reports",
    "system-monitoring.html": "sensors", "settings.html": "settings",
  };
  const progressService = progressServices[page] || "tracking";
  const progressBindings = [...main.querySelectorAll('[style*="width:"]')].map((bar, index) => {
    const labelContainer = bar.closest("li, article, tr") || bar.parentElement?.parentElement || bar.parentElement;
    const key = normalized(text(labelContainer)).slice(0, 100).replace(/\s+/g, "-") || `progress-${index + 1}`;
    bar.dataset.apiBar = key;
    bar.dataset.apiService = progressService;
    return { bar, key, service: progressService };
  });
  function renderProgressBars() {
    progressBindings.forEach(({ bar, key, service }) => {
      const state = states[service];
      const value = state?.data?.bars?.[key] ?? state?.data?.visualizations?.bars?.[key];
      const percent = value === null || value === undefined || value === "" ? Number.NaN : Number(value);
      bar.style.width = Number.isFinite(percent) ? `${Math.max(0, Math.min(100, percent))}%` : "0%";
      bar.setAttribute("aria-valuenow", Number.isFinite(percent) ? String(percent) : "");
      bar.setAttribute("aria-valuetext", Number.isFinite(percent) ? `${percent}%` : "Data unavailable");
    });
  }

  function clearChart(svg) {
    svg.querySelectorAll("g[data-api-series]").forEach((series) => series.remove());
  }
  function chartBounds(svg, chart) {
    const values = (svg.getAttribute("viewBox") || "0 0 400 200").split(/[ ,]+/).map(Number);
    const [x0, y0, w, h] = values.length === 4 ? values : [0, 0, 400, 200];
    const xDomain = chart.xDomain || [0, Math.max(1, ...(chart.series || []).flatMap((series) => (series.points || []).map((point) => Number(Array.isArray(point) ? point[0] : point.x) || 0)))];
    const yValues = (chart.series || []).flatMap((series) => (series.points || []).map((point) => Number(Array.isArray(point) ? point[1] : point.y) || 0));
    const yDomain = chart.yDomain || [Math.min(0, ...yValues), Math.max(1, ...yValues)];
    return { x: x0 + w * 0.1, y: y0 + h * 0.12, w: w * 0.84, h: h * 0.72, xDomain, yDomain };
  }
  function renderChart(svg, chart) {
    clearChart(svg);
    if (!chart || !Array.isArray(chart.series) || !chart.series.some((series) => series.points?.length)) return false;
    const bounds = chartBounds(svg, chart);
    const project = (point) => {
      const x = Number(Array.isArray(point) ? point[0] : point.x);
      const y = Number(Array.isArray(point) ? point[1] : point.y);
      return [bounds.x + ((x - bounds.xDomain[0]) / (bounds.xDomain[1] - bounds.xDomain[0] || 1)) * bounds.w, bounds.y + bounds.h - ((y - bounds.yDomain[0]) / (bounds.yDomain[1] - bounds.yDomain[0] || 1)) * bounds.h];
    };
    const palette = { primary: "text-primary-container", secondary: "text-secondary", tertiary: "text-tertiary", error: "text-error" };
    chart.series.forEach((series) => {
      const points = series.points || [];
      const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
      group.dataset.apiSeries = "true";
      group.setAttribute("class", palette[series.color] || "text-primary-container");
      if (chart.type === "bar") {
        const zero = project([Number(Array.isArray(points[0]) ? points[0][0] : points[0]?.x), bounds.yDomain[0]])[1];
        const barWidth = Math.max(2, bounds.w / Math.max(1, points.length) * 0.58);
        points.forEach((point) => {
          const [x, y] = project(point);
          const bar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
          bar.setAttribute("x", String(x - barWidth / 2)); bar.setAttribute("y", String(Math.min(y, zero)));
          bar.setAttribute("width", String(barWidth)); bar.setAttribute("height", String(Math.max(0, Math.abs(zero - y))));
          bar.setAttribute("fill", "currentColor"); group.append(bar);
        });
      } else if (chart.type === "scatter") {
        points.forEach((point) => {
          const [x, y] = project(point); const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
          dot.setAttribute("cx", String(x)); dot.setAttribute("cy", String(y)); dot.setAttribute("r", "3"); dot.setAttribute("fill", "currentColor");
          const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
          title.textContent = point.eventId ? `${point.eventId}: ${Array.isArray(point) ? point[0] + ", " + point[1] : `${point.x}, ${point.y}`}` : `${series.name || "Series"}: ${Array.isArray(point) ? point[1] : point.y}`;
          dot.append(title); group.append(dot);
        });
      } else {
        const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
        path.setAttribute("d", points.map((point, i) => { const [x, y] = project(point); return `${i ? "L" : "M"}${x},${y}`; }).join(" "));
        path.setAttribute("fill", "none"); path.setAttribute("stroke", "currentColor"); path.setAttribute("stroke-width", "2"); group.append(path);
        points.forEach((point) => {
          const [x, y] = project(point);
          const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
          dot.setAttribute("cx", String(x)); dot.setAttribute("cy", String(y)); dot.setAttribute("r", "2.5"); dot.setAttribute("fill", "currentColor");
          const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
          title.textContent = `${point.eventId || series.eventId || series.name || "Trajectory"}: ${point.x}, ${point.y}${Number.isFinite(point.crossTrackKm) ? `, ${point.crossTrackKm}` : ""}`;
          dot.append(title); group.append(dot);
        });
      }
      svg.append(group);
    });
    return true;
  }
  function renderCharts() {
    chartBindings.forEach(({ svg, key, service }) => {
      const state = states[service];
      const chart = page === "conjunction-analysis.html" ? conjunctionChart(state?.data, key) : state?.data ? getPath(state.data, `charts.${key}`) : null;
      const populated = renderChart(svg, chart);
      const note = svg.parentElement?.querySelector(`[data-chart-state="${CSS.escape(key)}"]`);
      if (note) {
        note.textContent = populated ? "" : state?.phase === "loading" ? "Loading data…" : state?.phase === "error" ? "Chart data unavailable because the request failed" : page === "conjunction-analysis.html" ? "Awaiting conjunction data" : "No chart data available";
        note.hidden = populated;
      }
      svg.dataset.dataState = populated ? "success" : (state?.phase || "unavailable");
      svg.setAttribute("aria-label", populated ? `${key} chart with API data` : `${key} chart: data unavailable`);
    });
  }

  function configureGlobe() {
    if (page === "orbital-map.html") return configureOrbitalMap();
    if (page !== "overview.html") return;
    const canvas = document.getElementById("orbitCanvas");
    if (!canvas) return;
    window.addEventListener("debris:object-selected", (event) => updateSelectedObject(event.detail));
    function updateSelectedObject(object) {
      const panel = document.querySelector("[data-selected-object-panel]");
      if (!panel) return;
      const name = panel.querySelector("[data-object-name]");
      const id = panel.querySelector("[data-object-id]");
      const status = panel.querySelector("[data-object-status]");
      if (!object) {
        if (name) name.textContent = "No object selected";
        if (id) id.textContent = "--";
        if (status) status.textContent = "DATA UNAVAILABLE";
        panel.querySelectorAll("[data-object-value]").forEach((node) => { node.textContent = "--"; });
        return;
      }
      if (name) name.textContent = object.name || `OBJECT ${object.noradId ?? "--"}`;
      if (id) id.textContent = object.noradId ?? "--";
      if (status) status.textContent = object.status || "--";
      const values = { altitudeKm: object.altitudeKm, regime: object.regime, inclinationDeg: object.inclinationDeg, epoch: object.epoch || object.timestamp, periodMinutes: object.periodMinutes, eccentricity: object.eccentricity, source: object.source };
      panel.querySelectorAll("[data-object-value]").forEach((node) => { node.textContent = values[node.dataset.objectValue] ?? "--"; });
    }
    function renderObjects() {
      const tracking = states.tracking?.data?.objects || [];
      const propagation = states.propagation?.data?.positions || [];
      const latest = new Map(propagation.map((position) => [String(position.noradId), position]));
      const objects = tracking.map((object) => {
        const merged = { ...object, ...(latest.get(String(object.noradId)) || {}) };
        if ((!Number.isFinite(Number(merged.latitudeDeg)) || !Number.isFinite(Number(merged.longitudeDeg)) || !Number.isFinite(Number(merged.altitudeKm))) && merged.positionKm) {
          const { x, y, z } = merged.positionKm;
          const radius = Math.hypot(Number(x), Number(y), Number(z));
          if (radius > 0) {
            merged.latitudeDeg = Math.asin(Number(z) / radius) * 180 / Math.PI;
            merged.longitudeDeg = Math.atan2(Number(y), Number(x)) * 180 / Math.PI;
            merged.altitudeKm = radius - 6371;
          }
        }
        return merged;
      })
        .filter((object) => Number.isFinite(Number(object.latitudeDeg)) && Number.isFinite(Number(object.longitudeDeg)) && Number.isFinite(Number(object.altitudeKm)));
      window.DEBRIS_GLOBE_OBJECTS = objects;
      window.dispatchEvent(new CustomEvent("debris:globe-data", { detail: objects }));
      canvas.dataset.dataState = objects.length ? "success" : (states.tracking?.phase || "unavailable");
      canvas.setAttribute("aria-label", objects.length ? `Orbital globe with ${objects.length} API-provided objects` : "Orbital globe with no orbital object data available");
      if (!objects.length) updateSelectedObject(null);
    }
    window.addEventListener("debris:data-change", renderObjects);
    renderObjects();
  }
  function configureOrbitalMap() {
    const globe = [...main.querySelectorAll("div")].find((node) => node.classList.contains("w-[440px]") && node.classList.contains("h-[440px]") && node.classList.contains("rounded-full"));
    if (!globe) return;
    const overlay = document.createElement("div");
    overlay.className = "absolute inset-0 z-20 pointer-events-none";
    overlay.dataset.apiOrbitalMarkers = "true";
    globe.append(overlay);
    const rings = [...main.querySelectorAll("div")].filter((node) => ["w-[680px]", "w-[530px]", "w-[536px]"].some((size) => node.classList.contains(size)));
    rings.forEach((node) => { node.hidden = true; node.style.display = "none"; });
    const inspector = main.querySelectorAll("aside");
    const panel = inspector[inspector.length - 1];
    const nameNode = panel?.querySelector("[data-object-name]");
    const metaNode = panel?.querySelector("[data-object-meta]");
    const fields = panel?.querySelectorAll("[data-orbit-field]") || [];
    let selectedId = null;
    const checkboxes = [...main.querySelectorAll('input[type="checkbox"]')];
    main.querySelectorAll("[data-api-static-marker]").forEach((node) => { node.hidden = true; node.style.display = "none"; });
    panel?.querySelector("[data-api-static-conjunction]")?.setAttribute("hidden", "");
    function selected(object) {
      if (nameNode) nameNode.textContent = object?.name || (object ? `OBJECT ${object.noradId ?? "--"}` : "No object selected");
      if (metaNode) metaNode.textContent = object ? `NORAD #${object.noradId ?? "--"} · ${object.objectType || "--"} · ${object.status || "--"}` : "NORAD #-- · Object data unavailable";
      const p = object?.positionKm || {};
      const v = object?.velocityKmS || {};
      const radius = [p.x, p.y, p.z].every((value) => Number.isFinite(Number(value))) ? Math.hypot(Number(p.x), Number(p.y), Number(p.z)) : null;
      const speed = [v.x, v.y, v.z].every((value) => Number.isFinite(Number(value))) ? Math.hypot(Number(v.x), Number(v.y), Number(v.z)) : null;
      const values = {
        radiusKm: radius, positionXKm: p.x, positionYKm: p.y, positionZKm: p.z, speedKmS: speed,
        velocityXKmS: v.x, velocityYKmS: v.y, velocityZKmS: v.z,
        semiMajorAxisKm: object?.semiMajorAxisKm, altitudeKm: object?.altitudeKm, eccentricity: object?.eccentricity,
        inclinationDeg: object?.inclinationDeg, raanDeg: object?.raanDeg, argumentOfPerigeeDeg: object?.argumentOfPerigeeDeg,
        meanAnomalyDeg: object?.meanAnomalyDeg, epoch: object?.epoch || object?.timestamp,
      };
      fields.forEach((node) => { node.textContent = format(values[node.dataset.orbitField]); });
    }
    function update() {
      const tracking = states.tracking?.data?.objects || [];
      const positions = states.propagation?.data?.positions || [];
      const latest = new Map(positions.map((position) => [String(position.noradId), position]));
      const objects = tracking.map((object) => {
        const merged = { ...object, ...(latest.get(String(object.noradId)) || {}) };
        if ((!Number.isFinite(Number(merged.latitudeDeg)) || !Number.isFinite(Number(merged.longitudeDeg)) || !Number.isFinite(Number(merged.altitudeKm))) && merged.positionKm) {
          const { x, y, z } = merged.positionKm;
          const radius = Math.hypot(Number(x), Number(y), Number(z));
          if (radius > 0) {
            merged.latitudeDeg = Math.asin(Number(z) / radius) * 180 / Math.PI;
            merged.longitudeDeg = Math.atan2(Number(y), Number(x)) * 180 / Math.PI;
            merged.altitudeKm = radius - 6371;
          }
        }
        return merged;
      }).filter((object) => Number.isFinite(Number(object.latitudeDeg)) && Number.isFinite(Number(object.longitudeDeg)) && Number.isFinite(Number(object.altitudeKm)));
      overlay.replaceChildren();
      const regimeControls = checkboxes.filter((input) => /leo|meo|geo|heo|molniya/i.test(input.closest("label")?.innerText || ""));
      const selectedRegimes = regimeControls.filter((input) => input.checked);
      const markerPasses = (object) => selectedRegimes.some((input) => {
        const label = input.closest("label")?.innerText.toLowerCase() || "";
        const regime = String(object.regime || "").toLowerCase();
        const matches = label.includes("leo") ? regime.includes("leo") : label.includes("meo") ? regime.includes("meo") : label.includes("geo") ? regime.includes("geo") : /heo|molniya/.test(regime);
        return matches;
      });
      objects.filter(markerPasses).forEach((object) => {
        const lat = Number(object.latitudeDeg) * Math.PI / 180;
        const lon = Number(object.longitudeDeg) * Math.PI / 180;
        const front = Math.cos(lat) * Math.cos(lon);
        if (front < 0) return;
        const radius = 50 + Math.max(0, Number(object.altitudeKm)) / 6371 * 3;
        const marker = document.createElement("button");
        marker.type = "button"; marker.className = `absolute w-2 h-2 -translate-x-1/2 -translate-y-1/2 rounded-full pointer-events-auto ${/debris|fragment/i.test(String(object.objectType)) ? "bg-error" : "bg-primary"}`;
        marker.style.left = `${50 + Math.sin(lon) * Math.cos(lat) * radius}%`;
        marker.style.top = `${50 - Math.sin(lat) * radius}%`;
        marker.title = `${object.name || "Orbital object"} · ${object.noradId ?? "--"}`;
        marker.setAttribute("aria-label", marker.title);
        marker.dataset.noradId = String(object.noradId ?? "");
        const type = `${object.objectType || ""} ${object.status || ""}`.toLowerCase();
        const opacityControl = [...main.querySelectorAll('input[type="range"]')].find((input) => {
          const label = input.closest(".space-y-1")?.innerText.toLowerCase() || "";
          return label.includes(/active|satellite/.test(type) ? "active satellites" : /defunct/.test(type) ? "defunct payloads" : /rocket|upper stage/.test(type) ? "rocket upper stages" : "fragmentation debris");
        });
        marker.style.opacity = opacityControl ? String(Number(opacityControl.value) / 100) : "1";
        marker.setAttribute("aria-pressed", String(String(selectedId) === String(object.noradId)));
        overlay.append(marker);
      });
      overlay.dataset.objectCount = String(objects.length);
      globe.dataset.dataState = objects.length ? "success" : (states.tracking?.phase || "unavailable");
      const selectedObject = objects.find((object) => String(object.noradId) === String(selectedId));
      if (!selectedObject) { selectedId = null; selected(null); } else selected(selectedObject);
      const events = states.conjunctions?.data?.events || [];
      const alert = panel?.querySelector("[data-api-static-conjunction]");
      const event = events.find((item) => /high|critical/i.test(String(item.tier || item.status || "")));
      if (alert) {
        alert.hidden = !event;
        alert.style.display = event ? "" : "none";
        if (event) {
          alert.querySelector("[data-event-id]").textContent = event.eventId || "--";
          alert.querySelector("[data-event-tier]").textContent = event.tier || event.status || "--";
          alert.querySelector("[data-event-secondary]").textContent = event.secondaryName || "--";
          alert.querySelector("[data-event-tca]").textContent = format(event.tca);
          alert.querySelector("[data-event-miss]").textContent = event.missDistanceKm == null ? "--" : `${format(event.missDistanceKm)} km`;
          alert.querySelectorAll("[data-event-relative]").forEach((node) => { node.textContent = format(event.relativePositionKm?.[node.dataset.eventRelative]); });
        }
      }
      events.filter((item) => Number.isFinite(Number(item.latitudeDeg)) && Number.isFinite(Number(item.longitudeDeg))).forEach((eventItem) => {
        const lat = Number(eventItem.latitudeDeg) * Math.PI / 180;
        const lon = Number(eventItem.longitudeDeg) * Math.PI / 180;
        if (Math.cos(lat) * Math.cos(lon) < 0) return;
        const marker = document.createElement("span");
        marker.className = "absolute w-2.5 h-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-error pointer-events-none";
        marker.style.left = `${50 + Math.sin(lon) * Math.cos(lat) * 50}%`;
        marker.style.top = `${50 - Math.sin(lat) * 50}%`;
        marker.title = eventItem.eventId || "Conjunction";
        overlay.append(marker);
      });
    }
    overlay.addEventListener("click", (event) => {
      const marker = event.target.closest("[data-norad-id]");
      if (!marker) return;
      selectedId = marker.dataset.noradId;
      const object = (states.tracking?.data?.objects || []).find((item) => String(item.noradId) === String(selectedId));
      if (object) selected(object);
    });
    selected(null);
    checkboxes.forEach((input) => input.addEventListener("change", update));
    main.querySelectorAll('input[type="range"]').forEach((input) => input.addEventListener("input", update));
    window.addEventListener("debris:data-change", update);
    update();
  }

  function renderAll() {
    renderConjunctionFilters();
    renderMetrics();
    renderTable();
    renderConjunctionDetails();
    renderConjunctionList();
    renderCharts();
    renderProgressBars();
    renderCounts();
    renderInference();
    renderSettings();
    renderCriticalConjunction();
    renderUnavailableOperationalClaims();
    if (page === "object-catalog.html") renderCatalogSelection((states.tracking?.data?.objects || []).find((object) => String(object.noradId) === String(selectedCatalogId)) || null);
  }
  function renderCatalogSelection(object) {
    if (page !== "object-catalog.html") return;
    const panel = [...main.querySelectorAll("div")].find((node) => node.classList.contains("xl:w-[32%]") && node.querySelector(".font-headline-lg"));
    if (!panel) return;
    const title = panel.querySelector(".font-headline-lg");
    if (title) title.textContent = object?.name || "No object selected";
    const header = title?.parentElement?.parentElement?.parentElement;
    const status = header?.querySelector(".bg-tertiary\\/15");
    if (status) status.textContent = object?.status || "UNAVAILABLE";
    const meta = header?.querySelector(".font-telemetry-sm.text-outline");
    if (meta) meta.textContent = object ? `NORAD ID: ${object.noradId ?? "--"} · INTL DES: ${object.intlDesignator || "--"}` : "NORAD ID: -- · INTL DES: --";
    const alertButton = [...panel.querySelectorAll("button")].find((button) => /alert/i.test(text(button)));
    const eventData = states.conjunctions?.data?.events;
    const alerts = object && Array.isArray(eventData) ? eventData.filter((item) => item.primaryName === object.name || item.secondaryName === object.name).length : null;
    if (alertButton) alertButton.lastChild.textContent = ` ${alerts == null ? "--" : alerts} Alert${alerts === 1 ? "" : "s"}`;
    const values = {
      "Semi-Major Axis (a)": object?.semiMajorAxisKm == null ? "--" : `${format(object.semiMajorAxisKm)} km`,
      "Inclination (i)": object?.inclinationDeg == null ? "--" : `${format(object.inclinationDeg)}°`,
      "Eccentricity (e)": format(object?.eccentricity),
      "Mean Motion (n)": object?.meanMotionRevDay == null ? "--" : `${format(object.meanMotionRevDay)} rev/day`,
      "RAAN (Ω)": object?.raanDeg == null ? "--" : `${format(object.raanDeg)}°`,
      "Arg of Perigee (ω)": object?.argumentOfPerigeeDeg == null ? "--" : `${format(object.argumentOfPerigeeDeg)}°`,
      "Mean Anomaly (M)": object?.meanAnomalyDeg == null ? "--" : `${format(object.meanAnomalyDeg)}°`,
    };
    panel.querySelectorAll(".p-2.rounded.bg-surface-container").forEach((card) => {
      const label = text(card.querySelector("span"));
      if (Object.hasOwn(values, label)) {
        const value = card.querySelector(".font-telemetry-md");
        if (value) value.textContent = values[label];
      }
      const description = card.querySelector("span:nth-child(3)");
      if (description) description.textContent = "--";
    });
    const coordinate = panel.querySelector(".space-y-space-sm > .flex.items-center.justify-between");
    if (coordinate) {
      const parts = coordinate.querySelectorAll("span");
      if (parts[1]) parts[1].textContent = `EPOCH: ${object?.epoch || "--"}`;
    }
    const bstar = [...panel.querySelectorAll(".p-2.rounded.bg-surface-container")].find((card) => text(card).includes("BSTAR Drag"));
    if (bstar?.querySelector(".font-telemetry-md")) bstar.querySelector(".font-telemetry-md").textContent = format(object?.bstar);
    const callout = panel.querySelector(".bg-error-container\\/20");
    if (callout) { callout.hidden = true; callout.style.display = "none"; }
    panel.querySelectorAll(".select-all .text-secondary, .select-all .text-primary").forEach((node) => { node.textContent = "Ephemeris data unavailable"; });
    panel.querySelectorAll(".select-all + div strong").forEach((node) => { node.textContent = "--"; });
    panel.querySelectorAll(".select-all").forEach((node) => { if (node.querySelector(".text-secondary, .text-primary")) return; node.textContent = "Ephemeris data unavailable"; });
    const mainWalker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
    while (mainWalker.nextNode()) {
      const node = mainWalker.currentNode;
      node.nodeValue = node.nodeValue.replace(/MODE:\s*DEMONSTRATION DATA \(SIMULATED\)/i, `MODE: ${data.config.testFixtures ? "CONTROLLED TEST FIXTURE" : "DATA UNAVAILABLE"}`);
      node.nodeValue = node.nodeValue.replace(/\b\d+(?:\.\d+)?% share\b/gi, "-- share").replace(/~\s*[\d,.]+\s*[MBK]?\s*est\.?/gi, "--");
      node.nodeValue = node.nodeValue.replace(/FILTERED MATCHES:\s*[\d,]+ OBJECTS of [\d,]+ QUERY EXEC:\s*\d+ms/i, `FILTERED MATCHES: ${Array.isArray(states.tracking?.data?.objects) ? states.tracking.data.objects.length : "--"} OBJECTS · QUERY EXEC: --`);
      node.nodeValue = node.nodeValue.replace(/Showing\s+\d+\s*-\s*\d+\s+of\s+[\d,]+ cataloged objects/i, `Showing ${object ? "1 - 1" : "0 - 0"} of ${Array.isArray(states.tracking?.data?.objects) ? states.tracking.data.objects.length : "--"} cataloged objects`);
      node.nodeValue = node.nodeValue.replace(/\b\d+(?:\.\d+)?\s*(?:ms|s) latency\b/gi, "-- latency");
    }
    const pageButtons = [...main.querySelectorAll("button")].filter((button) => /^\d[\d,]*$/.test(text(button)) && !button.closest("select"));
    pageButtons.forEach((button) => { button.disabled = !Array.isArray(states.tracking?.data?.objects) || states.tracking.data.objects.length <= 25; });
    const trackingObjects = states.tracking?.data?.objects;
    const matchLabel = [...main.querySelectorAll("span")].find((node) => text(node) === "FILTERED MATCHES:");
    const matchBar = matchLabel?.parentElement;
    if (matchBar) {
      const fields = [...matchBar.querySelectorAll("span")];
      const count = Array.isArray(trackingObjects) ? trackingObjects.length : null;
      if (fields[1]) fields[1].textContent = `${count ?? "--"} OBJECTS`;
      if (fields[2]) fields[2].textContent = count == null ? "of --" : "";
      const exec = fields.find((node) => /QUERY EXEC/i.test(text(node)));
      if (exec) exec.textContent = "QUERY EXEC: --";
    }
    ["Megaconstellations:", "Untracked Micro (<10cm):", "Upper Stages:", "Defunct:", "Stale Epochs (>72h):"].forEach((label) => {
      const labelNode = [...main.querySelectorAll("span")].find((node) => text(node) === label);
      const card = labelNode?.parentElement;
      if (card) card.querySelectorAll("strong, span.text-on-surface, span.text-error, span.text-amber-400").forEach((node) => { node.textContent = "--"; });
    });
    const categories = [
      { label: "Active Payloads", count: trackingObjects?.filter((item) => /active|satellite/i.test(`${item.status || ""} ${item.objectType || ""}`) && !/defunct/i.test(`${item.status || ""} ${item.objectType || ""}`)).length, total: trackingObjects?.length },
      { label: "Debris & Fragments", count: trackingObjects?.filter((item) => /debris|fragment/i.test(String(item.objectType || ""))).length, total: trackingObjects?.length },
      { label: "Spent Stages & Defunct", count: trackingObjects?.filter((item) => /rocket|upper stage|defunct/i.test(`${item.objectType || ""} ${item.status || ""}`)).length, total: trackingObjects?.length },
    ];
    categories.forEach(({ label, count, total }) => {
      const card = [...main.querySelectorAll("section > div > div")].find((node) => text(node.querySelector("span")) === label);
      if (!card) return;
      const share = card.querySelector(".font-telemetry-sm.text-on-surface-variant, .font-telemetry-sm.text-tertiary-container");
      if (share) share.textContent = total ? `${(count / total * 100).toFixed(1)}% share` : "-- share";
      const detail = card.querySelector(".flex.items-center.justify-between.font-telemetry-sm");
      if (detail) detail.querySelectorAll("strong, span.text-on-surface, span.text-error").forEach((node) => { node.textContent = "--"; });
      const bar = card.querySelector('[style*="width:"]');
      if (bar) bar.style.width = total ? `${Math.max(0, Math.min(100, count / total * 100))}%` : "0%";
    });
    const paginationSummary = main.querySelector(".mt-auto .text-outline strong");
    const paginationText = paginationSummary?.parentElement;
    if (paginationText) {
      const count = Array.isArray(trackingObjects) ? trackingObjects.length : null;
      paginationSummary.textContent = count ? `1 - ${count}` : "0 - 0";
      const textNode = [...paginationText.childNodes].find((node) => node.nodeType === Node.TEXT_NODE && node.nodeValue.includes("of"));
      if (textNode) textNode.nodeValue = ` of ${count ?? "--"} cataloged objects`;
    }
    if (!Array.isArray(trackingObjects) || trackingObjects.length <= 25) main.querySelectorAll(".mt-auto button").forEach((button) => { button.disabled = true; });
  }
  window.addEventListener("debris:catalog-object-selected", (event) => {
    selectedCatalogId = event.detail?.noradId ?? null;
    const object = (states.tracking?.data?.objects || []).find((item) => String(item.noradId) === String(event.detail?.noradId));
    renderCatalogSelection(object || null);
  });
  if (page === "object-catalog.html") renderCatalogSelection(null);
  document.addEventListener("DOMContentLoaded", () => {
    clearDisconnectedStatusClaims();
    neutralizeStaticOperationalData();
    clearOverviewTelemetry();
    renderAll();
    [["filterAll", "all"], ["filterHigh", "high"], ["filterCov", "covariance"]].forEach(([id, filter]) => {
      document.getElementById(id)?.addEventListener("click", () => {
        conjunctionFilter = filter;
        document.querySelectorAll("#filterAll,#filterHigh,#filterCov").forEach((button) => {
          button.classList.toggle("bg-primary-container", button.id === id);
          button.classList.toggle("text-on-primary-container", button.id === id);
          button.classList.toggle("font-semibold", button.id === id);
          button.classList.toggle("bg-surface-container", button.id !== id);
          button.classList.toggle("text-on-surface-variant", button.id !== id);
        });
        renderConjunctionList();
      });
    });
    data.store.subscribe((next) => { Object.entries(next).forEach(([name, state]) => { states[name] = { ...state }; }); renderAll(); });
    if (page === "conjunction-analysis.html") {
      const refreshFilteredView = () => { selectedConjunctionId = null; renderAll(); };
      main.querySelectorAll("select").forEach((select) => select.addEventListener("change", refreshFilteredView));
      main.querySelectorAll('input[type="text"]').forEach((input) => input.addEventListener("input", refreshFilteredView));
      window.addEventListener("debris:conjunction-filter", refreshFilteredView);
    }
    configureGlobe();
    if (data.config.testFixtures) {
      const banner = document.createElement("div");
      banner.className = "fixed top-16 right-4 z-[90] rounded border border-secondary/60 bg-surface-container px-3 py-2 text-secondary font-telemetry-sm shadow-lg";
      banner.textContent = "CONTROLLED DEVELOPMENT FIXTURE · NOT OPERATIONAL DATA";
      banner.setAttribute("role", "status");
      document.body.append(banner);
    }
  }, { once: true });
})();





