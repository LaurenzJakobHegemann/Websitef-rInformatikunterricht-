# KI-Protokoll – Defi-Lücke

Jugend forscht verlangt, dass die Unterstützung durch KI offengelegt wird. Dieses Protokoll
trennt deshalb, was das Team selbst gemacht und entschieden hat und wofür es KI-Werkzeuge
eingesetzt hat. Die Spalte „Geprüft durch“ wird erst ausgefüllt, wenn ein Teammitglied das
Ergebnis tatsächlich nachvollzogen hat.

> Hinweis an das Team: Bitte die Platzhalter `[…]` ergänzen und nur eintragen, was stimmt.
> Eine ehrliche, genaue Aufteilung wirkt in der Jury besser als eine geschönte: Die Arbeit
> des Teams liegt in Fragestellung, Entscheidungen, Datenbeschaffung, Prüfung und Bewertung.

## 1. Arbeitsteilung im Überblick

| Bereich | Team (Mensch) | KI-Werkzeug |
|---|---|---|
| Idee, Fragestellung, Region | Idee „Wo fehlen Defis?“, Wahl des Landkreises Bernkastel-Wittlich, Ziel Jugend forscht | – |
| Spezifikation (`SPEC.md`) | Anforderungen, Regeln („keine erfundenen Daten“, Meilensteine), offene Team-Entscheidungen festgelegt [ob dabei KI half, bitte ergänzen] | – |
| Datenquellen | Recherche weiterer Quellen (OpenAEDMap, Definetz, DEFI-Map, kommunale Register, parkrun), Kontakt zu parkrun; manueller Download der OSM-Daten über overpass-turbo, als der Server ausgelastet war | ChatGPT bei der Quellenrecherche (Jonathan, 19.12.2026); Claude Code für den Abfragetext |
| Programmcode (Pipeline, Web-App, Tests) | Vorgaben, Prüfung der Ergebnisse, Fehlerberichte | Claude Code (Hauptagent Opus, Unteragenten Sonnet und Haiku) hat den Code geschrieben |
| Prüfung und Feedback | Karte getestet, Fehler gefunden (Gebiet mit AEDs ohne Farbe), Farbskala geändert, neue Funktionen festgelegt (Defis in der Nähe, weitere Datenpunkte) | Umsetzung des Feedbacks |
| Veröffentlichung | Hosting der Web-App auf Netlify (Minh, 20.12.2026) | – |
| Design | Designvorschlag mit Logo „Ein Herz, dem eine Zelle fehlt“, Farben, Schriften, Kartensprache, Plakat und Titelblatt (24.12.2026) [ergänzen, wer ihn gemacht hat und ob dabei KI half] | Claude Code: Umsetzung in Web-App, Grafiken und Dokumenten |
| Erhebung vor Ort | [geplant: Teilgebiete begehen, Defis zählen] | – |
| Langfassung | Inhalt, Bewertung, Motivation, persönliche Erfahrungen [vom Team zu schreiben bzw. zu überarbeiten] | Claude Code: erster Entwurf aus Methodik und Ergebnissen |

## 2. Chronologie

| Datum | Aufgabe | Team (Mensch) | KI-Werkzeug und was es erzeugt hat | Geprüft durch |
|---|---|---|---|---|
| 2026-11-15 | M0 Setup | Projektordner und Vorgehen festgelegt, SPEC hochgeladen | Claude Code: Repo-Gerüst, Konfiguration, CLI-Grundgerüst, Tests, Dokumentationsvorlagen | ausstehend |
| 2026-11-15 | M1 Daten | AED-Daten selbst über overpass-turbo abgerufen und als GeoJSON exportiert (Stand 15.11.2026), weil der Overpass-Server aus der Cloud nicht erreichbar war | Claude Code: Abruf- und Aufbereitungscode für AEDs, Zensus-Gitter und VG250-EW; Plausibilitätsprüfungen; Fetch-Report | ausstehend |
| 2026-11-15 | M2 Abdeckung | Modellannahmen aus der SPEC vorgegeben (Radien, Umwegfaktor, Szenarien; noch als Platzhalter) | Claude Code: Abdeckungsmodell, Kennzahlen je Gemeinde, Verbandsgemeinde und Kreis, Tests | ausstehend |
| 2026-11-15 | M3 Optimierer | Vorgabe Greedy-Verfahren und zwei Kandidatenvarianten | Claude Code: Greedy-Optimierer (Variante A und B), Test gegen Brute-Force | ausstehend |
| 2026-11-15 | M4 Web-App | Anforderungen an die Karte (mobil, barrierearm, Hinweis „kein Notfall-Tool“) | Claude Code: statische Web-App (Vite, TypeScript, Leaflet) | ausstehend |
| 2026-11-15 | M5 Validierung und Grafiken | Plan für die Erhebung vor Ort | Claude Code: Validierungscode (Recall, Precision, Wilson-Intervalle, Chapman-Schätzer), Grafiken | ausstehend |
| 2026-11-15 | Integration und Dokumentation | – | Claude Code: Zusammenführung, `docs/methodik.md`, `docs/entscheidungen.md`, `README.md` | ausstehend |
| 2026-12-19 | Weitere Datenquellen | Recherche: OpenAEDMap (OSM-Daten, frei nutzbar), Definetz (kostenpflichtige Schnittstelle), DEFI-Map (Kooperation anfragen), kommunale Register; parkrun-Standorte mit AED | ChatGPT bei der Recherche | ausstehend |
| 2026-12-20 | Hosting | Web-App auf Netlify veröffentlicht | – | – |
| 2026-12-20 | Test und Feedback | ToDo-Liste: mehr Datenpunkte, Langfassung, nächster Defi, Navigation; Farben (Grün statt Gelb für „gut“); Frage nach Gebiet mit AEDs ohne Farbe | – | – |
| 2026-12-23 | Feedback umgesetzt | Anforderungen aus dem Feedback | Claude Code: neue Farbskala, Anzeige auf Landkreis + 2 km begrenzt, Import eigener Defi-Standorte (CSV), Funktion „Defis in der Nähe“, dieses Protokoll neu gegliedert | ausstehend |
| 2026-12-19 bis 23 | Weitere AED-Quelle | Jonathan: AED-Liste der VG Traben-Trarbach (16 Standorte) recherchiert und als GeoJSON aufbereitet; App um eigene Ebene „Weitere Quellen“ erweitert; Entscheidung, sie noch nicht in die Abdeckung einzurechnen | [Werkzeug bitte ergänzen, z. B. Freebuff/ChatGPT]: Datenpaket „AED Deutschland – erweiterte Online-Recherche“, Skript `build_external_aeds.mjs`, App-Änderungen. Claude Code: Prüfung der Punkte, Zusammenführung mit dem aktuellen Stand | ausstehend |
| 2026-12-23 | Langfassung, erster Entwurf | [Team überarbeitet und ergänzt] | Claude Code: Entwurf `docs/langfassung.md` aus Methodik, Ergebnissen und Chatverlauf | ausstehend |
| 2026-12-24 | Bundesweiter Ausbau | Auftrag: alle verfügbaren Datenquellen einbinden, bundesweit darstellen, Standort-Funktion; Sub-Agents für Datensätze und Design | Claude Code (ein Haupt-Agent, mehrere Sub-Agents): Recherche offener AED-Datensätze, Quellenmodul mit Snapshots, bundesweite Berechnung, Deutschlandkarte, Design-Überarbeitung der Kreis-App | ausstehend |
| 2026-12-24 | Datenquellen und Hauptauswertung | Frage, ob ostdeutsche Kreise wirklich kaum Defis haben; Entscheidung, dass amtliche Listen mitzählen; Wunsch nach Liste der Geräte ohne Standort und nach Risikogewichtung; Freigabe der abgefragten Webseiten | Claude Code mit Unteragenten: Suche nach weiteren amtlichen Listen, Web-Recherche mit Quellenangabe je Standort, Geokodierung, Abgleich, Neuberechnung. Mehrere eigene Aussagen hat die KI dabei korrigiert (z. B. zur Liste des Kreises Kleve, die schon in OSM steht) | ausstehend |
| 2026-12-24 | Design, Auswertung, Verbesserungsrunden | Designvorschlag; Auftrag, die App von Agenten in Runden prüfen und verbessern zu lassen und eine Auswertung mit klar benannten Problemen zu schreiben | Claude Code (Haupt-Agent) mit getrennten Unteragenten für Karte, Seiten, Auswertung, Text, Ideen und Gutachten. Alle Vorschläge mit Entscheidung stehen in `docs/verbesserungsrunden.md` | ausstehend |
| 2026-12-24 | Risikogewichte, Langfassung, Plakate | Designvorschlag für Titelblatt und Plakat; Auftrag, die Arbeit inhaltlich zu verbessern [Langfassung überarbeiten, persönliche Teile schreiben] | Claude Code: eigene erste Gewichte (Herzinfarkt-Sterbefälle) als zu alterslastig erkannt und durch den Jahresbericht des Deutschen Reanimationsregisters ersetzt; Literatursuche; neuer Entwurf der Langfassung nach der Gliederung von Jugend forscht, als PDF und Word-Datei; drei Plakate (Inhalt und Aufbau); Aufgabenliste und Formular für die Zählung in Wittlich; Wettbewerbsregeln, Notfallreform, Leitlinien 2025, Entwurf des Gesundheitsministeriums und Schweizer Studie im Original gelesen und Angaben abgeglichen | ausstehend |
