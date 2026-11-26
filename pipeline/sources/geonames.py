import zipfile

from ..core import profile
from ..core.source import Source, SourceInfo

CITIES_URL = "https://download.geonames.org/export/dump/cities15000.zip"
CITIES_FILE = "cities15000.zip"
POSTAL_URL = "https://download.geonames.org/export/zip/DE.zip"
POSTAL_FILE = "DE.zip"


def _lines(path, member):
    with zipfile.ZipFile(path) as z, z.open(member) as f:
        for raw in f:
            line = raw.decode("utf-8").rstrip("\r\n")
            if line:
                yield line.split("\t")


class GeoNames(Source):
    info = SourceInfo(
        id="geonames",
        title="GeoNames: Orte ab 15.000 Einwohnern und Postleitzahlen",
        publisher="GeoNames (unxos GmbH)",
        homepage="https://www.geonames.org/",
        license="Creative Commons Attribution 4.0 (laut geonames.org/export und readme.txt der Postleitzahl-Datei)",
        description="cities15000: Name, ASCII-Name, Koordinaten und Einwohner. Postleitzahlen (DE.zip): Ort, "
        "Kreisschlüssel (Spalte admin code 3) und Koordinaten.",
        used_for=["Ortskoordinaten", "Größter Ort je Kreis (Namensabgleich)"],
    )

    def fetch(self, force=False):
        self.download(CITIES_URL, CITIES_FILE, force=force, expect_binary=True)
        self.download(POSTAL_URL, POSTAL_FILE, force=force, expect_binary=True)

    def process(self):
        country = profile.get().country
        cities = []
        # Spalten laut GeoNames-Dokumentation: 1 name, 2 asciiname, 4 latitude, 5 longitude, 8 country code, 14 population
        for c in _lines(self.raw_dir / CITIES_FILE, "cities15000.txt"):
            if c[8] != country:
                continue
            cities.append({"name": c[1], "asciiname": c[2], "lon": float(c[5]), "lat": float(c[4]),
                           "population": int(c[14]) if c[14] else None})
        postal = []
        # Spalten laut readme.txt: country, postal code, place name, admin 1 (name, code), admin 2, admin 3, lat, lon, accuracy
        for c in _lines(self.raw_dir / POSTAL_FILE, f"{country}.txt"):
            if c[0] != country:
                continue
            ags = c[8].strip()
            postal.append({"plz": c[1], "ort": c[2], "kreis_ags": ags.zfill(5) if ags else None,
                           "lon": float(c[10]), "lat": float(c[9])})
        return {"vintage": "GeoNames cities15000 und Postleitzahlen DE", "_files": [CITIES_FILE, POSTAL_FILE],
                "cities": cities, "postal": postal}
