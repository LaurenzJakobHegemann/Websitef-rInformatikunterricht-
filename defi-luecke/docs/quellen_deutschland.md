# AED-Datenquellen der Deutschlandkarte

Automatisch erzeugt von `python -m pipeline.national build` am 2026-12-24. Nicht von Hand bearbeiten; Quellen werden in `config/sources.yaml` und `config/sources.d/*.yaml` gepflegt.

Deutschland: 82.570.995 Einwohner in 3.088.037 bewohnten 100-m-Zellen; 21.755 öffentliche AEDs zählen im Szenario „Tag“, davon 21.051 aus OpenStreetMap und der Rest aus amtlichen Listen und geprüften Webfunden. Mit ungeprüften Webfunden wären es 21.777.

| Quelle | Gebiet | Art | Stand | Einträge | schon in OSM (≤ 50 m) | neu | zählt in Tag/Nacht | Lizenz |
|---|---|---|---|---:|---:|---:|---|---|
| [OpenStreetMap (über OpenAEDMap)](https://openaedmap.org/api/v1/countries/DE.geojson) | Deutschland | osm | 2026-12-24 | 22197 | – | 21990 | ja | ODbL 1.0, © OpenStreetMap-Mitwirkende |
| [Kreis Kleve – AED (alle behördlich gemeldeten)](https://geodatenkatalog-niederrhein.de/trefferanzeige?docuuid=686e3af9-6093-4aef-aca2-0bb3beb14e32) | Kreis Kleve | official | 2026-12-24 | 411 | 410 | 1 | ja | Datenlizenz Deutschland – Zero – Version 2.0 |
| [Landeshauptstadt Schwerin – AED (Feuerwehr)](https://data.europa.eu/data/datasets/f7b52468-5e74-4bce-88ae-c0da7d0f136d) | Schwerin | official | 2026-12-24 | 25 | 3 | 22 | ja | Datenlizenz Deutschland - Namensnennung - 2.0 |
| [Landkreis Cham – Defibrillatoren](https://data-lra-cha.opendata.arcgis.com/datasets/ab5170ff44874f2b9305021ef9afa4b3_10) | Landkreis Cham | official | 2026-12-24 | 84 | 7 | 77 | ja | CC BY 4.0 |
| [Regionalverband Ruhr – POI Rettungswesen (Defibrillatoren)](https://data.europa.eu/data/datasets/80991159-e49d-4453-b5b8-1bb126b54ff7) | Ruhrgebiet | official | 2026-12-24 | 48 | 48 | 0 | ja | Datenlizenz Deutschland - Namensnennung - Version 2.0 |
| [Stadt Amberg – Defibrillatoren](https://data.europa.eu/data/datasets/https-open-bydata-de-api-hub-repo-datasets-defibrillator-standorte-stadt-amberg) | Amberg / Amberg-Sulzbach | official | 2026-12-24 | 76 | 25 | 51 | ja | CC BY 3.0 DE |
| [Stadt Bochum – Defibrillatoren](https://bochum.opendata.ruhr/dataset/bochum-gesundheit-defibrillatoren) | Bochum | official | 2026-12-24 | 152 | 6 | 146 | ja | Datenlizenz Deutschland Namensnennung 2.0 |
| [Stadt Bretten – Defibrillatoren](https://data.europa.eu/data/datasets/f849301c-55ed-4270-977f-9a9fa32c5b70) | Bretten | official | 2026-12-24 | 12 | 3 | 9 | ja | Creative Commons Namensnennung 4.0 (CC BY 4.0) |
| [Stadt Düsseldorf – AED-Geräte in Verwaltungsgebäuden](https://opendata.duesseldorf.de/dataset/e70cff74-6928-49e8-a476-d5b53de20513) | Düsseldorf | official | 2026-12-24 | 90 | 8 | 82 | ja | Datenlizenz Deutschland – Namensnennung – Version 2.0 |
| [Stadt Düsseldorf – Herzsicher (AED-Säulen im öffentlichen Raum)](https://opendata.duesseldorf.de/dataset/da6c2a85-8d71-496d-b128-977a88f26e1c) | Düsseldorf | official | 2026-12-24 | 11 | 7 | 4 | ja | other-closed (Angabe auf data.europa.eu; keine offene Lizenz bestätigt) |
| [Stadt Erlangen – Defibrillatoren in städtischen Gebäuden](https://data.europa.eu/data/datasets/defibrillatoren~~1) | Erlangen | official | 2026-12-24 | 28 | 8 | 20 | ja | CC BY 4.0 |
| [Stadt Gelsenkirchen – Defibrillatoren](https://gelsenkirchen.opendata.ruhr/dataset/defibrillator-der-stadt-gelsenkirchen) | Gelsenkirchen | official | 2026-12-24 | 27 | 0 | 27 | ja | Datenlizenz Deutschland – Zero – Version 2.0 |
| [Stadt Grevenbroich – Defibrillatoren](https://opendata.rhein-kreis-neuss.de/explore/dataset/grevenbroich-defibrillatoren/) | Grevenbroich | official | 2026-12-24 | 55 | 13 | 42 | ja | Creative Commons CC Zero License (cc-zero) |
| [Stadt Leipzig – Defibrillatoren in Verwaltungsobjekten](https://data.europa.eu/data/datasets/072848bf-7537-4efd-9009-2f535bdc9ebf) | Leipzig | official | 2026-12-24 | 7 | 0 | 7 | ja | Datenlizenz Deutschland – Namensnennung – Version 2.0 |
| [Stadt Meerbusch – Standorte von Defibrillatoren](https://opendata.rhein-kreis-neuss.de/explore/dataset/meerbusch-standorte-von-defibrillatoren/) | Meerbusch | official | 2026-12-24 | 13 | 4 | 9 | ja | Datenlizenz Deutschland – Zero – Version 2.0 |
| [Stadt Moers – Standorte der Defibrillatoren](https://data.europa.eu/data/datasets/ca0124f8-480f-4835-ae62-800d14bf2faf) | Moers | official | 2026-12-24 | 16 | 0 | 16 | ja | Datenlizenz Deutschland – Zero – Version 2.0 (widersprüchlich: anderer Katalogeintrag nennt other-closed) |
| [Stadt Oldenburg – Standorte der Defibrillatoren](https://opendata.oldenburg.de/dataset/standorte-der-defibrillatoren) | Oldenburg | official | 2026-12-24 | 161 | 22 | 139 | ja | dl-de/by-2-0 |
| [Stadt Rothenburg ob der Tauber – Defibrillatoren](https://data.europa.eu/data/datasets/skg-venus-defibrillatoren) | Rothenburg ob der Tauber | official | 2026-12-24 | 4 | 3 | 1 | ja | CC0 1.0 |
| VG Traben-Trarbach – AED-Liste | VG Traben-Trarbach | official | 2026-12-19 | 16 | 8 | 8 | ja | nicht eindeutig ausgewiesen (Prüfung offen) |
| Webrecherche Brandenburg/Thüringen | Frankfurt (Oder), Spree-Neiße, Suhl, Altenburger Land, Sonneberg | web | 2026-12-24 | 3 | 0 | 3 | nur geprüfte | Angaben öffentlicher Webseiten, Nutzung nicht geklärt (Quelle je Standort) |
| Webrecherche Herne, Bottrop, Hamm, Hagen, Delmenhorst (Salzgitter ohne Fund) | Herne, Bottrop, Hamm, Hagen, Salzgitter, Delmenhorst | web | 2026-12-24 | 50 | 2 | 48 | nur geprüfte | Angaben öffentlicher Webseiten, Nutzung nicht geklärt (Quelle je Standort) |
| Webrecherche Sachsen-Anhalt (Jerichower Land, Salzlandkreis, Anhalt-Bitterfeld, Börde, Saalekreis) | Sachsen-Anhalt (5 Kreise) | web | 2026-12-24 | 16 | 2 | 14 | nur geprüfte | Angaben öffentlicher Webseiten, Nutzung nicht geklärt (Quelle je Standort) |

„neu“ = nach Abgleich mit OpenStreetMap und den vorher geladenen Quellen. Bei OpenStreetMap: nach Entfernen von Doppeleinträgen (≤ 5 m).

## Geprüft und nicht verwendet

- [Landeshauptstadt Dresden – „Defibrillatoren“ (WFS)](https://data.europa.eu/data/datasets/7d1d3b3f-8c4d-4d42-8d2d-676dfa7d049b): Der Dienst heißt „Defibrillatoren“, liefert am 24.12.2026 aber 44 kühle Orte für Hitzetage (Museen, Kirchen, Einkaufszentren, Felder wie „klimatisiert“) und keinen einzigen Defi.
- Definetz e. V.: Schnittstelle nur gegen Gebühr.
- DEFI-Map / Region der Lebensretter: Nur über eine Kooperation nutzbar.
- Volksstimme.de (Zeitungsberichte): Die Seite schließt automatischen Zugriff aus.
