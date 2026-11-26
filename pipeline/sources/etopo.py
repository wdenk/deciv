import csv

from ..core import profile
from ..core.source import Source, SourceInfo

# ETOPO1 (1 Bogenminute) über NOAA ERDDAP. Fenster und Schrittweite kommen aus dem Profil (bbox_lonlat,
# etopo_stride). Mit Schrittweite 1 kann ERDDAP die Antwort begrenzen, deshalb wird das Fenster in
# Breitenbänder geteilt; an den Bandgrenzen liegen Zeilen doppelt (beide Enden sind eingeschlossen) und
# werden beim Einlesen verworfen.
ENDPOINT = "https://coastwatch.pfeg.noaa.gov/erddap/griddap/etopo180.csv"


def band_urls(bbox: tuple, stride: int, band_deg: float = 2.0) -> list[tuple[str, str]]:
    """Abruf-URL und Dateiname je Breitenband (lon_min, lat_min, lon_max, lat_max)."""
    lon0, lat0, lon1, lat1 = (float(v) for v in bbox)
    out = []
    south = lat0
    while south < lat1:
        north = min(south + band_deg, lat1)
        url = f"{ENDPOINT}?altitude%5B({south}):{stride}:({north})%5D%5B({lon0}):{stride}:({lon1})%5D"
        out.append((url, f"etopo_lat{south}_{north}_lon{lon0}_{lon1}_stride{stride}.csv"))
        south = north
    return out


def _bands():
    p = profile.get()
    return band_urls(p.bbox_lonlat, p.etopo_stride)


class Etopo(Source):
    info = SourceInfo(
        id="etopo",
        title="ETOPO1 globales Reliefmodell",
        publisher="NOAA National Centers for Environmental Information (über ERDDAP)",
        homepage="https://www.ncei.noaa.gov/products/etopo-global-relief-model",
        license="Gemeinfrei (Werk der US-Regierung); nicht geprüft",
        description="Geländehöhe und Meerestiefe in 1 Bogenminute (rund 1,8 km). Das Relief jedes Hexfelds "
        "(flach, Hügel, Gebirge, Gipfel) ergibt sich aus Mittelwert und Streuung der Landpunkte darin.",
        used_for=["Relief (Hügel, Gebirge)", "Schummerung", "Meerestiefe"],
    )

    def fetch(self, force=False):
        for url, name in _bands():
            self.download(url, name, force=force)

    def process(self):
        lat, lon, alt, seen = [], [], [], set()
        files = _bands()
        for _, name in files:
            with open(self.raw_dir / name, newline="") as f:
                rows = csv.reader(f)
                next(rows), next(rows)  # Kopfzeile + Einheiten
                for la, lo, al in rows:
                    if al == "NaN":
                        continue
                    key = (round(float(la), 4), round(float(lo), 4))
                    if key in seen:
                        continue
                    seen.add(key)
                    lat.append(key[0])
                    lon.append(key[1])
                    alt.append(int(float(al)))
        return {
            "vintage": f"ETOPO1, 1 Bogenminute, Schrittweite {profile.get().etopo_stride}",
            "_files": [name for _, name in files],
            "lat": lat,
            "lon": lon,
            "alt": alt,
        }
