# Gestaltungsregeln „Defi-Lücke“

Grundlage ist der Designvorschlag des Teams vom 24.12.2026 („Ein Herz, dem eine Zelle fehlt“).
Status: umgesetzt, **vom Team zu bestätigen** (im Vorschlag steht „noch nicht beschlossen“).

**Die wichtigste Regel: Orange heißt immer „Hier fehlt etwas“.** Orange ist für Lücken und
Vorschläge reserviert, nie für Knöpfe, Links, Warnungen oder Schmuck. Rot gibt es nur für den
Hinweis auf die 112. Grün kommt nicht vor (zu nah am grün-weißen Defi-Schild, und Rot/Grün ist bei
Farbfehlsichtigkeit schwer zu trennen).

## Farben

| Name | Wert | Einsatz |
|---|---|---|
| Nachtblau | `#10263B` | Logo, Text, Kopfzeile, vorhandene Defis |
| Blau | `#14507F` | versorgt, Knöpfe, Links, Auswahl |
| Hellblau | `#E4EDF4` | Flächen, Hinweiskästen (mit nachtblauer Kante) |
| Orange | `#F26A1B` | nur Lücken und Vorschläge; darauf nachtblaue Schrift |
| Rot | `#C1121F` | nur der 112-Hinweis, weiße Schrift |
| Graublau | `#44586B` | Nebentext, Achsen |
| Kartengrund | `#F3F6F8` | Karte ohne Hintergrundkacheln, Seitenhintergrund |

Entfernung zum nächsten Defi (nah → fern): `#14507F` ≤ 100 m, `#3D7EB0` ≤ 200 m, `#7AA9CC`
≤ 300 m, `#B5CFE3` ≤ 500 m. Anteil erreichter Menschen je Gebiet (wenig → viel): `#F26A1B`,
`#F7B083`, `#DCE7F0`, `#7AA9CC`, `#14507F`; keine Angabe: `#C9D2DA`.

Im Code stehen die Werte in `web/src/tokens.css`, `web/src/brand.ts` und `pipeline/brand.py`.
Neue Farbwerte werden dort ergänzt, nicht verstreut im Code.

## Schrift

**Barlow** (600/700) für Logo, Überschriften, Knöpfe und große Zahlen, **Source Sans 3** (400/600)
für Text, Tabellen und Bedienung. Beide liegen im Projekt (Lizenz OFL 1.1), nichts wird von
fremden Servern geladen.

## Logo

Pixel-Herz auf 5 × 5 Feldern, eine Zelle ist orange. Dateien in `web/public/brand/`, erzeugt mit
`scripts/build_brand_assets.py`. Auf hellem Grund nachtblau, auf Nachtblau weiß, auf Orange
nachtblau mit weißer Zelle, einfarbig mit offener Zelle. Nicht verzerren, nicht umfärben, rundum
mindestens eine Zelle Abstand.

## Kartensprache

| Bedeutung | Zeichen |
|---|---|
| vorhandener Defi | nachtblaue Scheibe mit weißem Rand. Füllung zeigt den Zugang: voll = rund um die Uhr, halb = eingeschränkt, leer (Ring) = Zeiten unbekannt |
| versorgte Zelle | blaues Quadrat, je dunkler, desto näher |
| Lücke | weißes Quadrat mit orangem Rand: bewohnt, aber im gewählten Radius kein Defi |
| Vorschlag | oranges Quadrat mit weißem Rand und nachtblauer Nummer |
| Hinweis ohne Standort | feine nachtblaue Schraffur über dem Kreis |
| eigener Standort | blauer Punkt mit weißem Rand und hellblauem Hof |

## Form und Ton

- Kantig und ruhig: kleine Radien (4–6 px), feine Linien, viel Weißraum. Keine Verläufe, keine
  Emojis, keine Schmuck-Icons.
- Überschriften sagen die Aussage („Nur jeder zwölfte Mensch …“), nicht nur das Thema.
- Kurze, einfache Sätze. In Texten für alle heißt es „Defi“, in der Arbeit „AED“ (einmal erklärt).
- Zahlen deutsch formatiert (8,2 %, 1.562 m), immer mit Radius und Datenstand.
- Jede Seite trägt oben die rote Leiste: „Kein Notfall-Tool. Im Notfall 112 anrufen.“
- Barrierearm: Textkontrast mindestens 4,5 : 1, Bedienflächen mindestens 44 px, sichtbarer Fokus,
  Bedeutung nie nur über Farbe.

## Seitenrahmen der Web-App

| Datei | Inhalt | Eintrag in der Navigation |
|---|---|---|
| `index.html` | Deutschlandkarte (Startseite) | Karte |
| `kreis.html` | Analyse Landkreis Bernkastel-Wittlich | Kreisanalyse |
| `melden.html` | Fehlenden Defi in OpenStreetMap eintragen | Fehlenden Defi melden |
| `methodik.html` | Methode, Quellen, Grenzen, Datenschutz | Methodik und Grenzen |
| `deutschland.html` | Weiterleitung für alte Links | – |

Alle Seiten haben denselben Kopf (`src/shell.css`, `src/shell.ts`); `aria-current="page"` markiert
die aktive Seite:

```html
<a class="skip" href="#main">Zum Inhalt springen</a>
<div class="strip-112" role="note">Kein Notfall-Tool. Im Notfall <a href="tel:112">112</a> anrufen.</div>
<header class="shell">
  <a class="shell-brand" href="index.html"><img src="/brand/logo-invers.svg" alt="Defi-Lücke, zur Karte" width="180" height="32" /></a>
  <button class="shell-menu" type="button" aria-expanded="false" aria-controls="nav">Menü</button>
  <nav class="shell-nav" id="nav" aria-label="Hauptnavigation">
    <a href="index.html" aria-current="page">Karte</a>
    <a href="kreis.html">Kreisanalyse</a>
    <a href="melden.html">Fehlenden Defi melden</a>
    <a href="methodik.html">Methodik und Grenzen</a>
  </nav>
</header>
```

In den `<head>` jeder Seite gehören `<link rel="icon" href="/brand/favicon.svg" type="image/svg+xml" />`,
`<link rel="apple-touch-icon" href="/brand/apple-touch-icon.png" />` und
`<meta name="theme-color" content="#10263b" />`.
