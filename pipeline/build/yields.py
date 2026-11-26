"""Die Abbildung Spielbegriff → echte Zahl, an einer Stelle (Entwurf §6.5).

Ein Ertrag ist ein Name für eine echte Zahl, nie eine geschätzte Aufteilung. Quelle ist das Interim `nuts_stats`
(Eurostat, Erwerbstätige am Arbeitsort nach NACE-Gruppen, BIP in Euro). Fehlt eine Gruppe, wird sie nur über die
exakte Identität TOTAL = A + B-E + F + G-J + K-N + O-U ergänzt, und nur wenn genau ein Glied fehlt; sonst bleibt sie
null. Eurostat rundet die Erwerbstätigen auf 10 Personen, daher gilt die Identität nur bis auf die Rundung (höchstens
10 Personen je Summand); die Differenz wird nicht umverteilt.
"""

from __future__ import annotations

# Die sechs NACE-Gruppen, deren Summe TOTAL ist (exakte Identität bis auf die Rundung von Eurostat).
NACE_PARTS = ["A", "B-E", "F", "G-J", "K-N", "O-U"]
# jobs-Partition (00 §5.9): Schlüssel → NACE-Gruppe; "B-E−C" ist der Rest des Produzierenden Gewerbes ohne C.
JOB_KEYS = {"agriculture": "A", "manufacturing": "C", "industry_other": "B-E−C", "construction": "F",
            "trade_transport_ict": "G-J", "finance_business": "K-N", "public_other": "O-U"}
INDUSTRIES = {
    "agriculture": "Land- und Forstwirtschaft, Fischerei",
    "manufacturing": "Verarbeitendes Gewerbe",
    "industry_other": "Bergbau, Energie- und Wasserversorgung, Entsorgung",
    "construction": "Baugewerbe",
    "trade_transport_ict": "Handel, Verkehr, Gastgewerbe, Information und Kommunikation",
    "finance_business": "Finanzen, Versicherungen, Grundstücke, Unternehmensdienstleister",
    "public_other": "Öffentliche und sonstige Dienstleister, Erziehung, Gesundheit",
}


def fill_jobs(jobs: dict[str, int | None]) -> tuple[dict[str, int | None], list[str]]:
    """(Zeile mit ergänzten Gruppen, ergänzte Gruppen). Nur TOTAL = Σ NACE_PARTS mit genau einem unbekannten Glied;
    ein negativer Rest (inkonsistente Zeile) bleibt null. Die Eingabe wird nicht verändert."""
    out = dict(jobs)
    unknown = [t for t in ("TOTAL", *NACE_PARTS) if out.get(t) is None]
    if len(unknown) != 1:
        return out, []
    u = unknown[0]
    known = sum(out[p] for p in NACE_PARTS if p != u)
    value = known if u == "TOTAL" else out["TOTAL"] - known
    if value < 0:
        return out, []
    out[u] = value
    return out, [u]


def job_partition(jobs: dict[str, int | None]) -> dict[str, int | None]:
    """Die sieben jobs-Schlüssel (Personen). industry_other = B-E − C; null, wenn ein Glied fehlt oder der Rest
    negativ wäre. Die Summe ist TOTAL bis auf die Rundung von Eurostat."""
    out: dict[str, int | None] = {}
    for key, group in JOB_KEYS.items():
        if key == "industry_other":
            be, c = jobs.get("B-E"), jobs.get("C")
            out[key] = be - c if be is not None and c is not None and be >= c else None
        else:
            out[key] = jobs.get(group)
    return out


# Ergänzte NACE-Gruppe → jobs-Schlüssel, den sie verändert (für `derived`; C wird nie ergänzt, TOTAL ist kein
# jobs-Schlüssel und steckt in `employed`).
_DERIVED_KEY = {"A": "agriculture", "B-E": "industry_other", "F": "construction", "G-J": "trade_transport_ict",
                "K-N": "finance_business", "O-U": "public_other"}
# Felder eines nuts_stats-Datensatzes, die sich über Kreise summieren lassen; die übrigen sind Raten oder Anteile.
_ADDITIVE = ["population", "pop_65plus", "area_km2", "gdp", "employed", "nights"]
_NOT_ADDITIVE = ["pop_change", "tertiary", "unemployment", "poverty", "rd", "life_expectancy"]
_JOB_GROUPS = ["TOTAL", "A", "B-E", "C", "F", "G-J", "J", "K-N", "M_N", "O-U", "R-U"]
SV_KEYS = ["total", "J", "M", "R"]


def _sum(values: list) -> int | float | None:
    """Exakte Summe; null, sobald ein Glied fehlt (eine Stadt ist null, wenn ein Mitgliedskreis null ist)."""
    if not values or any(v is None for v in values):
        return None
    return sum(values)


def sum_regions(codes: list[str], regions: dict[str, dict]) -> dict:
    """Summe der nuts_stats-Datensätze `codes` als Datensatz der Ebene 3 (für Städte). Jeder Kreis wird zuerst über
    fill_jobs ergänzt; die dabei ergänzten Gruppen stehen in "derived". Fehlt ein Kreis oder einer seiner Werte, ist
    der summierte Wert null. Raten und Anteile werden nicht summiert (null), BIP je Einwohner neu berechnet."""
    recs = [regions.get(c) for c in codes]
    present = [r for r in recs if r is not None]
    complete = bool(recs) and len(present) == len(recs)
    out: dict = {"level": 3, "name": None}
    for k in _ADDITIVE:
        out[k] = _sum([r.get(k) for r in present]) if complete else None
    if out["gdp"] is not None:
        out["gdp"] = float(round(out["gdp"]))  # BIP in ganzen Euro; Rundung gegen Gleitkommareste (F6)
    for k in _NOT_ADDITIVE:
        out[k] = None
    pop, gdp = out["population"], out["gdp"]
    out["gdp_per_capita"] = gdp / pop if gdp is not None and pop else None
    filled = [fill_jobs(r.get("jobs") or {}) for r in present]
    out["jobs"] = {k: (_sum([j.get(k) for j, _ in filled]) if complete else None) for k in _JOB_GROUPS}
    done = {g for _, d in filled for g in d}
    out["derived"] = [g for g in ("TOTAL", *NACE_PARTS) if g in done]
    return out


def sum_sv(codes: list[str], sv: dict[str, dict]) -> dict | None:
    """Summe der BA-Datensätze {"total", "J", "M", "R"} über `codes`; null, wenn ein Kreis fehlt, je Schlüssel null,
    wenn ein Kreis dort null ist."""
    recs = [sv.get(c) for c in codes]
    if not recs or any(r is None for r in recs):
        return None
    return {k: _sum([r.get(k) for r in recs]) for k in SV_KEYS}


def economy(rec: dict, sv: dict | None, years: dict, sv_year: int | None) -> dict:
    """Wirtschaftsprofil (00 §5.10.2, Vertrag v3) eines nuts_stats-Datensatzes (Kreis, Stadt-Summe, Land, Bund).

    `sv` = BA-Beschäftigte {"total", "J", "M", "R"} oder None (in A1 immer None, es gibt keine BA-Quelle). Mit `sv`
    sind Science = J + M und Culture = R auf jeder Ebene; ohne `sv` nur für Länder und Bund (Ebene 0/1) J + M_N bzw.
    R-U aus Eurostat, für Kreise und Städte null – auch für Berlin und Hamburg, deren Kreiszeilen J, M_N, R-U führen
    (Vertrag v3: null für jeden Kreis und jede Stadt)."""
    jobs, derived = fill_jobs(rec.get("jobs") or {})
    done = set(derived) | set(rec.get("derived") or [])
    partition = job_partition(jobs)
    # nur Gruppen mit Wert: in Stadtsummen kann eine im Kreis ergänzte Gruppe durch einen anderen Kreis null sein
    derived_keys = [_DERIVED_KEY[g] for g in NACE_PARTS if g in done and partition[_DERIVED_KEY[g]] is not None]
    if sv is not None:
        science, culture = _sum([sv.get("J"), sv.get("M")]), sv.get("R")
    elif rec.get("level") in (0, 1):
        science, culture = _sum([jobs.get("J"), jobs.get("M_N")]), jobs.get("R-U")
    else:
        science = culture = None
    total = jobs.get("TOTAL")
    return {
        "population": rec.get("population"),
        "employed": total if total is not None else rec.get("employed"),
        "employment_year": years["employment"],
        "sv_employed": sv.get("total") if sv is not None else None,
        "sv_year": sv_year if sv is not None else None,
        "sv_jobs": {k: sv.get(k) for k in ("J", "M", "R")} if sv is not None else None,
        "derived": derived_keys or None,
        "yields": {"food": jobs.get("A"), "production": _sum([jobs.get("B-E"), jobs.get("F")]),
                   "gold": rec.get("gdp"), "science": science, "culture": culture},
        "jobs": partition,
        "median_income": None, "median_rent": None, "home_value": None, "unemployment": None, "rent_burden": None,
        "gdp": rec.get("gdp"),
        "gdp_year": years["gdp"],
        "gdp_by_industry": None, "gdp_undisclosed": None, "gdp_estimated": None,
        "growth": None, "growth_years": None,
        "pop_series": None,
    }


# Hinweise für die Ertragsbeschreibungen (Almanach, Ertragsbericht).
WORKPLACE_NOTE = ("Gezählt am Arbeitsort, nicht am Wohnort: kreisfreie Städte zählen auch die Einpendler, ihr "
                  "Umland zählt sie nicht.")
ROUNDING_NOTE = ("Eurostat veröffentlicht die Erwerbstätigen auf 10 Personen gerundet; Summen über Branchen oder "
                 "Kreise weichen deshalb um einige zehn Personen von der Gesamtzahl ab.")
DERIVED_NOTE = ("Fehlt eine Branchengruppe, wird sie nur ergänzt, wenn sie sich aus der Gesamtzahl und allen anderen "
                "Gruppen ergibt („abgeleitet“); sonst bleibt der Wert leer, geschätzt wird nichts. Ein abgeleiteter "
                "Wert trägt allerdings die gesamte Rundungsdifferenz der gerundeten Eurostat-Werte und ist daher "
                "ungenauer als ein veröffentlichter, bei kleinen Gruppen auch deutlich.")
SV_NOTE = ("Gezählt werden nur sozialversicherungspflichtig Beschäftigte am Arbeitsort (Bundesagentur für Arbeit), "
           "ohne Selbständige und Beamte; Anteile beziehen sich auf alle sozialversicherungspflichtig Beschäftigten.")
STATE_ONLY_NOTE = ("Diesen Ertrag gibt es nur für Länder und Bund: Eurostat veröffentlicht diese Gruppen für deutsche "
                   "Kreise nicht, daher bleibt er für Städte und Kreise leer.")


def yield_defs(sv_source: bool) -> list[dict]:
    """Die fünf Ertragsdefinitionen für nation.json "yields". `sv_source`: BA-Beschäftigte liegen vor (in A1 nie)."""
    eurostat = f"(Eurostat nama_10r_3empers). {WORKPLACE_NOTE} {ROUNDING_NOTE}"
    if sv_source:
        science = ("Beschäftigte in Information und Kommunikation (J) sowie in freiberuflichen, wissenschaftlichen "
                   f"und technischen Dienstleistungen (M). {SV_NOTE}")
        culture = f"Beschäftigte in Kunst, Unterhaltung und Erholung (R). {SV_NOTE}"
    else:
        science = ("Erwerbstätige in Information und Kommunikation (J) sowie in freiberuflichen, wissenschaftlichen, "
                   f"technischen und sonstigen wirtschaftlichen Dienstleistungen (M_N), nur für Länder und Bund "
                   f"{eurostat} {STATE_ONLY_NOTE}")
        culture = ("Erwerbstätige in Kunst, Unterhaltung und Erholung, sonstigen Dienstleistungen und privaten "
                   f"Haushalten (R-U), nur für Länder und Bund {eurostat} {STATE_ONLY_NOTE}")
    return [
        {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Nahrung", "color": "#7fbf3f", "unit": "workers",
         "industries": ["agriculture"],
         "description": f"Erwerbstätige in Land- und Forstwirtschaft, Fischerei (A) {eurostat} {DERIVED_NOTE}"},
        {"key": "production", "icon": "y-production", "emoji": "⚙️", "label": "Produktion", "color": "#d9823b",
         "unit": "workers", "industries": ["industry_other", "manufacturing", "construction"],
         "description": "Erwerbstätige im Produzierenden Gewerbe: Bergbau, Verarbeitendes Gewerbe, Energie- und "
         f"Wasserversorgung, Entsorgung (B-E) und Baugewerbe (F) {eurostat} {DERIVED_NOTE}"},
        {"key": "gold", "icon": "y-gold", "emoji": "💰", "label": "Gold", "color": "#f2c94c", "unit": "eur",
         "industries": [],
         "description": "Bruttoinlandsprodukt zu Marktpreisen in Euro je Jahr, am Ort der Wertschöpfung (Eurostat "
         "nama_10r_3gdp, Mio. € × 10⁶). Eine Stadt ist die Summe ihrer Kreise."},
        {"key": "science", "icon": "y-science", "emoji": "🔬", "label": "Wissenschaft", "color": "#4fa3e0",
         "unit": "workers", "industries": [], "description": science},
        {"key": "culture", "icon": "y-culture", "emoji": "🎭", "label": "Kultur", "color": "#b07ce0",
         "unit": "workers", "industries": [], "description": culture},
    ]
