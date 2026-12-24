---
title: "Defi-Lücke – Wo fehlen öffentliche Defibrillatoren? Eine datengestützte Analyse und Standortoptimierung für den Landkreis Bernkastel-Wittlich"
subtitle: "Jugend forscht 2027 – schriftliche Arbeit (Langfassung), Entwurf 1"
lang: de
---

> **Entwurf 1 vom 23.12.2026.** Erstellt mit KI-Unterstützung (Claude Code) aus der Projekt-
> dokumentation, den berechneten Ergebnissen und dem Team-Chat. Stellen in eckigen Klammern
> `[…]` muss das Team ausfüllen oder prüfen. Alle Zahlen stammen aus der Pipeline
> (Datenstand OSM 15.11.2026) und gelten mit **vorläufigen Modellparametern**.
> Vor der Abgabe: Umfang (höchstens 15 Seiten ohne Deckblatt, Inhalts- und Quellenverzeichnis)
> und Formvorgaben im aktuellen Leitfaden von Jugend forscht prüfen.

**Deckblatt** (Formular von Jugend forscht verwenden)

- Projekttitel: [endgültiger Titel, wie angemeldet]
- Teilnehmende: [Name 1], [Name 2], [Name 3]
- Fachgebiet: [Mathematik/Informatik **oder** Geo- und Raumwissenschaften – Team-Entscheidung]
- Wettbewerbssparte: [Jugend forscht / Schüler experimentieren]
- Schule, Bundesland: [Schule], Rheinland-Pfalz
- Projektbetreuung: [Name]

<div class="pb"></div>

## Kurzfassung

Bei einem Herzstillstand zählt jede Minute. Ein öffentlich zugänglicher automatisierter
externer Defibrillator (AED) kann Leben retten, aber nur, wenn er schnell erreichbar ist. Wir
haben untersucht, welcher Anteil der Bevölkerung im Landkreis Bernkastel-Wittlich zu Fuß in
kurzer Entfernung einen öffentlich eingetragenen AED erreicht, und wo zusätzliche Geräte den
größten Nutzen brächten. Dazu haben wir AED-Standorte aus OpenStreetMap mit dem
100-Meter-Bevölkerungsgitter des Zensus 2022 und den amtlichen Gemeindegrenzen verknüpft.
Für jede bewohnte Gitterzelle berechnet unser Programm die Entfernung zum nächsten AED und
daraus Abdeckungsquoten für Gemeinden, Verbandsgemeinden und den Kreis, getrennt für Tag und
Nacht. Ein Greedy-Verfahren für das *Maximal Covering Location Problem* schlägt neue Standorte
vor. Die Ergebnisse zeigt eine Web-App auf einer interaktiven Karte.

Mit den vorläufigen Annahmen (300 m Fußweg, Umwegfaktor 1,3) erreichen nur **9,9 %** der
112.552 Einwohner einen der 53 öffentlich eingetragenen AEDs, nachts sicher nur **5,1 %**.
In 68 von 107 Gemeinden ist niemand abgedeckt. 20 optimal platzierte zusätzliche Geräte würden
die Abdeckung auf rund **24 %** steigern. Weil OpenStreetMap unvollständig ist, sind diese Werte
eine untere Schranke; wie groß die Datenlücke ist, prüfen wir mit einer eigenen Erhebung vor Ort.

<div class="pb"></div>

## Inhaltsverzeichnis

1. Einleitung
2. Vorgehensweise, Materialien und Methoden
3. Ergebnisse
4. Ergebnisdiskussion
5. Fazit und Ausblick
6. Quellen- und Literaturverzeichnis
7. Unterstützungsleistungen und Einsatz von KI

<div class="pb"></div>

## 1. Einleitung

### 1.1 Motivation

[**Persönlicher Anlass – nur eintragen, wenn es ihn wirklich gibt.** Zum Beispiel ein
Erste-Hilfe-Kurs, ein Erlebnis im Verein oder beim Sport, eine Frage, die euch beim Anblick
eines Defi-Kastens gekommen ist. Eine erfundene Geschichte gehört nicht in die Arbeit: Die Jury
fragt am Stand nach, und Jugend forscht bewertet die Eigenständigkeit und Ehrlichkeit der
Arbeit.]

Wer einen plötzlichen Herzstillstand außerhalb eines Krankenhauses erleidet, hat ohne
sofortige Hilfe kaum eine Chance. Mit jeder Minute ohne Herzdruckmassage und Defibrillation
sinkt die Überlebenswahrscheinlichkeit deutlich [Quelle: ERC-Leitlinien 2021, Zahl pro Minute
prüfen und zitieren]. Der Rettungsdienst braucht, gerade im ländlichen Raum, oft länger als
diese entscheidenden ersten Minuten [Quelle: Hilfsfrist Rheinland-Pfalz bzw. Deutsches
Reanimationsregister]. Deshalb empfehlen die Leitlinien Programme, bei denen Laien einen
öffentlich zugänglichen AED holen und einsetzen (*Public Access Defibrillation*) [Quelle].

Ein Defibrillator nützt aber nur, wenn er nah genug ist, wenn man weiß, wo er hängt, und wenn
er in dem Moment zugänglich ist. Ein Gerät in einer Bank, die nachts schließt, hilft um
2 Uhr nachts nicht. Uns hat interessiert, wie gut ein ländlich geprägter Landkreis wie
Bernkastel-Wittlich mit seinen vielen kleinen Ortsgemeinden versorgt ist.

### 1.2 Fragestellung

1. Welcher Anteil der Einwohner im Landkreis Bernkastel-Wittlich erreicht innerhalb einer
   kurzen Fußstrecke einen öffentlich eingetragenen AED, tagsüber und nachts?
2. Wie unterscheidet sich die Versorgung zwischen Gemeinden und Verbandsgemeinden?
3. An welchen Standorten brächte ein zusätzlicher AED den größten Zugewinn an abgedeckten
   Einwohnern, und wie viel ließe sich mit wenigen Geräten erreichen?
4. Wie vollständig sind die frei verfügbaren AED-Daten, und wie stark beeinflusst das die
   Ergebnisse?

**Hypothesen** [Vorschlag, vom Team zu prüfen und vor der Auswertung festzuhalten]:

- H1: Weniger als ein Viertel der Einwohner erreicht tagsüber innerhalb von 300 m einen
  eingetragenen AED.
- H2: Nachts ist die Abdeckung deutlich geringer als tagsüber, weil viele Geräte in Gebäuden
  hängen.
- H3: Wenige zusätzliche, optimal platzierte Geräte erhöhen die Abdeckung stärker als die
  gleiche Zahl zufällig platzierter Geräte.
- H4: OpenStreetMap enthält nicht alle öffentlich zugänglichen AEDs.

### 1.3 Abgrenzung

Unser Werkzeug richtet sich an Gemeinden, Vereine, Sponsoren und den Rettungsdienst, die
entscheiden, wo ein neues Gerät hängen soll. Es ist **kein Notfall-Werkzeug**. Für den
Notfall gibt es die 112 und Ersthelfer-Apps. Die Funktion „Defis in der Nähe“ in unserer Web-App
ist ausdrücklich nur eine Information (siehe Abschnitt 2.7).

---

## 2. Vorgehensweise, Materialien und Methoden

### 2.1 Überblick

Wir haben eine Datenpipeline in Python geschrieben, die mit einem einzigen Befehl
(`python -m pipeline.cli run --region bernkastel-wittlich`) alle Schritte ausführt: Daten laden
und prüfen, Abdeckung berechnen, neue Standorte optimieren, Grafiken erzeugen und die Daten für
die Web-App exportieren. Jede Entscheidung, die wir dabei getroffen haben, steht mit Begründung
in einem Entscheidungsprotokoll. Der Code ist mit 99 automatischen Tests abgesichert.

### 2.2 Datenquellen

| Daten | Quelle | Stand | Lizenz |
|---|---|---|---|
| AED-Standorte | OpenStreetMap (OSM), Objekte mit `emergency=defibrillator`, abgerufen über overpass-turbo | 15.11.2026 | ODbL |
| Bevölkerung | Zensus 2022, Einwohnerzahl im 100-m-Gitter (Statistische Ämter des Bundes und der Länder) | Stichtag 15.05.2022 | dl-de/by-2-0 |
| Grenzen | Verwaltungsgebiete 1:250.000 mit Einwohnerzahlen (VG250-EW), Bundesamt für Kartographie und Geodäsie | 31.12.2025 | dl-de/by-2-0 |
| Kandidatenorte | öffentlich zugängliche Orte aus OSM (Rathaus, Feuerwehr, Apotheke, Schule, Supermarkt, Bushaltestelle u. a.) | 28.07.2026 | ODbL |

In OpenStreetMap tragen Freiwillige Defibrillatoren als Punkte ein, oft mit Zusatzangaben wie
Öffnungszeiten (`opening_hours`), genauer Lage (`defibrillator:location`), innen oder außen
(`indoor`) und Zugang (`access`). Dieselben Daten zeigt die Karte OpenAEDMap.

Wir haben auch andere Quellen geprüft: Definetz e. V. bietet eine Schnittstelle nur gegen
Gebühr an, die DEFI-Map der „Region der Lebensretter“ nur über eine Kooperation, und
kommunale AED-Register sind regional sehr unterschiedlich. Eine einzige vollständige
Schnittstelle gibt es nicht. Deshalb kann unser Programm zusätzlich eigene Listen einlesen
(Abschnitt 2.6).

### 2.3 Aufbereitung und Plausibilitätsprüfung

Alle Berechnungen laufen im flächentreuen Koordinatensystem ETRS89-LAEA (EPSG:3035), in dem
auch das Zensus-Gitter vorliegt. So lassen sich Entfernungen direkt in Metern berechnen.

Das Programm prüft die Daten automatisch:

- **Einwohnersumme:** Die Summe des Zensus-Gitters im Kreis (112.552) weicht nur um −0,18 % von
  der amtlichen Einwohnerzahl (112.751) ab. Die Stichtage sind verschieden.
- **Kreisschlüssel:** Der amtliche Schlüssel 07231 gehört zu Bernkastel-Wittlich.
- **Duplikate:** 3 AEDs lagen höchstens 5 m neben einem anderen und wurden als doppelt
  eingetragen entfernt.
- **Lage:** Alle 189 AED-Koordinaten lagen im Abfragegebiet.

Damit Einwohner am Kreisrand nicht benachteiligt werden, zählen auch AEDs bis 2 km jenseits der
Kreisgrenze für die Entfernungen mit.

### 2.4 Abdeckungsmodell

Jede bewohnte 100-m-Gitterzelle wird durch ihren Mittelpunkt dargestellt und mit ihrer
Einwohnerzahl gewichtet (6.474 bewohnte Zellen). Für jede Zelle sucht das Programm mit einem
k-d-Baum den nächsten zulässigen AED. Weil man nicht in Luftlinie läuft, wird die Luftlinie mit
einem **Umwegfaktor** von 1,3 multipliziert. Eine Zelle gilt als *abgedeckt*, wenn diese
geschätzte Wegstrecke höchstens so lang ist wie der Radius *R*:

$$ d_\text{Luftlinie} \cdot 1{,}3 \le R $$

Wir rechnen mit *R* = 100, 200, 300 und 500 m. [Hier begründen, welcher Radius aus der
Fachliteratur folgt, z. B. aus der Zeit, die für Hin- und Rückweg zum AED bleibt. Beispiel für
die Rechnung: Bei 1,4 m/s Gehgeschwindigkeit und höchstens 5 Minuten für Hin- und Rückweg
bleiben 1,4 · 300 / 2 = 210 m. Die Werte sind bisher Platzhalter.]

Die **Abdeckungsquote** eines Gebiets ist der Anteil seiner Einwohner in abgedeckten Zellen.

### 2.5 Szenarien für Tag und Nacht

Fast die Hälfte der AEDs hat in OSM keine Öffnungszeiten. Statt zu raten, rechnen wir drei
Szenarien, die die Wirklichkeit eingrenzen:

| Szenario | Gezählte AEDs | Bedeutung |
|---|---|---|
| tagsüber (`all`) | alle außer `access=private` und `access=no` | obere Schranke tagsüber |
| nachts, streng | nur `opening_hours=24/7` | untere Schranke nachts |
| nachts, optimistisch | zusätzlich AEDs ohne Zeitangabe, die außen hängen (`indoor=no`) | obere Schranke nachts |

### 2.6 Zusätzliche Datenquellen

Eigene Funde und Listen (etwa von Gemeinden oder Betreibern) kann das Team als Tabelle
(CSV mit Breitengrad, Längengrad, Quelle und optional Öffnungszeiten) ablegen. Das Programm
übernimmt nur Zeilen mit gültigen Koordinaten. Liegt ein Standort höchstens 50 m neben einem
OSM-AED, gilt er als dasselbe Gerät und wird nicht doppelt gezählt. Jeder AED behält seine
Quelle.

Als erste zusätzliche Quelle haben wir die öffentliche AED-Liste der Verbandsgemeinde
Traben-Trarbach aufbereitet (16 Standorte, Stand 19.12.2026). 4 davon standen schon in OSM,
**12 waren neu**. Weil die Liste keine Öffnungszeiten enthält, nicht unabhängig geprüft ist und
ihre Lizenz noch geklärt werden muss, zeigen wir diese Geräte in der Karte an, rechnen sie aber
für die Hauptergebnisse noch nicht mit (siehe Abschnitt 3.6).

### 2.7 Standortoptimierung

Die Frage „Wo bringen *k* neue Geräte am meisten?“ ist das *Maximal Covering Location Problem*
(MCLP): Wähle aus einer Menge möglicher Standorte *k* aus, sodass die Zahl der zusätzlich
abgedeckten Einwohner maximal wird. Das Problem ist NP-schwer. Wir lösen es mit einem
**Greedy-Verfahren**: In jedem Schritt wird der Standort gewählt, der die meisten noch nicht
abgedeckten Einwohner erreicht. Für diese Art Problem garantiert Greedy mindestens
(1 − 1/e) ≈ 63 % des optimalen Werts [Quelle: Nemhauser, Wolsey, Fisher 1978]. Wir haben die
Implementierung an kleinen Beispielen gegen eine vollständige Suche (Brute-Force) getestet.

Wir vergleichen zwei Kandidatenmengen:

- **Variante A (theoretisch):** die Mittelpunkte aller bewohnten Zellen.
- **Variante B (praxisnah):** öffentlich zugängliche Orte aus OSM wie Rathaus, Feuerwehr,
  Apotheke, Schule oder Bushaltestelle, an denen man ein Gerät tatsächlich aufhängen könnte.

### 2.8 Web-App

Die Ergebnisse zeigt eine Web-App (TypeScript, Leaflet), die auch auf dem Handy funktioniert
[Adresse: https://defi-luecke.netlify.app/]. Sie zeigt die Gemeinden eingefärbt nach
Abdeckung, alle AEDs mit ihrem Zugangsstatus (Kreis = rund um die Uhr, Raute = eingeschränkt,
Quadrat mit „?“ = unbekannt), die nicht abgedeckten bewohnten Zellen und die empfohlenen neuen
Standorte. Zu jeder Gemeinde gibt es einen Steckbrief. Eine Seite erklärt, wie man fehlende
Defis in OSM einträgt.

Nach dem Testen haben wir die Farbskala geändert: Zuerst war die beste Abdeckung gelb, was wir
eher als „mittelmäßig“ gelesen haben. Jetzt reicht die Skala von Rot (geringe Abdeckung) über
Gelb nach Grün (hohe Abdeckung). Weil Rot und Grün bei Farbfehlsichtigkeit schwer zu
unterscheiden sind, unterscheiden sich die Klassen auch in der Helligkeit und tragen
Zahlenbereiche.

Neu ist die Liste **„Defis in der Nähe“**: Nach Freigabe des Standorts oder Tippen auf die Karte
nennt sie die drei nächsten öffentlichen AEDs mit Luftlinie, geschätztem Fußweg und
Zugangsstatus und verlinkt die Fußweg-Route in OpenStreetMap. Darüber steht immer:
„Zuerst 112 anrufen, Herzdruckmassage beginnen, eine zweite Person zum Defi schicken.“ Wir
haben bewusst keine eigene Notfall-Navigation gebaut, weil unsere Daten unvollständig sind
und fast die Hälfte der Geräte unbekannte Zugangszeiten hat.

### 2.9 Validierung durch eine Erhebung vor Ort

Um zu schätzen, wie viele AEDs in OSM fehlen, [haben wir / werden wir] in ausgewählten
Teilgebieten [Namen der Gebiete] alle öffentlich zugänglichen AEDs vor Ort erfasst. Erst wurde
der OSM-Stand eingefroren, dann erhoben. Das Programm ordnet die gefundenen Geräte den
OSM-Einträgen zu (Toleranz 50 m, optimale 1:1-Zuordnung) und berechnet:

- **Recall:** Anteil der real vorhandenen AEDs, die in OSM stehen,
- **Precision:** Anteil der OSM-AEDs, die es vor Ort wirklich gibt,

jeweils mit 95-%-Konfidenzintervall nach Wilson. Liegt eine zweite unabhängige Liste vor,
schätzt der Chapman-Schätzer (Capture-Recapture) die wahre Zahl der Geräte.

---

## 3. Ergebnisse

*Alle Werte: OSM-Stand 15.11.2026, Umwegfaktor 1,3, vorläufige Radien.*

### 3.1 AED-Bestand

Im Landkreis sind **53 öffentlich zugängliche AEDs** in OSM eingetragen, also etwa einer pro
2.100 Einwohner. Davon sind 21 rund um die Uhr zugänglich, 7 eingeschränkt, und bei **25
(47,2 %) ist der Zugang unbekannt**.

### 3.2 Abdeckung im Kreis

| Radius | tagsüber | nachts, streng | nachts, optimistisch |
|---|---|---|---|
| 100 m | 1,5 % | 0,7 % | 1,3 % |
| 200 m | 5,2 % | 2,6 % | 4,4 % |
| 300 m | **9,9 %** | **5,1 %** | **8,3 %** |
| 500 m | 19,1 % | 9,6 % | 15,4 % |

Bei 300 m sind tagsüber 11.124 von 112.552 Einwohnern abgedeckt. Die Hälfte der Einwohner hat
mehr als rund 2 km Luftlinie bis zum nächsten eingetragenen AED (bevölkerungsgewichteter
Median 1.977 m).

![Abdeckung je Gemeinde bei 300 m, tagsüber (Rot = gering, Grün = hoch). Kartengrundlage im Original: OpenStreetMap.](abbildungen/karte_abdeckung_300m.png)

![Abdeckungsquote tagsüber und nachts je Radius.](abbildungen/c_szenarien_tag_nacht.png)

### 3.3 Unterschiede zwischen Gemeinden

Bei 300 m ist in **68 der 107 Gemeinden niemand abgedeckt**; dort wohnen 41.257 Menschen.
Hohe Quoten erreichen kleine Orte mit einem zentral hängenden Gerät, etwa Lückenburg (86 %,
95 Einwohner) oder Minheim (72 %, 436 Einwohner).

| Verbandsgemeinde | Einwohner | AEDs (öffentlich) | Abdeckung 300 m tagsüber | nachts, streng |
|---|---|---|---|---|
| Bernkastel-Kues | 27.498 | 22 | 19,8 % | 10,7 % |
| Thalfang am Erbeskopf | 7.525 | 8 | 14,6 % | 2,4 % |
| Wittlich-Land | 31.096 | 15 | 8,8 % | 4,7 % |
| Traben-Trarbach | 17.137 | 5 | 7,8 % | 5,1 % |
| Morbach | 10.542 | 2 | 4,5 % | 2,9 % |
| Stadt Wittlich | 18.754 | 1 | 0,05 % | 0,0 % |

Auffällig ist die **Stadt Wittlich**: Für die größte Stadt des Kreises mit 18.754 Einwohnern
ist in OSM nur ein einziger öffentlicher AED eingetragen, mit eingeschränkten Zeiten. Das ist
sehr wahrscheinlich eine Lücke in den Daten und nicht in der Wirklichkeit [vor Ort prüfen].

![Verteilung der Abdeckungsquoten der Gemeinden.](abbildungen/a_verteilung_abdeckung_gemeinden.png)

### 3.4 Empfohlene neue Standorte

| Neue AEDs | Variante A (Zellmittelpunkte) | Variante B (öffentliche Orte) |
|---|---|---|
| 0 | 9,9 % | 9,9 % |
| 1 | 11,2 % | 11,0 % |
| 5 | 15,3 % | 13,6 % |
| 10 | 18,6 % | 16,3 % |
| 20 | **24,3 %** | **21,1 %** |

(Radius 300 m, tagsüber.) Die ersten Vorschläge liegen fast alle in Wittlich: Ein einziges
neues Gerät dort erreicht rund 1.500 zusätzliche Einwohner. Der Zugewinn pro Gerät nimmt mit
jedem weiteren Standort ab (von 1.524 auf 590 Einwohner beim 20. Gerät in Variante A).

![Abdeckung in Abhängigkeit von der Zahl neuer AEDs.](abbildungen/e_optimierer_abdeckungskurve.png)

### 3.5 Empfindlichkeit gegenüber den Annahmen

![Abdeckung bei verschiedenen Umwegfaktoren (1,0 bis 1,6) und Radien.](abbildungen/d_sensitivitaet_radius_umwegfaktor.png)

Der Umwegfaktor beeinflusst die Ergebnisse stark: Bei 300 m und tagsüber liegt die Abdeckung
mit Umwegfaktor 1,0 (reine Luftlinie) bei 14,1 %, mit 1,3 bei 9,9 % und mit 1,6 bei 7,2 %. Die
Aussage „nur ein kleiner Teil der Bevölkerung ist abgedeckt“ gilt aber in allen Fällen. Genauso
wichtig ist der Radius: Von 300 m auf 500 m verdoppelt sich die Quote fast (9,9 % → 19,1 %).
Deshalb müssen wir den Radius gut begründen.

### 3.6 Datenqualität (Erhebung vor Ort)

Ein erster Hinweis auf die Datenlücke kommt aus der Liste der Verbandsgemeinde
Traben-Trarbach: Von den 16 dort genannten Geräten standen nur 4 in OpenStreetMap. Würde man
die 12 fehlenden mitzählen, stiege die Abdeckung (300 m, tagsüber) in der Verbandsgemeinde von
**7,8 % auf 23,6 %** und im ganzen Kreis von 9,9 % auf 12,3 %. Für diese Verbandsgemeinde
entspricht das einem Recall von OSM von nur 4 von 16 (25 %), wenn die Liste vollständig und
richtig ist.

[Ergebnisse der eigenen Erhebung eintragen: Teilgebiete, Zahl der gefundenen AEDs, Recall und
Precision mit Konfidenzintervall, ggf. Chapman-Schätzung.]

---

## 4. Ergebnisdiskussion

**Die Versorgung ist nach den Daten sehr lückenhaft.** Selbst tagsüber erreicht nur etwa jeder
zehnte Einwohner innerhalb von 300 m Fußweg einen eingetragenen AED. Nachts ist es, wenn man
nur sicher zugängliche Geräte zählt, etwa jeder zwanzigste. Der Abstand zwischen Tag und Nacht
zeigt, dass nicht nur die Zahl, sondern auch die Zugänglichkeit der Geräte zählt: Ein AED in
einem Gebäude, das nachts schließt, hilft nachts niemandem.

**Die Datenlage ist selbst ein Ergebnis.** Bei fast der Hälfte der Geräte ist nicht bekannt,
wann man an sie herankommt. Und die Stadt Wittlich mit nur einem eingetragenen Gerät zeigt,
dass OSM in manchen Orten sehr unvollständig ist. Unsere Werte sind deshalb eine **untere
Schranke** für die echte Abdeckung. Wie groß die Lücke ist, soll die Erhebung vor Ort zeigen.
Dabei ist die Reihenfolge wichtig: Erst haben wir den Datenstand eingefroren, dann erhoben,
und erst nach der Auswertung tragen wir neu gefundene Geräte in OSM nach. Sonst würden wir das
Ergebnis unserer eigenen Messung verfälschen.

**Wenige gut platzierte Geräte bringen viel.** Das erste empfohlene Gerät bringt mehr als
zweieinhalbmal so viele neue Einwohner in Reichweite wie das zwanzigste. Für Gemeinden heißt
das: Zuerst lohnen sich Standorte in dicht bewohnten Ortskernen ohne Gerät.

**Variante A und B.** Bei 300 m liegt die theoretische Variante A über der praxisnahen
Variante B, weil sie an jedem bewohnten Ort ein Gerät setzen darf. Der Abstand (24,3 % gegen
21,1 % bei 20 Geräten) zeigt, wie viel man verliert, wenn man nur bestehende öffentliche Orte
nutzt. Bei 100 m ist es umgekehrt: Dort liegt B vorn. Das liegt an unserem Modell: Bei
100 m Weg bleiben nur 77 m Luftlinie, weniger als der Abstand zweier Zellmittelpunkte. Ein
Gerät auf einem Zellmittelpunkt deckt dann nur seine eigene Zelle ab, ein Gerät an einem Ort
zwischen mehreren Zellen dagegen mehrere. Das zeigt eine Grenze der 100-m-Rasterung.

**Grenzen des Modells.** Luftlinie mal Umwegfaktor ist eine Näherung; Steigungen, Flüsse
(die Mosel) und Straßen ohne Gehweg fehlen. Wir betrachten nur die Wohnbevölkerung, nicht
Arbeitsplätze, Weinfeste oder Tourismus. Ob ein Gerät funktioniert, steht in keinem
Datensatz. Die Bevölkerungszahlen stammen von 2022, und kleine Zellwerte sind aus
Datenschutzgründen leicht verändert. Die Radien sind noch nicht aus der Fachliteratur
abgeleitet [nachholen].

### 4.1 Probleme auf dem Weg und wie wir sie gelöst haben

- **Datenabruf:** Der öffentliche Overpass-Server, über den man OSM-Daten abfragt, war mehrfach
  überlastet („Gateway Timeout … at capacity“) und aus unserer Programmierumgebung nicht
  erreichbar. Wir haben die Abfrage deshalb von Hand über overpass-turbo ausgeführt, als
  GeoJSON gespeichert und das Programm so erweitert, dass es diese Datei lesen kann. Der
  Dateiname enthält das Abrufdatum, damit jede Auswertung reproduzierbar bleibt.
- **Umgezogene Datenquelle:** Die Zensus-Website ist während des Projekts auf eine neue Adresse
  umgezogen (von zensus2022.de zu destatis.de); die Download-Adresse mussten wir anpassen.
- **Spaltennamen und Sonderzeichen:** In der Beschreibung des Zensus-Gitters heißt die
  Wertspalte „Bevoelkerungszahl“, in der Datei aber „Einwohner“. Zellen mit „–“ bedeuten 0. Das
  Programm prüft deshalb die Spaltennamen, statt sie zu raten.
- **Zeichenkodierung:** [Problem vom 25.11.2026: Eine Datei wurde im Editor als UTF-16 geöffnet
  und zeigte nur Zeichensalat. Welche Datei war es, und wie habt ihr es gelöst?]
- **Doppelte Einträge:** Drei AEDs waren doppelt eingetragen und wurden automatisch entfernt.
- **Fehlende Öffnungszeiten:** Statt die Lücke zu füllen, haben wir drei Szenarien als
  Schranken gerechnet (Abschnitt 2.5).
- **Missverständliche Karte:** Beim Testen haben wir ein Gebiet mit vielen AEDs, aber ohne
  Farbe gefunden. Es lag außerhalb des Landkreises (u. a. Trier). Das Programm hatte alle AEDs
  in einem Rechteck um den Kreis angezeigt. Jetzt zeigt die Karte nur noch AEDs im Kreis und bis
  2 km dahinter, und die Legende sagt, dass nur der Landkreis ausgewertet wird. Die Ergebnisse
  ändern sich dadurch nicht.
- **Keine vollständige Datenquelle:** Siehe Abschnitt 2.2 und 2.6.

---

## 5. Fazit und Ausblick

Mit frei verfügbaren Daten lässt sich die AED-Versorgung eines ganzen Landkreises auf 100 m
genau berechnen und verständlich auf einer Karte zeigen. Für Bernkastel-Wittlich zeigen die
eingetragenen Daten eine große Lücke, besonders nachts und in der Stadt Wittlich. Gleichzeitig
zeigt die Arbeit, wie unvollständig die Datengrundlage ist. Das Werkzeug hilft damit doppelt:
Es zeigt, wo neue Geräte am meisten bringen, und es zeigt, wo zuerst Daten gesammelt werden
sollten.

Nächste Schritte:

1. Erhebung vor Ort abschließen und Datenqualität auswerten.
2. Eigene Standortliste und weitere Quellen einlesen (z. B. Gemeinden, Betreiber, ggf. Definetz
   oder DEFI-Map über eine Kooperation; parkrun-Standorte, falls im Kreis vorhanden).
3. Radien mit der Fachliteratur begründen.
4. Echte Fußwege über ein Wegenetz statt Luftlinie mal Umwegfaktor berechnen.
5. Eine zweite Region (Region B) vergleichen.
6. Ergebnisse mit dem Kreis, den Gemeinden und dem Rettungsdienst besprechen und fehlende
   Geräte in OSM nachtragen.

### 5.1 Was wir gelernt haben

[Von euch selbst zu schreiben, ehrlich und konkret. Mögliche Fragen: Was wusstet ihr vorher
nicht über Koordinatensysteme, Zensusdaten oder Optimierung? Wo habt ihr der KI widersprochen
oder einen Fehler gefunden? Wie habt ihr euch im Team aufgeteilt, obwohl ihr euch oft nur per
Videoanruf getroffen habt? Was würdet ihr beim nächsten Projekt anders machen?]

<div class="pb"></div>

## 6. Quellen- und Literaturverzeichnis

Daten:

- OpenStreetMap-Mitwirkende: Kartendaten, abgerufen über overpass-turbo.eu am 15.11.2026.
  Lizenz ODbL. https://www.openstreetmap.org/copyright
- Statistische Ämter des Bundes und der Länder: Zensus 2022, Bevölkerung im 100-m-Gitter.
  dl-de/by-2-0. https://www.zensus2022.de
- Bundesamt für Kartographie und Geodäsie: VG250-EW, Stand 31.12.2025. dl-de/by-2-0.
- OpenAEDMap. https://openaedmap.org

Literatur [ergänzen und prüfen]:

- European Resuscitation Council: Leitlinien Reanimation 2021 (deutsche Fassung, German
  Resuscitation Council).
- Church, R.; ReVelle, C. (1974): The maximal covering location problem. *Papers of the
  Regional Science Association* 32, S. 101–118.
- Nemhauser, G. L.; Wolsey, L. A.; Fisher, M. L. (1978): An analysis of approximations for
  maximizing submodular set functions. *Mathematical Programming* 14, S. 265–294.
- Wilson, E. B. (1927): Probable inference, the law of succession, and statistical inference.
  *Journal of the American Statistical Association* 22, S. 209–212.
- Chapman, D. G. (1951): Some properties of the hypergeometric distribution with applications
  to zoological sample censuses. *University of California Publications in Statistics* 1.
- [Deutsches Reanimationsregister, Jahresbericht]
- [Studien zur AED-Abdeckung bzw. Standortoptimierung, z. B. zu Public Access Defibrillation]

Software: Python (pandas, GeoPandas, Shapely, SciPy, Matplotlib), TypeScript, Vite, Leaflet.

---

## 7. Unterstützungsleistungen und Einsatz von KI

[Betreuung, Schule, ggf. Kontakte (parkrun, Gemeinden) nennen.]

Wir haben KI-Werkzeuge eingesetzt und legen das offen. Den Programmcode der Pipeline und der
Web-App hat überwiegend das KI-Werkzeug Claude Code (Anthropic) nach unseren Vorgaben
geschrieben. Wir haben die Fragestellung, die Region und die Anforderungen festgelegt, die
AED-Daten selbst abgerufen, weitere Datenquellen recherchiert (dabei half ChatGPT), die
Ergebnisse geprüft, Fehler gefunden, die Darstellung verbessert und über neue Funktionen
entschieden. Den ersten Entwurf dieser Langfassung hat Claude Code aus unserer Dokumentation
erstellt; wir haben ihn überarbeitet [ergänzen, was ihr geändert habt]. Eine genaue Aufstellung
steht im KI-Protokoll (`docs/ki-protokoll.md`).
