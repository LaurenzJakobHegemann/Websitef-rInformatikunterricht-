---
title: "Defi-Lücke"
subtitle: "Wie gut ist die Bevölkerung mit öffentlich zugänglichen Defibrillatoren versorgt, und wo bringt ein zusätzliches Gerät am meisten?"
wettbewerb: "Jugend forscht 2027"
cover_foot:
  - "Team Defi-Lücke"
  - "[Schule]"
  - "[Namen der Teilnehmenden]"
  - "[Fachgebiet: Mathematik/Informatik oder Geo- und Raumwissenschaften]"
lang: de
---

> **Entwurf 3 vom 24.12.2026, erstellt mit KI-Unterstützung (Claude Code).** Stellen in eckigen
> Klammern muss das Team ausfüllen oder prüfen, den Text selbst überarbeiten und diesen Kasten vor
> der Abgabe löschen. Alle Zahlen beruhen auf dem Datenstand 24.12.2026.

## Projektüberblick

Bei einem Herzstillstand zählt jede Minute. Ein Defibrillator, den auch Laien bedienen können,
hilft aber nur, wenn er nah genug hängt, wenn jemand weiß, wo er hängt, und wenn man in diesem
Moment an ihn herankommt. Ein vollständiges Verzeichnis dieser Geräte gibt es in Deutschland noch
nicht.

Wir haben deshalb berechnet, wie weit es für die Menschen in Deutschland bis zum nächsten
eingetragenen Defi ist. Dafür haben wir Standorte aus OpenStreetMap und 18 amtlichen Listen mit den
Einwohnerzahlen des Zensus verbunden, und zwar für jedes bewohnte Quadrat von 100 mal 100 Metern.
Am Tag erreichen nur 8,2 % der Menschen innerhalb von 300 m Fußweg ein Gerät, in der Nacht sicher
nur 1,5 %. Ein Teil dieser Lücke liegt allerdings in den Daten: Viele Geräte, die in amtlichen
Listen stehen, fehlen in OpenStreetMap.

Unser Programm schlägt für jeden Kreis zehn Standorte vor, an denen ein neues Gerät den meisten
Menschen hilft. Eine Karte im Internet zeigt die Ergebnisse für ganz Deutschland, auch auf dem
Handy: wo Geräte fehlen, wo Einträge fehlen und wo der nächste bekannte Defi hängt. Genauer
untersucht haben wir unseren eigenen Landkreis Bernkastel-Wittlich.

## Inhaltsverzeichnis {.new-page}

{{TOC}}

## Fachliche Kurzfassung {.new-page}

Wir untersuchen die räumliche Erreichbarkeit öffentlich zugänglicher automatisierter externer
Defibrillatoren (AED) in Deutschland. Grundlage sind 21.755 öffentliche AED-Standorte aus
OpenStreetMap, 18 amtlichen Listen und geprüften Webseiten sowie die Einwohnerzahlen des Zensus
2022 in 3.088.037 bewohnten 100-m-Zellen. Für jede Zelle bestimmen wir mit einem k-d-Baum die
Entfernung zum nächsten AED (Luftlinie mal Umwegfaktor 1,3) und daraus den Anteil der Einwohner,
die in 100, 200, 300 oder 500 m ein Gerät erreichen. Drei Szenarien grenzen den unbekannten Zugang
bei Nacht ein. Zusätzlich gewichten wir nach dem Alter mit Daten des Deutschen
Reanimationsregisters. Neue Standorte wählt ein Greedy-Verfahren für das *Maximal Covering Location
Problem*.

**Ergebnisse:** Am Tag erreichen 8,2 % der Einwohner in 300 m einen eingetragenen AED, nachts sicher
1,5 %. Ein Teil der Lücke ist eine Datenlücke: Von 758 Geräten auf amtlichen Listen aus 16 Orten standen
nur 14 % in OSM. Gäbe es in Deutschland in Wirklichkeit 50.000 öffentliche Geräte, also mehr als doppelt so
viele wie eingetragen, läge die Abdeckung trotzdem nur bei etwa 15 %. Zehn gut gewählte neue Geräte je
Kreis könnten die Abdeckung fast verdoppeln; sie erreichen fast dreimal so viele Menschen wie zufällig
verteilte. Das Greedy-Verfahren kommt dabei auf 99,4 % der exakt berechneten besten Lösung. Im
Landkreis Bernkastel-Wittlich sind es heute 13,0 % und mit zehn neuen Geräten bis zu 21,7 %.

## 1. Motivation und Fragestellung

### 1.1 Motivation

[**Persönlicher Anlass, nur eintragen, wenn es ihn wirklich gibt:** ein Erste-Hilfe-Kurs, ein
Erlebnis im Verein, eine Frage beim Anblick eines Defi-Kastens. Die Jury fragt am Stand nach.]

In Deutschland werden jedes Jahr mindestens 59.800 Menschen außerhalb eines Krankenhauses
wiederbelebt. Von den genauer ausgewerteten Fällen verließen 10,9 % das Krankenhaus lebend [@register].
Zwischen Alarm und Eintreffen des ersten Rettungsfahrzeugs vergehen im Mittel 6 Minuten und 40
Sekunden [@register], und jede Minute ohne Defibrillation senkt die Überlebenswahrscheinlichkeit um etwa
10 % [@erc25]. Diese Zeit können nur Menschen in der Nähe überbrücken: mit
Herzdruckmassage und mit einem AED, umgangssprachlich Defi.

Ein AED nützt aber nur, wenn er nah genug hängt, wenn jemand weiß, wo er hängt, und wenn er gerade
zugänglich ist. Ein Gerät in einer Bank, die nachts schließt, hilft um 2 Uhr niemandem. Wie gut
Deutschland in diesem Sinn versorgt ist, weiß bisher niemand genau, denn ein vollständiges
Verzeichnis fehlt. Erst die Notfallreform vom Dezember 2026 schreibt ein bundesweites AED-Kataster
vor. Es soll bis zum 1. Juli 2028 entstehen, vorhandene Geräte müssen bis zum 1. August 2028 gemeldet
werden [@gesetz]. Bis dahin muss man mit verstreuten und lückenhaften Daten arbeiten. Genau das tun wir, und wir messen dabei auch, wie
lückenhaft sie sind.

### 1.2 Fragestellung

1. Welcher Anteil der Einwohner erreicht zu Fuß in kurzer Entfernung einen öffentlich zugänglichen
   AED, am Tag und in der Nacht, in der Stadt und auf dem Land?
2. Wie vollständig sind die frei verfügbaren AED-Daten, und wie stark verändert das die Ergebnisse?
3. Wo bringt ein zusätzliches Gerät am meisten, und wie viel lässt sich mit wenigen Geräten
   erreichen?

Wir beantworten die Fragen für ganz Deutschland und genauer für den Landkreis Bernkastel-Wittlich,
einen ländlichen Kreis mit 107 Gemeinden. [Hypothesen nur aufführen, wenn das Team sie vor der
Auswertung aufgeschrieben hat.]

Unser Werkzeug richtet sich an Gemeinden, Vereine und Sponsoren, die entscheiden, wo ein neues Gerät
hängen soll. Es ist **kein Notfall-Werkzeug**: Im Notfall gilt immer zuerst die 112.

## 2. Hintergrund und theoretische Grundlagen

### 2.1 Herzstillstand und Zeit

Nach dem Jahresbericht des Deutschen Reanimationsregisters geschehen 68,3 % der Reanimationen in
der Wohnung und 16,6 % in der Öffentlichkeit; 53,5 % der Betroffenen werden schon vor dem Eintreffen
des Rettungsdienstes von Ersthelfenden wiederbelebt [@register]. Weil die meisten Fälle zu Hause geschehen,
ist die Wohnbevölkerung eine sinnvolle Grundlage für unsere Rechnung. Die Fälle bei der Arbeit, beim
Sport oder unterwegs erfasst sie nicht.

Aus der mittleren Zeit von 6:40 Minuten leiten wir ab, welche Entfernungen überhaupt sinnvoll sind.
Bei zügigem Gehen (1,4 m/s) schafft man in dieser Zeit 560 m. Wer den AED erst holen und dann
zurücklaufen muss, darf also höchstens etwa 280 m entfernt sein. Bringt jemand das Gerät direkt mit,
zum Beispiel weil eine App ihn alarmiert hat, reichen gut 500 m.

Tabelle 1: Zeit für das Holen eines AED zu Fuß (1,4 m/s), verglichen mit 6:40 min bis zum ersten
Rettungsfahrzeug

| Fußweg bis zum AED | 100 m | 200 m | 300 m | 500 m |
|---|---|---|---|---|
| Hin- und Rückweg | 2:23 min | 4:46 min | 7:09 min | 11:54 min |
| nur ein Weg | 1:11 min | 2:23 min | 3:34 min | 5:57 min |

Wir verwenden deshalb **300 m als Hauptwert** (Holen und Zurückbringen) und geben 100, 200 und 500 m
zum Vergleich an. [Vom Team zu bestätigen.]

### 2.2 Wo stehen AED-Standorte?

Die größte freie Sammlung ist **OpenStreetMap** (OSM): Freiwillige tragen Defibrillatoren als Punkte
ein, oft mit Öffnungszeiten, Lage und Zugang. Daneben veröffentlichen einzelne Städte und Kreise
eigene Listen. Andere Verzeichnisse sind nur gegen Gebühr oder über eine Kooperation nutzbar
(Definetz, DEFI-Map). Wie viele Geräte es wirklich gibt, weiß niemand genau; das
Bundesgesundheitsministerium ging 2024 von mindestens rund 34.000 aus, davon etwa 60 % im nicht
öffentlichen Raum [@bmg]. Der Entwurf der Notfallreform rechnete 2026 nur mit 20.000 meldepflichtigen
Geräten [@bundestag], obwohl allein in OSM schon über 22.000 stehen. Das ist für unsere Arbeit
entscheidend: Wir messen die Versorgung mit **bekannten** Geräten, nicht mit allen vorhandenen.

### 2.3 Neue Standorte als Überdeckungsproblem

Die Frage „Wo bringen *k* neue Geräte am meisten?“ ist als *Maximal Covering Location Problem* (MCLP)
bekannt [@church]: Wähle aus einer Menge möglicher Orte *k* so aus, dass möglichst viele Menschen innerhalb
eines festen Radius liegen. Das Problem ist NP-schwer, eine garantiert beste Lösung wird mit
wachsender Größe also sehr aufwendig. Ein **Greedy-Verfahren** wählt stattdessen in jedem Schritt den
Ort mit dem größten Zugewinn. Weil sich der Nutzen eines Geräts durch bereits gewählte nur
verringern kann (Submodularität), erreicht es immer mindestens 1 − 1/e ≈ 63 % des Optimums [@nemhauser].

### 2.4 Verwandte Arbeiten

- **Toronto:** Chan u. a. wählten AED-Standorte mit dem MCLP anhand früherer Herzstillstände [@chan].
  Sun u. a. berücksichtigten zusätzlich, zu welchen Zeiten die Geräte erreichbar sind [@sun]. Für
  Deutschland sind Orte früherer Herzstillstände nicht frei verfügbar. Wir nutzen stattdessen, wo die
  Menschen wohnen und wie alt sie sind.
- **Schweiz:** Jerjen und Gemperli werteten ein freiwillig gepflegtes Verzeichnis auf Grundlage von
  OSM mit 14.446 Geräten aus. 28,9 % der Bevölkerung wohnen dort höchstens 300 m Luftlinie von einem AED entfernt, der rund um
  die Uhr zugänglich ist; wären alle Geräte immer zugänglich, wären es 51,6 % [@jerjen].
- **Leitlinien:** Der Europäische Rat für Wiederbelebung (ERC) empfahl 2021 zwei AED je
  Quadratkilometer [@erc21]. Grundlage ist eine niederländische Studie, nach der eine höhere Dichte die
  Zeit bis zum ersten Schock nicht weiter verkürzte [@stieglis]. Die Leitlinien 2025 empfehlen, AED gut
  sichtbar, in unverschlossenen Kästen und rund um die Uhr zugänglich aufzuhängen [@erc25].
- **Düsseldorf:** Das offene Projekt „AED-Netz“ untersucht mit einem ähnlichen Zellenansatz, wo ein AED
  vor dem Rettungsdienst beim Patienten sein kann [@aednetz].

[Im Original lesen: Chan, Sun, ERC 2021, Stieglis und AED-Netz; bisher nur Zusammenfassungen.] Eine
Auswertung für ganz Deutschland, die auch misst, wie unvollständig die Daten sind, haben wir nicht
gefunden. Genau dort setzt unsere Arbeit an.

## 3. Vorgehensweise, Materialien und Methoden

### 3.1 Daten

Tabelle 2: Verwendete Daten

| Daten | Quelle und Umfang | Stand | Lizenz |
|----------|-----------------------------|--------|-------|
| AED aus OpenStreetMap | Export von OpenAEDMap, 22.197 Einträge in Deutschland [@osm] | 24.12.2026 | ODbL |
| Amtliche AED-Listen | 18 Listen von Städten, Kreisen und Verbänden mit 4 bis 411 Geräten [@listen] | Dezember 2026 | je Liste verschieden |
| Webfunde | 69 Standorte von Seiten der Städte, des DRK und der Medien; 43 zählen mit | Dezember 2026 | Quelle je Standort |
| Einwohner und Alter | Zensus 2022, 100-m-Gitter, 82.570.995 Einwohner [@zensus] | 15.05.2022 | dl-de/by-2-0 |
| Grenzen | Verwaltungsgebiete VG250-EW [@vg250] | 31.12.2025 | dl-de/by-2-0 |
| Reanimationen | Deutsches Reanimationsregister, Jahresbericht 2025 [@register] | 2025 | zitiert |
| Mögliche neue Orte | Rathäuser, Feuerwehren, Apotheken, Bushaltestellen u. a. aus OSM, nur im Landkreis | 28.07.2026 | ODbL |

### 3.2 Zusammenführen der Standorte

Jede Liste hat ein anderes Format. Unser Programm liest sie ein, rechnet die Koordinaten in ein
gemeinsames System um und vergleicht sie mit OSM: Liegt ein Gerät höchstens 50 m neben einem
OSM-Eintrag, gilt es als dasselbe und zählt nur einmal. So kamen 661 Geräte aus den Listen hinzu.
Geräte, die laut Eintrag nicht öffentlich sind (`access=private` oder `no`), zählen nicht. Funde aus
der Web-Recherche zählen nur, wenn die Quellseite selbst gelesen wurde. Von 31 weiteren Geräten in
neun Kreisen wissen wir nur, dass es sie gibt, aber nicht genau wo. Sie zählen nicht mit; ihre Kreise
sind auf der Karte schraffiert, damit die Lücke sichtbar bleibt.

### 3.3 Abdeckungsmodell

Alle Berechnungen laufen im flächentreuen Koordinatensystem ETRS89-LAEA (EPSG:3035), in dem auch das
Zensus-Gitter vorliegt. Jede bewohnte 100-m-Zelle wird durch ihren Mittelpunkt vertreten. Für jede
Zelle sucht das Programm mit einem **k-d-Baum** den nächsten AED. Das ist eine Datenstruktur, die den
Raum fortlaufend halbiert; so muss nicht jede der 3,1 Millionen Zellen mit jedem der 21.755 Geräte
verglichen werden. Weil man nicht in Luftlinie läuft, multiplizieren wir die Luftlinie mit einem
Umwegfaktor von 1,3. Eine Zelle gilt als abgedeckt, wenn

$$ d_\text{Luftlinie} \cdot 1{,}3 \le R $$

gilt. Die **Abdeckung** eines Gebiets ist der Anteil seiner Einwohner in abgedeckten Zellen. Für die
Kreise zählen auch Geräte jenseits der Kreisgrenze, damit niemand am Rand benachteiligt wird.

### 3.4 Tag und Nacht

Bei vielen Geräten fehlt die Angabe, wann man an sie herankommt. Statt zu raten, rechnen wir mit
Grenzen: **Tag** zählt alle öffentlichen Geräte (obere Grenze), **Nacht, sicher** nur Geräte mit der
Angabe „24/7“ (untere Grenze), **Nacht, möglich** zusätzlich Geräte ohne Zeitangabe, die außen
hängen. Die wahre Abdeckung bei Nacht liegt mit unseren Daten zwischen den beiden Nachtwerten.

### 3.5 Gewichtung nach Herzrisiko

Ältere Menschen erleiden viel häufiger einen Herzstillstand als junge. In einer zweiten Rechnung
zählt deshalb jede Zelle nicht mit ihren Einwohnern, sondern mit den geschätzten Reanimationen pro
Jahr. Das Register nennt 71,6 Reanimationen je 100.000 Einwohner und Jahr, davon 1,4 % unter 18 und
gut 45 % unter 70 Jahre [@register]. Weil es zwischen 18 und 69 Jahren keine feineren Anteile angibt,
verteilen wir diese Fälle wie die Sterbefälle insgesamt [@destatis]. Zusammen mit den fünf Altersklassen des
Zensus ergeben sich Gewichte von 4,4 (18 bis 29 Jahre) bis 228,6 (ab 65 Jahren) Reanimationen je
100.000 Einwohner und Jahr.

### 3.6 Suche nach neuen Standorten

Das Greedy-Verfahren aus Abschnitt 2.3 wählt für jeden der 400 Kreise zehn Standorte (300 m, Tag).
Als mögliche Orte dienen die Mittelpunkte aller bewohnten Zellen (**Variante A**, theoretisch). Für
den Landkreis Bernkastel-Wittlich rechnen wir bis zu 20 Geräte und zusätzlich mit echten,
öffentlich zugänglichen Orten wie Rathaus, Feuerwehr, Apotheke oder Bushaltestelle (**Variante B**,
praxisnah).

### 3.7 Wie gut sind die Daten? Zwei Prüfungen

**Vergleich mit amtlichen Listen.** Für jedes Gerät einer Liste prüfen wir, ob OSM im Umkreis von 50 m
ein Gerät kennt; jedes OSM-Gerät darf nur einmal zugeordnet werden. Der Anteil der gefundenen Geräte
heißt *Recall*. Für einzelne Orte geben wir den Vertrauensbereich nach Wilson [@wilson] an, für alle
Orte zusammen einen Bereich, der durch wiederholtes zufälliges Ziehen ganzer Orte entsteht
(Bootstrap).

**Ausdünnungsversuch.** Wir nehmen Kreise mit besonders vielen Einträgen, löschen dort zufällig einen
Teil der Geräte und berechnen die Abdeckung neu, jeweils viele Male. So sehen wir, wie stark fehlende
Einträge das Ergebnis drücken, und können zurückrechnen, was die gemessenen 8,2 % bedeuten, wenn nur
ein bestimmter Anteil aller Geräte eingetragen ist.

### 3.8 Umsetzung und Kontrolle

Die Berechnung ist in Python geschrieben (GeoPandas, SciPy), die Karte in TypeScript mit Leaflet. Der
Code ist öffentlich, die Rechnung für ganz Deutschland dauert etwa eine Minute. Die Karte läuft unter
https://defi-luecke01.netlify.app. Kontrolliert haben wir auf vier Wegen:

- Über 180 automatische Tests; das Greedy-Verfahren wird dabei an kleinen Beispielen mit der
  vollständigen Suche verglichen.
- Die Auswertung für den Landkreis und die für Deutschland sind getrennt programmiert und liefern
  für Bernkastel-Wittlich dieselben Werte.
- Die Summe der Zensus-Zellen im Landkreis (112.552) weicht nur um 0,18 % von der amtlichen
  Einwohnerzahl ab.
- Jede inhaltliche Entscheidung steht mit Begründung in einem Protokoll.

## 4. Ergebnisse

### 4.1 Die meisten Menschen haben keinen eingetragenen AED in der Nähe

Am Tag erreichen **8,2 %** der Einwohner innerhalb von 300 m Fußweg einen eingetragenen AED. Zählen
nur Geräte, die sicher rund um die Uhr zugänglich sind, bleiben **1,5 %** (Tabelle 3). Für die Hälfte
der Menschen ist der nächste eingetragene AED am Tag mehr als 1,45 km entfernt, in der Nacht mehr als
6,66 km. In 6.317 von 10.837 Gemeinden mit zusammen 15 Millionen Menschen wohnt niemand im Umkreis
von 300 m um ein Gerät.

Tabelle 3: Anteil der Einwohner, die einen eingetragenen AED erreichen (Deutschland, Stand 24.12.2026)

| Szenario | Geräte | 100 m | 200 m | 300 m | 500 m | mittlerer Weg (Median) |
|----------------------|--------|------|------|------|------|-----------|
| Tag | 21.755 | 1,0 % | 4,0 % | **8,2 %** | 17,8 % | 1.451 m |
| Tag, nach Herzrisiko | 21.755 | 0,9 % | 3,7 % | **7,7 %** | 16,9 % | 1.541 m |
| Nacht, möglich | 8.357 | 0,4 % | 1,4 % | **2,9 %** | 6,3 % | 4.129 m |
| Nacht, sicher | 3.921 | 0,2 % | 0,7 % | **1,5 %** | 3,3 % | 6.662 m |

Nach dem Herzrisiko gewichtet ist der Wert etwas schlechter. Menschen ab 65 Jahren wohnen seltener in
der Nähe eines Geräts (7,7 %) als Menschen zwischen 18 und 29 Jahren (10,4 %), obwohl sie viel
häufiger einen Herzstillstand erleiden.

**Einordnung.** Die ERC-Empfehlung von zwei AED je Quadratkilometer ist nach den eingetragenen Daten
nur für 10,9 % der Menschen erfüllt (Geräte in der eigenen 1-km-Gitterzelle). Rechnen wir wie die
Schweizer Studie mit 300 m Luftlinie, kommen wir auf 12,5 % für alle Geräte und 2,3 % für rund um die
Uhr zugängliche; in der Schweiz sind es 51,6 % und 28,9 % [@jerjen].

### 4.2 Stadt und Land: gleiche Lücke, verschiedene Gründe

In kleinen Gemeinden gibt es je Einwohner mehr Geräte als in Großstädten, trotzdem ist die Abdeckung
nicht besser (Tabelle 4). Auf dem Land wohnen im Umkreis eines Geräts im Mittel nur etwa 160 Menschen,
und 78 % der Gemeinden unter 2.000 Einwohnern haben gar keinen Eintrag. In Großstädten erreicht ein
Gerät viel mehr Menschen, aber es gibt zu wenige.

Tabelle 4: Versorgung nach Größe der Gemeinde (Tag, 300 m)

| Einwohner der Gemeinde | Geräte je 10.000 | Abdeckung | Median | Menschen im Umkreis je Gerät |
|---------------------|----------|----------|---------|-------------|
| unter 2.000 | 4,4 | 6,5 % | 4.125 m | 158 |
| 2.000 bis 5.000 | 4,4 | 8,1 % | 2.808 m | 211 |
| 5.000 bis 20.000 | 3,2 | 8,2 % | 1.965 m | 318 |
| 20.000 bis 100.000 | 2,3 | 8,0 % | 1.350 m | 472 |
| über 100.000 | 1,7 | 8,6 % | 1.111 m | 729 |

Daran sieht man auch, warum die übliche Kennzahl „Geräte je Einwohner“ täuscht: Der Kreis
Weißenburg-Gunzenhausen hat 17,3 Geräte je 10.000 Einwohner und erreicht 28 %, Heidelberg hat 10,5
und erreicht 36 %. Abbildung 1 zeigt alle Kreise. Die Spanne reicht von 0 bis 37 %.

![Abbildung 1: Anteil der Einwohner, die am Tag in 300 m einen eingetragenen AED erreichen, nach Kreisen. In den 81 schraffierten Kreisen ist weniger als ein Gerät je 10.000 Einwohner eingetragen; dort zeigt die Karte vor allem Datenlücken.](abbildungen/druck_karte_kreise.png)

### 4.3 Wie viel der Lücke liegt an den Daten?

Von 758 Geräten auf 17 amtlichen Listen aus 16 Orten standen nur **109 in OSM, also 14 %**
(95-%-Bereich 9 bis 22 %). Die Spanne zwischen den Orten ist groß: In Gelsenkirchen und Moers fanden wir keines der
Listengeräte in OSM, in Düsseldorf standen 7 von 11 AED-Säulen darin. Nicht mitgezählt ist der Kreis
Kleve, dessen 411 Geräte offensichtlich schon in OSM übernommen wurden. Die Listen enthalten vor allem
Geräte in Verwaltungsgebäuden und Schulen, die seltener eingetragen werden als frei zugängliche
Säulen. Der Wert gilt deshalb nicht für alle AED in Deutschland, zeigt aber, wie groß die Datenlücke
sein kann.

Was heißt das für die Abdeckung? Dazu haben wir den Versuch umgekehrt: In 27 Kreisen mit mindestens 8
Geräten je 10.000 Einwohnern, die wir für gut erfasst halten, liegt die Abdeckung bei 24,1 %. Löschen
wir dort zufällig Geräte, bis nur noch etwa jedes vierte übrig ist, sinkt sie auf die 8,2 %, die wir
heute für ganz Deutschland messen (Abbildung 2). Damit lässt sich zurückrechnen, was unsere Messung
bedeutet, je nachdem, wie viele öffentliche Geräte es wirklich gibt (Tabelle 5).

![Abbildung 2: Ausdünnungsversuch in den 27 am besten erfassten Kreisen: Abdeckung, wenn nur ein Teil der Geräte in den Daten steht (Mittel und 95-%-Bereich aus 200 Wiederholungen).](abbildungen/druck_ausduennung.png)

Tabelle 5: Geschätzte wahre Abdeckung (Tag, 300 m) je nach tatsächlicher Zahl öffentlicher Geräte

| Öffentliche Geräte in Deutschland | 21.755 (eingetragen) | 34.000 | 50.000 | 100.000 |
|---------------------------|----------------|----------|----------|----------|
| geschätzte Abdeckung | 8,2 % | 11 % | 15 % | 28 % |
| höchstens | 8,2 % | 13 % | 19 % | 37 % |

Die 14 % aus dem Listenvergleich dürfen wir nicht auf alle Geräte übertragen: Dann müsste es rund
146.000 öffentliche Geräte geben, und dafür kennen wir keinen Beleg. **Die Lücke ist also zum Teil eine
Datenlücke. Aber auch mit doppelt so vielen Geräten bliebe sie groß.**

Besonders wenige Einträge gibt es in Ostdeutschland (1,2 Geräte je 10.000 Einwohner, im Westen 3,0).
In 81 Kreisen mit 23 Millionen Menschen ist weniger als ein Gerät je 10.000 Einwohner eingetragen.
Dort lässt sich aus der Karte nicht ablesen, ob Geräte fehlen oder nur Einträge.

### 4.4 Landkreis Bernkastel-Wittlich

Im Landkreis erreichen am Tag **13,0 %** der 112.552 Einwohner in 300 m einen AED (14.655 Menschen),
in der Nacht sicher **5,1 %**. Das ist mehr als im Bundesschnitt; unter den 400 Kreisen liegt er auf
Rang 93. Innerhalb des Kreises sind die Unterschiede groß (Tabelle 6). In der Stadt Wittlich, dem
größten Ort, ist nur ein einziges öffentliches Gerät eingetragen, in 58 von 107 Gemeinden wohnt
niemand im Umkreis eines Geräts. Abbildung 3 zeigt den Unterschied zwischen Wittlich und
Bernkastel-Kues.

![Abbildung 3: Bewohnte 100-m-Zellen in Wittlich und Bernkastel-Kues mit der Entfernung zum nächsten eingetragenen AED (Tag). Die Zahlen sind der Rang unserer zehn Vorschläge für den Landkreis.](abbildungen/kreis_zellen.svg)

Tabelle 6: Landkreis Bernkastel-Wittlich nach Verbandsgemeinden (300 m)

| Gebiet | Einwohner | Geräte | Tag | Nacht, sicher |
|---------------------------|---------|-------|--------|--------|
| VG Bernkastel-Kues | 27.498 | 22 | 19,8 % | 10,7 % |
| Einheitsgemeinde Morbach | 10.542 | 2 | 4,5 % | 2,9 % |
| VG Thalfang am Erbeskopf | 7.525 | 8 | 14,6 % | 2,4 % |
| VG Traben-Trarbach | 17.137 | 17 | 23,5 % | 5,1 % |
| Stadt Wittlich | 18.754 | 1 | 0,05 % | 0,0 % |
| VG Wittlich-Land | 31.096 | 19 | 11,5 % | 4,7 % |

Wie sehr die Daten das Ergebnis bestimmen, zeigt der Vergleich mit unserem ersten Datenstand vom
15.11.2026. Damals kamen wir auf 9,9 %. In fünfeinhalb Wochen kamen in OSM acht öffentliche Geräte
dazu, und wir haben die Liste der Verbandsgemeinde Traben-Trarbach mit 16 Geräten aufgenommen.
Zusammen macht das 3,1 Prozentpunkte aus, ohne dass deswegen ein einziges Gerät neu aufgehängt
worden sein muss.

[**Eigene Erhebung vor Ort eintragen,** falls sie bis zur Abgabe stattfindet: Teilgebiete, Zahl der
gefundenen Geräte, Anteil davon in OSM mit Vertrauensbereich.]

### 4.5 Neue Standorte: gut gewählt bringt fast dreimal so viel wie zufällig

Zehn neue Geräte je Kreis, zusammen 4.000, würden die Abdeckung in Deutschland von 8,2 % auf
**16,5 %** verdoppeln und 6,9 Millionen Menschen zusätzlich erreichen, im Mittel 1.729 je Gerät. Das
gilt, wenn jedes Gerät genau in der Mitte seiner Zelle hängt. Steht es an einer zufälligen Stelle
innerhalb der Zelle, sind es 1.402 Menschen je Gerät und 15,0 %. Mit diesem vorsichtigeren Wert
vergleichen wir: An zufällig gewählten Wohnorten erreicht ein neues Gerät nur 509 Menschen. In den
Landkreisen ist unsere Auswahl auch deutlich besser als die einfache Regel „immer in die größten Orte“
(1.144 gegen 767 Menschen je Gerät, Abbildung 4).

![Abbildung 4: Zusätzlich erreichte Menschen je neuem Gerät nach Art der Auswahl (300 m, Tag, zehn Geräte je Kreis, 275 Kreise mit mindestens zehn Gemeinden).](abbildungen/druck_neue_geraete.png)

Ob das Greedy-Verfahren gut genug ist, haben wir geprüft, indem wir die beste Lösung für alle 400
Kreise zusätzlich exakt berechnet haben (ganzzahlige lineare Optimierung). Greedy erreicht im Mittel
**99,4 % des Optimums**, im schlechtesten Kreis 95,3 %. Die theoretische Garantie liegt nur bei 63 %.

Im Landkreis Bernkastel-Wittlich steigt die Abdeckung mit zehn neuen Geräten von 13,0 % auf 21,7 %.
Die ersten vier Vorschläge liegen in der Stadt Wittlich; schon der erste bringt 1.524 Menschen in
Reichweite. Beschränkt man die Auswahl auf echte öffentliche Orte (Variante B), sind es mit zehn
Geräten 19,4 %.

### 4.6 Neue Geräte kaufen oder vorhandene öffnen?

Nachts zählen bei uns nur Geräte, deren Zugang rund um die Uhr belegt ist. Eine Gemeinde kann das auf
zwei Wegen verbessern: ein neues, immer zugängliches Gerät aufstellen oder ein vorhandenes nach außen
hängen. Tabelle 7 vergleicht beides mit höchstens zehn Geräten je Kreis.

Tabelle 7: Sicher erreichte Einwohner in der Nacht (300 m; neue Geräte an zufälliger Stelle ihrer Zelle)

| | heute | vorhandene öffnen | neue aufstellen |
|--------------------------------|--------|-------------|-------------|
| Deutschland | 1,5 % | 4,8 % | 8,6 % |
| Landkreis Bernkastel-Wittlich | 5,1 % | 8,5 % | 12,3 % |
| zusätzliche Menschen je Gerät (Deutschland) | | 742 | 1.472 |

Ein neues Gerät an der besten Stelle bringt etwa doppelt so viel wie ein geöffnetes. Es kostet aber
auch etwa doppelt so viel: Die Stadt Sulzburg rechnete 2022 mit rund 980 € für ein Gerät und 899 € für
einen beheizten Außenkasten [@sulzburg] [im Original prüfen, weitere Preise suchen]. Reicht zum Öffnen
der Kasten, sind beide Wege je Euro ungefähr gleich gut. Außerdem ist bei 3.002 der 3.708 ausgewählten
Geräte der Zugang nur unbekannt: Manche sind vielleicht schon jetzt immer zugänglich. Dort genügt es,
den Eintrag zu ergänzen, und das kostet nichts.

### 4.7 Wie stark hängen die Ergebnisse von unseren Annahmen ab?

- **Umwegfaktor:** Mit 1,0 (Luftlinie) wären es 12,5 %, mit 1,6 nur 5,7 %. Die Reihenfolge der
  Kreise bleibt dabei fast gleich (Rangkorrelation 0,996).
- **Abgleich der Listen:** Ob wir Geräte im Abstand von 25, 50 oder 100 m für dasselbe halten, ändert
  das Ergebnis um höchstens 0,002 Prozentpunkte.
- **Wer zählt als „öffentlich“?** Bei vielen Geräten fehlt die Angabe, wer an sie herandarf. Am Tag
  zählen wir alle ohne Verbot mit. Nur mit ausdrücklich öffentlichen Geräten wären es 3,5 %.
- **Nacht:** Wären alle Geräte ohne Zeitangabe rund um die Uhr offen, käme man auf 6,9 %. Wären es so
  viele wie unter den Geräten mit Angabe (55 %), wären es 4,7 %.
- **Risikogewichte:** Drei andere Gewichtungen nach Todesursachen führen zu 7,6 bis 7,7 %, also
  praktisch zum gleichen Ergebnis.

## 5. Ergebnisdiskussion

### 5.1 Antworten auf unsere Fragen

**1. Wie viele Menschen erreichen einen AED?** Nur wenige: am Tag 8,2 %, nachts sicher 1,5 %. Stadt und
Land unterscheiden sich im Ergebnis kaum, aber in der Ursache. Auf dem Land wohnen wenige Menschen im
Umkreis eines Geräts, in Großstädten gibt es zu wenige Geräte.

**2. Wie vollständig sind die Daten?** Lückenhaft und von Ort zu Ort sehr verschieden. Im Vergleich mit
amtlichen Listen fehlte in OSM der größte Teil der Geräte. Die 8,2 % sind deshalb eher eine
**untere Grenze**. Je nachdem, wie viele Geräte es wirklich gibt, liegt der wahre Wert vermutlich eher zwischen
11 und 15 %. Datenlücken allein erklären die niedrigen Werte also nicht.

**3. Wo bringt ein neues Gerät am meisten?** Dort, wo viele Menschen dicht beieinander wohnen und noch
kein Gerät eingetragen ist, im Landkreis zuerst in der Stadt Wittlich. Die Auswahl des Ortes ist
wichtiger als die bloße Zahl der Geräte: Gut gewählte Standorte erreichen fast dreimal so viele
Menschen wie zufällige.

### 5.2 Was unsere Zahlen nicht zeigen

Die wichtigste Einschränkung steckt schon im Wort „eingetragen“: Wir messen, wie weit es bis zum
nächsten **bekannten** Defi ist. Tabelle 8 nennt alle Schwächen, die wir gefunden
haben, wie stark sie wirken und wie wir damit umgehen.

Tabelle 8: Probleme, ihre Wirkung und unser Umgang damit

| Problem | Wie stark wirkt es? | Was wir tun | Was offen bleibt |
|--------------|-----------------------|---------------------|-----------------|
| Geräte fehlen in den Daten | groß: nur 14 % der Listengeräte in OSM | amtliche Listen ergänzt, Ausdünnungsversuch | wahre Zahl der Geräte |
| Ungleich gut erfasst | groß: 81 Kreise fast ohne Einträge, Osten besonders | Hinweis auf der Karte, Schraffur bei bekannten Geräten ohne Ort | Kreise nicht vergleichbar |
| Zugang unbekannt | groß: bei 67 % der OSM-Geräte keine Zeitangabe | Szenarien als Grenzen (1,5 bis 6,9 % in der Nacht) | echte Öffnungszeiten |
| „Öffentlich“ nicht eindeutig | groß: nur ausdrücklich öffentliche Geräte ergeben 3,5 % | alles ohne Verbot zählt am Tag mit | Angaben der Betreiber |
| Umweg geschätzt | mittel: Faktor 1,0 bis 1,6 ergibt 12,5 bis 5,7 % | Faktor 1,3, Rechnung mit anderen Werten | echte Fußwege, Flüsse, Steigungen |
| Nur Wohnorte | mittel: 16,6 % der Fälle in der Öffentlichkeit [@register] | Einschränkung genannt | Arbeit, Schule, Tourismus, Feste |
| Risiko nur nach Alter | klein: 7,6 bis 7,7 % je nach Gewichtung | Register als Grundlage | Orte früherer Herzstillstände |
| Geräte in Räumen, die nicht jeder betreten darf | klein: 123 Geräte, 0,04 Prozentpunkte | gezählt, obere Grenze am Tag | Kontrolle vor Ort |
| Zustand der Geräte | unbekannt: nur 22 % der OSM-Einträge in zwei Jahren geprüft | in der App genannt | Batterie, Elektroden, Diebstahl |

Zwei Punkte sind uns besonders wichtig. Erstens darf man aus der Karte **keine Rangliste der Kreise**
ablesen. Ein orangefarbener Kreis kann schlecht versorgt sein oder nur schlecht erfasst; die Karte
sagt das deshalb ausdrücklich dazu. Zweitens sind unsere vorgeschlagenen Standorte **Suchräume und
keine fertigen Adressen**. Ob dort schon ein nicht eingetragenes Gerät hängt, ob es Strom gibt und
wer sich kümmert, muss vor Ort geklärt werden.

### 5.3 Fehler auf dem Weg und was wir daraus gelernt haben

- **Eine Liste war keine Defi-Liste.** Die KI hatte einen amtlichen Kartendienst der Stadt Dresden
  eingebaut, der „Defibrillatoren“ heißt, aber 44 kühle Orte für Hitzetage liefert. 38 davon standen
  kurz in unserer Auswertung. Aufgefallen ist es erst, als die einzelnen Einträge gelesen wurden.
  Seitdem wird bei jeder Quelle der Inhalt geprüft und nicht nur der Name.
- **Die ersten Risikogewichte waren falsch.** Auch sie kamen von der KI und beruhten auf Sterbefällen
  durch Herzinfarkt. Danach wären 52 % der Fälle 80 Jahre oder älter gewesen, das Reanimationsregister
  nennt 32 % [@register]. Die Gewichte sind deshalb jetzt an das Register angepasst.
- **Server und Dateien.** Der öffentliche OSM-Server war mehrfach überlastet, die Zensus-Seite zog
  während des Projekts um, und eine Datei hatte eine unerwartete Zeichenkodierung [Problem vom
  25.11.2026 kurz beschreiben]. Wir speichern deshalb jede Eingabedatei mit Datum und können jede
  Rechnung wiederholen.
- **Missverständliche Karte.** Beim Testen sahen wir ein Gebiet mit vielen Geräten, aber ohne Farbe.
  Es lag außerhalb des ausgewerteten Kreises. Die Karte zeigt jetzt klar, welches Gebiet gemeint ist.
- [**Weitere eigene Erfahrungen des Teams ergänzen:** Was hat nicht geklappt? Wo habt ihr der KI
  widersprochen oder einen Fehler gefunden?]

## 6. Fazit und Ausblick

Mit frei verfügbaren Daten lässt sich für jede bewohnte Hektarzelle in Deutschland berechnen, wie weit
der nächste eingetragene Defi entfernt ist. Das Ergebnis ist deutlich: Mehr als neun von zehn
Menschen haben keinen eingetragenen Defi in 300 m, und nachts sind es fast alle. Ebenso wichtig ist die zweite
Erkenntnis: Viele vorhandene Geräte stehen in keinem öffentlichen Verzeichnis und sind damit im Notfall
für Fremde kaum zu finden.

Daraus ergeben sich drei einfache Empfehlungen: **eintragen** (jedes Gerät mit genauem Ort und
Zugangszeiten), **öffnen** (vorhandene Geräte nach außen hängen) und **gezielt ergänzen** (neue Geräte
dort, wo sie die meisten Menschen erreichen). Unser Werkzeug zeigt für jeden Kreis, womit man anfangen
kann.

Als Nächstes wollen wir

1. in ausgewählten Orten alle Geräte vor Ort zählen und so messen, wie vollständig die Daten wirklich
   sind (das Auswertungsprogramm dafür ist fertig und getestet),
2. echte Fußwege statt Luftlinie mal 1,3 berechnen,
3. die Vorschläge mit Gemeinden, Feuerwehr und Rettungsdienst besprechen und
4. das geplante AED-Kataster einlesen. Laut Gesetz muss es Adresse, Koordinaten und Zugänglichkeit
   jedes Geräts öffentlich bereitstellen [@gesetz]. Dann lässt sich prüfen, wie gut unsere Schätzung der
   Datenlücke war.

[**Was wir gelernt haben:** vom Team in eigenen Worten schreiben, konkret und ehrlich.]

## Quellen- und Literaturverzeichnis {.new-page}

[@register] Fischer, M., Wnent, J., Gräsner, J.-T., Seewald, S., Rück, L., Hoffmann, H., Bein, B.,
Ramshorn-Zimmer, A., Bohn, A. & die teilnehmenden Rettungsdienste (2026): *Öffentlicher Jahresbericht
2025 des Deutschen Reanimationsregisters: Außerklinische Reanimation 2025.*
www.reanimationsregister.de/berichte.html, gelesen am 24.12.2026. Verwendet: S. 6, 7, 9 bis 15.

[@erc25] European Resuscitation Council (2025): *The ERC Guidelines 2025 on Resuscitation for
Everyone* (Fassung der Leitlinien 2025 für Laien), S. 24 und 25.
https://www.erc.edu/media/p5ymaeej/gl2025_layperson_book_ipdf-v11-e.pdf, gelesen am 24.12.2026.

[@gesetz] Gesetz zur Reform der Notfallversorgung vom 14. Dezember 2026. *Bundesgesetzblatt* 2026 I
Nr. 383, S. 26 und 27 (§ 133h SGB V: AED-Kataster) und S. 43 (§ 17a Medizinprodukte-Betreiberverordnung:
Meldepflicht). https://www.recht.bund.de/bgbl/1/2026/383/regelungstext.pdf, gelesen am 24.12.2026.

[@bmg] Bundesministerium für Gesundheit (2024): *Referentenentwurf zur Neufassung der
Medizinprodukte-Betreiberverordnung*, Bearbeitungsstand 27.11.2024, S. 28 und 29.
https://www.bundesgesundheitsministerium.de/fileadmin/Dateien/3_Downloads/Gesetze_und_Verordnungen/GuV/M/RefE_Neufassung_MPBetreibV_MPAV.pdf,
gelesen am 24.12.2026.

[@bundestag] Deutscher Bundestag (2026): *Entwurf eines Gesetzes zur Reform der Notfallversorgung*,
Gesetzentwurf der Bundesregierung, Drucksache 21/6808 vom 01.07.2026, S. 106.
https://dserver.bundestag.de/btd/21/068/2106808.pdf, gelesen am 24.12.2026.

[@church] Church, R. & ReVelle, C. (1974): The maximal covering location problem. *Papers of the
Regional Science Association* 32, S. 101–118.

[@nemhauser] Nemhauser, G. L., Wolsey, L. A. & Fisher, M. L. (1978): An analysis of approximations for
maximizing submodular set functions. *Mathematical Programming* 14, S. 265–294.

[@chan] Chan, T. C. Y. u. a. (2013): Identifying locations for public access defibrillators using
mathematical optimization. *Circulation* 127(17), S. 1801–1809. doi:10.1161/CIRCULATIONAHA.113.001953

[@sun] Sun, C. L. F. u. a. (2016): Overcoming spatial and temporal barriers to public access
defibrillators via optimization. *Journal of the American College of Cardiology* 68(8), S. 836–845.
doi:10.1016/j.jacc.2016.03.609

[@jerjen] Jerjen, S. M. E. & Gemperli, A. (2026): Automated external defibrillator accessibility and
overcoverage across the urban-rural gradient: a national cross-sectional geospatial analysis. *Swiss
Medical Weekly* 156:4928. https://doi.org/10.57187/4928, gelesen am 24.12.2026.

[@erc21] European Resuscitation Council (2021): European Resuscitation Council Guidelines 2021:
Systems saving lives. *Resuscitation* 161, S. 80–97.

[@stieglis] Stieglis, R. u. a. (2020): AED and text message responders density in residential areas for
rapid response in out-of-hospital cardiac arrest. *Resuscitation* 150, S. 170–177.

[@aednetz] AED-Netz (2026): *Ist ein öffentlicher AED vor dem Rettungsdienst beim Patienten?*
https://github.com/2708Tom/AED-Netz, gefunden am 24.12.2026.

[@sulzburg] Stadt Sulzburg (2022): *Beratungsvorlage zu TOP III-6: Kauf von drei Defibrillatoren*,
Gemeinderatssitzung GR 2022-03. https://sulzburg.de [im Original prüfen, genaue Adresse ergänzen]

[@wilson] Wilson, E. B. (1927): Probable inference, the law of succession, and statistical inference.
*Journal of the American Statistical Association* 22, S. 209–212.

[@osm] OpenStreetMap-Mitwirkende: AED-Einträge für Deutschland, Export von OpenAEDMap, abgerufen am
24.12.2026. Lizenz ODbL. https://openaedmap.org, https://www.openstreetmap.org/copyright

[@listen] Amtliche AED-Listen der Städte Amberg, Bochum, Bretten, Düsseldorf (zwei Listen), Erlangen,
Gelsenkirchen, Grevenbroich, Leipzig, Meerbusch, Moers, Oldenburg, Rothenburg ob der Tauber und
Schwerin, der Kreise Kleve und Cham, des Regionalverbands Ruhr und der Verbandsgemeinde
Traben-Trarbach, abgerufen am 24.12.2026. Adresse und Lizenz jeder Liste sowie die Quelle jedes
Webfunds: `docs/quellen_deutschland.md` im Projektordner.

[@zensus] Statistische Ämter des Bundes und der Länder (2024): Zensus 2022, Bevölkerungszahl und Alter
in fünf Altersklassen im 100-m-Gitter. Lizenz dl-de/by-2-0. https://www.destatis.de

[@vg250] Bundesamt für Kartographie und Geodäsie (2026): Verwaltungsgebiete 1:250 000 mit
Einwohnerzahlen (VG250-EW), Stand 31.12.2025. Lizenz dl-de/by-2-0.

[@destatis] Statistisches Bundesamt (2026): *Todesursachen in Deutschland 2025*, Tabelle 23211-b11,
Zeile „A00–U85: Insgesamt“, erschienen am 09.10.2026.

**Software:** Python mit pandas, GeoPandas, Shapely, SciPy und Matplotlib; TypeScript mit Vite und
Leaflet; Schriften Barlow und Source Sans 3 (SIL Open Font License).

**Abbildungen:** alle mit unserem Programm aus den genannten Daten erzeugt.

## Unterstützungsleistungen {.new-page}

**Betreuung und Hilfe:** [Name der Betreuungsperson, Schule, Gespräche mit Gemeinden, Feuerwehr oder
Rettungsdienst eintragen. Genau angeben, wobei geholfen wurde.]

**Einsatz von KI.** Wir haben KI-Werkzeuge eingesetzt und legen das offen:

| Bereich | Eigene Leistung des Teams | Beitrag der KI |
|--------|-----------------------------|-----------------------------|
| Idee und Fragestellung | Idee „Wo fehlen Defis?“, Wahl des Landkreises, Regeln für das Projekt | [Eintragen: Hat eine KI beim Aufschreiben der Projektbeschreibung geholfen?] |
| Daten | Eigener Abruf der ersten OSM-Daten, Recherche der Verzeichnisse, Liste der Verbandsgemeinde Traben-Trarbach aufbereitet | ChatGPT: Hilfe bei der Recherche; Claude Code: Suche und Einbau weiterer Listen |
| Programmcode | Anforderungen, Prüfung der Ergebnisse, Fehlermeldungen | Claude Code hat den Code geschrieben |
| Entscheidungen | Annahmen des Modells, Szenarien, Gewichtung nach Herzrisiko [bestätigen] | Vorschläge und Umsetzung |
| Karte und Design | Designvorschlag [wer, womit?], Tests auf dem Handy, Rückmeldungen, Veröffentlichung | Umsetzung |
| Schriftliche Arbeit | [Eintragen, welche Teile das Team selbst geschrieben und was es geändert hat] | Claude Code: Entwurf aus Methodik und Ergebnissen |

Eine Aufstellung mit Datum führt unser KI-Protokoll (`docs/ki-protokoll.md` im Projektordner). [Vor
der Abgabe ausfüllen, wer welches Ergebnis geprüft hat.]
