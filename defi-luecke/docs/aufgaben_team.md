# Was das Team noch selbst machen muss

Stand 24.12.2026. Hier steht nur, was weder das Programm noch die KI erledigen kann. Reihenfolge = Vorschlag
für die Bearbeitung. Abhaken: `[ ]` durch `[x]` ersetzen.

## 1. Wettbewerb klären (zuerst)

- [ ] Prüfen, ob die Anmeldung vollständig ist. Anmeldeschluss war der 30.11.2026.
- [ ] Fachgebiet festlegen: Mathematik/Informatik oder Geo- und Raumwissenschaften. Es muss zur Anmeldung
      passen.
- [ ] Genauen Abgabetag für die schriftliche Arbeit bei der Wettbewerbsleitung erfragen (Januar 2027).
- [ ] Klären, wer euch betreut. Bis zur Abgabe könnt ihr höchstens zwei Betreuende angeben, sie müssen sich
      dafür selbst registrieren.
- [ ] Beim Hochladen alle Hilfen in der Liste angeben, auch die KI: welches Programm, wofür. **Euer
      Eigenanteil muss klar erkennbar sein, sonst kann die Arbeit ausgeschlossen werden.** Er ist auch das
      wichtigste Thema im Gespräch mit der Jury.
- [ ] Größe der Stellwand am Stand erfragen, bevor ihr die Plakate drucken lasst.

Die Formvorgaben sind am 24.12.2026 auf jugend-forscht.de geprüft, die Langfassung hält sie ein: höchstens
15 Seiten (Titelblatt, Projektüberblick, Inhaltsverzeichnis, Quellen und Unterstützungsleistungen zählen
nicht), Arial ab 10 pt, 1,5 Zeilen, PDF bis 30 MB, kein Anhang, keine Weblinks im Text. Erlaubt sind Links im
Quellenverzeichnis und zu eurer eigenen Karte.

## 2. Langfassung fertig schreiben

Am einfachsten in `docs/druck/langfassung.docx`, dort sind die offenen Stellen gelb. Wichtig: Danach ist die
Word-Datei die gültige Fassung. Wer weiter mit dem PDF-Skript arbeiten will, ändert stattdessen
`docs/langfassung.md`.

- [ ] Titelblatt: Namen, Schule, Fachgebiet.
- [ ] 1.1 Motivation: euer echter Anlass. Wenn es keinen gab, den Platzhalter löschen und nichts erfinden.
- [ ] 1.2 Hypothesen: nur eintragen, wenn ihr sie vor der Auswertung aufgeschrieben hattet, sonst löschen.
- [ ] 4.4 Eigene Zählung: Ergebnis eintragen oder den Platzhalter löschen (siehe Punkt 4).
- [ ] 5.3 Das Problem mit der Datei vom 25.11.2026 kurz beschreiben. Dazu: Was hat bei euch nicht geklappt?
      Wo habt ihr der KI widersprochen?
- [ ] 6 „Was wir gelernt haben“ in euren Worten.
- [ ] Unterstützungsleistungen: Betreuung, Schule, wer womit geholfen hat, wer das Design gemacht hat und
      womit, welche Teile des Textes von euch sind.
- [ ] Den ganzen Text in eure Sprache umschreiben und den Kasten „Entwurf 3“ löschen. Jeder von euch muss
      jeden Satz erklären können.
- [ ] Danach Seitenzahl und Inhaltsverzeichnis prüfen (in Word: Rechtsklick, „Felder aktualisieren“).

## 3. Quellen im Original lesen

Im Original geprüft und mit Seitenzahl eingetragen sind: Reanimationsregister 2025, Leitlinien 2025 (Fassung
für Laien), Notfallreform im Bundesgesetzblatt, Bundestagsdrucksache 21/6808, Entwurf des
Gesundheitsministeriums und die Schweizer Studie. Lest sie trotzdem selbst an, die Jury kann danach fragen.
Diese Angaben kennen wir nur aus Zusammenfassungen. Erst nach dem Lesen darf der Hinweis im Text weg:

- [ ] Studien in 2.4: Chan 2013, Sun 2016, ERC 2021, Stieglis 2020, AED-Netz.
- [ ] Preise in 4.6: Vorlage der Stadt Sulzburg lesen und mindestens zwei weitere Preise suchen.

## 4. Eigene Zählung vor Ort (euer stärkster eigener Beitrag)

Damit zeigt ihr mit eigenen Daten, wie viele Defis in den Karten fehlen. Gut geeignet ist die Stadt Wittlich:
18.754 Einwohner, aber nur ein eingetragener Defi.

Das Formular dafür ist fertig: `validation/begehung_wittlich.xlsx`.

- [ ] Im Blatt „Suchliste“ die 84 öffentlichen Orte ansehen oder dort nachfragen (Rathaus, Feuerwehr,
      Schulen, Banken, Apotheken, Supermärkte und so weiter) und „ja“ oder „nein“ eintragen.
- [ ] Weitere Orte prüfen, die auf der Liste fehlen: Krankenhaus, Bahnhof, Schwimmbad, Stadion, Betriebe.
- [ ] Jedes gefundene Gerät im Blatt „Funde“ eintragen: Koordinaten, Beschreibung, Zugang, Datum, Foto.
- [ ] Datei als `validation/surveys/bernkastel-wittlich_wittlich.xlsx` speichern und
      `python -m pipeline.cli validate --region bernkastel-wittlich` ausführen. Das Programm rechnet aus, wie
      viele eurer Funde auf der Karte stehen. Das Ergebnis kommt in Abschnitt 4.4.
- [ ] Wenn ihr nur einen Teil der Stadt schafft: im Text genau sagen, welchen.

## 5. Entscheidungen bestätigen

Die KI hat Vorschläge gemacht, entscheiden müsst ihr. Alle Begründungen stehen in
[`entscheidungen.md`](entscheidungen.md).

- [ ] 300 m als wichtigste Entfernung, Umwegfaktor 1,3 und Gehgeschwindigkeit 1,4 m/s.
- [ ] Am Tag zählen alle Geräte mit, bei denen kein Verbot eingetragen ist.
- [ ] Das Herzrisiko wird nur nach dem Alter gewichtet.
- [ ] Die Liste aus Traben-Trarbach zählt jetzt mit. Sprecht das mit Jonathan ab, denn Jonathan hatte sie
      bewusst noch nicht mitgezählt.
- [ ] Listen aus Traben-Trarbach, Moers und Düsseldorf („HERZSICHER“): Die Lizenz ist unklar. Mit Quelle
      behalten oder weglassen?
- [ ] Sicherheitstexte in der App lesen (112 zuerst, kein Notfall-Werkzeug), am besten mit jemandem vom
      Rettungsdienst oder DRK.

## 6. Website

- [ ] Minh: den Inhalt der Website-ZIP bei Netlify hochladen. Die Startseite ist jetzt die Deutschlandkarte.
- [ ] Auf euren eigenen Handys testen, vor allem „Mein Standort“ (geht nur über https).
- [ ] Mit eurer Lehrkraft klären, ob die Seite ein Impressum und eine Datenschutzerklärung braucht. Erklärt
      ist bisher nur, was mit dem Standort passiert.
- [ ] Wenn sich die Adresse ändert: QR-Code auf den Plakaten erneuern.

## 7. Plakate und Vortrag

- [ ] Texte durchsehen. Die Druckdateien mit eurer Schule habt ihr als PDF bekommen. Im öffentlichen Code
      steht nur `[Schule]`. Neu erzeugen: `python scripts/build_plakate.py --schule "Name der Schule"`.
- [ ] In A1 drucken lassen und vorher eine Probe in A4 ansehen.
- [ ] Laptop mit Karte und Quellcode an den Stand mitnehmen. Die Jury soll den Code ansehen können.
- [ ] Kurzvortrag üben. Jeder sollte erklären können: Wie rechnet das Programm die Entfernung aus? Warum
      300 m? Wie wählt es neue Orte? Woher wissen wir, dass Daten fehlen? Was hat die KI gemacht und was ihr?

## 8. KI-Protokoll

- [ ] In [`ki-protokoll.md`](ki-protokoll.md) die Platzhalter ausfüllen (ChatGPT, Jonathans Werkzeug, Design).
- [ ] In der Spalte „Geprüft durch“ steht noch überall „ausstehend“. Eintragen, wer was wirklich geprüft hat.
      Für den Anfang reichen drei Dinge: ein kleines Beispiel von Hand nachrechnen, zehn Defis auf der Karte
      mit der Quelle vergleichen, einen Vorschlag vor Ort ansehen.
