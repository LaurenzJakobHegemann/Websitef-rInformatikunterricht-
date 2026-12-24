"""Webrecherche Defi-Standorte: Herne, Bottrop, Hamm, Hagen, Salzgitter, Delmenhorst.

Delmenhorst: Standortliste der Stadt selbst gelesen (verified=true); Hausnummern der
Sporthallen aus dem Energiebericht 2022 der Stadt. Alle anderen Einträge stammen nur aus
Suchmaschinen-Auszügen (verified=false): hammwiki.info antwortete mit 403, zu
laienreanimationkannjeder.de brach die Verbindung ab, die Herner Meldung war auf herne.de
nicht auffindbar, die übrigen Seiten waren nicht freigegeben. Salzgitter: kein Fund.

Aufruf: .venv/bin/python scripts/scrape_web_staedte.py
"""

import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data/raw/sources/web_staedte"
OUT = OUT_DIR / "web_staedte_2026-12-24.geojson"
CACHE = OUT_DIR / "nominatim_cache.json"
UA = "open-data-client/1.0"
AGS = {
    "Herne": "05916",
    "Bottrop": "05512",
    "Hamm": "05915",
    "Hagen": "05914",
    "Salzgitter": "03102",
    "Delmenhorst": "03401",
}
# Kein road/city/postcode: nur hausgenaue Treffer
BAD_TYPES = {
    "city",
    "town",
    "village",
    "suburb",
    "quarter",
    "neighbourhood",
    "road",
    "residential",
    "postcode",
    "city_district",
    "borough",
    "hamlet",
    "county",
    "park",
}

DEL = "https://www.delmenhorst.de/leben/soziales/defibrillatoren.php"
HER = "https://www.radioherne.de/artikel/heute-ist-restart-a-heart-day-2783154"
HERP = (
    "https://www.piraten-herne.de/piraten-wirken-herner-piraten-begruessen-schnelle-"
    "umsetzung-bei-defibrillatoren/"
)
HW = "https://hammwiki.info/wiki/"
HWK = HW + "Kategorie:Defibrillatoren"
SPH = "https://www.sparkasse-hamm.de/de/home/toolbar/filialen/sparkasse-hamm-"
BY_NAME = "Adresse nicht in der Quelle, über den Gebäudenamen geokodiert"
NO_TIME = "Zugänglichkeit in der Quelle nicht angegeben"

# (Gemeinde, Name, Adresse bzw. None, Zugänglichkeit, Quelle, Datum, Suchanfrage oder None)
FINDS = []


def add(city, name, address, note, url, date=None, query=None):
    FINDS.append((city, name, address, note, url, date, query))


# Delmenhorst: Standortliste der Stadt
for name, address, note in [
    ("Städtische Galerie Haus Coburg", "Fischstraße 30", "Kassenbereich"),
    ("Stadion Delmenhorst", "Düsternortstraße 55", "Hauptgebäude"),
    ("Theater Kleines Haus", "Max-Planck-Straße 4", NO_TIME),
    ("Berufsfeuerwehr", "Rudolf-Königer-Straße 35", NO_TIME),
    ("City-Center", "Lange Straße 1a", "Bürgerbüro EG, Gewerbeservice 1. OG, Gesundheit 3. OG"),
    ("Stadtbücherei", "Lange Straße 1a", "Eingangsbereich"),
    ("Rathaus", "Rathausplatz 1", "Erdgeschoss"),
    ("Volkshochschule", "Am Turbinenhaus 11", NO_TIME),
    ("GraftTherme", "Am Stadtbad 2", "Sauna, Sportbereich, Kasse"),
    ("Stadthaus", "Am Stadtwall 1", "Eingangsbereich im Übergangsbereich"),
    ("Markthalle", "Rathausplatz 2", "Aufgang zu den WCs"),
    ("Musikschule", "Schulstraße 19", "Eingangsbereich neben der Treppe"),
    ("Nordwestdeutsches Museum für IndustrieKultur", "Am Turbinenhaus 10", "Fabrikmuseum"),
    ("Integrierte Gesamtschule", "Pestalozziweg 88", "Verwaltungsbereich"),
    ("DLRG-Vereinsheim", "Am Stadtbad 4", NO_TIME),
    ("Familienzentrum", "Breslauer Straße 41", NO_TIME),
    ("Betriebsärztlicher Dienst", "Cramerstraße 177", NO_TIME),
    ("Kita Moorkamp", "Moorkampstraße 30", NO_TIME),
    ("Kita Schreberstraße", "Schreberstraße 10", NO_TIME),
    ("Volksbank Delmenhorst-Schierbrok", "Mühlenstraße 146", NO_TIME),
    ("Inkoop Verbrauchermarkt", "Oldenburger Straße 74", "Kassenbereich"),
    ("Praxis für Ergotherapie (Neuberger)", "Hasporter Damm 127", "Praxisräume"),
    ("Schaar-Haus", "Bremer Straße 14", NO_TIME),
    ("Stadthaus II", "Hans-Böckler-Platz 16", "Eingangsbereich/Treppenhaus"),
]:
    add("Delmenhorst", name, address, note, DEL)
# Hausnummer in OSM nicht gefunden: Zweitversuch über den Gebäudenamen
RETRY = {
    "Stadthaus": "Stadthaus, Delmenhorst",
    "Nordwestdeutsches Museum für IndustrieKultur": "Nordwestdeutsches Museum für IndustrieKultur, Delmenhorst",
}
FINDS[:] = [f[:6] + (RETRY.get(f[1], f[6]),) for f in FINDS]
# Sporthallen: Stadtliste nennt nur die Straße; Hausnummer aus dem Energiebericht 2022
# https://www.delmenhorst.de/vv/oe/fb60/index.php.media/108220/Energiebericht_2022.pdf
for street, address in [
    ("Am Stadtbad", "Am Stadtbad 1"),
    ("Uhlandstraße", "Uhlandstraße 2"),
    ("Am Stadion", "Düsternortstraße 57B"),
    ("Blücherweg", None),
    ("Stubbenweg", "Stubbenweg 3"),
    ("Annenweg", "Annenweg 24"),
    ("Am Wehrhahn", "Am Wehrhahn 6"),
    ("Pestalozziweg", "Pestalozziweg 88"),
    ("Rosenstraße", "Rosenstraße 11"),
]:
    note = (
        "Sporthalle; Hausnummer aus Energiebericht 2022 der Stadt"
        if address
        else "Sporthalle; keine Hausnummer gefunden"
    )
    add("Delmenhorst", f"Sporthalle {street}", address or street, note, DEL)
# StadtWerkegruppe: ohne Hausnummer, Versuch über den Namen
for name, query in [
    ("StadtWerke Verwaltungsgebäude Fischstraße", "StadtWerke, Fischstraße, Delmenhorst"),
    ("Wasserwerk Annenheide", "Wasserwerk Annenheide, Delmenhorst"),
    ("Kläranlage, altes Betriebsgebäude", "Kläranlage altes Betriebsgebäude, Delmenhorst"),
    ("StadtWerke ServiceCenter Lange Straße", "ServiceCenter StadtWerke, Delmenhorst"),
]:
    add("Delmenhorst", name, None, BY_NAME, DEL, query=query)

# Herne: städtische Standorte (Meldung zum Restart a Heart Day, Jahr unbekannt)
for name, address in [
    ("Rathaus Herne", "Friedrich-Ebert-Platz 2"),
    ("Rathaus Wanne (Gesundheitsamt)", "Rathausstraße 6"),
    ("Technisches Rathaus", "Langekampstraße 36"),
    ("Verwaltungsgebäude Ludwigstraße", "Ludwigstraße 24"),
    ("Verwaltungsgebäude Freiligrathstraße", "Freiligrathstraße 12"),
    ("Straßenverkehrsamt", "Südstraße 8"),
    ("Kulturzentrum", "Willi-Pohlmann-Platz 1"),
]:
    add(
        "Herne",
        name,
        address,
        f"Städtisches Gebäude, {NO_TIME}; Stand unsicher, teils abweichend: {HERP}",
        HER,
    )
add(
    "Herne",
    "Flottmann-Hallen",
    None,
    f"{NO_TIME}; {BY_NAME}",
    HERP,
    query="Flottmann-Hallen, Herne",
)
add(
    "Herne",
    "Minizoo Revierpark Gysenberg",
    None,
    f"Notfallkoffer mit Defibrillator im Eingangsbereich (seit 2018); {BY_NAME}",
    "https://www.halloherne.de/artikel/notfallkoffer-am-minizoo-im-gysenberg-31606.htm",
    query="Streichelzoo Gysenberg, Herne",
)

# Bottrop
add(
    "Bottrop",
    "Sparkasse Kunden-Center Stadtmitte",
    "Pferdemarkt 8",
    NO_TIME,
    "https://www.sparkasse-bottrop.de/de/home/toolbar/filialen/"
    "sparkasse-bottrop-kunden-center-stadtmitte-101611.html",
)
add(
    "Bottrop",
    "Kreuzkampkapelle",
    None,
    f"Notfallkoffer mit Defibrillator im Eingangsbereich (2021); {BY_NAME}",
    "https://www.alt-katholisch.de/unsere-gemeinden/gemeinde-bottrop-startseite/aktuelles-neu/"
    "rueckblicke/rueckblick-2021/",
    query="Kreuzkampkapelle, Bottrop",
)

# Hamm
add(
    "Hamm",
    "Sparkasse Hauptstelle Mitte",
    "Weststraße 5",
    NO_TIME,
    SPH + "hauptstelle-hamm-mitte-107432.html",
    query="Weststraße 5, 59065 Hamm",
)
add(
    "Hamm",
    "Sparkasse Bockum-Hövel",
    "Hohenhöveler Straße 33",
    NO_TIME,
    SPH + "geschaeftsstelle-bockum-hoevel-15971.html",
)
add(
    "Hamm",
    "Allee-Center",
    "Richard-Matthaei-Platz 1",
    "Center Mo-Sa 10:00-20:00 Uhr, sonntags geschlossen",
    "https://www.allee-center-hamm.de/services/defibrillator-s10019/",
)
add(
    "Hamm",
    "Technisches Rathaus",
    "Gustav-Heinemann-Straße 10",
    "EG - Haupteingang",
    HW + "Technisches_Rathaus",
)
add("Hamm", "Friedensschule", "Marker Allee 20", "Sporthalle", HW + "Friedensschule")
add("Hamm", "Polizeipräsidium", "Grünstraße 10", NO_TIME, HWK)
for name, note, url, query in [
    ("Zentralhallen", "Veranstaltungshalle", HW + "Zentralhallen_Hamm", "Zentralhallen, Hamm"),
    ("Kurhaus Bad Hamm", "Foyer", HW + "Kurhaus_Bad_Hamm", "Kurhaus Bad Hamm, Hamm"),
    ("Maximare", "Sanitätsraum", HW + "Maximare", "Maximare, Hamm"),
    (
        "Berufsförderungswerk",
        "Beim Pförtner",
        HW + "Berufsf%C3%B6rderungswerk_Hamm_GmbH",
        "Berufsförderungswerk, Hamm",
    ),
    ("Mercure Hotel", "Rezeption", HWK, "Mercure Hotel, Hamm, Westfalen"),
    (
        "Märkisches Gymnasium",
        "Während der Öffnungszeiten",
        HW + "M%C3%A4rkisches_Gymnasium",
        "Märkisches Gymnasium, Hamm",
    ),
    ("Polizeiwache Bockum-Hövel", "bei den Wachbeamten", HWK, "Polizeiwache Bockum-Hövel, Hamm"),
    ("Heinrich-von-Kleist-Forum", NO_TIME, HWK, "Heinrich-von-Kleist-Forum, Hamm"),
    ("Hauptbahnhof", NO_TIME, HWK, "Hamm (Westf) Hauptbahnhof"),
    ("Maximilianpark", NO_TIME + " (Gelände)", HWK, "Maximilianpark, Hamm"),
]:
    add("Hamm", name, None, f"{note}; {BY_NAME}", url, query=query)
# Weitläufiges Gelände ohne Angabe zum Gerät: nicht hausgenau
TOO_LARGE = {"Maximilianpark"}

# Hagen
LRKJ = "https://www.laienreanimationkannjeder.de/"
add(
    "Hagen",
    "Amtshaus Boele",
    "Schwerter Straße 168",
    NO_TIME,
    LRKJ + "2025/10/16/amtshaus-in-hagen-boele-ist-herzsicher/",
    "2025-10-16",
)
add(
    "Hagen",
    "Kiosk am Bismarckturm",
    None,
    f"während der Öffnungszeiten des Kiosks; {BY_NAME}",
    LRKJ + "2026/06/05/ein-weiterer-defibrillator-fuer-hagen/",
    "2026-06-05",
    query="Bismarckturm, Hagen, Westfalen",
)


def main():
    districts = json.loads((ROOT / "web/public/data/de/kreise.geojson").read_text("utf-8"))
    polygons = {f["properties"]["ags"]: shape(f["geometry"]) for f in districts["features"]}
    cache = json.loads(CACHE.read_text("utf-8")) if CACHE.exists() else {}
    features, rejected = [], []
    for city, name, address, note, url, date, query in FINDS:
        q = query or f"{address}, {city}"
        if q not in cache:
            params = urlencode(
                {"format": "jsonv2", "addressdetails": 1, "limit": 1, "countrycodes": "de", "q": q}
            )
            request = Request(
                "https://nominatim.openstreetmap.org/search?" + params, headers={"User-Agent": UA}
            )
            with urlopen(request, timeout=30) as response:
                cache[q] = json.load(response)
            CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), "utf-8")
            time.sleep(1.1)
        hit = cache[q][0] if cache[q] else None
        kind = (hit or {}).get("addresstype") or (hit or {}).get("type")
        if (
            not hit
            or name in TOO_LARGE
            or kind in BAD_TYPES
            or hit.get("category") == "highway"
            or not polygons[AGS[city]].contains(Point(float(hit["lon"]), float(hit["lat"])))
        ):
            rejected.append((city, name, q, kind))
            continue
        if address is None:  # Anschrift aus dem Nominatim-Treffer
            a = hit.get("address", {})
            address = " ".join(x for x in (a.get("road"), a.get("house_number")) if x)
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(hit["lon"]), float(hit["lat"])],
                },
                "properties": {
                    "verified": url == DEL,
                    "defibrillator_location": name,
                    "address": f"{address}, {city}".lstrip(", "),
                    "municipality": city,
                    "source_url": url,
                    "access_note": note
                    + (
                        "; Quellseite selbst gelesen (2026-12-24)"
                        if url == DEL
                        else "; nur Suchauszug, Quellseite nicht gelesen"
                    ),
                    "source_date": date,
                    "geocoder": "Nominatim",
                    "geocode_type": kind,
                },
            }
        )
        print("OK ", city, "|", name, "|", kind, "|", hit["display_name"][:110])
    OUT.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=1
        ),
        "utf-8",
    )
    for row in rejected:
        print("REJ", *row, sep=" | ")
    for city in AGS:
        total = sum(f[0] == city for f in FINDS)
        ok = sum(f["properties"]["municipality"] == city for f in features)
        print(f"{city}: {total} Funde, {ok} hausgenau, {total - ok} verworfen")


if __name__ == "__main__":
    main()
