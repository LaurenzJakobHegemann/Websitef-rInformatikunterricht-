# Methodik – Defi-Lücke

Stand: 24.12.2026. Dieses Dokument beschreibt die Methodik der Kreisanalyse (Pilotregion A, Landkreis Bernkastel-Wittlich) und der Deutschlandkarte. Beide nutzen dasselbe Modell und denselben Datenstand. Die Ergebnisse und die Liste aller Probleme stehen in [`auswertung.md`](auswertung.md).

Parameter mit **Platzhalter** übernehmen die Standardwerte aus `SPEC.md` (v0.1). Das Team legt die endgültigen Werte anhand der Fachliteratur fest (SPEC Abschnitt 13). Die Werte stehen in `config/params.yaml`.

---

## Ziel und Forschungsfragen

Defi-Lücke zeigt, wie gut die Bevölkerung einer Region mit öffentlich zugänglichen Defibrillatoren (AED) versorgt ist, und berechnet, an welchen Standorten ein zusätzliches Gerät den größten Zugewinn bringt.

Zielgruppe des Werkzeugs: Gemeinden, Vereine, Sponsoren, Rettungsdienste. Das Werkzeug ist **kein Notfall-Tool**. Im Notfall gilt die 112.

Forschungsfragen:

- **F1:** Welcher Anteil der Einwohner erreicht innerhalb einer festgelegten Distanz einen öffentlich zugänglichen AED, je Gemeinde, tagsüber und nachts?
- **F2:** Wie vollständig sind die offenen AED-Daten (OpenStreetMap) im Vergleich zu einer eigenen Erhebung vor Ort?
- **F3:** An welchen Standorten bringen k zusätzliche AEDs den größten Abdeckungsgewinn, und wie nah kommt ein einfaches Greedy-Verfahren an das exakte Optimum?

**Untersuchungsgebiet:** Pilotregion A, Landkreis Bernkastel-Wittlich (Rheinland-Pfalz), Kreisschlüssel (AGS) 07231. Der Kreis hat 107 Gemeinden und 6 Verbandsgemeinde-Einheiten (verbandsfreie Gemeinden zählen als eigene Einheit). Seit dem 24.12.2026 rechnet dieselbe Methode auch für ganz Deutschland: 3.088.037 bewohnte Zellen, 82.570.995 Einwohner, alle Gemeinden, 400 Kreise und 16 Länder. Pilotregion B ist noch nicht festgelegt (SPEC Abschnitt 13).

---

## Datenquellen

Die Rohdaten und ihr Ablageort sind in `data/raw/SOURCES.md` beschrieben.

| Quelle | Inhalt und Datenstand | Lizenz und Quellenvermerk |
|---|---|---|
| OpenStreetMap, Export von OpenAEDMap | Alle AED-Knoten in Deutschland (`emergency=defibrillator`) mit allen Tags, Stand 24.12.2026: 22.197 Einträge, 21.990 nach Entfernen von Doppeleinträgen (höchstens 5 m Abstand). Die Kreisanalyse nutzt einen Ausschnitt daraus (`scripts/osm_kreis_schnitt.py`). Der erste Snapshot vom 15.11.2026 (overpass-turbo) bleibt zum Vergleich im Repository. | ODbL, „© OpenStreetMap-Mitwirkende“ |
| Amtliche und kommunale AED-Listen | 18 Listen von Städten, Kreisen und Verbänden, je Liste ein datierter Snapshot. Übersicht mit Anzahl und Lizenz: [`quellen_deutschland.md`](quellen_deutschland.md) | je Quelle verschieden, drei noch ungeklärt (Traben-Trarbach, Moers, Düsseldorf „HERZSICHER“) |
| Web-Recherche | 69 Standorte aus Meldungen von Städten, DRK und Medien, jeweils mit Quellen-URL; mitgezählt werden nur die, deren Quellseite wir gelesen haben | Angaben öffentlicher Webseiten, Nutzung nicht geklärt (Quelle je Standort) |
| Zensus 2022, Alter in 5 Klassen | Einwohner je 100-m-Zelle unter 18, 18–29, 30–49, 50–64, ab 65 | dl-de/by-2-0, „© Statistisches Bundesamt (Destatis)“ |
| Reanimationsregister 2025 | Reanimationen je 100.000 Einwohner und Altersanteile, Deutsches Reanimationsregister, Öffentlicher Jahresbericht 2025 (Fischer et al. 2026), S. 6 und 7 | nur Einzelwerte zitiert, https://www.reanimationsregister.de/berichte.html |
| Todesursachen 2025 | Sterbefälle nach Altersgruppe, Statistischer Bericht, Tabelle 23211-b11 | © Statistisches Bundesamt (Destatis), 2026, Verbreitung mit Quellenangabe gestattet |
| OpenStreetMap, Kandidaten (Variante B) | Öffentlich zugängliche Orte. Datei vom 15.11.2026 (`osm_candidates_bernkastel-wittlich_2026-11-15.json`), **OSM-Datenstand 28.07.2026** (Overpass-Mirror). 3.549 Elemente. | ODbL, „© OpenStreetMap-Mitwirkende“ |
| Zensus 2022, 100-m-Gitter | Bevölkerungszahlen je Gitterzelle, Stichtag 15.05.2022. 3.088.037 Zeilen gelesen, 6.474 Zellen mit Einwohnern größer null, Summe 112.552. | dl-de/by-2-0, „© Statistische Ämter des Bundes und der Länder, 2024“ |
| BKG VG250-EW | Gemeinden, Verbandsgemeinden, Kreise mit Einwohnerzahl (Attribut `EWZ`). Stand 31.12.2025. Landflächen per `GF = 4`. | dl-de/by-2-0, „© BKG (2026) dl-de/by-2-0“ |

**Abgeleitete Kandidatenorte (Variante B):** keine eigene Datenquelle. Die Tags stehen in `config/params.yaml` (`optimize.candidate_osm_tags`): `amenity` mit townhall, fire_station, community_centre, bank, pharmacy, place_of_worship und school; `leisure` mit sports_hall; `shop` mit supermarket; `highway` mit bus_stop. Die Zuordnung von Kirche (`amenity=place_of_worship`) und Sporthalle (`leisure=sports_hall`) ist eine Annahme und vom Team zu prüfen (`docs/entscheidungen.md`).

**Datenstand und Reproduzierbarkeit:** Die OSM-Snapshots liegen im Repository, weil sie eingefrorene Eingangsdaten sind und sich nicht identisch neu abrufen lassen. Zensus und VG250 liegen nicht im Repository und lassen sich neu laden. Welcher Snapshot verwendet wird, legt `osm.snapshot_date` fest; er ist auf den 24.12.2026 fixiert.

**Abgleich mehrerer Quellen:** OpenStreetMap ist der Grundbestand. Jede weitere Liste wird mit allem verglichen, was schon geladen ist. Ein Eintrag, der höchstens 50 m neben einem vorhandenen Gerät liegt, gilt als dasselbe Gerät und wird nicht doppelt gezählt. Jeder AED behält seine Quelle.

**Zugang aus amtlichen Listen:** Einige Listen nennen den Zugang nur als Text. Gelesen werden nur eindeutige Angaben: „ohne Einschränkung“ oder „durchgehend erreichbar“ gilt als 24/7, genannte Zeiten gelten als eingeschränkt, „Außenwand“ als außen. Alles andere bleibt „unbekannt“. Liegt der Listeneintrag höchstens 25 m neben einem OSM-Gerät ohne Zeitangabe, bekommt dieses die Angabe der Liste (23 Fälle, Spalte `hours_source` in `aeds.csv`).

**Inhaltsprüfung:** Der Titel eines Datensatzes reicht nicht. Der Dresdner Dienst „Defibrillatoren“ lieferte am 24.12.2026 kühle Orte für Hitzetage statt Defis und wird nicht verwendet. Alle übrigen Listen haben wir auf Felder und Beispiele geprüft.

**Was mitzählt (Entscheidung vom 24.12.2026):** OpenStreetMap, amtliche und kommunale Listen und geprüfte Webfunde. Ungeprüfte Webfunde stehen nur im Szenario `all_sources`. Hinweise auf Geräte ohne genauen Standort (`config/hinweise.yaml`) zählen nirgends; die Karte schraffiert die betroffenen Kreise und nennt die Quelle.

**Web-Recherche:** Gesucht wurde in Kreisen, für die OpenStreetMap auffällig wenige Geräte kennt. Übernommen wurde ein Standort nur mit Quellen-URL und hausgenauer Adresse; die Koordinaten stammen von Nominatim und müssen im richtigen Kreis liegen. Seiten, die automatischen Zugriff ausschließen, wurden nicht ausgewertet.

---

## Datenaufbereitung

- **Gitterzellen:** Die 100-m-CSV wird mit Trennzeichen `;` gelesen. Die Wertespalte heißt in der Datei „Einwohner“, die Datensatzbeschreibung nennt „Bevoelkerungszahl“; der Code akzeptiert beide und protokolliert den gefundenen Namen. Das Zeichen „–“ bedeutet „genau null oder auf null geändert“ und wird als 0 gelesen. Verwendet werden nur Zellen mit Einwohnern größer null, deren Mittelpunkt in der Kreisfläche liegt (EPSG:3035).
- **Gebiete:** Aus VG250-EW werden Kreis, Gemeinden und Verbandsgemeinden mit Landflächenfilter `GF = 4` übernommen. Die Zuordnung Gemeinde zu Verbandsgemeinde erfolgt über die ersten 9 Stellen des ARS. Zellen ohne Gemeindezuordnung werden verworfen; die Pipeline gibt dazu eine Warnung aus.
- **AEDs (Kreisanalyse):** Gespeichert werden die Tags `access`, `opening_hours`, `indoor`, `defibrillator:location`, `level`, `operator`, `check_date`, `survey:date` und `description`. Weg- und Relationstreffer erhalten den Mittelpunkt (`center`). Die Klasse `access_class` ist `24/7`, wenn `opening_hours` den Wert „24/7“ hat, `restricted`, wenn ein anderer Wert vorhanden ist, sonst `unknown`.
- **Duplikate:** AEDs mit einem Abstand von höchstens 5 m (Platzhalter) gelten als doppelt; der erste bleibt erhalten. Entfernt wurden 3 Duplikate.
- Alle Ebenen liegen in `data/interim/bernkastel-wittlich.gpkg` in EPSG:3035.

---

## Abdeckungsmodell

- **Koordinatensystem:** Die Rechnung erfolgt in EPSG:3035 (ETRS89-LAEA, natives System des Gitters). Für die Web-App werden die Daten nach EPSG:4326 (WGS84) exportiert.
- **Nachfragepunkt:** Mittelpunkt jeder bewohnten 100-m-Zelle, gewichtet mit ihrer Einwohnerzahl.
- **Distanz v1:** Luftlinie mal Umwegfaktor. Umwegfaktor **1,3 (Platzhalter)**. Sensitivität: Umwegfaktor 1,0 bis 1,6.
- **Distanz v2 (optional):** Fußweg im OSM-Wegenetz, nicht umgesetzt (M6).
- **Abgedeckt:** Eine Zelle gilt als abgedeckt, wenn die effektive Distanz (Luftlinie mal Umwegfaktor) zum nächsten zulässigen AED höchstens R beträgt. Der nächste AED wird per KD-Tree gesucht.
- **Pufferzone:** AEDs im 2-km-Puffer um den Kreis zählen für die Distanzen, nicht aber für die Kennzahl „AEDs im Gebiet“.
- **Radien (Platzhalter):** 100 m, 200 m, 300 m, 500 m. Die Hilfsfunktion rechnet eine maximale Hin-und-Rück-Zeit mit einer Gehgeschwindigkeit von **1,4 m/s (Platzhalter)** in einen Radius um. Sie ersetzt nicht die Festlegung der Radien, die das Team begründen muss. Vorschlag für die Begründung: Im Mittel vergehen 6:40 Minuten bis zum ersten Rettungsfahrzeug (Reanimationsregister 2025, S. 11). Holen und Zurückbringen dauert bei 300 m 7:09 Minuten, bei 500 m reicht die Zeit nur für einen Weg (5:57 Minuten).

### Szenarien

- **`all`:** alle öffentlichen AEDs (`is_public`). Nicht öffentlich sind AEDs mit `access=private` oder `access=no`. Eine fehlende Angabe `is_public` gilt als nicht öffentlich.
- **`night_strict`:** öffentliche AEDs mit `opening_hours=24/7` (untere Schranke).
- **`night_optimistic`:** `night_strict` plus öffentliche AEDs ohne Öffnungszeiten, die laut `indoor=no` außen hängen (obere Schranke). Leere `opening_hours` gelten als fehlend.

Für jeden AED wird die Klasse gespeichert: 24/7, eingeschränkt oder unbekannt. Der Anteil „unbekannt“ wird immer ausgewiesen.

- **`risk`** (nur Deutschlandkarte, „Herzrisiko“): dieselben AEDs wie in `all`, aber jede Zelle zählt mit den geschätzten Reanimationen pro Jahr statt mit ihren Einwohnern: Einwohner × Summe über die Altersklassen (Anteil der Klasse × Reanimationen je 100.000 Einwohner dieser Klasse). Zellen ohne nutzbare Altersangaben (1,5 % der Einwohner) bekommen den Durchschnitt ihrer Gemeinde.
  Die Gewichte (je 100.000 Einwohner und Jahr: unter 18: 6,0; 18–29: 4,4; 30–49: 13,6; 50–64: 68,8; ab 65: 228,6) sind an das Deutsche Reanimationsregister angepasst: 71,6 Reanimationen je 100.000 Einwohner, davon 1,4 % unter 18 und 45 % unter 70 Jahre. Zwischen 18 und 69 Jahren sind die Fälle wie alle Sterbefälle verteilt, weil der Bericht keine feineren Anteile nennt. Das bleibt eine **Näherung** nur nach dem Alter. Zum Vergleich: Mit Herzinfarkt-Sterbefällen (I21) als Gewicht lägen 52 % der Fälle bei Menschen ab 80 Jahren, im Register sind es 32 %. Die Abdeckung ändert sich dadurch kaum, weil alle Altersklassen ähnlich gut versorgt sind (300 m, Tag: 7,5 bis 10,4 %). Gewichte und Vergleichsvarianten stehen in `config/risk_weights.yaml`.
- **`all_sources`:** `all` plus ungeprüfte Webfunde (nur zum Vergleich).

### Kennzahlen

Je Gemeinde, Verbandsgemeinde und Kreis, jeweils pro Radius und Szenario (`metrics_<level>.csv`, Langformat):

- Einwohner gesamt, abgedeckte Einwohner, Abdeckungsquote
- bevölkerungsgewichteter Mittelwert und Median der effektiven Distanz zum nächsten AED
- AEDs je 10.000 Einwohner
- Anteil der AEDs mit fehlenden Angaben zu Zugang oder Öffnungszeiten sowie Anteil der Klasse „unbekannt“

Der **gewichtete Median** ist der kleinste Distanzwert, bei dem das kumulierte Gewicht mindestens 50 % erreicht. Bei exakt 50 % wird das Mittel aus diesem und dem nächsten Wert gebildet.

---

## Standort-Optimierer

- **Problemtyp:** Maximal Covering Location Problem. Gegeben sind bestehende AEDs, gewichtete Nachfragepunkte, Kandidatenstandorte und der Radius R. Gesucht sind k neue Standorte, die möglichst viele bisher nicht abgedeckte Einwohner erreichen.
- **Greedy-Verfahren (Pflicht):** In jedem Schritt wird der Kandidat gewählt, der die meisten noch nicht abgedeckten Einwohner erreicht. Die Implementierung ist exakt und verwendet eine Lazy-Auswertung mit Heap. Bei Gleichstand gewinnt der kleinste Index. Das Verfahren bricht ab, wenn kein Zugewinn mehr entsteht.
- **Nachfrage:** Einwohner der Zellen, die im Szenario `all` nicht abgedeckt sind. Die Quote `cumulative_rate` enthält die bereits abgedeckten Einwohner.
- **Läufe:** k = 1 bis 20 je Kreis (`k_max_district`) sowie k = 1 bis 3 je Gemeinde (`k_max_municipality`). Getrennte Läufe für Variante A und Variante B.
- **Varianten:** Variante A (theoretisch) sind die Mittelpunkte aller bewohnten Zellen. Variante B (praxisnah) sind öffentlich zugängliche OSM-Orte, beschriftet mit Name oder Kategorie.
- **Test:** Der Greedy-Algorithmus wird gegen das Brute-Force-Optimum an kleinen Beispielen geprüft und gegen die (1−1/e)-Schranke.
- **Deutschlandkarte:** zehn Standorte je Kreis (300 m, Szenario `all`, Variante A), zusätzlich eine zweite Liste, die statt der Einwohner die erwarteten Fälle maximiert.
- **Vorhandene Geräte öffnen (Deutschlandkarte, Nacht):** Dasselbe Greedy-Verfahren wählt je Kreis bis zu zehn vorhandene Geräte, deren Zugang rund um die Uhr nicht belegt ist, und berechnet, wie viele Menschen man nachts zusätzlich erreicht, wenn genau diese Geräte rund um die Uhr zugänglich wären (`open24` in `kreise.geojson`, 300 m, Ausgangspunkt `night_strict`). Bei den meisten ist der Zugang nur unbekannt: Vielleicht genügt es, den Eintrag zu ergänzen.
- **Exaktes Verfahren:** Für alle 400 Kreise ist das beste Ergebnis mit zehn Geräten zusätzlich als ganzzahliges lineares Programm berechnet (`scipy.optimize.milp`, `pipeline/auswertung.py`). Greedy erreicht zusammen 99,4 % davon, im schlechtesten Kreis 95,3 %.

---

## Validierung

Die Validierung prüft die Datenvollständigkeit der OSM-AEDs in einem Teilgebiet (F2).

- **Vorgehen:** Das Team erhebt in klar abgegrenzten Teilgebieten alle tatsächlich vorhandenen AEDs. Formular mit Suchliste: `validation/begehung_wittlich.xlsx`; einfache Vorlage für andere Orte: `validation/field_survey_template.csv`.
- **Zuordnung:** Erhobene AEDs werden 1:1 per `linear_sum_assignment` den OSM-AEDs zugeordnet, Toleranz **50 m** (`validation.match_tolerance_m`).
- **Recall:** Anteil der real vorhandenen AEDs, die in OSM stehen. Zeilen mit `access_type` „nicht öffentlich“ zählen nicht.
- **Precision:** Anteil der OSM-AEDs, die vor Ort bestätigt wurden. Berücksichtigt werden nur öffentliche OSM-AEDs.
- **Intervalle:** Wilson-Konfidenzintervall, Konfidenzniveau 0,95.
- **Optional:** Schätzung der wahren AED-Zahl nach Chapman, wenn eine zweite unabhängige Liste vorliegt (Dateiname `<region>_<gebiet>_list2.csv`).
- **Teilgebiete:** In `config/params.yaml` steht unter `validation.areas` die Stadt Wittlich als Vorschlag. Es liegen noch keine Erhebungsergebnisse vor. Die Auswahl trifft das Team.
- **Reihenfolge (wichtig):** Zuerst wird der OSM-Snapshot eingefroren, dann erhoben. Neu gefundene AEDs werden erst nach der Auswertung in OSM nachgetragen.

---

## Plausibilitätsprüfungen

- **Einwohnersumme:** Zensus-Summe 112.552 gegen amtliche Einwohnerzahl 112.751 (EWZ des Kreises, Stand 31.12.2025). Abweichung **−0,18 %**, Schwelle 3 % (Platzhalter für „wenige Prozent“). Die Stichtage sind verschieden (15.05.2022 gegen 31.12.2025); das ist in der Prüfmeldung vermerkt.
- **AED-Anzahl:** größer null (203 Elemente im Abfragegebiet, Stand 24.12.2026).
- **Koordinaten:** 0 von 203 AED-Koordinaten liegen außerhalb des Abfragegebiets.
- **Duplikate:** 3 AEDs mit einem Abstand von höchstens 5 m (Platzhalter) entfernt.
- **Zwei Rechenwege:** Kreisanalyse (`pipeline/coverage.py`) und Deutschlandkarte (`pipeline/national.py`) sind getrennt programmiert und liefern für Bernkastel-Wittlich dieselben Werte (300 m, `all`: 13,02 %, 69 AEDs, Median 1.562 m).
- **Kreisschlüssel:** 07231 = „Bernkastel-Wittlich“ im VG250-EW bestätigt.

---

## Ergebnisse in Kürze (Stand 24.12.2026, Platzhalter-Parameter)

**Vorläufig.** Die Werte hängen von den Platzhalter-Parametern ab (Umwegfaktor 1,3, Radien) und davon, wie vollständig die Daten sind. Sie beschreiben die **eingetragenen** Geräte, nicht die tatsächliche Versorgung. Ausführlich mit Unsicherheiten: [`auswertung.md`](auswertung.md).

| Anteil der Einwohner innerhalb von 300 m | `all` | `night_strict` | `night_optimistic` |
|---|---|---|---|
| Landkreis Bernkastel-Wittlich | 13,0 % | 5,1 % | 9,9 % |
| Deutschland | 8,2 % | 1,5 % | 2,9 % |

- **Kreis:** 69 öffentliche AEDs, davon 61 aus OpenStreetMap und 8 nur aus der Liste der VG Traben-Trarbach. Bei 59,4 % sind keine Öffnungszeiten bekannt. In 58 von 107 Gemeinden (31.323 Einwohner) ist bei 300 m niemand abgedeckt.
- **Optimierer im Kreis (Greedy, 20 neue Standorte, 300 m, `all`):** 27,3 % mit Variante A, 23,9 % mit Variante B.
- **Früherer Stand:** Mit OpenStreetMap vom 15.11.2026 allein waren es im Kreis 9,9 % (53 AEDs).

---

## Grenzen

Diese Einschränkungen stehen in der App und in der schriftlichen Arbeit.

- **OpenStreetMap ist unvollständig, und zwar regional sehr verschieden.** Die berechnete Abdeckung ist deshalb eher eine untere Schranke. Unterschiede zwischen Kreisen können Unterschiede in den Daten sein. Der Vergleich mit amtlichen Listen gibt einen ersten Anhaltspunkt; die Erhebung vor Ort steht noch aus.
- **Auch amtliche Listen sind nicht vollständig** und enthalten oft nur Geräte in Gebäuden der Verwaltung.
- **OSM-Datenstand:** Der AED-Snapshot stammt vom 24.12.2026. Die Kandidatenorte stammen aus einem Overpass-Mirror mit OSM-Datenstand 28.07.2026 und sind damit älter.
- **Bevölkerungsdaten vom Stichtag 15.05.2022.** Kleine Zellwerte sind durch ein Geheimhaltungsverfahren (Cell-Key-Methode) verändert; Summen können abweichen. Die amtliche Vergleichszahl ist vom 31.12.2025.
- **Nur Wohnbevölkerung.** Arbeitsplätze, Veranstaltungen oder Tourismus sind nicht abgebildet.
- **Luftlinie mal Umwegfaktor** ist eine Näherung. Steigungen und Barrieren fehlen.
- **Funktionsbereitschaft** eines Geräts lässt sich aus den Daten nicht ablesen.
- **Keine Ersatzplanung.** Das Werkzeug ersetzt keine fachliche Planung durch Rettungsdienst oder Kommune.
- **Platzhalter-Parameter:** Umwegfaktor, Radien, Gehgeschwindigkeit, Plausibilitäts- und Duplikat-Schwellen sind Platzhalter (siehe `docs/entscheidungen.md`).

---

## Offene Entscheidungen des Teams

Diese Punkte trifft das Team, nicht der Agent (SPEC Abschnitt 13):

- Pilotregion B festlegen
- Endgültige Radien bzw. Zeitmodell mit Fachliteratur begründen
- Fachgebiet für die Anmeldung: Mathematik/Informatik oder Geo- und Raumwissenschaften
- Projekttitel und Kurzbeschreibung für die Anmeldung (Frist 30.11.2026)
- Projektbetreuung klären und bei der Wettbewerbsleitung nachfragen, wie KI-Unterstützung anzugeben ist
- Teilgebiete für die Erhebung vor Ort auswählen
- Kandidaten-Datenstand (28.07.2026) akzeptieren oder neu abrufen
- Zuordnung der Kandidaten-Tags Kirche und Sporthalle prüfen
- Risikogewichte nach dem Deutschen Reanimationsregister bestätigen (`config/risk_weights.yaml`)
- Lizenz der Listen aus Traben-Trarbach, Moers und Düsseldorf („HERZSICHER“) klären
- Nutzungsbedingungen des Kachelanbieters für die Web-App prüfen
