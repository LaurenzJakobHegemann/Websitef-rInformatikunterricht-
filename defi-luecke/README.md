# Defi-Lücke

<img src="web/public/brand/logo.svg" alt="Defi-Lücke" height="56">

Defi-Lücke zeigt, wie gut die Bevölkerung mit öffentlich zugänglichen Defibrillatoren (AED) versorgt ist, und berechnet, an welchen Standorten ein zusätzliches Gerät den größten Zugewinn bringt: auf 100 m genau für ganz Deutschland und mit einer Detailanalyse für den Landkreis Bernkastel-Wittlich. Das Projekt entsteht für Jugend forscht 2027.

**Kein Notfall-Tool. Im Notfall die 112 wählen.** Die Karte zeigt keine Echtzeitdaten und keine Funktionsbereitschaft der Geräte.

Zielgruppe: Gemeinden, Vereine, Sponsoren, Rettungsdienste.

## Projektstand

Pilotregion A (Landkreis Bernkastel-Wittlich): **M0 bis M5 umgesetzt.** Aus M6 ist die Deutschlandkarte dazugekommen (24.12.2026). Die Erhebung vor Ort steht noch aus, das Formular dafür ist fertig (`validation/begehung_wittlich.xlsx`). Pilotregion B ist noch nicht festgelegt.

Ergebnisse und offene Probleme: [docs/auswertung.md](docs/auswertung.md) · Was das Team noch tun muss: [docs/aufgaben_team.md](docs/aufgaben_team.md)

- M0 Setup, M1 Daten, M2 Abdeckung, M3 Optimierer, M4 Web-App, M5 Validierung und Grafiken: umgesetzt
- M6 Ausbau: bundesweite Auswertung und Vergleich mit dem exakten Optimum umgesetzt; Fußweg im Wegenetz und Pilotregion B offen, einzeln freizugeben

## Schnellstart

Voraussetzung: Python 3.11 oder neuer (getestet mit Python 3.13).

```bash
cd defi-luecke
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
source .venv/bin/activate
python -m pipeline.cli run --region bernkastel-wittlich
```

**AED-Daten:** Der Snapshot vom 24.12.2026 liegt im Repository. Für einen neuen Stand: `python -m pipeline.national update-sources`, dann `python scripts/osm_kreis_schnitt.py --region bernkastel-wittlich` und `osm.snapshot_date` in `config/params.yaml` anpassen. Zensus und VG250 lädt die Pipeline selbst herunter. Alternativen und Details stehen in `data/raw/SOURCES.md`.

Einzelschritte:

```bash
python -m pipeline.cli check-config --region bernkastel-wittlich
python -m pipeline.cli fetch --region bernkastel-wittlich
python -m pipeline.cli coverage --region bernkastel-wittlich
python -m pipeline.cli optimize --region bernkastel-wittlich
python -m pipeline.cli validate --region bernkastel-wittlich
python -m pipeline.cli figures --region bernkastel-wittlich
python -m pipeline.cli export-web --region bernkastel-wittlich
```

## Web-App

Die Web-App ist eine statische Seite (Vite, TypeScript, Leaflet) ohne Backend. Sie lädt nur vorberechnete Dateien.

```bash
# Zuerst die Daten aus der Pipeline exportieren (im Ordner defi-luecke/)
python -m pipeline.cli export-web --region bernkastel-wittlich

cd web
npm ci
npm run dev       # Entwicklungsserver
npm run build     # Typprüfung und statischer Build nach web/dist/
```

Die einzige externe Anfrage sind die Kartenkacheln von `tile.openstreetmap.org`. Es gibt keine Cookies, Tracker oder externen Schriftarten.

## Deutschlandkarte (`web/index.html`, Startseite)

Dasselbe Modell wie die Kreisanalyse, für alle 10.949 Gemeinden, 400 Kreise und 16 Länder. Eingangsdaten sind:
- das Zensus-Gitter (3,09 Mio. bewohnte Zellen),
- die Gemeindegrenzen aus VG250,
- alle AED-Quellen aus `config/sources.yaml` und `config/sources.d/`, dokumentiert in [`docs/quellen_deutschland.md`](docs/quellen_deutschland.md).

```bash
python -m pipeline.aed_sources list             # Quellen und vorhandene Snapshots
python -m pipeline.national update-sources      # neue Snapshots aller Quellen laden (z. B. monatlich)
python -m pipeline.national prepare             # Zellen -> Gemeinden (einmalig, ca. 1 min)
python -m pipeline.national prepare-age         # Altersklassen je Zelle (einmalig, ca. 1 min)
python -m pipeline.national build               # Abstände, Kennzahlen, Raster, Export (ca. 1,5 min)
python -m pipeline.auswertung                   # Auswertung für die schriftliche Arbeit
```

- Jede Quelle wird einmal als datierter Snapshot unter `data/raw/sources/<quelle>/` gespeichert.
- Alle Berechnungen lesen nur diese Snapshots.
- Ein Update legt einen neuen Snapshot daneben; alte bleiben erhalten, damit Ergebnisse reproduzierbar bleiben.
- `snapshot_date:` in der Quell-Konfiguration friert einen Stand ein.

Eine neue Quelle bekommt eine eigene Datei `config/sources.d/<name>.yaml`:
- Pflichtangaben: URL, Format, Feldzuordnung, Lizenz.
- Prüfen mit `python -m pipeline.aed_sources update <name>`.

Zusätzliche Altersdaten für die Ansicht „Herzrisiko“: `Alter_in_5_Altersklassen.zip` von https://www.destatis.de/static/DE/zensus/gitterdaten/ nach `data/raw/zensus_alter/` legen. Die Gewichte erzeugt `scripts/build_risk_weights.py`.

Die App lädt die Daten nur bei Bedarf: Länder und Kreise sofort, Gemeinden, 1-km-Raster und 100-m-Felder erst beim Hineinzoomen und nur für das sichtbare Gebiet. „Mein Standort“ zoomt auf die eigene Position und zeigt die Kennzahlen der Gemeinde und die nächsten Defis. Der Standort verlässt dabei den Browser nicht.

## Ergebnisse

| Pfad | Inhalt |
|---|---|
| `data/interim/<region>.gpkg` | Ebenen AEDs, Zellen, Gemeinden, VG, Kreis, Kandidaten (EPSG:3035) |
| `data/interim/<region>_fetch_report.json` | Snapshot-Dateien, Datenstände, Plausibilitätsprüfungen |
| `data/processed/<region>/metrics_<level>.csv` | Kennzahlen je Gemeinde, Verbandsgemeinde und Kreis |
| `data/processed/<region>/optimize_<variant>_<scope>.csv` | Optimierer-Ranglisten für Variante A und B |
| `data/processed/<region>/validation_<area>.json` | Validierung: Recall, Precision, Intervalle |
| `data/processed/<region>/figures/` | Auswertungsgrafiken (PNG und SVG) |
| `web/public/data/<region>/` | Daten für die Web-App |

Die Methodik und die Grenzen stehen in `docs/methodik.md`. Die Datenverträge zwischen den Modulen beschreibt `docs/schnittstellen.md`.

## Langfassung und Plakate

```bash
python scripts/build_druck.py                   # docs/druck/langfassung.pdf
python scripts/build_plakate.py                 # drei Plakate in A1: plakat_1_frage.pdf, …
python scripts/build_plakate.py --schule "…"    # dieselben mit Schulnamen, im Ordner ausgabe/ (nicht in Git)
python scripts/build_word.py                    # docs/druck/langfassung.docx zum Weiterschreiben
```

Braucht `pandoc`, `node` und Playwright mit Chromium. Der Text steht in `docs/langfassung.md`, das Layout folgt den Vorgaben von Jugend forscht (Arial, 10 pt, 1,5 Zeilen, höchstens 15 gezählte Seiten; das Skript warnt, wenn es mehr sind). Offene Stellen `[…]` sind im PDF hell und in Word gelb hinterlegt. Die Plakate lesen ihre Zahlen direkt aus den Daten. Die Word-Fassung braucht zusätzlich `pip install python-docx`.

## Tests und Linting

```bash
.venv/bin/pytest
.venv/bin/ruff check .
```

## Dokumentation

- [SPEC.md](SPEC.md): Ziel, Forschungsfragen, Datenquellen, Meilensteine
- [docs/aufgaben_team.md](docs/aufgaben_team.md): was das Team noch selbst machen muss
- [docs/auswertung.md](docs/auswertung.md): Ergebnisse, Unsicherheiten und Problemliste
- [docs/methodik.md](docs/methodik.md): Methodik und Grenzen
- [docs/langfassung.md](docs/langfassung.md): schriftliche Arbeit (Entwurf)
- [docs/verbesserungsrunden.md](docs/verbesserungsrunden.md): Vorschläge der Verbesserungsrunden mit Entscheidung
- [docs/design/README.md](docs/design/README.md): Gestaltungsregeln, Logo, Farben, Kartensprache
- [docs/schnittstellen.md](docs/schnittstellen.md): Datenverträge zwischen den Pipeline-Schritten
- [docs/entscheidungen.md](docs/entscheidungen.md): Entscheidungen mit Begründung und Status
- [docs/ki-protokoll.md](docs/ki-protokoll.md): KI-Unterstützung im Projekt
- [data/raw/SOURCES.md](data/raw/SOURCES.md): Datenquellen und Quellenvermerke
