# Auswertung: Ergebnisse und offene Probleme

Stand 24.12.2026. Alle Zahlen stehen in `web/public/data/de/auswertung.json` und entstehen mit
`python -m pipeline.auswertung`. Ein Test vergleicht diesen Text mit den Daten.

**Abdeckung** heißt hier: Anteil der Einwohner, die höchstens 300 m Fußweg (Luftlinie × 1,3) von einem
**eingetragenen**, öffentlich zugänglichen Defi entfernt wohnen. Wie das Modell rechnet, steht in
[`methodik.md`](methodik.md), die Fassung für den Wettbewerb in [`langfassung.md`](langfassung.md).

## Das Wichtigste in sechs Sätzen

1. Am Tag erreichen 8,2 % der Menschen in Deutschland in 300 m einen eingetragenen Defi, in der Nacht
   sicher nur 1,5 %.
2. Ein Teil dieser Lücke sind fehlende Einträge: Von 758 Defis auf 17 amtlichen Listen aus 16 Orten
   standen nur 109 in OpenStreetMap (14 %).
3. Fehlende Einträge erklären aber nicht alles: Selbst wenn es 50.000 öffentliche Defis gäbe, also mehr
   als doppelt so viele wie eingetragen, läge die Abdeckung nur bei etwa 15 % (höchstens 19 %).
4. Auf dem Land hängen mehr Defis je Einwohner als in Großstädten, doch jeder erreicht viel weniger
   Menschen. Im Ergebnis ist die Abdeckung fast gleich niedrig.
5. Zehn gut gewählte neue Defis je Kreis würden die Abdeckung fast verdoppeln. Sie erreichen 2,8-mal so
   viele Menschen wie zufällig verteilte.
6. Nachts hilft auch das Öffnen: Wären je Kreis bis zu zehn vorhandene Defis rund um die Uhr
   zugänglich, stiege die sichere Abdeckung in der Nacht von 1,5 % auf 4,8 %.

## Ergebnisse im Einzelnen

### 1. Tag und Nacht

![Abdeckung am Tag und in der Nacht](abbildungen/de_tag_nacht.png)

Für die Hälfte der Menschen ist der nächste eingetragene Defi am Tag mehr als 1.451 m entfernt, nachts
(nur sicher zugängliche Geräte) mehr als 6.662 m. 62 % haben es weiter als 1 km. Bei 67 % der Defis in
OpenStreetMap fehlt die Angabe, wann man an sie herankommt. Deshalb gibt es für die Nacht zwei Werte
statt einer Schätzung.

### 2. Unterschiede zwischen den Kreisen

![Abdeckung nach Kreisen](abbildungen/de_karte_kreise.png)

Die Spanne reicht von 0 % (Frankfurt (Oder), Jerichower Land) bis 37 % (Schwabach). In 81 Kreisen mit
22,8 Millionen Menschen ist weniger als ein Defi je 10.000 Einwohner eingetragen. Dort lässt sich nicht
sagen, ob Defis fehlen oder nur Einträge. Im Osten mit Berlin sind es 1,2 Defis je 10.000 Einwohner, im
Westen 3,0.

### 3. Stadt und Land

![Stadt und Land](abbildungen/de_stadt_land.png)

In Gemeinden unter 2.000 Einwohnern kommen 4,4 Defis auf 10.000 Menschen, in Großstädten 1,7. Um einen
Defi in einem Dorf wohnen aber im Mittel nur 158 Menschen, in der Großstadt 729. „Defis je Einwohner“
allein ist deshalb keine gute Kennzahl. In 6.317 von 10.837 Gemeinden hat niemand einen eingetragenen
Defi in 300 m.

### 4. Wie vollständig ist OpenStreetMap?

![Anteil der Listengeräte in OpenStreetMap](abbildungen/de_osm_vollstaendigkeit.png)

Zusammen fanden wir 14 % der Listengeräte in OpenStreetMap wieder (95-%-Bereich 9 bis 22 %). Der Kreis
Kleve ist nicht dabei, denn seine Liste wurde offensichtlich dorthin übernommen. Viele Listen enthalten
vor allem Geräte in Verwaltungsgebäuden und Schulen. Frei zugängliche Geräte sind häufiger
eingetragen, der Bereich ist dort aber sehr breit (30 %, 95-%-Bereich 10 bis 59 %, nur 57 Geräte).

Die Listen selbst bringen 661 zusätzliche Geräte. Bundesweit ändert das wenig (7,9 auf 8,2 %), vor Ort
viel: In Oldenburg steigt die Abdeckung von 7 auf 26 %, in Bochum von 2 auf 16 %.

### 5. Was wäre, wenn alle Defis eingetragen wären?

![Ausdünnungsversuch](abbildungen/de_ausduennung.png)

In 27 Kreisen mit besonders vielen Einträgen liegt die Abdeckung bei 24 %. Löscht man dort zufällig
Geräte, bis nur noch 26 % übrig sind, kommt man auf den Wert von ganz Deutschland. Daraus folgt eine
Schätzung, je nachdem, wie viele öffentliche Defis es wirklich gibt:

| Öffentliche Defis in Deutschland | geschätzte Abdeckung | höchstens |
|---|---|---|
| 21.755 (eingetragen) | 8,2 % | 8,2 % |
| 34.000 | 11 % | 13 % |
| 50.000 | 15 % | 19 % |
| 100.000 | 28 % | 37 % |

### 6. Neue Standorte

![Neue Defis nach Art der Auswahl](abbildungen/de_neue_geraete.png)

Zehn neue Defis je Kreis (zusammen 4.000) heben die Abdeckung auf 16,5 %, wenn jedes Gerät genau in der
Mitte seiner Zelle hängt, und auf 15,0 % an einer zufälligen Stelle in der Zelle. Je Gerät sind das im
zweiten Fall 1.402 zusätzliche Menschen, bei zufälliger Verteilung nach Einwohnern 509. Das
Greedy-Verfahren erreicht 99,4 % der exakt berechneten besten Lösung, im schlechtesten Kreis 95,3 %.

![Nutzen je weiterem Defi](abbildungen/de_ertrag_je_geraet.png)

Der Nutzen sinkt langsam: Der zehnte neue Defi im Kreis bringt noch 61 % des ersten.

### 7. Kaufen oder öffnen?

| Sichere Abdeckung in der Nacht (300 m) | heute | bis zu 10 je Kreis öffnen | 10 je Kreis neu aufstellen |
|---|---|---|---|
| Deutschland | 1,5 % | 4,8 % | 8,6 % |
| Landkreis Bernkastel-Wittlich | 5,1 % | 8,5 % | 12,3 % |

Ein neues Gerät bringt etwa doppelt so viel wie ein geöffnetes. Bei 3.002 der 3.708 ausgewählten Geräte
ist der Zugang aber nur unbekannt. Manche sind vielleicht schon heute immer zugänglich, dann fehlt nur
der Eintrag.

### 8. Alter und Herzrisiko

Menschen ab 65 Jahren wohnen seltener nahe an einem Defi (7,7 %) als Menschen zwischen 18 und 29 Jahren
(10,4 %). Nach geschätzten Reanimationen gewichtet sinkt die Abdeckung deshalb von 8,2 auf 7,7 %. Drei
andere Gewichtungen führen fast zum gleichen Wert (7,6 bis 7,7 %).

### 9. Wie stark wirken unsere Annahmen?

![Einfluss der Annahmen](abbildungen/de_empfindlichkeit.png)

Am stärksten wirken die Datenlücken, der gewählte Radius und die Frage, welche Geräte als öffentlich
zählen. Zählt man nur Defis, die ausdrücklich als öffentlich eingetragen sind, bleiben 9.218 Geräte und
3,5 %. Der Umwegfaktor verschiebt den Wert zwischen 12,5 % (Luftlinie) und 5,7 % (Faktor 1,6), ändert
aber die Reihenfolge der Kreise kaum (Rangkorrelation 0,996). Ob Listen und OpenStreetMap im Abstand
von 25, 50 oder 100 m abgeglichen werden, ist praktisch egal.

### 10. Landkreis Bernkastel-Wittlich

![Entwicklung im Landkreis](abbildungen/de_pilotkreis.png)

Im Kreis sind 69 öffentliche Defis bekannt. Die Abdeckung liegt bei 13,0 % am Tag und 5,1 % sicher in
der Nacht (Rang 93 von 400). In der Stadt Wittlich mit 18.754 Einwohnern ist nur ein Gerät eingetragen.
Von den zehn besten neuen Standorten liegen sechs dort. Der Anstieg von 9,9 % (15.11.2026) auf 13,0 %
kommt nur aus neuen Einträgen und der Liste der Verbandsgemeinde Traben-Trarbach. Ob in dieser Zeit
wirklich ein neues Gerät aufgehängt wurde, wissen wir nicht.

## Die Probleme, klar benannt

| Nr. | Problem | Wie stark? | Was wir tun | Was noch fehlt |
|---|---|---|---|---|
| 1 | **Defis fehlen in den Daten.** | groß: 14 % der Listengeräte in OpenStreetMap | amtliche Listen ergänzt, Ausdünnungsversuch, überall „eingetragene Defis“ geschrieben | eine vollständige Zählung in einem Gebiet |
| 2 | **Die Kreise sind ungleich gut erfasst.** Eine Rangliste wäre falsch. | groß: 81 Kreise fast ohne Einträge | Hinweis auf der Karte; Schraffur, wo wir von Defis ohne genauen Ort wissen | gleiche Erfassung überall |
| 3 | **Öffnungszeiten fehlen.** | groß: 67 % der Defis in OpenStreetMap ohne Angabe; nachts 1,5 bis 6,9 % | zwei Grenzen statt einer Schätzung | echte Zeiten |
| 4 | **„Öffentlich“ ist nicht eindeutig.** Oft fehlt die Angabe, wer an das Gerät darf. | groß: nur ausdrücklich öffentliche ergeben 3,5 % statt 8,2 % | alles ohne Verbot zählt am Tag mit, der Tageswert ist also eine obere Grenze für die eingetragenen Geräte | Angaben der Betreiber |
| 5 | **Der Fußweg ist geschätzt.** Flüsse, Bahnlinien und Berge fehlen. | mittel: 12,5 bis 5,7 % je nach Faktor | Faktor 1,3, andere Werte mitgerechnet | Rechnung auf dem echten Wegenetz |
| 6 | **Gezählt wird, wo Menschen wohnen.** | mittel: 16,6 % der Reanimationen geschehen in der Öffentlichkeit | als Grenze genannt | Daten zu Arbeit, Schule, Sport, Tourismus |
| 7 | **Das Herzrisiko kennt nur das Alter.** | klein: 7,6 bis 7,7 % je nach Gewichtung | an das Deutsche Reanimationsregister angepasst | Orte früherer Einsätze (nicht öffentlich) |
| 8 | **Die Listen decken nur wenige Orte ab** und enthalten oft nur Gebäude der Verwaltung. | mittel: neue Geräte in 24 von 400 Kreisen | nach Art der Liste getrennt ausgewertet | mehr Listen |
| 9 | **Vorschläge sind Rechenergebnisse.** Bei 17 von 160 geprüften Vorschlägen kannte eine amtliche Liste dort schon einen Defi. | mittel | „nicht vor Ort geprüft“ steht dabei | Blick vor Ort: Gibt es schon ein Gerät, Strom, einen Betreuer? |
| 10 | **Ein Gerät im Gebäude ist nicht für jeden erreichbar.** | klein: 123 Geräte in schwer zugänglichen Räumen, 0,04 Punkte | gezählt und genannt | Kontrolle vor Ort |
| 11 | **Ob ein Gerät funktioniert, wissen wir nicht.** | unbekannt: 22 % der Einträge in den letzten zwei Jahren geprüft | in der App genannt | Angaben zu Batterie und Elektroden |
| 12 | **Der Zensus ist von 2022** und enthält absichtlich kleine Zufallsabweichungen zum Schutz der Menschen. | klein: 1,1 % weniger Einwohner als in der amtlichen Zahl vom 31.12.2025 | Summen geprüft | – |
| 13 | **Vergleichswerte aus anderen Studien** kennen wir bisher nur aus Suchergebnissen. | betrifft die Einordnung, nicht unsere Rechnung | in der Arbeit markiert | Originale lesen |

### Fehler, die uns passiert sind

- **Falscher Datensatz.** Ein Kartendienst der Stadt Dresden heißt „Defibrillatoren“, liefert aber 44
  kühle Orte für Hitzetage. 38 davon zählten kurz als Defis (8,21 statt 8,17 %). Seitdem prüfen wir bei
  jeder Quelle die einzelnen Einträge.
- **Falsche Risikogewichte.** Die ersten Gewichte beruhten auf Sterbefällen durch Herzinfarkt. Danach
  wären 52 % der Fälle 80 Jahre oder älter gewesen, das Reanimationsregister nennt 32 %.
- **Unfairer Vergleich.** Zuerst standen neue Geräte genau in der Zellmitte, vorhandene aber an ihrem
  echten Ort. Das macht neue Geräte zu gut. Für Vergleiche stehen neue Geräte jetzt an einer
  zufälligen Stelle ihrer Zelle (8,6 statt 10,3 % in der Nacht).

## Was man aus den Zahlen nicht schließen darf

- **Keine Rangliste.** Ein orangefarbener Kreis kann schlecht versorgt oder nur schlecht erfasst sein.
- **Kein Vorwurf an Gemeinden.** Wir sehen Einträge, nicht die Arbeit vor Ort.
- **Keine geretteten Leben.** Wir zählen Menschen in Reichweite. Ob ein Defi geholt wird und hilft,
  hängt von viel mehr ab.
- **Keine Hilfe im Notfall.** Im Notfall gilt: 112 anrufen, drücken, eine zweite Person holt den Defi,
  den die Leitstelle nennt.

## Kontrollen

Die Auswertung rechnet mit eigenem Code nach, was die Karte zeigt. Beide Wege kommen auf dieselbe
Zahl erreichter Menschen (6.744.444, Unterschied 16), auf dieselben Vorschläge in allen 400 Kreisen
und für den Landkreis auf dieselben 14.655 Menschen wie die getrennt programmierte Kreisanalyse. Alle
Zufallsversuche haben einen festen Startwert und lassen sich wiederholen.
