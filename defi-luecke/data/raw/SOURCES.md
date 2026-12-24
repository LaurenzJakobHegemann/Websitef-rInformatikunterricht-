# Datenquellen (Rohdaten)

Dieses Dokument beschreibt die Rohdaten der Kreisanalyse und der Deutschlandkarte. Die Abschnitte 1 bis 4 sind am 15.11.2026 gegen die tatsächlichen Dateien geprüft (siehe auch `docs/schnittstellen.md`), Abschnitt 5 am 24.12.2026.

**Hinweis:** Zensus- und VG250-Dateien liegen nicht im Repository (per `.gitignore` ausgeschlossen, groß und jederzeit neu ladbar). Versioniert sind diese Datei, die OSM-Snapshots (`osm_*.json`, `osm_*.geojson`) und die Overpass-Abfragen (`overpass_query_*.overpassql`), weil ein OSM-Stand nicht identisch neu abrufbar ist (siehe `docs/entscheidungen.md`). Der Befehl `python -m pipeline.cli fetch --region bernkastel-wittlich` lädt ZIP-Dateien selbst herunter, wenn sie fehlen (vorhandene werden nicht erneut geladen). Scheitert ein Download, bricht die Pipeline mit einer Anleitung ab (SPEC, Abschnitt 0); der manuelle Schritt steht jeweils unten.

---

## 1. AED-Standorte: OpenStreetMap (Overpass API)

**Was:** Öffentlich erfasste Defibrillatoren aus OpenStreetMap (Grundlage für F1 und F2).

**Woher:** Overpass API. Endpunkte in `config/params.yaml` (`osm.overpass_urls`), jeder wird einmal in dieser Reihenfolge versucht (Verbindungs-Timeout 8 s, Antwort-Timeout `timeout_s` + 30 s).

**Abfragegebiet:** Kreisfläche (VG250, GF = 4) in EPSG:3035 um `query_buffer_m` = 2000 m gepuffert, nach WGS84 umgerechnet, Bounding Box auf 4 Nachkommastellen. Für Bernkastel-Wittlich (Süd, West, Nord, Ost): `49.6550, 6.6534, 50.1495, 7.2916`.

**AED-Abfrage:**

```
[out:json][timeout:180];
nwr["emergency"="defibrillator"](49.6550,6.6534,50.1495,7.2916);
out center tags;
```

**Kandidaten-Abfrage (Variante B)**, Tags aus `optimize.candidate_osm_tags`:

```
[out:json][timeout:180];
(
  nwr["amenity"~"^(townhall|fire_station|community_centre|bank|pharmacy|place_of_worship|school)$"](49.6550,6.6534,50.1495,7.2916);
  nwr["leisure"="sports_hall"](49.6550,6.6534,50.1495,7.2916);
  nwr["shop"="supermarket"](49.6550,6.6534,50.1495,7.2916);
  node["highway"="bus_stop"](49.6550,6.6534,50.1495,7.2916);
);
out center tags;
```

Die Pipeline schreibt beide Abfragen bei jedem Lauf nach `data/raw/overpass_query_aed_<region>.overpassql` und `data/raw/overpass_query_candidates_<region>.overpassql`.

**Gespeicherte Tags (AEDs):** `access`, `opening_hours`, `indoor`, `defibrillator:location`, `level`, `operator`, `check_date`, `survey:date`, `description`. Wege und Relationen werden über `center` zum Punkt.

**Lizenz:** ODbL. **Quellenvermerk:** „© OpenStreetMap-Mitwirkende".

**Snapshot-Dateien:**

```
data/raw/osm_aed_<region>_<YYYY-MM-DD>.json
data/raw/osm_candidates_<region>_<YYYY-MM-DD>.json
```

Datum = Abruftag. Die Datei ist die unveränderte Overpass-Antwort. Auswahl: `osm.snapshot_date` (wenn gesetzt, wird genau dieser Snapshot verwendet und nichts geladen), sonst existiert für heute ein Snapshot (kein Download), sonst wird ein Abruf versucht und bei Misserfolg der neueste vorhandene Snapshot verwendet. Das verwendete Datum steht im Fetch-Report.

**Manueller Download (wenn kein Overpass-Server erreichbar ist, Exit-Code 4):**

1. Abfrage ausführen, entweder per Direktlink (Muster `https://overpass-api.de/api/interpreter?data=<URL-kodierte Abfrage>`; die Pipeline gibt den fertigen Link in der Fehlermeldung aus) oder: Inhalt der `.overpassql`-Datei auf https://overpass-turbo.eu einfügen, ausführen, Export > Rohdaten (JSON) speichern.
2. Antwort **unverändert** als `data/raw/osm_aed_<region>_<heutiges Datum>.json` bzw. `data/raw/osm_candidates_<region>_<heutiges Datum>.json` speichern.
3. `python -m pipeline.cli fetch --region <region>` erneut ausführen. Grenzen und Zensus sind dann bereits verarbeitet, die ZIP-Dateien werden nicht erneut geladen.

Bei Zeitüberschreitung oder Ablehnung (z. B. HTTP 429) probiert die Pipeline den nächsten Server; sind alle erfolglos, gilt der manuelle Schritt.

---

## 2. Bevölkerung: Zensus 2022, 100-m-Gitter

**Was:** Datensatz „Bevölkerungszahl" in 100-m-Gitterzellen. Grundlage für die Nachfragepunkte.

**Woher:** `https://www.destatis.de/static/DE/zensus/gitterdaten/Zensus2022_Bevoelkerungszahl.zip` (zensus2022.de leitet auf destatis.de um). Ablage: `data/raw/zensus2022/Zensus2022_Bevoelkerungszahl.zip`.

**ZIP-Inhalt:** `Zensus2022_Bevoelkerungszahl_100m-Gitter.csv` (verwendet), `…_1km-Gitter.csv`, `…_10km-Gitter.csv`, `Datensatzbeschreibung_Bevoelkerungszahl_Gitterzellen.xlsx`.

**Spalten der 100-m-CSV (Trennzeichen `;`):** `GITTER_ID_100m`, `x_mp_100m`, `y_mp_100m`, Wertespalte. Die Datensatzbeschreibung nennt die Wertespalte `Bevoelkerungszahl`, die tatsächliche Kopfzeile lautet aber `Einwohner`. Der Code akzeptiert beide (`census.population_columns`) und schreibt den gefundenen Namen in den Fetch-Report. Fehlt beides, bricht er mit einer Fehlermeldung ab.

**Koordinaten:** `x_mp_100m`/`y_mp_100m` sind Zellmittelpunkte in EPSG:3035. Das Zeichen `–` in der Wertespalte heißt „genau null oder auf null geändert" und wird als 0 gelesen. Zellen ohne Einwohner fehlen in der Datei. Die Pipeline behält nur Zellen mit Einwohnern > 0, deren Mittelpunkt im Kreis liegt.

**Stichtag:** 15.05.2022. Geheimhaltung per Cell-Key-Methode (stochastische Überlagerung), Summen können abweichen.

**Lizenz:** Datenlizenz Deutschland – Namensnennung – Version 2.0 (dl-de/by-2-0). **Quellenvermerk:** „© Statistische Ämter des Bundes und der Länder, 2024".

**Manueller Download:** ZIP von der obigen URL im Browser laden und unter `data/raw/zensus2022/` ablegen (nicht entpacken, die Pipeline liest die CSV direkt aus dem ZIP).

---

## 3. Verwaltungsgrenzen: BKG VG250-EW

**Was:** „Verwaltungsgebiete 1:250 000 mit Einwohnerzahlen" (Stand 31.12.2025) des BKG.

**Woher:** `https://daten.gdz.bkg.bund.de/produkte/vg/vg250-ew_ebenen_1231/aktuell/vg250-ew_12-31.utm32s.gpkg.ebenen.zip`. Ablage: ZIP und entpackt in `data/raw/vg250/`; GeoPackage `data/raw/vg250/vg250-ew_ebenen_1231/DE_VG250.gpkg` (EPSG:25832).

**Ebenen:** `vg250_krs`, `vg250_vwg` (Verbandsgemeinden), `vg250_gem`. Attribute in Großbuchstaben: `AGS`, `ARS`, `GEN`, `BEZ`, `GF`, `EWZ`, `KFL`, …

**Landflächen:** Filter `GF = 4` (`vg250.pdf`, Abschnitt 3.2.3; Konfiguration `boundaries.land_gf_value`).

**Kreisschlüssel:** `07231` = „Bernkastel-Wittlich", Landkreis, EWZ 112751; die Pipeline prüft ihn bei jedem Lauf. Zuordnung Gemeinde → Verbandsgemeinde: die ersten 9 Stellen des Gemeinde-`ARS` entsprechen dem `ARS` der Verwaltungsgemeinschaft.

**Lizenz:** dl-de/by-2-0. **Quellenvermerk:** „© BKG (2026) dl-de/by-2-0", Links https://www.bkg.bund.de und https://www.govdata.de/dl-de/by-2-0 (`dokumentation/nutzungsbedingungen_vg250.pdf`).

**Manueller Download:** ZIP von der obigen URL laden, nach `data/raw/vg250/` legen und dort entpacken. Alternativ WFS `https://sgx.geodatenzentrum.de/wfs_vg250` (von der Pipeline nicht automatisch genutzt).

---

## 4. Kandidatenstandorte für neue AEDs

Keine eigene Datenquelle.

- **Variante A:** Mittelpunkte der bewohnten Zellen (Ebene `cells` der Interim-Datei).
- **Variante B:** OSM-Orte aus der Kandidaten-Abfrage (Abschnitt 1), Ebene `candidates` mit `category` (z. B. `amenity=pharmacy`).

Ablage der Ergebnisse: `data/interim/<region>.gpkg` (Ebenen `aeds`, `cells`, `municipalities`, `vg`, `district`, `candidates`, alle EPSG:3035) und `data/interim/<region>_fetch_report.json` (Snapshot-Dateien, Datenstände, Quellenvermerke, Plausibilitätsergebnisse, verwendete Bevölkerungsspalte).

## Zusätzliche AED-Standorte des Teams (`extra_aeds_<region>_<name>.csv`)

Standorte, die nicht in OpenStreetMap stehen (eigene Erhebung, Listen von Gemeinden oder
Betreibern), legt das Team als CSV ab, z. B. `extra_aeds_bernkastel-wittlich_jonathan.csv`.
Vorlage mit allen Spalten: `extra_aeds_VORLAGE.csv` (wird selbst nicht eingelesen).

- Pflicht: `lat`, `lon` (WGS84, Dezimalgrad, Punkt oder Komma), `source` (woher die Angabe stammt)
- Optional: `defibrillator_location`, `opening_hours` (OSM-Schreibweise, z. B. `24/7`),
  `access` (`yes`, `private`, `no`), `operator`, `description`, `check_date`
- Trennzeichen `,` oder `;`. Nur Geräte eintragen, die jemand gesehen hat oder die der
  Betreiber bestätigt hat. Koordinaten nicht schätzen.
- Standorte bis 50 m neben einem OSM-AED gelten als dasselbe Gerät (Liste im Fetch-Report).

## Zusätzliche AED-Quelle: Liste der VG Traben-Trarbach (`external_aeds_bernkastel-wittlich_2026-12-19.geojson`)

**Erstellt von:** Jonathan (Team), 19.12.2026, aus dem Datenpaket „AED Deutschland – erweiterte
Online-Recherche“ (Eingabedatei `AED_Deutschland_erweitert.csv`, nicht im Repository) mit dem Skript
`scripts/build_external_aeds.mjs`. Quelle der Standorte laut Paket:
https://www.traben-trarbach.de/de/standorte-defibrillatoren-verbandsgemeinde-traben-trarbach.html

**Inhalt:** 16 AEDs in der VG Traben-Trarbach, ohne Öffnungszeiten (Zugang unbekannt).

**Prüfung (23.12.2026, Pipeline):** Alle 16 Punkte liegen in der VG Traben-Trarbach. 4 liegen höchstens
10 m neben einem OSM-AED (Irmenach ×2, Lorettahalle, Feuerwehr Wolf) und gelten als dasselbe Gerät;
12 sind neu. Das Feld `possible_duplicate` des Datenpakets stimmt bei 4 Punkten nicht (markiert,
aber 1,1–3,2 km vom nächsten OSM-AED entfernt) und wird nicht verwendet. Der Punkt „Kapelle,
Diefenbach“ liegt laut Koordinate in der Gemeinde Willwerscheid; vor Ort prüfen.

**Lizenz:** nicht eindeutig ausgewiesen (`license_status: review`). Vor einer öffentlichen
Veröffentlichung klären (z. B. bei der VG nachfragen).

**Einbindung:** Die Pipeline liest die Datei selbst (`pipeline/extra_sources.py`). Seit dem 24.12.2026
zählen die Punkte in Abdeckung und Optimierung mit (`count_in_coverage: true`). Im OSM-Stand vom
24.12.2026 stehen inzwischen 8 der 16 Geräte (vorher 4), 8 kommen aus der Liste dazu.

---

## 5. Zusätzliche Daten der Deutschlandkarte (Stand 24.12.2026)

**AED-Standorte bundesweit:** Export `https://openaedmap.org/api/v1/countries/DE.geojson` (OSM-Daten,
ODbL) und amtliche Listen. Jede Quelle hat einen Eintrag in `config/sources.yaml` oder
`config/sources.d/` und datierte Snapshots unter `data/raw/sources/<quelle>/`. Übersicht:
`docs/quellen_deutschland.md`. Der Ausschnitt `osm_aed_bernkastel-wittlich_2026-12-24.geojson` für die
Kreisanalyse entsteht daraus mit `scripts/osm_kreis_schnitt.py`.

**Altersklassen je 100-m-Zelle:** Zensus 2022, `Alter_in_5_Altersklassen.zip`, abgelegt unter
`data/raw/zensus_alter/` (nicht im Repository). Spalten `Unter18`, `a18bis29`, `a30bis49`, `a50bis64`,
`a65undaelter`. Lizenz dl-de/by-2-0. Kleine Werte sind wie bei der Einwohnerzahl verändert oder
unterdrückt; `python -m pipeline.national prepare-age` füllt solche Zellen mit dem Schnitt der Gemeinde.

**Todesursachen nach Alter:** Destatis, Statistischer Bericht „Todesursachen in Deutschland 2025“
(erschienen am 09.10.2026), Tabelle 23211-b11. Verwendete Zeilen als Auszug:
`data/raw/sources/todesursachen_2025_auszug.csv`. Daraus erzeugt `scripts/build_risk_weights.py` die
Gewichte in `config/risk_weights.yaml`. Verbreitung mit Quellenangabe gestattet.

**Reanimationen nach Alter:** Fischer, M. et al. (2026): Öffentlicher Jahresbericht 2025 des Deutschen
Reanimationsregisters: Außerklinische Reanimation 2025, https://www.reanimationsregister.de/berichte.html
(gelesen am 24.12.2026 als PDF über
https://www.laienreanimationkannjeder.de/2026/08/18/oeffentlicher-jahresbericht-2025-vom-deutschen-reanimationsregister/).
Verwendet: S. 6 (71,6 Reanimationen je 100.000 Einwohner und Jahr) und S. 7 (1,4 % unter 18 Jahre, „knapp über
45 %“ unter 70 Jahre, 32,1 % über 80 Jahre). Das PDF liegt nicht im Repository.

**Hinweise ohne Standort:** `config/hinweise.yaml`, jeder Eintrag mit Quellen-URL.
