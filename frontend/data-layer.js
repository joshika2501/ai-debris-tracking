(() => {
  const runtime = window.DEBRIS_AI_RUNTIME_CONFIG || {};
  const meta = document.querySelector('meta[name="debris-api-base-url"]');
  const endpointMeta = document.querySelector('meta[name="debris-api-endpoints"]');
  const parseJson = (value, fallback) => {
    try { return value ? JSON.parse(value) : fallback; } catch { return fallback; }
  };
  const query = new URLSearchParams(location.search);
  const config = Object.freeze({
    baseUrl: String(runtime.baseUrl || meta?.content || "").replace(/\/$/, ""),
    endpoints: Object.freeze({ ...parseJson(endpointMeta?.content, {}), ...(runtime.endpoints || {}) }),
    refreshIntervalMs: Math.max(0, Number(runtime.refreshIntervalMs) || 0),
    realtime: runtime.realtime || null,
    timeoutMs: Math.max(1000, Number(runtime.timeoutMs) || 15000),
    testFixtures: query.get("data-test-fixtures") === "1" && /^(localhost|127\.0\.0\.1|\[::1\])$/i.test(location.hostname),
  });

  const names = ["tracking", "propagation", "conjunctions", "risk", "maneuvers", "sensors", "ingestion", "inference", "notifications", "reports", "historicalEvents", "settings"];
  const initialState = () => Object.fromEntries(names.map((name) => [name, {
    phase: "unavailable", data: null, error: null, updatedAt: null, refreshing: false,
  }]));
  let snapshot = initialState();
  const subscribers = new Set();
  const publish = () => {
    const frozen = Object.freeze({ ...snapshot });
    subscribers.forEach((subscriber) => subscriber(frozen));
    window.dispatchEvent(new CustomEvent("debris:data-change", { detail: frozen }));
  };
  const transition = (name, next) => {
    snapshot = { ...snapshot, [name]: { ...snapshot[name], ...next } };
    publish();
  };

  const store = Object.freeze({
    getState: () => Object.freeze({ ...snapshot }),
    get: (name) => snapshot[name] || null,
    subscribe(callback) { subscribers.add(callback); callback(this.getState()); return () => subscribers.delete(callback); },
    setLoading(name) {
      const previous = snapshot[name];
      transition(name, { phase: previous?.data ? "refreshing" : "loading", error: null, refreshing: Boolean(previous?.data) });
    },
    setSuccess(name, data) {
      const collectionKey = { tracking: "objects", conjunctions: "events", risk: "assessments", maneuvers: "recommendations", sensors: "stations", notifications: "records", historicalEvents: "events", settings: "fleets" }[name];
      const collection = collectionKey ? data?.[collectionKey] : data?.records;
      const phase = Array.isArray(collection) && collection.length === 0 ? "empty" : "success";
      transition(name, { phase, data, error: null, updatedAt: new Date().toISOString(), refreshing: false });
    },
    setEmpty(name) { transition(name, { phase: "empty", data: null, error: null, updatedAt: new Date().toISOString(), refreshing: false }); },
    setUnavailable(name, reason = "No endpoint is configured") { transition(name, { phase: "unavailable", data: null, error: reason, refreshing: false }); },
    setError(name, error) {
      const previous = snapshot[name];
      transition(name, { phase: "error", data: name === "conjunctions" ? null : previous?.data || null, error: error instanceof Error ? error.message : String(error), refreshing: false });
    },
  });

  function endpointFor(name) {
    const configured = config.endpoints[name];
    if (!configured) return null;
    if (/^https?:\/\//i.test(configured)) return configured;
    if (!config.baseUrl) return null;
    return `${config.baseUrl}${configured.startsWith("/") ? "" : "/"}${configured}`;
  }
  function normalizeResponse(body) {
    if (body && typeof body === "object" && "data" in body) return body.data;
    if (body && typeof body === "object" && "result" in body) return body.result;
    return body;
  }
  async function fetchService(name, { signal, query } = {}) {
    const endpoint = endpointFor(name);
    if (!endpoint) { store.setUnavailable(name); return null; }
    const requestUrl = new URL(endpoint, location.href);
    Object.entries(query || {}).forEach(([key, value]) => {
      if (value !== undefined && value !== null) requestUrl.searchParams.set(key, String(value));
    });
    const url = requestUrl.toString();
    store.setLoading(name);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(new Error("Request timed out")), config.timeoutMs);
    if (signal) signal.addEventListener("abort", () => controller.abort(signal.reason), { once: true });
    try {
      const response = await fetch(url, { headers: { Accept: "application/json" }, credentials: runtime.credentials || "same-origin", signal: controller.signal });
      if (!response.ok) throw new Error(`Request failed (${response.status})`);
      const payload = normalizeResponse(await response.json());
      if (!payload || typeof payload !== "object") throw new Error("Response must be a JSON object or array");
      store.setSuccess(name, payload);
      return payload;
    } catch (error) {
      store.setError(name, error);
      return null;
    } finally { clearTimeout(timeout); }
  }

  const pageServices = Object.freeze({
    "overview.html": ["tracking", "conjunctions", "risk", "inference", "ingestion", "notifications"],
    "orbital-map.html": ["tracking", "propagation", "conjunctions"],
    "object-catalog.html": ["tracking", "conjunctions"],
    "conjunction-analysis.html": ["tracking", "conjunctions", "propagation", "risk", "maneuvers"],
    "ai-risk-assessment.html": ["risk", "inference", "conjunctions", "maneuvers"],
    "historical-events.html": ["historicalEvents", "reports"],
    "analytics-reports.html": ["reports", "conjunctions", "risk"],
    "system-monitoring.html": ["sensors", "ingestion", "tracking", "inference"],
    "settings.html": ["settings", "sensors", "propagation", "tracking", "ingestion"],
  });

  let fixtureMode = false;
  async function start() {
    const page = location.pathname.split("/").pop() || "overview.html";
    const services = pageServices[page] || [];
    if (config.testFixtures && page !== "conjunction-analysis.html" && window.DEBRIS_AI_DEV_FIXTURES) {
      fixtureMode = true;
      services.forEach((name) => {
        if (name in window.DEBRIS_AI_DEV_FIXTURES) store.setSuccess(name, window.DEBRIS_AI_DEV_FIXTURES[name]);
        else store.setUnavailable(name, "Not included in the controlled test fixture");
      });
      document.documentElement.dataset.dataMode = "development-fixture";
      return;
    }
    const forcedErrors = new Set((new URLSearchParams(location.search).get("data-test-errors") || "").split(",").filter((name) => names.includes(name)));
    services.forEach((name) => {
      if (forcedErrors.has(name)) { store.setLoading(name); store.setError(name, new Error("Controlled development error state")); }
      else if (!endpointFor(name)) store.setUnavailable(name);
      else fetchService(name);
    });
    if (config.refreshIntervalMs > 0) {
      services.filter(endpointFor).forEach((name) => setInterval(() => fetchService(name), config.refreshIntervalMs));
    }
    connectRealtime();
  }

  function connectRealtime() {
    const realtime = config.realtime;
    if (!realtime?.url) return;
    const url = /^wss?:\/\//i.test(realtime.url) ? realtime.url : `${config.baseUrl}${realtime.url}`;
    if (realtime.transport === "sse") {
      const events = new EventSource(url, { withCredentials: Boolean(runtime.withCredentials) });
      events.onmessage = (event) => acceptRealtime(event.data);
      return;
    }
    const socket = new WebSocket(url);
    socket.onmessage = (event) => acceptRealtime(event.data);
  }
  function acceptRealtime(raw) {
    try {
      const message = JSON.parse(raw);
      if (!names.includes(message.service) || !("data" in message)) return;
      store.setSuccess(message.service, normalizeResponse(message.data));
    } catch (error) { console.error("Ignored invalid Debris AI realtime message", error); }
  }

  window.DebrisData = Object.freeze({ config, store, pageServices, services: Object.freeze(Object.fromEntries(names.map((name) => [name, Object.freeze({ load: (options) => fetchService(name, options), getState: () => store.get(name) })]))), start, get fixtureMode() { return fixtureMode; } });
  document.addEventListener("DOMContentLoaded", start, { once: true });
})();
