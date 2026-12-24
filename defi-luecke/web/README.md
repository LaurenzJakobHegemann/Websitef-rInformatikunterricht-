# Defi-Lücke – Web-App

Statische Website (Vite, TypeScript, Leaflet). Sie lädt nur fertig berechnete Dateien aus der Pipeline.
Kein Backend, keine Cookies, keine Tracker, keine fremden Schriften. Von außen kommen nur die Kartenbilder
von `tile.openstreetmap.org` (Adresse in `src/config.ts`).

## Seiten

| Datei | Inhalt | Code |
|---|---|---|
| `index.html` | Deutschlandkarte (Startseite) | `src/national*.ts`, `cells.ts`, `hints.ts`, `national.css` |
| `kreis.html` | Kreisanalyse Bernkastel-Wittlich | `src/main.ts`, `nearby.ts`, `style.css` |
| `melden.html` | Fehlenden Defi eintragen | `src/page.ts`, `style.css` |
| `methodik.html` | Methode, Quellen, Grenzen, Datenschutz | `src/methodik.ts`, `page.ts`, `style.css` |
| `deutschland.html` | Weiterleitung für alte Links | – |

Alte Adressen `kreis.html#/melden` und `kreis.html#/methodik` leiten auf die eigenen Seiten weiter.

Gemeinsam: `tokens.css` (Farben, Schriften, Maße), `shell.css` und `shell.ts` (112-Leiste, Kopfzeile, Menü, Knöpfe),
`brand.ts` (Farben für Karte und SVG), `colors.ts` (Kartenzeichen und Farbstufen der Kreisseite), `format.ts` (Zahlen, Datum,
sicheres Erzeugen von HTML). Gestaltungsregeln: [`docs/design/README.md`](../docs/design/README.md).

## Befehle

```bash
npm install            # einmalig
npm run dev            # Entwicklungsserver
npm run build          # Typprüfung und Website nach dist/
npm run preview        # fertige Website lokal ansehen
npm run build:single   # Kreisanalyse als eine Datei, siehe unten
```

## Daten

| Ordner | Inhalt | Erzeugt von (im Ordner `defi-luecke/`) |
|---|---|---|
| `public/data/de/` | Deutschlandkarte, Quellen, Risikogewichte | `python -m pipeline.national build` |
| `public/data/bernkastel-wittlich/` | Kreisanalyse | `python -m pipeline.cli export-web --region bernkastel-wittlich` |

Wie ein neuer Datenstand entsteht, steht in der [Projekt-README](../README.md). Zahlen und Quellentabelle der Methodikseite kommen beim Laden aus `public/data/de/meta.json`. Fehlen Dateien, zeigt die Seite einen
Hinweis. Es gibt keine Beispieldaten.

## Veröffentlichen

`dist/` läuft mit relativen Pfaden auf jedem statischen Hoster, auch in einem Unterordner. Vor dem Build die Daten exportieren.

## Kreisanalyse als einzelne Datei

`npm run build:single` erzeugt `dist-single/defi-luecke.html` (rund 3 MB) mit Code, Schriften, Logo und allen Kreisdaten. Die Datei
öffnet sich per Doppelklick, auch vom USB-Stick und ohne Webserver. Ohne Internet fehlt nur der Kartenhintergrund. Die anderen
Seiten sind nicht enthalten, deshalb gibt es dort keine Navigation.
