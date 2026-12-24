// Build defi-luecke/data/raw/external_aeds_bernkastel-wittlich.geojson from the
// AED_Deutschland_erweitert.csv data package and merge the points into the web data.
// Usage (from workspace root): "$FREEBUFF_BUN" uploaded/build_external_aeds.mjs
// Provenance only: the input CSV (uploaded/aed_daten/AED_Deutschland_erweitert.csv) is not in the repo.
import { readFileSync, writeFileSync } from 'node:fs';

const ROOT = 'defi-luecke';
const BBOX = [6.68122, 49.67299, 7.26379, 50.1315]; // meta.json bbox (minLon,minLat,maxLon,maxLat)
const SNAPSHOT = '2026-12-19';
const SOURCE_URL = 'https://www.traben-trarbach.de/de/standorte-defibrillatoren-verbandsgemeinde-traben-trarbach.html';
const SOURCE_NAME = 'VG Traben-Trarbach – AED-Liste';
const LICENSE = 'Nicht eindeutig ausgewiesen (Prüfung vor Veröffentlichung nötig)';

function parseCSV(t) {
  const rows = [];
  let row = [], f = '', q = false;
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (q) {
      if (c === '"') {
        if (t[i + 1] === '"') { f += '"'; i++; } else q = false;
      } else f += c;
    } else if (c === '"') q = true;
    else if (c === ',') { row.push(f); f = ''; }
    else if (c === '\n') { row.push(f); rows.push(row); row = []; f = ''; }
    else if (c !== '\r') f += c;
  }
  row.push(f); rows.push(row);
  return rows;
}

function dist(lat1, lon1, lat2, lon2) {
  const R = 6371008.8, rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad, dLon = (lon2 - lon1) * rad;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

const raw = readFileSync('uploaded/aed_daten/AED_Deutschland_erweitert.csv', 'utf8').replace(/^\uFEFF/, '');
const rows = parseCSV(raw);
const h = rows[0];
const ix = Object.fromEntries(h.map((k, i) => [k, i]));
const [minLon, minLat, maxLon, maxLat] = BBOX;
const inB = (lat, lon) => lon > minLon && lon < maxLon && lat > minLat && lat < maxLat;

const osmOld = JSON.parse(readFileSync(`${ROOT}/data/raw/osm_aed_bernkastel-wittlich_2026-11-15.geojson`, 'utf8')).features;

const extra = [];
for (let r = 1; r < rows.length; r++) {
  const x = rows[r];
  if (x.length < 5) continue;
  const sourceKey = x[ix.source_key];
  if (sourceKey === 'osm') continue;
  const lat = parseFloat(x[ix.latitude]), lon = parseFloat(x[ix.longitude]);
  if (!isFinite(lat) || !isFinite(lon) || !inB(lat, lon)) continue;
  if (x[ix.record_type] !== 'aed_source_record') continue;
  let near = Infinity;
  for (const f of osmOld) {
    const [olon, olat] = f.geometry?.coordinates ?? [];
    if (olat === undefined) continue;
    near = Math.min(near, dist(lat, lon, olat, olon));
  }
  const loc = [x[ix.name], x[ix.city]].filter(Boolean).join(', ');
  extra.push({
    type: 'Feature',
    properties: {
      osm_id: null,
      osm_url: null,
      source: sourceKey,
      record_id: x[ix.record_id],
      source_name: x[ix.source_name],
      source_url: x[ix.record_url] || x[ix.source_url] || SOURCE_URL,
      license_status: x[ix.license_status],
      license: x[ix.license],
      matching_status: x[ix.matching_status],
      nearest_osm_distance_m: isFinite(near) ? Math.round(near) : null,
      possible_duplicate: x[ix.matching_status].startsWith('possible_duplicate'),
      access_class: 'unknown',
      is_public: true,
      in_region: true,
      scenarios: ['all'],
      defibrillator_location: loc || null,
      opening_hours: null,
      indoor: null,
      level: null,
      operator: null,
      description: x[ix.notes] || null,
      check_date: null,
      survey_date: null,
    },
    geometry: { type: 'Point', coordinates: [Math.round(lon * 1e5) / 1e5, Math.round(lat * 1e5) / 1e5] },
  });
}

const fc = {
  type: 'FeatureCollection',
  metadata: {
    note: 'Zusätzliche AEDs aus weiteren Quellen (nicht OpenStreetMap). Keine Funktions- oder Zugangsgarantie.',
    retrieved_date: SNAPSHOT,
    source: SOURCE_NAME,
    source_url: SOURCE_URL,
    license: LICENSE,
    license_status: 'review',
    count: extra.length,
  },
  features: extra,
};
writeFileSync(`${ROOT}/data/raw/external_aeds_bernkastel-wittlich_${SNAPSHOT}.geojson`, JSON.stringify(fc, null, 1) + '\n');
console.log('external raw written', extra.length, 'features');
for (const f of extra) console.log(' ', f.properties.record_id, '|', f.properties.defibrillator_location, '| near OSM', f.properties.nearest_osm_distance_m, 'm |', f.properties.matching_status);

// The former second step (patching web/public/data/.../aeds.geojson and meta.json directly) was
// removed on 2026-12-23: the pipeline now reads data/raw/external_aeds_<region>_<date>.geojson
// itself (pipeline/extra_sources.py), so `python -m pipeline.cli run` keeps the points.
