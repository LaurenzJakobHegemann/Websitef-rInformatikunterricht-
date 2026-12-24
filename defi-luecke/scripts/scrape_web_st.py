"""Webrecherche AED-Standorte Sachsen-Anhalt (fünf Kreise), Stand 2026-12-24.

Quellseiten am 2026-12-24 direkt gelesen (verified=True); verified=False: Seite war gesperrt,
Angabe stammt nur aus dem Auszug der Websuche. Entfernt: Geräte, die die DRK-Meldung nur als
Eintrag in der Online-Karte (Definetz) nennt, und Funde, die die Quellseite nicht bestätigt.
"""

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data/raw/sources/web_st"
OUT = OUT_DIR / "web_st_2026-12-24.geojson"
CACHE = OUT_DIR / "nominatim_cache.json"
KREISE = ROOT / "web/public/data/de/kreise.geojson"
UA = "open-data-client/1.0"

DRK = "https://www.drk-wanzleben.de/aktuell/presse-service/meldung/lebensretter-hier-finden-buerger-defibrillatoren.html"
DRK2 = "https://www.drk-wanzleben.de/aktuell/presse-service/meldung/defis-gehen-ins-ganze-land.html"
KSK = "https://www.ksk-boerde.de/de/home/toolbar/filialen/kreissparkasse-boerde-"
KOET = "https://www.radiosaw.de/artikel/koethen-stadt-installiert-defibrillatoren"
SPK = "Ausstattungsmerkmal der Filiale laut Sparkassenseite"
DRKN = "Standort laut DRK KV Wanzleben; Zugänglichkeit nicht angegeben; der Artikel nennt Definetz als Webseite für Defi-Standorte"
LK = "Gebäude des Landkreises, laut Landkreis-Sprecherin mit Defibrillator; Zugänglichkeit nicht angegeben"

B, S, A = "15083", "15089", "15082"

# (AGS, Name, Gemeinde, Adresse, [Suchanfragen], Hinweis, URL, Datum)
FINDS = [
    (
        B,
        "Kreissparkasse Börde, Geschäftsstelle Haldensleben",
        "Haldensleben",
        "Hagenstraße 39, 39340 Haldensleben",
        None,
        SPK,
        KSK + "geschaeftsstelle-haldensleben-110114.html",
        None,
    ),
    (
        B,
        "Kreissparkasse Börde, Hauptgeschäftsstelle Oschersleben",
        "Oschersleben (Bode)",
        "Lindenstraße 17, 39387 Oschersleben",
        None,
        SPK,
        KSK + "hauptgeschaeftsstelle-oschersleben-21462.html",
        None,
    ),
    (
        B,
        "Kreissparkasse Börde, Geschäftsstelle Wanzleben",
        "Wanzleben-Börde",
        "Markt 14, 39164 Wanzleben-Börde",
        None,
        SPK,
        KSK + "geschaeftsstelle-wanzleben-5485.html",
        None,
    ),
    (
        B,
        "Kreissparkasse Börde, Geschäftsstelle Beendorf",
        "Beendorf",
        "Schulstraße 3, 39343 Beendorf",
        None,
        SPK,
        KSK + "geschaeftsstelle-beendorf-35437.html",
        None,
    ),
    (
        B,
        "Kreissparkasse Börde, Geschäftsstelle Wolmirstedt",
        "Wolmirstedt",
        "Bahnhofstraße 39, 39326 Wolmirstedt",
        None,
        SPK,
        KSK + "geschaeftsstelle-wolmirstedt-110133.html",
        None,
    ),
    (
        B,
        "Wobau, Bahnhofsgebäude Haldensleben",
        "Haldensleben",
        "Bahnhofsplatz 2, 39340 Haldensleben",
        None,
        "in den Räumlichkeiten der Wobau",
        DRK2,
        "2026-09-22",
    ),
    (
        B,
        "Milchhof Helming (Betriebsgelände)",
        "Gröningen",
        "Am Dalldorfer Weg 23, 39397 Gröningen",
        ["Helming Milchhof, Gröningen", "Milchhof, Am Dalldorfer Weg, Gröningen"],
        "Betriebsgelände; " + DRKN,
        DRK2,
        "2026-09-22",
    ),
    (
        B,
        "DRK-Begegnungsstätte Kroppenstedt",
        "Kroppenstedt",
        "Am Turnplatz 1, 39397 Kroppenstedt",
        ["DRK, Kroppenstedt"],
        "in der DRK-Begegnungsstätte",
        DRK2,
        "2026-09-22",
    ),
    (
        B,
        "Reha- und Gesundheitssportverein Barleben",
        "Barleben",
        "Breiteweg 156, 39179 Barleben",
        None,
        "im Vereinsgebäude; " + DRKN,
        DRK,
        "2026-03-31",
    ),
    (
        B,
        "Freibad Wolmirstedt",
        "Wolmirstedt",
        "Freibad Wolmirstedt",
        ["Freibad Wolmirstedt", "swimming pool, Wolmirstedt"],
        "im Freibad; " + DRKN,
        DRK,
        "2026-03-31",
    ),
    (
        B,
        "DRK-Begegnungsstätte Wanzleben",
        "Wanzleben-Börde",
        "Lindenpromenade 14, 39164 Wanzleben-Börde",
        None,
        DRKN,
        DRK,
        "2026-03-31",
    ),
    (
        B,
        "Landratsamt Börde, Haldensleben",
        "Haldensleben",
        "Bornsche Straße 2, 39340 Haldensleben",
        None,
        LK,
        DRK,
        "2026-03-31",
    ),
    (
        B,
        "Landratsamt Börde, Oschersleben",
        "Oschersleben (Bode)",
        "Triftstraße 9-10, 39387 Oschersleben",
        ["Triftstraße 9, 39387 Oschersleben"],
        LK,
        DRK,
        "2026-03-31",
    ),
    (
        B,
        "Landkreis Börde, Verwaltungsgebäude Kronesruhe",
        "Haldensleben",
        "Kronesruhe 8, 39340 Haldensleben",
        None,
        LK,
        DRK,
        "2026-03-31",
    ),
    (
        B,
        "Feuerwehrtechnische Zentrale Oschersleben",
        "Oschersleben (Bode)",
        "Feuerwehrtechnische Zentrale, Oschersleben",
        None,
        LK,
        DRK,
        "2026-03-31",
    ),
    (
        S,
        "Rathaus Schönebeck",
        "Schönebeck (Elbe)",
        "Markt 1, 39218 Schönebeck (Elbe)",
        None,
        "Eingangsbereich links neben der Rathaustür, alarmgesicherter Wandschrank; nur während der Öffnungszeiten (freitags bis 14 Uhr)",
        "https://www.radiosaw.de/artikel/schoenebeck-leben-retten-mit-einschraenkungen",
        "2024-12-17",
    ),
    (
        S,
        "Hegersporthalle Calbe",
        "Calbe (Saale)",
        "Große Angergasse 5, 39240 Calbe (Saale)",
        ["Große Angergasse 5, Calbe", "Hegersporthalle, Calbe"],
        "steht in der Calbenser Sporthalle",
        "https://www.handball-calbe.de/aktuell/8907/",
        "2021",
    ),
    (
        A,
        "Rathaus Köthen",
        "Köthen (Anhalt)",
        "Marktstraße 1-3, 06366 Köthen (Anhalt)",
        ["Marktstraße 1, 06366 Köthen", "Rathaus, Köthen"],
        "öffentlicher, ausgeschilderter Defibrillator der Stadt",
        KOET,
        "2026-03-03",
    ),
    (
        A,
        "Einwohnermeldeamt Köthen",
        "Köthen (Anhalt)",
        "Wallstraße 1-5, 06366 Köthen (Anhalt)",
        ["Wallstraße 1, 06366 Köthen", "Wallstraße 5, 06366 Köthen"],
        "öffentlicher, ausgeschilderter Defibrillator der Stadt",
        KOET,
        "2026-03-03",
    ),
    # entfernt: Quelle (volksstimme.de) untersagt automatisierte Zugriffe per robots.txt
    #     ("15086", "Roland-Gymnasium Burg", "Burg", "Roland-Gymnasium, Burg", ["Roland-Gymnasium, Burg", "Gymnasium Roland, 39288 Burg"], "je ein Gerät im Schulgebäude und in der Sporthalle (Stand 2017)", "https://www.volksstimme.de/lokal/burg/intelligente-helfer-fur-den-ernstfall-852972", "2017-09-20"),
]

# Genannte, aber nicht eindeutig verortbare Geräte (nur für die Zählung)
UNLOCATABLE = [
    (A, "Köthen, öffentliche Toiletten auf 'dem Friedhof' (Friedhof nicht genannt)", 1),
    (A, "Bitterfeld, Durchgang am Marktplatz (keine Hausnummer, Amtsblatt 2012)", 1),
    ("15086", "Burg/Möser/Körbelitz, weitere Einrichtungen (nicht namentlich)", 2),
]

# Anschrift laut Nominatim-Treffer (die Quelle nennt nur das Gebäude)
ADDRESS_OUT = {
    "Feuerwehrtechnische Zentrale Oschersleben": "Schermcker Winkel 3, 39387 Oschersleben (Bode)",
    "Roland-Gymnasium Burg": "Brüderstraße 46, 39288 Burg",
}

# Quellseiten, die nicht gelesen werden konnten
UNREAD = {"https://www.handball-calbe.de/aktuell/8907/"}

OK_TYPES = {
    "building",
    "amenity",
    "leisure",
    "office",
    "shop",
    "tourism",
    "club",
    "craft",
    "emergency",
    "healthcare",
}


def geocode(query: str, cache: dict) -> list:
    if query not in cache:
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
            {"format": "jsonv2", "addressdetails": 1, "limit": 1, "countrycodes": "de", "q": query}
        )
        time.sleep(1.1)
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30
        ) as resp:
            cache[query] = json.load(resp)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return cache[query]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    kreise = {
        f["properties"]["ags"]: shape(f["geometry"])
        for f in json.loads(KREISE.read_text(encoding="utf-8"))["features"]
    }
    features = []
    for ags, name, gem, adr, queries, note, url, date in FINDS:
        for q in [adr] + (queries or []):
            hits = geocode(q, cache)
            if not hits:
                continue
            h = hits[0]
            kind = h.get("type") if h.get("type") == "house" else h.get("addresstype")
            pt = Point(float(h["lon"]), float(h["lat"]))
            m = re.search(r"\b\d{5}\b", adr)
            plz_ok = not m or h.get("address", {}).get("postcode") == m.group()
            if (kind == "house" or kind in OK_TYPES) and plz_ok and kreise[ags].contains(pt):
                features.append(
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [pt.x, pt.y]},
                        "properties": {
                            "defibrillator_location": name,
                            "address": ADDRESS_OUT.get(name, adr),
                            "municipality": gem,
                            "access_note": note,
                            "source_url": url,
                            "source_date": date,
                            "verified": url not in UNREAD,
                            "geocoder": "Nominatim",
                            "geocode_type": f"{h.get('category')}/{h.get('type')}",
                        },
                    }
                )
                print("OK ", ags, name, "|", q, "|", h.get("display_name"))
                break
            print("?? ", name, "|", q, "|", kind, h.get("display_name"))
        else:
            print("VERWORFEN", ags, name)
    OUT.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=1
        ),
        encoding="utf-8",
    )
    print(
        f"{len(features)} von {len(FINDS)} geschrieben; nicht verortbar: {sum(n for *_, n in UNLOCATABLE)}"
    )


if __name__ == "__main__":
    main()
