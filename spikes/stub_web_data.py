"""Nur für den frühen Sichttest (überholt seit P5b: cities.json und nation.json bauen jetzt die echten Builder).

Schreibt einen Platzhalter für cities.json (eine Stadt: Berlin, DE001MC) und nation.json, beide gültig nach
Datenvertrag v3 (docs/DATA_CONTRACTS.md). Alle Wirtschaftswerte sind null (fehlende Daten, nie 0), außer der
Einwohnerzahl der Stub-Stadt. Die Zelle der Stadt kommt aus der gebauten web/data/world.json.

Das Skript schreibt NUR in das ausdrücklich angegebene Zielverzeichnis und weigert sich, in web/data zu schreiben
(dort liegen die echten Dateien; ein versehentlicher Aufruf überschrieb sie, Schlussreview M4):

    uv run python spikes/stub_web_data.py <zielverzeichnis>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.core import profile  # noqa: E402
from pipeline.core.geo import MapProjection  # noqa: E402
from pipeline.core.hexgrid import HexGrid  # noqa: E402

YIELD_KEYS = ["food", "production", "gold", "science", "culture"]
JOB_KEYS = ["agriculture", "manufacturing", "industry_other", "construction", "trade_transport_ict",
            "finance_business", "public_other"]
EMPLOYMENT_YEAR = 2023  # Jahr der Eurostat-Erwerbstätigen (Vertrag: int, nie null)
POPULATION_YEAR = 2025
PLACEHOLDER = "Platzhalter bis P5b"


def econ(population: int | None) -> dict:
    """The economic shape of a city / nation.nation (00 §5.10.2), every value null except population."""
    return {
        "population": population, "employed": None, "employment_year": EMPLOYMENT_YEAR,
        "sv_employed": None, "sv_year": None, "sv_jobs": None, "derived": None,
        "yields": {k: None for k in YIELD_KEYS},
        "jobs": {k: None for k in JOB_KEYS},
        "median_income": None, "median_rent": None, "home_value": None, "unemployment": None, "rent_burden": None,
        "gdp": None, "gdp_year": None, "gdp_by_industry": None, "gdp_undisclosed": None, "gdp_estimated": None,
        "growth": None, "growth_years": None,
    }


def cities(world: dict) -> list[dict]:
    proj, grid = MapProjection(**world["projection"]), HexGrid(**world["grid"])
    x, y = proj(13.405, 52.52)
    cell = grid.cell_at(x, y)
    if cell < 0 or world["owner"][cell] < 0:
        raise SystemExit(f"Berlin (13,405° O, 52,52° N) liegt nicht auf einer Landzelle (Zelle {cell})")
    berlin = {
        "id": profile.get().capital, "name": "Berlin", "full": "Berlin", "states": ["BE"], "metro": True,
        "capital": True, "x": round(x, 1), "y": round(y, 1), "cell": cell,
        **econ(3_700_000),
        "counties": ["DE300"], "footprint": [cell], "pop_series": None,
        "ranks": {"population": 1, "gdp": None, "gdp_per_capita": None, "growth": None, **{k: None for k in YIELD_KEYS}},
        "peers": [],
    }
    return [berlin]


def nation() -> dict:
    meta = [  # key, icon, emoji, label, color, unit (Symbole wie im Original, Einheiten nach Vertrag v3)
        ("food", "y-food", "🌾", "Nahrung", "#7fbf3f", "workers"),
        ("production", "y-production", "⚙️", "Produktion", "#d9823b", "workers"),
        ("gold", "y-gold", "💰", "Gold", "#f2c94c", "eur"),
        ("science", "y-science", "🔬", "Wissenschaft", "#4fa3e0", "workers"),
        ("culture", "y-culture", "🎭", "Kultur", "#b07ce0", "workers"),
    ]
    return {
        "vintage": PLACEHOLDER, "year": POPULATION_YEAR, "gdp_vintage": None,
        "nation": econ(None),
        "yields": [{"key": k, "icon": i, "emoji": e, "label": lab, "color": c, "unit": u, "description": PLACEHOLDER,
                    "industries": []} for k, i, e, lab, c, u in meta],
        "industries": {k: PLACEHOLDER for k in JOB_KEYS},
        "gdp_industries": {},
    }


def target_dir(argv: list[str]) -> Path:
    """Das Zielverzeichnis aus der Kommandozeile; ohne Angabe oder mit web/data als Ziel bricht das Skript ab."""
    if len(argv) != 2:
        raise SystemExit("usage: stub_web_data.py <zielverzeichnis>  (schreibt cities.json und nation.json dorthin, nie nach web/data)")
    target = Path(argv[1]).resolve()
    if target == (ROOT / "web" / "data").resolve():
        raise SystemExit("refusing to write into web/data: it holds the real data files; pass another directory")
    return target


def main(argv: list[str] | None = None) -> None:
    target = target_dir(sys.argv if argv is None else argv)
    world = json.loads((ROOT / "web" / "data" / "world.json").read_text())
    target.mkdir(parents=True, exist_ok=True)
    for name, data in (("cities.json", cities(world)), ("nation.json", nation())):
        text = json.dumps(data, separators=(",", ":"), allow_nan=False)
        (target / name).write_text(text)
        print(f"    → {target / name} ({len(text) / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
