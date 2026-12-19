# Frontend data integration contract

This is a contract for connecting a future API. It does not declare that any endpoint exists. The frontend requests only service endpoints explicitly configured at runtime. With no endpoint configured, values are unavailable, tables remain empty, SVG chart frames remain present without series, progress bars are empty, and the globe has no object markers.

## Configuration

Run from `frontend/` after setting deployment environment variables:

```powershell
$env:DEBRIS_API_BASE_URL = 'https://backend-host.example'
$env:DEBRIS_API_ENDPOINTS = '{"tracking":"/provided/path","propagation":"/provided/path"}'
$env:DEBRIS_API_REFRESH_MS = '30000'
$env:DEBRIS_API_TIMEOUT_MS = '15000'
node scripts/write-runtime-config.mjs
```

`DEBRIS_API_ENDPOINTS` is a JSON object whose keys are service names below and values are paths or complete HTTP(S) URLs provided by the backend owner. Paths in the example are placeholders. Optional realtime configuration uses `DEBRIS_API_REALTIME_URL` and `DEBRIS_API_REALTIME_TRANSPORT` (`websocket` or `sse`). The runtime client does not assume authentication. Keep secrets out of this static frontend configuration.

To run without a backend, serve this folder with `python -m http.server 8000` and open `http://localhost:8000/pages/overview.html`. A controlled fixture is available only on localhost with `?data-test-fixtures=1` for development verification. The fixture mode is disabled on non-localhost hosts. Reload without the flag to return to unavailable/empty state. Fixtures are not operational data.

## Service payloads

Responses may be a JSON resource directly or wrapped in `{ "data": resource }` / `{ "result": resource }`. Every service resource can include `summary`, `records` and `charts` as appropriate. Missing fields remain unavailable; the UI does not substitute fictional values.

| Service | Preferred resource shape |
| --- | --- |
| `tracking` | `{ summary: { totalObjects, activeSatellites, debrisObjects, dataIntegrityPercent, covarianceQualityPercent }, objects: [{ noradId, name, objectType, regime, status, latitudeDeg, longitudeDeg, altitudeKm, inclinationDeg, raanDeg, eccentricity, meanMotionRevDay, rcsM2, tleAgeHours, covarianceStatus, epoch, source }] }` |
| `propagation` | `{ positions: [{ noradId, timestamp, latitudeDeg, longitudeDeg, altitudeKm, positionKm: { x, y, z }, velocityKmS: { x, y, z }, periodMinutes, eccentricity, inclinationDeg, regime, source }] }` |
| `conjunctions` | `{ summary: { totalEvents, screenedPairs, closeApproaches, criticalCount }, events: [{ eventId, primaryName, secondaryName, primaryObject, secondaryObject, tca, missDistanceKm, relativeVelocityKmS, combinedHbrM, collisionProbability, tier, status, covarianceStatus, bPlanePositionKm: { radialKm, crossTrackKm }, trajectoryRIC: [{ radialKm, inTrackKm, crossTrackKm }], relativePositionKm }] , charts?: { "b-plane": ChartData, "trajectory-ric": ChartData } }` |
| `risk` | `{ summary: { auroc, prAuc, operatorReliefPercent, brierScore, f1, latencyMs, inDistributionPercent, riskScore }, assessments: [{ eventId, primaryName, secondaryName, riskScore, collisionProbability, missDistanceKm, riskDriver, tier, covarianceStatus, recommendedAction }], charts: { [chartKey]: ChartData } }` |
| `maneuvers` | `{ summary: { recommendationCount }, recommendations: [{ eventId, deltaVKmS, burnEpoch, postBurnMissDistanceKm, status }] }` |
| `sensors` | `{ summary: { stationCount, uptimePercent, trackRate, activeNodes, synchronizedNodes }, stations: [{ stationId, name, modality, frequency, latitudeDeg, longitudeDeg, activeTarget, covarianceSigma, status }] }` |
| `ingestion` | `{ summary: { latencyMs, status }, records: [{ id, timestamp, level, message, status }] }` |
| `inference` | `{ summary: { modelVersion, status, latencyMs } }` |
| `notifications` | `{ summary: { activeCount }, records: [{ notificationId, timestamp, severity, title, message, read }] }` |
| `reports` | `{ summary: { metricCoveragePercent, closeApproachEvents, meanRelativeVelocityKmS, modelReliabilityPercent }, records: [{ reportId, periodStart, periodEnd, metrics }], charts: { [chartKey]: ChartData } }` |
| `historicalEvents` | `{ summary: { totalFragments, activeRemnantsPercent, meanOrbitalFieldAgeYears, meanOrbitalLifetimeYears }, events: [{ eventId, epoch, primaryName, secondaryName, classification, regime, initialFragments, activeRemnants, severity, actions }], charts: { [chartKey]: ChartData } }` |
| `settings` | `{ summary: { collisionProbabilityThreshold, lookaheadHours, staleEpochHours }, fleets: [{ name, operator, altitudeBand, activeAssets, autonomyMode, status }] }` |

The tracking total/active/debris counts and conjunction event/critical counts can be calculated from returned records when their explicit summary values are omitted. Other metrics require the corresponding API summary field.

## Charts and other visualizations

Chart key names are attached as `data-api-chart` to their existing SVG elements; inspect that attribute in the rendered page when mapping the response. A chart uses this shape:

```json
{
  "type": "line",
  "xDomain": [0, 3],
  "yDomain": [0, 10],
  "series": [{
    "name": "Encounter count",
    "color": "primary",
    "points": [{ "x": 0, "y": 2 }, { "x": 1, "y": 7 }]
  }]
}
```

Supported types are `line`, `bar` and `scatter`; supported palette names are `primary`, `secondary`, `tertiary` and `error`, which reuse the page's current theme. Chart series preserve the existing SVG frame and axis artwork. Existing horizontal progress visualizations accept percentages under `bars` or `visualizations.bars`, keyed by each element's `data-api-bar` attribute. Omit a key when its value is unknown.

The overview globe uses tracking `objects`, optionally merged with newer propagation `positions` by `noradId`. It accepts geodetic `latitudeDeg`, `longitudeDeg`, `altitudeKm`, or ECI `positionKm` coordinates plus the same altitude. Selection details use the fields present on that selected record. No marker or orbit is generated without those positions. Supplied timestamps are retained in selected-object details; the frontend does not fabricate orbital propagation between updates.

The Conjunction Assessment B-plane chart can use each event's `bPlanePositionKm` (radial/cross-track coordinates) and the RIC trajectory chart can use `trajectoryRIC` points. Missing or invalid positions are omitted; no point is inferred from miss distance alone. Optional `charts["b-plane"]` and `charts["trajectory-ric"]` datasets may be supplied by the same configured conjunction service. Event row selection and the page's current filters are applied to record-derived chart points.

## Lifecycle and updates

`window.DebrisData.store` exposes `unavailable`, `loading`, `success`, `empty`, `refreshing` and `error`. Refresh failures retain the last received payload. Service helpers are exposed under `window.DebrisData.services.<service>.load()` and `.getState()`. Page services load only on their corresponding page. A configured refresh interval polls the configured page services. Realtime WebSocket/SSE messages use `{ "service": "tracking", "data": { ...resource } }`, where `service` is one of the module names above.

When backend response names differ, map them in the frontend service normalization layer before connecting the view. No backend code or route is implied or changed by these contracts.

