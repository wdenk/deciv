"""Regionsprofil: Gebiet, Projektion, Maßstab, Schwellen und aktive Module/Quellen einer Karte.

Entwurf §6.1, Übersicht §5.1 (Gerüst P1, vollständig seit P2a).
Das Profil wird über die Umgebungsvariable EUCIV_PROFILE gewählt (Standard "de");
`python -m pipeline … --profile X` setzt sie vor dem Import der Registries.
Abgeschaltete Module und Quellen werden von der Discovery übersprungen,
bevor sie importiert werden, und nicht gelöscht.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

ENV = "EUCIV_PROFILE"


@dataclass(frozen=True)
class Relief:
    """Schwellen der Reliefklassen (Hügel, Gebirge, Gipfel, Talböden); kalibriert P3d."""

    hills_std_m: float
    mountains_std_m: float
    mountains_mean_m: float
    peaks_mean_m: float
    valley_min_samples: int
    valley_low_share: float
    valley_max_alt_m: float
    valley_span_m: float


@dataclass(frozen=True)
class Profile:
    """Alle gebietsabhängigen Werte einer Karte (Übersicht §5.1).

    Abgeleitete Größen (margin_km, raster_step_km, label_km, cluster_min_mw)
    folgen dem Hexradius, sodass dataclasses.replace(DE, radius_km=…) stimmige Werte liefert.
    """

    id: str
    country: str
    nuts_version: int
    radius_km: float
    margin_factor: float
    # Lage des Hexrasters (P10d): Punkt der Projektionsebene (km, y nach oben), auf dem eine Hexmitte einer geraden
    # Zeile liegt. Der Kartenursprung rastet auf dieses Gitter ein; der Rand fügt nur ganze Zeilen und Spalten hinzu.
    grid_anchor_km: tuple[float, float]
    projection: str
    projection_epsg: int
    projection_params: dict
    bbox_lonlat: tuple
    # Äußerste Punkte des Landes (lon_min, lat_min, lon_max, lat_max); daraus und aus dem Rand folgt das Abrufgebiet
    # der Landbedeckung (sources/worldcover.window). None: das Quellfenster bbox_lonlat gilt (P10d, aus worldcover).
    country_bbox_lonlat: tuple | None
    gisco_scale: str  # GISCO-Maßstab der Kreis-, Landes- und Auslandsumrisse ("01M", "03M", "10M", …; P10c)
    etopo_stride: int
    coast_depth_m: float
    relief: Relief
    urban_min_pct: int
    river_max_rank: int
    capital: str
    # Die Landeshauptstädte (P10d): (NUTS-3-Code des Kreises, in dem sie liegt, Ortsname), je Land eine. cities.py prüft
    # jede gegen eurostat_lau (genau eine Gemeinde dieses Namens im Kreis) und setzt `state_capital`.
    state_capitals: tuple
    plant_min_mw: dict
    cluster_min_base_mw: dict
    # Korrekturrunde 1 (P10d): Typ → MW mit Koordinate, ab denen ein Land mindestens ein Symbol dieses Typs zeigen soll
    # (resources.check WARN sonst); die Bündelschwelle ist so gewählt, dass das in `de` gilt.
    cluster_state_min_mw: dict
    airport_classes: tuple
    county_banners: bool
    lenses: tuple
    disabled: tuple[str, ...]
    disabled_sources: tuple[str, ...]
    terms: dict
    art: dict
    web: dict
    # Check points of world.check() (Entwurf §6.14, P3d). Empty tuples = nothing to check for this profile.
    calibration_relief: tuple = ()  # ((name, lon, lat, "flat" | "hills+" | "mountains+"), ...)
    calibration_urban: tuple = ()  # ((name, lon, lat), ...): city centres whose hex should be urban
    lowland_states: tuple = ()  # ISO abbrs of Länder whose land hexes should be almost all flat

    @property
    def margin_km(self) -> float:
        return self.margin_factor * self.radius_km

    @property
    def raster_step_km(self) -> float:
        return self.radius_km / 12

    @property
    def label_km(self) -> tuple[float, float]:
        # gerundet, damit z. B. 0.56 * 25 als 14.0 und nicht als 14.000000000000002 erscheint
        return (round(0.56 * self.radius_km, 9), round(4.4 * self.radius_km, 9))

    @property
    def cluster_min_mw(self) -> dict[str, int]:
        scale = (self.radius_km / 25) ** 2
        return {k: round(v * scale) for k, v in self.cluster_min_base_mw.items()}

    def in_area(self, code: str) -> bool:
        """True, wenn der NUTS-/GISCO-Code zum Gebiet des Profils gehört."""
        return code.startswith(self.country)

    def web_dict(self) -> dict:
        """Der Teil des Profils, den das Web liest (world.json → profile)."""
        return {
            "id": self.id,
            "radius": self.radius_km,
            "disabled": list(self.disabled),
            "terms": dict(self.terms),
            "art": dict(self.art),
            "web": dict(self.web),
        }


DE = Profile(
    id="de",
    country="DE",
    nuts_version=2024,
    radius_km=8.0,
    # 20·R = 160 km Datenrand (P10c, docs/research/raster-umbau.md): Nachbarländer laufen breiter aus.
    margin_factor=20.0,
    # Der Ursprung, den der 160-km-Rand bis P10c ergab (Länderbox − 160 km): die Rasterlage von P10c bleibt, ein
    # anderer Rand verschiebt sie nicht mehr (P10d; Kalibrierpunkte in dieser Lage geprüft).
    grid_anchor_km=(3871.6162664362396, 3710.094456892732),
    projection="laea",
    projection_epsg=3035,
    projection_params={"lat0": 52.0, "lon0": 10.0, "false_easting": 4321000.0,
                       "false_northing": 3210000.0, "a": 6378137.0, "inv_f": 298.257222101},
    bbox_lonlat=(2.0, 45.0, 19.0, 57.0),  # Quellfenster; deckt das Gitter samt 160 km Rand (Ostkante rund 18,7°)
    country_bbox_lonlat=(5.866, 47.270, 15.042, 55.059),  # Selfkant, Haldenwanger Eck, Neißeaue, List auf Sylt
    gisco_scale="03M",  # 1:3 Mio.: 0 statt 29 Kreise über ±10 % Rasterabweichung (P10c)
    etopo_stride=1,
    coast_depth_m=-20.0,
    relief=Relief(
        hills_std_m=40.0,
        mountains_std_m=150.0,
        mountains_mean_m=2300.0,
        peaks_mean_m=2700.0,
        valley_min_samples=6,
        valley_low_share=0.6,
        valley_max_alt_m=400.0,
        valley_span_m=60.0,
    ),
    urban_min_pct=20,
    river_max_rank=10,
    capital="DE001MC",
    state_capitals=(
        ("DE111", "Stuttgart"), ("DE212", "München"), ("DE300", "Berlin"), ("DE404", "Potsdam"), ("DE501", "Bremen"),
        ("DE600", "Hamburg"), ("DE714", "Wiesbaden"), ("DE804", "Schwerin"), ("DE929", "Hannover"),
        ("DEA11", "Düsseldorf"), ("DEB35", "Mainz"), ("DEC01", "Saarbrücken"), ("DED21", "Dresden"),
        ("DEE03", "Magdeburg"), ("DEF02", "Kiel"), ("DEG01", "Erfurt"),
    ),
    plant_min_mw={"hydro": 100, "coal": 500, "gas": 500, "oil": 500, "pumped_storage": 300},
    # Basis bei 25 km Radius, skaliert mit (R/25)²: bei R = 8 km Wind 82, Solar 92, Wind auf See 102 MW. Gewählt in
    # P10d, Korrekturrunde 1, nach der Tabelle je Land (Bericht): die höchste Schwelle, bei der jedes Land mit
    # mindestens 1.000 MW mit Koordinate noch ein Symbol des Typs zeigt (kleinstes größtes Bündel: Wind BW 86 MW, Solar
    # TH 94 MW), auf runde Basiswerte abgerundet. Ergebnis: 257 Wind-, 73 Solarsymbole (500: 475/211), Landhexe mit
    # Symbol in Schleswig-Holstein 42 % (500: 57 %). Wind auf See mit eigenem Schlüssel (25 Parks), Biomasse 500.
    cluster_min_base_mw={"wind": 800, "solar": 900, "battery": 400, "geothermal": 100, "biomass": 500,
                         "wind_offshore": 1000},
    cluster_state_min_mw={"wind": 1000, "solar": 1000},
    airport_classes=(("L", 10_000_000), ("M", 2_000_000), ("S", 200_000), ("N", 1)),
    county_banners=True,
    lenses=(
        "density", "pop_change", "age65", "age", "foreign", "religion",
        "gdp_per_capita", "income", "unemployment", "poverty",
        "tertiary", "rd", "broadband",
        "homeownership", "rent", "vacancy", "tourism", "life_expectancy",
        "forest", "cropland", "grassland", "developed",
    ),
    disabled=("cityView", "advisors", "citizens", "districts", "military", "trade", "disasters", "wonders"),
    disabled_sources=(
        "acs", "bea_gdp", "bls_qcew", "cbsa_delineation", "cdc_places", "census_boundaries",
        "census_gazetteer", "dmdc", "eia_860m", "eia_coal", "eia_shale_plays", "faf5", "ipeds",
        "mirta", "msha_mines", "nlcd", "noaa_billion", "nps", "nps_visits", "nrhp_nhl", "nsf_herd",
        "oldcc", "openfema", "pep", "transport_hubs", "usrc_2020",
    ),
    terms={"l1": "Bundesland", "l1s": "Bundesländer", "l3": "Kreis", "l3s": "Kreise",
           "metro": "Metropolregion", "metros": "Metropolregionen", "nation": "Deutschland", "code": "NUTS"},
    art={"us_regions": False},
    web={"max_rpx": 150, "portrait_zoom": 1.3, "focus_city_min_rpx": 20,
         # Hafenstufen in t Umschlag (P10d, gemessen): 3 große (Hamburg, Bremerhaven, Wilhelmshaven), 5 mittlere, 24
         # kleine der 32 kartierten Häfen; [50 Mio., 10 Mio.] gab 1/3/28.
         "focus_state_max_rpx": 55, "port_tiers_t": [30_000_000, 5_000_000],
         # City tiles and banners (web/js/render/art/city.js, render/banners.js; calibrated by P10b). Zoom is the hex
         # radius in screen px (Rpx), populations are rankPop: a Landkreis banner counts with landkreis_weight.
         # Step lists [[Rpx, pop], ...]: the first step whose Rpx is above the current zoom applies.
         "city": {
             "dot": [[9, None], [18, 200_000], [26, 50_000]],  # Rpx < r and (pop < p or p None) → a dot, no tile
             "tile_visible": [[6, 1_000_000], [9, 150_000]],  # Rpx < r and pop < p → not drawn
             "class_min": {"town": 30_000, "city": 400_000, "metropolis": 1_500_000, "megalopolis": 5_000_000},
             "spill_min_pop": 1_000_000,  # skyline spills into the urban footprint hexes from here
             "spill_div": 6,  # k-th spill hex (from 0) = a town of population / (spill_div · (k + 1))
             "landkreis_weight": 0.2,  # rank weight of a Landkreis banner (an area, not a town)
         },
         "banner": {
             "pop_floor": [[8, 240_000], [14, 100_000], [24, 45_000]],
             "yields_rpx": 24,  # yield row above this Rpx
             "compact_rpx": 8,  # compact plates below this Rpx
             # plates per view: min + per_area per plate_area (css px², a plate with its share of room around it:
             # compact 170×50, full 200×62) of own land on screen (P10d: plate_area from render/banners.js PLATE_AREA)
             "budget": {"min": 6, "per_area": 0.38, "plate_area": {"compact": 170 * 50, "full": 200 * 62}},
         }},
    # Summit and city-centre coordinates as publicly listed. These are the test set: P3d chose the thresholds
    # on other points and on the per-Land distribution (see the P3d report for what was known when).
    calibration_relief=(
        ("Brocken", 10.6156, 51.7991, "hills+"),
        ("Feldberg (Schwarzwald)", 8.0043, 47.8742, "hills+"),
        ("Großer Arber", 13.1361, 49.1128, "hills+"),
        ("Zugspitze", 10.9853, 47.4211, "mountains+"),
        ("Hamburg", 9.9937, 53.5511, "flat"),
        ("Berlin", 13.4050, 52.5200, "flat"),
    ),
    calibration_urban=(
        ("Berlin", 13.4050, 52.5200),
        ("Hamburg", 9.9937, 53.5511),
        ("München", 11.5755, 48.1374),
        ("Köln", 6.9603, 50.9375),
        ("Frankfurt", 8.6821, 50.1109),
    ),
    lowland_states=("SH", "HH", "HB", "MV", "BE", "BB"),  # Norddeutsches Tiefland
)

PROFILES: dict[str, Profile] = {"de": DE}


def get(profile_id: str | None = None) -> Profile:
    """Profil nach id; None liest EUCIV_PROFILE (Standard "de"). Unbekannt: ValueError."""
    pid = os.environ.get(ENV, "de") if profile_id is None else profile_id
    try:
        return PROFILES[pid]
    except KeyError:
        raise ValueError(f"unbekanntes Profil {pid!r} (bekannt: {', '.join(sorted(PROFILES))})") from None


def is_disabled(name: str) -> bool:
    return name in get().disabled


def is_disabled_source(name: str) -> bool:
    return name in get().disabled_sources


def select_from_argv(argv: list[str]) -> None:
    """"--profile X" oder "--profile=X" irgendwo in argv → os.environ[ENV] = X (geprüft).

    Muss vor dem Import von pipeline.build und pipeline.sources laufen: deren Discovery
    liest das Profil beim Import einmalig. Unbekanntes oder fehlendes Profil: SystemExit.
    """
    for i, arg in enumerate(argv):
        if arg == "--profile":
            value = argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith("-") else ""
        elif arg.startswith("--profile="):
            value = arg.split("=", 1)[1]
        else:
            continue
        if not value:
            sys.exit("--profile verlangt einen Wert (bekannt: " + ", ".join(sorted(PROFILES)) + ")")
        if value not in PROFILES:
            sys.exit(f"unbekanntes Profil: {value} (bekannt: {', '.join(sorted(PROFILES))})")
        os.environ[ENV] = value
        return
