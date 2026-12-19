/* Controlled, explicitly opt-in browser fixtures. Never enabled in normal operation. */
window.DEBRIS_AI_DEV_FIXTURES = Object.freeze({
  tracking: { summary: { totalObjects: 3, activeSatellites: 2, debrisObjects: 1, dataIntegrityPercent: 98.4 }, objects: [
    { noradId: 10001, name: "FIXTURE SATELLITE A", objectType: "ACTIVE SATELLITE", status: "ACTIVE", altitudeKm: 542.1, inclinationDeg: 53.2, epoch: "2026-01-01T00:00:00Z", latitudeDeg: 12, longitudeDeg: 34, source: "FIXTURE", regime: "LEO" },
    { noradId: 10002, name: "FIXTURE SATELLITE B", objectType: "ACTIVE SATELLITE", status: "ACTIVE", altitudeKm: 620, inclinationDeg: 97.4, epoch: "2026-01-01T00:00:00Z", latitudeDeg: -8, longitudeDeg: 110, source: "FIXTURE", regime: "LEO" },
    { noradId: 10003, name: "FIXTURE DEBRIS", objectType: "DEBRIS", status: "UNTRACKED", altitudeKm: 780, inclinationDeg: 74, epoch: "2026-01-01T00:00:00Z", latitudeDeg: 35, longitudeDeg: -75, source: "FIXTURE", regime: "LEO" },
  ] },
  risk: { summary: { auroc: 0.91, prAuc: 0.88, brierScore: 0.04, f1: 0.86, latencyMs: 24 }, assessments: [
  ], charts: {
    "empirical-reliability-calibration-curve": { type: "line", xDomain: [0, 1], yDomain: [0, 1], series: [{ name: "Fixture reliability", color: "primary", points: [{ x: 0, y: 0 }, { x: 0.25, y: 0.28 }, { x: 0.6, y: 0.58 }, { x: 1, y: 1 }] }] },
    "precision-recall-score-separation": { type: "line", xDomain: [0, 1], yDomain: [0, 1], series: [{ name: "Fixture precision", color: "secondary", points: [{ x: 0, y: 1 }, { x: 0.4, y: 0.82 }, { x: 0.7, y: 0.55 }, { x: 1, y: 0.1 }] }] },
  } },
  inference: { summary: { status: "TEST FIXTURE READY" } },
  propagation: { summary: { epoch: "2026-01-01T00:00:00Z" }, positions: [] },
  maneuvers: { recommendations: [] },
  sensors: { summary: { stationCount: 1 }, stations: [{ stationId: "TEST-STATION", name: "FIXTURE SENSOR", modality: "RADAR", latitudeDeg: 38, longitudeDeg: -77, status: "TEST FIXTURE" }] },
  ingestion: { summary: { status: "TEST FIXTURE" }, records: [] },
  notifications: { records: [] },
  reports: { summary: {}, records: [], charts: {
    "chart-1": { type: "bar", xDomain: [0, 3], yDomain: [0, 10], series: [{ name: "Fixture report", color: "tertiary", points: [{ x: 0, y: 3 }, { x: 1, y: 7 }, { x: 2, y: 5 }, { x: 3, y: 8 }] }] },
    "chart-2": { type: "line", xDomain: [0, 3], yDomain: [0, 10], series: [{ name: "Fixture report", color: "primary", points: [{ x: 0, y: 8 }, { x: 1, y: 6 }, { x: 2, y: 7 }, { x: 3, y: 4 }] }] },
  } },
  historicalEvents: { summary: {}, events: [], charts: { "chart-1": { type: "line", xDomain: [0, 3], yDomain: [0, 10], series: [{ name: "Fixture history", color: "secondary", points: [{ x: 0, y: 4 }, { x: 1, y: 3 }, { x: 2, y: 8 }, { x: 3, y: 6 }] }] } } },
  settings: { summary: {}, fleets: [] },
});
