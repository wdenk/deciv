"""Eurostat-Regionalstatistik für Deutschland auf NUTS 0–3 (Interim: 00 §5.7.6).

Tabellen (Dimensionscodes am 2026-11-26 gegen die echten API-Antworten bestätigt):

* ``demo_r_pjanaggr3``   Bevölkerung 1.1.: ``sex=T, unit=NR``, ``age=TOTAL`` / ``Y_GE65``        (NUTS 0–3)
* ``reg_area3``          Fläche: ``unit=KM2``, ``landuse=L0008`` (Landfläche; TOTAL ist Gesamtfläche)  (NUTS 0–3)
* ``demo_r_gind3``       Bevölkerungsänderung: ``indic_de=GROWRT`` (je 1000 Einwohner)              (NUTS 0–3)
* ``nama_10r_3gdp``      BIP: ``unit=MIO_EUR`` / ``EUR_HAB``                                         (NUTS 0–3)
* ``nama_10r_3empers``   Erwerbstätige: ``wstatus=EMP, unit=THS``, 11 NACE-Gruppen                   (NUTS 0–3)
* ``tour_occ_nin3``      Übernachtungen: ``unit=NR, nace_r2=I551-I553, c_resid=TOTAL``               (nur NUTS 3)
* ``tour_occ_nin2``      dieselben Dimensionen für NUTS 0–2 (``tour_occ_nin3`` hat dort nur 2020/2021)
* ``edat_lfse_04``       Tertiärabschluss: ``sex=T, age=Y25-64, isced11=ED5-8, unit=PC``             (NUTS 0–2)
* ``lfst_r_lfu3rt``      Arbeitslosenquote: ``sex=T, age=Y15-74, isced11=TOTAL, unit=PC``             (NUTS 0–2)
* ``ilc_peps11n``        Armut/Ausgrenzung: ``unit=PC``                                              (NUTS 0–2)
* ``demo_r_mlifexp``     Lebenserwartung: ``sex=T, age=Y_LT1, unit=YR``                              (NUTS 0–2)
* ``rd_e_gerdreg``       FuE-Ausgaben: ``sectperf=TOTAL, unit=PC_GDP``                               (NUTS 0–2)

Abfrage: je Tabelle und Ebene eine Anfrage. NUTS 0 mit ``geo=<Land>``, NUTS 1–3 mit ``geoLevel=nutsN``
(Eurostat liefert dann alle Länder; ``process`` behält nur das Gebiet des Profils; so bleibt die URL kurz und
braucht keine Blöcke aus Hunderten ``geo``-Parametern). Antwortet die API mit HTTP 413, wird die Bulk-TSV der
Tabelle geladen (``<tabelle>.tsv.gz``) und daraus gelesen.

NUTS-Version: Eurostat mischt in einer Tabelle Codes von 2021 und 2024 (Thüringen). Das Interim enthält nur
NUTS-2024-Regionen: Die Menge der Regionen sind die Codes, die in ``demo_r_pjanaggr3`` im gewählten Jahr einen
Wert haben. Werte unter 2021-Codes werden nie übersetzt (Entwurf §6.3), Extra-Regio-Codes (``…Z``) fallen weg.

Jahr: je Tabellengruppe das jüngste Jahr, für das mindestens 90 % der Regionen der untersten Ebene der Gruppe
einen Wert haben (Erwerbstätige 2024 hat z. B. nur Werte für 2 Kreise und wird so nicht gewählt).
Flaggen: ein Wert mit Flagge (p, e, b, d, u, …) zählt; vertraulich (``c``) hat keinen Wert und bleibt ``None``.
"""

from __future__ import annotations

import json
import urllib.error
from typing import Callable

from ..core import eurostat, nuts, profile
from ..core.source import Source, SourceInfo

SINCE = 2015  # sinceTimePeriod der Abfragen; ältere Jahre werden auch aus der Bulk-Datei verworfen
MIN_COVERAGE = 0.9
NACE = ("TOTAL", "A", "B-E", "C", "F", "G-J", "J", "K-N", "M_N", "O-U", "R-U")

# Umrechnung Eurostat-Wert → Interim-Wert
CONVERT: dict[str, Callable[[float], float | int]] = {
    "int": lambda v: int(round(v)),
    "float": float,
    "ths": lambda v: int(round(v * 1000)),  # Tausend Personen → Personen
    "mio_eur": lambda v: float(round(v * 1_000_000)),  # Mio. EUR → EUR
    "share": lambda v: round(v / 100, 6),  # Prozent → Anteil 0..1
}

# Tabellencode → Gruppe (Jahr), feste Dimensionen, Ebenen, Zielschlüssel.
# "targets": Interim-Schlüssel → (Auswahl der mehrwertigen Dimensionen, Umrechnung). Der erste Zielschlüssel
# ist der Leitwert, nach dem das Jahr gewählt wird; "jobs" ist ein Wörterbuch über NACE.
TABLES: dict[str, dict] = {
    "demo_r_pjanaggr3": {
        "group": "population", "levels": (0, 1, 2, 3),
        "dims": {"sex": ["T"], "unit": ["NR"], "age": ["TOTAL", "Y_GE65"]},
        "targets": {"population": ({"age": "TOTAL"}, "int"), "pop_65plus": ({"age": "Y_GE65"}, "int")},
    },
    "reg_area3": {
        "group": "area", "levels": (0, 1, 2, 3),
        "dims": {"unit": ["KM2"], "landuse": ["L0008"]},
        "targets": {"area_km2": ({}, "float")},
    },
    "demo_r_gind3": {
        "group": "pop_change", "levels": (0, 1, 2, 3),
        "dims": {"indic_de": ["GROWRT"]},
        "targets": {"pop_change": ({}, "float")},
    },
    "nama_10r_3gdp": {
        "group": "gdp", "levels": (0, 1, 2, 3),
        "dims": {"unit": ["MIO_EUR", "EUR_HAB"]},
        "targets": {"gdp": ({"unit": "MIO_EUR"}, "mio_eur"), "gdp_per_capita": ({"unit": "EUR_HAB"}, "float")},
    },
    "nama_10r_3empers": {
        "group": "employment", "levels": (0, 1, 2, 3),
        "dims": {"wstatus": ["EMP"], "unit": ["THS"], "nace_r2": list(NACE)},
        "targets": {"employed": ({"nace_r2": "TOTAL"}, "ths"), "jobs": ({}, "ths")},
    },
    "tour_occ_nin3": {
        "group": "tourism", "levels": (3,),
        "dims": {"unit": ["NR"], "nace_r2": ["I551-I553"], "c_resid": ["TOTAL"]},
        "targets": {"nights": ({}, "int")},
    },
    "tour_occ_nin2": {
        "group": "tourism", "levels": (0, 1, 2),
        "dims": {"unit": ["NR"], "nace_r2": ["I551-I553"], "c_resid": ["TOTAL"]},
        "targets": {"nights": ({}, "int")},
    },
    "edat_lfse_04": {
        "group": "tertiary", "levels": (0, 1, 2),
        "dims": {"sex": ["T"], "age": ["Y25-64"], "isced11": ["ED5-8"], "unit": ["PC"]},
        "targets": {"tertiary": ({}, "share")},
    },
    "lfst_r_lfu3rt": {
        "group": "unemployment", "levels": (0, 1, 2),
        "dims": {"sex": ["T"], "age": ["Y15-74"], "isced11": ["TOTAL"], "unit": ["PC"]},
        "targets": {"unemployment": ({}, "share")},
    },
    "ilc_peps11n": {
        "group": "poverty", "levels": (0, 1, 2),
        "dims": {"unit": ["PC"]},
        "targets": {"poverty": ({}, "share")},
    },
    "demo_r_mlifexp": {
        "group": "life_expectancy", "levels": (0, 1, 2),
        "dims": {"sex": ["T"], "age": ["Y_LT1"], "unit": ["YR"]},
        "targets": {"life_expectancy": ({}, "float")},
    },
    "rd_e_gerdreg": {
        "group": "rd", "levels": (0, 1, 2),
        "dims": {"sectperf": ["TOTAL"], "unit": ["PC_GDP"]},
        "targets": {"rd": ({}, "share")},
    },
}
# Reihenfolge der Jahres-Schlüssel im Interim (00 §5.7.6)
GROUPS = ("population", "employment", "gdp", "area", "pop_change", "tourism",
          "tertiary", "unemployment", "poverty", "life_expectancy", "rd")
SCALAR_KEYS = ("population", "pop_65plus", "area_km2", "pop_change", "gdp", "gdp_per_capita", "employed",
               "nights", "tertiary", "unemployment", "poverty", "rd", "life_expectancy")


def _dim_names(table: str) -> list[str]:
    return sorted(TABLES[table]["dims"])


def _key(table: str, sel: dict[str, str]) -> tuple[str, ...]:
    """Schlüssel einer Zelle: Codes der festen Dimensionen (in Namensreihenfolge); `sel` füllt die mehrwertigen."""
    return tuple(sel.get(d, codes[0]) if len(codes) == 1 else sel[d] for d, codes in sorted(TABLES[table]["dims"].items()))


def _json_name(table: str, level: int) -> str:
    return f"{table}_L{level}.json"


def _bulk_name(table: str) -> str:
    return f"{table}.tsv.gz"


class NutsStats(Source):
    info = SourceInfo(
        id="nuts_stats",
        title="Eurostat-Regionalstatistik (NUTS 0–3)",
        publisher="Eurostat",
        homepage="https://ec.europa.eu/eurostat",
        license="CC BY 4.0 (Eurostat-Standard, auf der Datenseite nicht gesondert geprüft)",
        description="Bevölkerung (1.1.), Fläche, Bevölkerungsänderung, BIP, Erwerbstätige nach Wirtschaftszweig und "
        "Übernachtungen je Region (NUTS 0–3) sowie Tertiärabschluss, Arbeitslosenquote, Armutsrisiko, "
        "Lebenserwartung und FuE-Ausgaben auf Länder- und Regierungsbezirksebene (NUTS 0–2), jeweils im jüngsten "
        "Jahr mit Werten für mindestens 90 % der Regionen. Basis der Dichte, der Erträge und der Linsen.",
        used_for=["Einwohner und Dichte", "Erträge aus Erwerbstätigen und BIP", "Linsen (Wirtschaft, Bevölkerung, Tourismus, Bildung)"],
    )

    # ------------------------------------------------------------------ fetch

    def _params(self, table: str, level: int) -> dict[str, str | list[str]]:
        params: dict[str, str | list[str]] = {}
        if level == 0:
            params["geo"] = profile.get().country
        else:
            params["geoLevel"] = f"nuts{level}"
        params["sinceTimePeriod"] = str(SINCE)
        params.update({d: list(codes) for d, codes in TABLES[table]["dims"].items()})
        return params

    def fetch(self, force: bool = False) -> None:
        for table, spec in TABLES.items():
            bulk_cached = (self.raw_dir / _bulk_name(table)).exists()
            bulk_used = False
            for level in spec["levels"]:
                rel = _json_name(table, level)
                if bulk_used or (bulk_cached and not force and not (self.raw_dir / rel).exists()):
                    continue  # diese Ebene kommt aus der Bulk-Datei (HTTP 413 beim ersten Abruf)
                url = eurostat.api_url(table, self._params(table, level))
                try:
                    path = self.download(url, rel, force=force)
                except urllib.error.HTTPError as exc:
                    if exc.code != 413:
                        raise
                    exc.close()
                    print(f"    HTTP 413 für {table} Ebene {level}: Bulk-TSV")
                    self.download(eurostat.bulk_url(table), _bulk_name(table), force=force, expect_binary=True)
                    bulk_used = True
                    continue
                try:
                    doc = json.loads(path.read_text(encoding="utf-8"))
                    ok = doc.get("class") == "dataset" and "value" in doc
                except ValueError:
                    ok = False
                if not ok:
                    self.discard(rel)
                    raise RuntimeError(f"{url}: keine JSON-stat-Antwort")

    # ---------------------------------------------------------------- process

    def _rows(self, table: str, level: int, names: dict[str, str]) -> tuple[dict, str]:
        """{(Dimensionsschlüssel, Region, Jahr): Wert} für Regionen des Profils auf `level`; dazu die Rohdatei.

        Namen der Regionen (JSON-stat-Beschriftung) kommen in `names`. Werte `None` sind enthalten.
        """
        wanted = TABLES[table]["dims"]
        dim_order = _dim_names(table)
        country = profile.get()
        cells: dict[tuple, float | None] = {}

        def keep(geo: str) -> bool:
            return country.in_area(geo) and nuts.level(geo) == level

        def year(period: str) -> int | None:
            p = period.strip()
            return int(p) if p.isdigit() and int(p) >= SINCE else None

        jpath = self.raw_dir / _json_name(table, level)
        if jpath.exists():
            doc = json.loads(jpath.read_text(encoding="utf-8"))
            for d, codes in wanted.items():
                have = doc["dimension"].get(d, {}).get("category", {}).get("index", {})
                missing = [c for c in codes if c not in have]
                if missing:
                    raise RuntimeError(f"{table}: Dimension {d} ohne Codes {missing} (Antwort hat {sorted(have)[:8]})")
            for geo, label in doc["dimension"]["geo"]["category"].get("label", {}).items():
                if keep(geo):
                    names.setdefault(geo, label)
            for key, value in eurostat.jsonstat_values(doc).items():
                row = dict(zip(doc["id"], key))
                if not keep(row["geo"]) or any(row[d] not in wanted[d] for d in wanted):
                    continue
                y = year(row["time"])
                if y is not None:
                    cells[(tuple(row[d] for d in dim_order), row["geo"], y)] = value
            return cells, _json_name(table, level)

        bpath = self.raw_dir / _bulk_name(table)
        if bpath.exists():
            for codes, series in eurostat.read_bulk_tsv(bpath):
                if "geo" not in codes or not keep(codes["geo"]) or any(codes.get(d) not in wanted[d] for d in wanted):
                    continue
                for period, value in series.items():
                    y = year(period)
                    if y is not None:
                        cells[(tuple(codes[d] for d in dim_order), codes["geo"], y)] = value
            return cells, _bulk_name(table)
        raise FileNotFoundError(f"{self.id}: {table} Ebene {level} nicht geladen (run fetch {self.id})")

    @staticmethod
    def _covered(cells: dict, key: tuple, codes: set[str], year: int) -> int:
        return sum(1 for g in codes if cells.get((key, g, year)) is not None)

    @classmethod
    def _choose_year(cls, cells: dict, key: tuple, codes: set[str], what: str) -> int:
        """Jüngstes Jahr, in dem mindestens MIN_COVERAGE der `codes` einen Wert haben."""
        years = sorted({y for (k, _g, y) in cells if k == key}, reverse=True)
        for y in years:
            if codes and cls._covered(cells, key, codes, y) >= MIN_COVERAGE * len(codes):
                return y
        raise RuntimeError(f"{what}: kein Jahr mit Werten für {MIN_COVERAGE:.0%} der {len(codes)} Regionen "
                           f"(Jahre in den Daten: {years})")

    def process(self) -> dict:
        names: dict[str, str] = {}
        data: dict[str, dict[int, dict]] = {}  # Tabelle → Ebene → Zellen
        files: list[str] = []
        for table, spec in TABLES.items():
            data[table] = {}
            for level in spec["levels"]:
                data[table][level], rel = self._rows(table, level, names)
                if rel not in files:
                    files.append(rel)

        # 1. Regionen: Codes mit Einwohnerzahl im gewählten Jahr der Bevölkerungstabelle (NUTS 2024)
        pop_key = _key("demo_r_pjanaggr3", {"age": "TOTAL"})
        pop_cells = data["demo_r_pjanaggr3"]
        base3 = {g for (_k, g, _y) in pop_cells[3] if g not in nuts.NUTS2021_TO_2024 and not g.endswith("Z")}
        years: dict[str, int] = {"population": self._choose_year(pop_cells[3], pop_key, base3, "demo_r_pjanaggr3 Ebene 3")}
        universe: dict[int, set[str]] = {}
        for level in (0, 1, 2, 3):
            universe[level] = {g for (k, g, y), v in pop_cells[level].items()
                               if k == pop_key and y == years["population"] and v is not None
                               and g not in nuts.NUTS2021_TO_2024 and not g.endswith("Z")}
            if not universe[level]:
                raise RuntimeError(f"demo_r_pjanaggr3: keine Region auf NUTS {level} im Jahr {years['population']}")

        # 2. Jahr je Gruppe: Leitwert der Tabelle(n) auf der untersten Ebene der Gruppe
        top = {g: max(max(s["levels"]) for s in TABLES.values() if s["group"] == g) for g in GROUPS}
        for table, spec in TABLES.items():
            group = spec["group"]
            if group == "population" or max(spec["levels"]) != top[group]:
                continue
            lead_sel = next(iter(spec["targets"].values()))[0]
            years[group] = self._choose_year(
                data[table][top[group]], _key(table, lead_sel), universe[top[group]], f"{table} Ebene {top[group]}")

        # 3. Regionen zusammensetzen
        regions: dict[str, dict] = {}
        for level in (0, 1, 2, 3):
            for code in sorted(universe[level]):
                rec: dict = {"level": level, "name": names.get(code)}
                rec.update({k: None for k in SCALAR_KEYS})
                rec["jobs"] = {n: None for n in NACE}
                regions[code] = rec
        for table, spec in TABLES.items():
            year = years[spec["group"]]
            for level in spec["levels"]:
                cells = data[table][level]
                if not any(v is not None for (_k, _g, y), v in cells.items() if y == year):
                    raise RuntimeError(f"{table}: Ebene {level} hat im Jahr {year} keine Werte")
                for code in universe[level]:
                    for target, (sel, conv) in spec["targets"].items():
                        f = CONVERT[conv]
                        if target == "jobs":
                            for n in NACE:
                                v = cells.get((_key(table, {"nace_r2": n}), code, year))
                                regions[code]["jobs"][n] = None if v is None else f(v)
                        else:
                            v = cells.get((_key(table, sel), code, year))
                            regions[code][target] = None if v is None else f(v)

        employment, gdp = years["employment"], years["gdp"]
        emp_gdp = f"Erwerbstätige und BIP {gdp}" if employment == gdp else f"Erwerbstätige {employment}, BIP {gdp}"
        return {
            "vintage": f"Eurostat-Regionalstatistik: Bevölkerung 1.1.{years['population']}, {emp_gdp}",
            "nuts_version": profile.get().nuts_version,
            "years": {g: years[g] for g in GROUPS},
            "regions": regions,
            "_files": files,
        }
