"""Linsen = Hex-Überlagerungen aus Kreisdaten (Eurostat) und aus der Landbedeckung (WorldCover).

Jedes Hex der Karte wird an 7 Punkten abgetastet (siehe world.py). Die Bevölkerung eines Kreises wird im Verhältnis
der Probenpunkte, die in ein Hex fallen, auf die Hexe verteilt, so dass jeder Kreis genau einmal gezählt wird. Kleine
Kreise (kreisfreie Städte), die kein Probenpunkt trifft, kommen ganz in das Hex ihres Mittelpunkts (oder in das
nächste Land-Hex, wenn der Mittelpunkt im Wasser liegt). Dichte = Einwohner ÷ Landfläche des Hex; jede andere
Kreislinse ist der nach diesen Einwohnern gewichtete Mittelwert der Kreise im Hex. Landlinsen sind je Hex gemessen
(Anteile aus world.json `pct`).

`county_records` baut je Kreis einen Datensatz aus `nuts_stats`: die NUTS-3-Werte des Kreises und die Werte seiner
NUTS-2-Elternregion (für alle ihre Kreise gleich, in der Linse mit `resolution: "nuts2"` gekennzeichnet).
`LENS_DEFS` ist die Linsenliste (00 §5.9, §5.11); P6c leitet die Kreisspalten daraus ab.

Die Linsen aus dem Zensus-2022-Raster, dem Breitbandatlas und den VGR der Länder (P6b) kommen als Kreiswerte aus
`kreiswerte.extra_values()`. Zensus-Linsen tragen je Kreis eine Abdeckung (Anteil der Einwohner in Zellen mit Wert);
unter `kreiswerte.COVERAGE_MIN` bleibt der Kreiswert null. Jede Linse hat ein maschinenlesbares `year`.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from ..core import nuts, profile
from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, load_interim_payload, write_web
from . import kreiswerte
from .cities import nearest_land

# zensus_grid, breitband, vgrdl und eurostat_lau sind optional (fehlt eine, entfällt ihre Linse mit NOTE im check).
REQUIRES = ["_world", "gisco_nuts", "nuts_stats", "zensus_grid", "breitband", "vgrdl", "eurostat_lau"]
PRODUCES = ["lenses.json"]

GROUPS = [
    {"id": "people", "name": "Menschen"},
    {"id": "prosperity", "name": "Wohlstand"},
    {"id": "knowledge", "name": "Wissen"},
    {"id": "life", "name": "Alltag"},
    {"id": "land", "name": "Land"},
]

NUTS2_NOTE = "Wert der NUTS-2-Region (Regierungsbezirk bzw. Land), für alle ihre Kreise gleich"
DOMAIN_NOTE = " Die Farben reichen vom 2. bis zum 98. Perzentil der Hexe; Werte darüber hinaus erhalten die Endfarbe."
LAND_NOTE = " Anteil der Landpunkte des Hex (Wasser und Pixel ohne Daten zählen nicht), auf ganze Prozent gerundet."
WORLDCOVER = "ESA WorldCover 2021"

# NUTS-2-Werte, die jeder Kreis von seiner Elternregion erbt (Entwurf §6.9).
NUTS2_KEYS = ("unemployment", "poverty", "tertiary", "rd", "life_expectancy")


def _de(v: float, digits: int = 0) -> str:
    """Deutsche Zahl: Tausenderpunkt, Dezimalkomma."""
    s = f"{v:,.{digits}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


# Größte Konfession: Reihenfolge = Index = Wert der Linse (kreiswerte.RELIGION_KEYS).
RELIGION_CATEGORIES = [
    {"id": "catholic", "name": "römisch-katholisch", "color": "#d9a43a"},
    {"id": "protestant", "name": "evangelisch", "color": "#4a78b8"},
    {"id": "other", "name": "sonstige/keine", "color": "#8a8f98",
     "description": "Alle übrigen Einwohner: andere öffentlich-rechtliche Religionsgesellschaften, keine Zugehörigkeit "
                    "oder ohne Angabe"},
]
WORLDCOVER_YEAR = 2021
# Eine Zensus-Linse wird nicht gebaut, wenn weniger als dieser Anteil der Kreise einen Wert hat (zu viele Kreise leer).
MIN_COUNTIES_WITH_VALUE = 0.5


def _zensus_note(weight: str, secret: bool = True) -> str:
    """Vorbehalt jeder Zensus-Linse: Geheimhaltung, Gewichtung, Abdeckungsschwelle, Stichtag (`secret` False: keine
    Zelle des Themas ist geheim, wie beim Durchschnittsalter)."""
    if not secret:
        return ("Aus dem Zensus-2022-Gitter (1 km) auf Kreise gemittelt, Stichtag 15.05.2022. Für dieses Merkmal ist "
                f"keine Zelle geheim gehalten. {weight}")
    limit = _de(kreiswerte.COVERAGE_MIN * 100)
    return (f"Aus dem Zensus-2022-Gitter (1 km) auf Kreise gemittelt, Stichtag 15.05.2022. Geheim gehaltene Zellen fehlen "
            f"und sind nicht ersetzt: Der Wert beschreibt nur die Zellen mit Angabe, und das sind überwiegend dichter "
            f"besiedelte Zellen. {weight} Kreise, in denen weniger als {limit} % der Einwohner in Zellen mit Wert "
            f"leben, zeigen keinen Wert.")


def raster_check_doc(check: dict, names: dict[str, str], eurostat_year, boundary_scale: str) -> dict:
    """Gegenprobe Rasterbevölkerung gegen Kreisbevölkerung für lenses.json (`raster_check`); `boundary_scale` ist der
    Maßstab der Kreisumrisse (gisco_nuts-Interim `scale`, z. B. "1:3 Mio.")."""
    return {"eurostat_year": eurostat_year, "boundary_scale": boundary_scale,
            "n": check["n"], "limit": check["limit"], "over_limit": check["over10"],
            "median": round(check["median"], 6), "p5": round(check["p5"], 6), "p95": round(check["p95"], 6),
            "min": round(check["min"], 6), "max": round(check["max"], 6),
            "outliers": [{"geoid": c, "name": names.get(c) or c, "raster": ras, "eurostat": ref, "deviation": round(dev, 6)}
                         for c, ras, ref, dev in check["outliers"]]}


def _signed_pct(v: float, digits: int = 0) -> str:
    return ("+" if v > 0 else "") + _de(100 * v, digits).replace("-", "−") + " %"


def boundary_scale(gisco: dict) -> str:
    """Maßstab der Kreisumrisse aus dem gisco_nuts-Interim (`scale`, seit P10d). Ein älteres Interim hat ihn nicht:
    dann eine Meldung mit dem Befehl, der es neu schreibt, statt eines KeyError."""
    if not gisco.get("scale"):
        raise ValueError("gisco_nuts-Interim ohne `scale` (älter als P10d): erst "
                         "`uv run python -m pipeline process gisco_nuts` ausführen, dann neu bauen")
    return gisco["scale"]


def polygon_sentence(rc: dict) -> str:
    """Satz für die `note` der Raster-Linsen: Zuordnung über die Kreisgrenzen; Maßstab und Zahlen aus `raster_check`.
    Ein Mangel steht nur da, wenn Kreise über der Grenze liegen; sonst die Zahl (P10d)."""
    top = ", ".join(f"{o['name']} ({_signed_pct(o['deviation'])})" for o in rc["outliers"][:3])
    limit, scale = _de(100 * rc["limit"]), rc["boundary_scale"]
    if not rc["over_limit"]:
        return (f"Die Zellen werden über die Kreisgrenzen im Maßstab {scale} den Kreisen zugeordnet. Bei keinem der "
                f"{rc['n']} Kreise weicht die Rasterbevölkerung (Zensus 2022) um mehr als {limit} % von der "
                f"Eurostat-Bevölkerung ({rc['eurostat_year']}) ab" + (f"; die größten Abweichungen: {top}." if top else "."))
    return (f"Die Zuordnung der Zellen zu Kreisen hängt von der Genauigkeit der Kreisgrenzen ab (Maßstab {scale}): Bei "
            f"kleinen kreisfreien Städten und ihrem Umland können Zellen im falschen Kreis landen. Bei {rc['over_limit']} von "
            f"{rc['n']} Kreisen weicht die Rasterbevölkerung (Zensus 2022) um mehr als {limit} % von der "
            f"Eurostat-Bevölkerung ({rc['eurostat_year']}) ab, am stärksten bei {top}.")


def raster_check_note(rc: dict) -> str:
    """check-NOTE: Kreise über der Grenze und die fünf größten Abweichungen mit Namen."""
    top = "; ".join(f"{o['name']} {_signed_pct(o['deviation'], 1)}" for o in rc["outliers"])
    cause = "; Stadt und Umland tauschen Zellen" if rc["over_limit"] else ""
    return (f"Rasterbevölkerung (Zensus 2022) gegen Kreisbevölkerung (Eurostat {rc['eurostat_year']}): {rc['over_limit']} von "
            f"{rc['n']} Kreisen weichen um mehr als ±{_de(100 * rc['limit'])} % ab (Median {_signed_pct(rc['median'], 1)}, "
            f"Spannweite {_signed_pct(rc['min'], 1)} bis {_signed_pct(rc['max'], 1)}; Kreisgrenzen "
            f"{rc.get('boundary_scale') or 'Maßstab unbekannt'}{cause}); größte Abweichungen: {top}")


def _lens(id, key, group, name, icon, emoji, unit, format, scale, ramp, higher_is, source, resolution, description,
          note=None, categories=None):
    d = {"id": id, "key": key, "group": group, "name": name, "icon": icon, "emoji": emoji, "unit": unit,
         "format": format, "scale": scale, "ramp": ramp, "higher_is": higher_is, "source": source,
         "resolution": resolution, "description": description}
    if note:
        d["note"] = note
    if categories:
        d["categories"] = categories
    return d


# Linsen aus Eurostat (nuts_stats) und WorldCover, in der Reihenfolge von 00 §5.11. `key` = Schlüssel im
# Kreisdatensatz bzw. in world.json `pct` (Befund F11: Linse cropland/grassland, Schlüssel crop/pasture).
LENS_DEFS: list[dict] = [
    _lens("density", "density", "people", "Bevölkerungsdichte", "l-people", "👥", "Einwohner je km²", "int", "log",
          ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"], "neutral", "nuts_stats", "nuts3",
          "Einwohner je km² Landfläche. Die Bevölkerung jedes Kreises (Eurostat, 1. Januar) wird im Verhältnis seiner "
          "Probenpunkte auf die Hexe verteilt, die er berührt; Kreise ohne Probenpunkt kommen ganz in das Hex ihres "
          "Mittelpunkts."),
    _lens("pop_change", "pop_change", "people", "Bevölkerungsveränderung", "l-people", "📈", "‰ je Jahr", "float", "linear",
          ["#2a0f33", "#5b2a6e", "#8f4a8a", "#c47a8f", "#e8b98a", "#f8f0b0"], "neutral", "nuts_stats", "nuts3",
          "Veränderung der Einwohnerzahl im Berichtsjahr je 1.000 Einwohner (Eurostat: Differenz der Bevölkerungsstände "
          "zum 1. Januar). Negative Werte bedeuten Schrumpfung. Je Hex der nach Einwohnern gewichtete Mittelwert der "
          "Kreise.",
          "Bestandsdifferenz der Einwohnerzahl zwischen zwei Stichtagen am 1. Januar (Eurostat). Einzelne kleine Kreise "
          "zeigen Sprünge, deren Ursache aus den Daten nicht hervorgeht."),
    _lens("age65", "age65", "people", "Anteil ab 65", "l-age", "👵", "Anteil der Einwohner ab 65 Jahren", "pct", "linear",
          ["#00224e", "#35456c", "#666970", "#948e77", "#c8b866", "#fee838"], "neutral", "nuts_stats", "nuts3",
          "Anteil der Einwohner ab 65 Jahren an allen Einwohnern des Kreises (Eurostat, 1. Januar), je Hex nach "
          "Einwohnern gewichtet gemittelt."),
    _lens("age", "age", "people", "Durchschnittsalter", "l-age", "🎂", "Jahre", "years", "linear",
          ["#1a0f2e", "#4a2a6a", "#8a4a8f", "#c9708a", "#f0a37a", "#fbe0a8"], "neutral", "zensus_grid", "raster_1km",
          "Durchschnittsalter der Einwohner (Zensus 2022, vollendete Lebensjahre am Stichtag), je Kreis aus den "
          "1-km-Zellen des Zensus-Gitters gemittelt und je Hex nach Einwohnern gewichtet.",
          _zensus_note("Gewichtet mit den Einwohnern der Zelle; die Rohwerte kleiner Zellen schwanken stark und gehen "
                       "nur mit ihrem kleinen Gewicht ein.", secret=False)),
    _lens("foreign", "foreign", "people", "Ausländeranteil", "l-foreign-born", "🌍", "Anteil der Einwohner", "pct",
          "linear", ["#06182b", "#0f3d5e", "#1b6a85", "#3b9a9a", "#86c9a8", "#e6f5c0"], "neutral", "zensus_grid",
          "raster_1km",
          "Anteil der Einwohner mit nicht deutscher Staatsangehörigkeit (Zensus 2022), je Kreis aus den 1-km-Zellen "
          "des Zensus-Gitters gemittelt; Personen mit deutscher und weiterer Staatsangehörigkeit gelten als Deutsche.",
          _zensus_note("Gewichtet mit den Einwohnern der Zelle; besonders viele Zellen sind geheim gehalten. Ob die geheimen "
                       "Zellen mehr oder weniger Ausländer haben als die offenen, lässt sich aus den Daten nicht ablesen; die "
                       "Richtung der Verzerrung ist daher offen.")),
    _lens("religion", "religion", "people", "Größte Konfession", "l-faith-tradition", "⛪", "größte Gruppe", "category",
          "linear", [c["color"] for c in RELIGION_CATEGORIES], "neutral", "zensus_grid", "raster_1km",
          "Die Gruppe mit dem größten Einwohneranteil im Kreis (Zensus 2022, Zugehörigkeit zu einer "
          "öffentlich-rechtlichen Religionsgesellschaft nach dem Melderegister), je Hex die größte Gruppe der Kreise "
          "im Hex nach Einwohnern. „Sonstige/keine“ bündelt alle übrigen Einwohner, auch Konfessionslose und Personen "
          "ohne Angabe, und ist dadurch in Städten und im Osten oft die größte Gruppe.",
          _zensus_note("Gewichtet mit den Einwohnern der Zelle; eine Zelle fehlt ganz, sobald auch nur eine der drei "
                       "Gruppen geheim gehalten ist."), RELIGION_CATEGORIES),
    _lens("gdp_per_capita", "gdp_per_capita", "prosperity", "BIP je Einwohner", "l-income", "💶", "€ je Einwohner", "eur",
          "linear", ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"], "good", "nuts_stats", "nuts3",
          "Bruttoinlandsprodukt je Einwohner (Eurostat, laufende Preise), je Hex nach Einwohnern gewichtet gemittelt. "
          "BIP am Arbeitsort je Einwohner am Wohnort – kreisfreie Städte mit vielen Einpendlern liegen deshalb hoch."),
    _lens("income", "income", "prosperity", "Verfügbares Einkommen je Einwohner", "l-income", "💰", "€ je Einwohner und Jahr",
          "eur", "linear", ["#1c1405", "#4b3a0b", "#857016", "#bfa82b", "#e6d56a", "#fbf5c4"], "good", "vgrdl", "nuts3",
          "Verfügbares Einkommen der privaten Haushalte einschließlich privater Organisationen ohne Erwerbszweck je "
          "Einwohner (Volkswirtschaftliche Gesamtrechnungen der Länder, Kreisergebnisse), je Hex nach Einwohnern "
          "gewichtet gemittelt. Das Einkommen ist vor Abzug von Mieten und Lebenshaltungskosten angegeben."),
    _lens("unemployment", "unemployment", "prosperity", "Arbeitslosenquote", "l-poverty", "💼",
          "Anteil der Erwerbspersonen (15–74 Jahre)", "pct", "linear",
          ["#03051a", "#2a1b4a", "#6a2a6e", "#b13a5f", "#ee7a5a", "#fbd7a0"], "bad", "nuts_stats", "nuts2",
          "Erwerbslose in Prozent der Erwerbspersonen von 15 bis 74 Jahren nach der Definition der ILO (Eurostat, "
          "Arbeitskräfteerhebung); das ist nicht die Arbeitslosenquote der Bundesagentur für Arbeit.", NUTS2_NOTE),
    _lens("poverty", "poverty", "prosperity", "Armuts- oder Ausgrenzungsgefährdung", "l-poverty", "🥣",
          "Anteil der Bevölkerung", "pct", "linear",
          ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"], "bad", "nuts_stats", "nuts2",
          "Anteil der Bevölkerung, der von Armut oder sozialer Ausgrenzung bedroht ist (Eurostat, Kennzahl AROPE: "
          "Armutsrisiko, erhebliche materielle Entbehrung oder Haushalt mit sehr niedriger Erwerbsintensität).",
          NUTS2_NOTE),
    _lens("tertiary", "tertiary", "knowledge", "Tertiärer Abschluss (25–64)", "l-degrees", "🎓",
          "Anteil der 25- bis 64-Jährigen", "pct", "linear",
          ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"], "good", "nuts_stats", "nuts2",
          "Anteil der 25- bis 64-Jährigen mit tertiärem Bildungsabschluss (ISCED 5–8, Eurostat), also Hochschul- und "
          "vergleichbare Abschlüsse wie Meister und Techniker.", NUTS2_NOTE),
    _lens("rd", "rd", "knowledge", "F&E-Ausgaben (Anteil am BIP)", "l-degrees", "🔬", "Anteil am BIP", "pct", "linear",
          ["#071c1f", "#0f4a52", "#1f7a80", "#43a8a0", "#8fd3bd", "#e3f7e8"], "good", "nuts_stats", "nuts2",
          "Ausgaben für Forschung und Entwicklung (Wirtschaft, Staat und Hochschulen zusammen) in Prozent des "
          "regionalen Bruttoinlandsprodukts (Eurostat).", NUTS2_NOTE),
    _lens("broadband", "broadband", "knowledge", "Gigabit-Versorgung der Haushalte", "l-broadband", "📶",
          "Anteil der Privathaushalte", "pct", "linear",
          ["#1a0b2e", "#3c1f6e", "#5a3fb0", "#5f7fe0", "#6fbaf0", "#d6f2ff"], "good", "breitband", "nuts3",
          "Anteil der Privathaushalte, für die ein Festnetzanschluss mit mindestens 1.000 Mbit/s verfügbar ist "
          "(Breitbandatlas, alle Technologien). Es zählt die Verfügbarkeit am Haus, nicht ein gebuchter Anschluss; je "
          "Hex nach Einwohnern gewichtet gemittelt."),
    _lens("homeownership", "homeownership", "life", "Eigentümerquote", "l-homeownership", "🏡",
          "Anteil der bewohnten Wohnungen", "pct", "linear",
          ["#2a0e0e", "#5e2217", "#9a4120", "#d27a35", "#efb862", "#faeab5"], "neutral", "zensus_grid", "raster_1km",
          "Anteil der von Eigentümern bewohnten Wohnungen an allen bewohnten Wohnungen in Wohngebäuden (Zensus 2022, "
          "ohne Wohnheime), je Kreis aus den 1-km-Zellen des Zensus-Gitters gemittelt.",
          _zensus_note("Gewichtet mit den Einwohnern der Zelle; die Zahl der Wohnungen je Zelle liegt nicht vor, die "
                       "Einwohner sind eine Näherung dafür.")),
    _lens("rent", "rent", "life", "Nettokaltmiete je m²", "l-home", "🔑", "€ je m² und Monat", "float", "linear",
          ["#10202e", "#1f4e63", "#3a8a7c", "#a2b85a", "#f0b43f", "#f06a3a"], "neutral", "zensus_grid", "raster_1km",
          "Durchschnittliche Nettokaltmiete je m² Wohnfläche (Zensus 2022; vermietete Wohnungen in Wohngebäuden, ohne "
          "Wohnheime und mietfrei überlassene Wohnungen), je Kreis aus den 1-km-Zellen des Zensus-Gitters gemittelt. "
          "Es sind Bestandsmieten aller laufenden Mietverhältnisse, keine Angebotsmieten.",
          _zensus_note("Gewichtet mit der Zahl der vermieteten Wohnungen je Zelle.")),
    _lens("vacancy", "vacancy", "life", "Leerstandsquote", "l-home", "🏚️", "Anteil der Wohnungen", "pct", "linear",
          ["#13131f", "#2e2d52", "#56497f", "#8a6aa0", "#c496b8", "#f0d4de"], "neutral", "zensus_grid", "raster_1km",
          "Anteil der leer stehenden Wohnungen an allen bewohnten und leer stehenden Wohnungen in Wohngebäuden (Zensus "
          "2022, ohne Ferien- und Freizeitwohnungen), je Kreis aus den 1-km-Zellen des Zensus-Gitters gemittelt.",
          _zensus_note("Gewichtet mit den Einwohnern der Zelle; die Zahl der Wohnungen je Zelle liegt nicht vor, die "
                       "Einwohner sind eine Näherung dafür. Die meisten Zellen sind geheim gehalten, und das sind vor allem kleine "
                       "Zellen; in den kleineren der offenen Zellen eines Kreises ist der Leerstand im Mittel höher als in den "
                       "größeren. Bei geringer Abdeckung liegt der Kreiswert daher eher zu niedrig.")),
    _lens("tourism", "tourism", "life", "Übernachtungen je Einwohner", "l-amenities", "🏖️",
          "Übernachtungen je Einwohner und Jahr", "float", "linear",
          ["#0b2230", "#12506a", "#1f84a0", "#4fb3b8", "#a5dcc0", "#f5f3c4"], "neutral", "nuts_stats", "nuts3",
          "Übernachtungen in Beherbergungsbetrieben (Hotels, Ferienunterkünfte, Campingplätze; Gäste aus dem In- und "
          "Ausland) je Einwohner des Kreises, je Hex nach Einwohnern gewichtet gemittelt."),
    _lens("life_expectancy", "life_expectancy", "life", "Lebenserwartung bei Geburt", "l-uninsured", "🩺", "Jahre",
          "years", "linear", ["#1a0505", "#4a0f2a", "#7a2150", "#b3466b", "#e8806f", "#fbd1a2"], "good", "nuts_stats",
          "nuts2",
          "Lebenserwartung bei der Geburt für Frauen und Männer zusammen (Eurostat).", NUTS2_NOTE),
    _lens("forest", "forest", "land", "Wald", "l-forest", "🌲", "Anteil der Landfläche", "pct", "linear",
          ["#0b1f0f", "#14401c", "#1f6b2b", "#3a9443", "#7fc07a", "#d5efcd"], "neutral", "worldcover", "hex",
          f"Anteil der Baumbedeckung ({WORLDCOVER}, Klasse 10) an der Landfläche des Hex. WorldCover misst "
          "Baumbedeckung, nicht Waldfläche: Auch Parks, Obstwiesen, Feldgehölze und Straßenbäume zählen mit, und Laub- "
          "und Nadelwald sind nicht getrennt.",
          "Auf der Geländekarte wird ein Hex erst als Wald gezeichnet, wenn die Baumbedeckung größer ist als Acker und "
          "Grünland zusammen; diese Linse zeigt den Baumanteil selbst, er liegt daher über der Waldfläche." + LAND_NOTE),
    _lens("cropland", "crop", "land", "Acker", "l-farmland", "🌾", "Anteil der Landfläche", "pct", "linear",
          ["#141d05", "#2f4510", "#557019", "#84a02a", "#b8cf55", "#eef7b8"], "neutral", "worldcover", "hex",
          f"Anteil des Ackerlands ({WORLDCOVER}, Klasse 40) an der Landfläche des Hex.",
          "Auf der Geländekarte gilt ein Hex als Acker, wenn Ackerland die größte Gruppe ist außer der Baumbedeckung "
          "(und diese nicht größer ist als Acker und Grünland zusammen)." + LAND_NOTE),
    _lens("grassland", "pasture", "land", "Grünland", "l-farmland", "🌿", "Anteil der Landfläche", "pct", "linear",
          ["#10200a", "#24451a", "#3f6f25", "#6a9a35", "#a3c85a", "#e6f4b0"], "neutral", "worldcover", "hex",
          f"Anteil des Graslands ({WORLDCOVER}, Klasse 30) an der Landfläche des Hex, überwiegend Wiesen und Weiden.",
          "WorldCover unterscheidet nicht zwischen Wiese, Weide und Rasenfläche; auch Grünflächen in Siedlungen "
          "zählen zum Grasland." + LAND_NOTE),
    _lens("developed", "developed", "land", "Bebauung", "l-developed", "🏙️", "Anteil der Landfläche", "pct", "linear",
          ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"], "neutral", "worldcover", "hex",
          f"Anteil der bebauten Fläche ({WORLDCOVER}, Klasse 50) an der Landfläche des Hex.",
          "Die Karte nutzt eine grobe Überblicksstufe der 10-m-Daten: Jedes Pixel trägt den häufigsten Code seiner "
          "Umgebung, kleine Flächen wie Straßen und lockere Bebauung fallen weg. Die Bebauung wird deshalb "
          "unterschätzt." + LAND_NOTE),
]

# Interim-Quelle jeder Linse aus 00 §5.11, auch der Linsen von P6b (für die NOTE „Linse … fehlt“).
LENS_SOURCES = {
    "density": "nuts_stats", "pop_change": "nuts_stats", "age65": "nuts_stats", "age": "zensus_grid",
    "foreign": "zensus_grid", "religion": "zensus_grid", "gdp_per_capita": "nuts_stats", "income": "vgrdl",
    "unemployment": "nuts_stats", "poverty": "nuts_stats", "tertiary": "nuts_stats", "rd": "nuts_stats",
    "broadband": "breitband", "homeownership": "zensus_grid", "rent": "zensus_grid", "vacancy": "zensus_grid",
    "tourism": "nuts_stats", "life_expectancy": "nuts_stats", "forest": "worldcover", "cropland": "worldcover",
    "grassland": "worldcover", "developed": "worldcover",
}

# Gruppe(n) in nuts_stats["years"], aus der das Datenjahr einer Linse stammt.
YEAR_GROUPS = {
    "density": ("population",), "pop_change": ("pop_change",), "age65": ("population",), "gdp_per_capita": ("gdp",),
    "unemployment": ("unemployment",), "poverty": ("poverty",), "tertiary": ("tertiary",), "rd": ("rd",),
    "tourism": ("tourism", "population"), "life_expectancy": ("life_expectancy",),
}

SYMMETRIC: set[str] = set()  # Linsen mit um 0 symmetrischer Domäne (derzeit keine)


# ---------------------------------------------------------------- Hilfen


def nice(v: float, up: bool) -> float:
    """v rounded outward (up or down) to 2 significant digits."""
    if v == 0:
        return 0
    mag = 10 ** (math.floor(math.log10(abs(v))) - 1)
    return round((math.ceil if up else math.floor)(v / mag) * mag, 10)


def percentile_domain(values: list, log: bool) -> list[float] | None:
    """[2nd, 98th] percentile of the non-null hex values, rounded outward; positive values only on a log scale.

    Bleibt die Domäne leer (lauter gleiche Werte, wie bei einer NUTS-2-Linse mit wenigen Stufen), weicht sie auf den
    größten Wert und zuletzt auf einen kleinen Zuschlag aus, damit `hi > lo` immer gilt."""
    vals = sorted(v for v in values if v is not None and (v > 0 or not log))
    if not vals:
        return None
    lo, hi = vals[int(0.02 * (len(vals) - 1))], vals[int(0.98 * (len(vals) - 1))]
    lo, hi = nice(lo, False), nice(hi, True)
    if hi > lo:
        return [lo, hi]
    hi = nice(vals[-1], True)
    if hi > lo:
        return [lo, hi]
    return [lo, nice(lo + (abs(lo) * 0.1 or 1), True)]


def round_value(v: float | None, fmt: str) -> float | None:
    """Rundung eines Linsen- oder Kreiswerts nach seinem Format (None bleibt None)."""
    if v is None:
        return None
    if fmt == "pct":
        return round(v, 4)
    if fmt in ("int", "eur"):
        return round(v)
    if fmt == "years":
        return round(v, 1)
    return round(v, 2) if abs(v) < 100 else (round(v, 1) if abs(v) < 1000 else round(v))


def _ratio(num, den) -> float | None:
    return None if num is None or not den else num / den


def county_records(world: dict, gisco: dict, stats: dict, extra: dict[str, dict] | None = None) -> list[dict | None]:
    """Je Kreis von `world["counties"]` ein Datensatz (None ohne Einwohnerzahl, dann weder Dichte noch Gewicht).

    NUTS-3-Werte kommen vom Kreis, `NUTS2_KEYS` von der NUTS-2-Elternregion. Ein fehlender Wert ist None, nie 0;
    age65 und tourism sind Quotienten und fehlen, wenn Zähler oder Nenner fehlt. `extra` ({geoid: {Schlüssel: Wert}})
    ergänzt Werte weiterer Quellen (P6b). `land_km2` ist die Landfläche (nicht die Gesamtfläche)."""
    regions = stats.get("regions") or {}
    centre = {c["geoid"]: c for c in gisco.get("counties") or [] if isinstance(c, dict) and "geoid" in c}
    out: list[dict | None] = []
    for geoid in world["counties"]:
        reg = regions.get(geoid) or {}
        pop = reg.get("population")
        if not pop:
            out.append(None)
            continue
        parent = regions.get(nuts.parent(geoid, 2)) or {}
        area = reg.get("area_km2")
        c = centre.get(geoid) or {}
        rec = {
            "geoid": geoid, "name": reg.get("name"), "pop": pop,
            "land_km2": area, "density": _ratio(pop, area),
            "pop_change": reg.get("pop_change"),
            "age65": _ratio(reg.get("pop_65plus"), pop),
            "gdp_per_capita": reg.get("gdp_per_capita"),
            "tourism": _ratio(reg.get("nights"), pop),
            **{k: parent.get(k) for k in NUTS2_KEYS},
            "lon": c.get("lon"), "lat": c.get("lat"),
        }
        rec.update((extra or {}).get(geoid) or {})
        out.append(rec)
    return out


def counties_without_hex(geoids: list[str], county: list[int], stats: dict) -> tuple[list[str], int]:
    """Kreise, die in `county` (Kreis je Hex) kein Hex besitzen, und ihre Einwohner (nuts_stats)."""
    owned = {k for k in county if k >= 0}
    codes = [g for k, g in enumerate(geoids) if k not in owned]
    regions = stats.get("regions") or {}
    return codes, sum((regions.get(g) or {}).get("population") or 0 for g in codes)


def kreis_vorbehalt(codes: list[str], population: int) -> str:
    """Vorbehalt für jede Linse, die Hexe nach Kreis färbt (leer, wenn jeder Kreis ein Hex hat)."""
    n = len(codes)
    if not n:
        return ""
    pop = f"{_de(population / 1e6, 1)} Mio. Einwohner" if population >= 1_000_000 else f"{_de(population)} Einwohner"
    if n == 1:
        return (f"Vorbehalt: 1 Kreis ({pop}) hat kein eigenes Hex und ist in der Hex-Färbung nicht einzeln sichtbar; "
                "sein Wert fließt nur anteilig in die Farbe benachbarter Hexe ein.")
    return (f"Vorbehalt: {n} Kreise (zusammen {pop}) haben kein eigenes Hex und sind in der Hex-Färbung nicht "
            "einzeln sichtbar; ihre Werte fließen nur anteilig in die Farbe benachbarter Hexe ein.")


def lens_year(lens_id: str, stats: dict) -> str | None:
    """Datenjahr einer Linse aus `nuts_stats["years"]` („2025“ oder „2023 und 2025“); None für Landlinsen."""
    years = stats.get("years") or {}
    found = sorted({years[g] for g in YEAR_GROUPS.get(lens_id, ()) if years.get(g)})
    return " und ".join(str(y) for y in found) or None


def lens_year_int(lens_id: str, source: str, stats: dict, stands: dict) -> int | None:
    """Maschinenlesbares Datenjahr (`year`): Eurostat-Gruppe, Stichtag des Zensus, Stand des Breitbandatlas, Jahr der VGR
    bzw. WorldCover 2021. Mischt eine Linse zwei Jahre (Übernachtungen 2025, Einwohner 2024), zählt das Jahr der
    Hauptgröße (erste Gruppe in `YEAR_GROUPS`). None, wenn die Quelle kein Jahr führt."""
    if source == "worldcover":
        return WORLDCOVER_YEAR
    if source in stands:
        return stands[source]["year"]
    years = stats.get("years") or {}
    for g in YEAR_GROUPS.get(lens_id, ()):
        if years.get(g):
            return int(years[g])
    return None


def coverage_summary(lens_id: str, records: list[dict | None]) -> dict | None:
    """Abdeckung einer Zensus-Linse über die Kreise mit Datensatz: Schwelle, Median, Spannweite, Zahl der Kreise mit und
    ohne Wert und die Abdeckung je Kreis. None, wenn kein Kreis eine Abdeckung führt (Quelle fehlt)."""
    key = lens_id
    rows = [(r["geoid"], r[f"{key}_coverage"], r.get(key)) for r in records if r and f"{key}_coverage" in r]
    if not rows:
        return None
    covs = sorted(c for _, c, _ in rows)
    mid = len(covs) // 2
    median = covs[mid] if len(covs) % 2 else (covs[mid - 1] + covs[mid]) / 2
    return {"threshold": kreiswerte.COVERAGE_MIN, "median": round(median, 4), "min": covs[0], "max": covs[-1],
            "counties_with_value": sum(1 for _, _, v in rows if v is not None),
            "counties_null": sum(1 for _, _, v in rows if v is None),
            "by_county": {g: c for g, c, _ in rows}}


def coverage_sentence(cov: dict) -> str:
    """Kennzahl der Abdeckung für die Linsenbeschreibung (Median und Spannweite, Zahl der Kreise ohne Wert)."""
    pct = lambda v: f"{_de(100 * v)} %"  # noqa: E731
    text = (f" Abdeckung: Im Median der Kreise leben {pct(cov['median'])} der Einwohner in Zellen mit Wert "
            f"(Spannweite {pct(cov['min'])} bis {pct(cov['max'])}).")
    n = cov["counties_null"]
    if n == 1:
        text += f" 1 Kreis liegt unter der Schwelle von {pct(cov['threshold'])} und zeigt keinen Wert."
    elif n:
        text += f" {n} Kreise liegen unter der Schwelle von {pct(cov['threshold'])} und zeigen keinen Wert."
    return text


def pop_change_note(records: list[dict | None], stats: dict, base: str) -> str:
    """Hinweis zu `pop_change`: Stichtage aus dem Datenjahr und die größten Ausschläge dieses Datenstands."""
    year = (stats.get("years") or {}).get("pop_change")
    vals = [(r["pop_change"], r["name"] or r["geoid"]) for r in records if r and r.get("pop_change") is not None]
    text = base
    if year:
        text = text.replace("zwischen zwei Stichtagen am 1. Januar", f"vom 1. Januar {year} zum 1. Januar {int(year) + 1}")
    if vals:
        lo, hi = min(vals), max(vals)
        signed = lambda v: ("+" if v > 0 else "") + _de(v, 1).replace("-", "−")  # noqa: E731
        text += f" Größte Ausschläge in diesem Datenstand: {lo[1]} {signed(lo[0])} ‰, {hi[1]} {signed(hi[0])} ‰."
    return text


# ---------------------------------------------------------------- Verteilung Kreis → Hexe


def spread(world: dict, records: list[dict | None]):
    """(weights, density, moved, lost): je Hex die Anteile (Kreisindex, Einwohner) und die Dichte (Einw./km²)."""
    proj = MapProjection(**world["projection"])
    grid = HexGrid(**world["grid"])
    owner, samples = world["owner"], world["county_samples"]
    hex_area = 1.5 * math.sqrt(3) * grid.radius**2
    state_index = {code: i for i, code in enumerate(world["states"])}
    total_hits = Counter(k for s in samples for k in s if k >= 0)

    # Unbeprobte Kreise kommen ins Hex ihres Mittelpunkts (aufs Land verschoben, wenn nötig).
    small_by_cell: dict[int, list[int]] = {}
    moved, lost = [], []
    for k, rec in enumerate(records):
        if not rec or total_hits[k]:
            continue
        if rec.get("lon") is None or rec.get("lat") is None:
            lost.append(rec["geoid"])
            continue
        x, y = proj(rec["lon"], rec["lat"])
        cell = grid.cell_at(x, y)
        if cell < 0 or not samples[cell]:
            cell = nearest_land(grid, owner, max(cell, 0), x, y, state_index.get(rec["geoid"][:3], -1))
            moved.append(rec["name"] or rec["geoid"])
        if cell < 0:
            lost.append(rec["geoid"])
            continue
        small_by_cell.setdefault(cell, []).append(k)

    weights: list[list[tuple[int, float]]] = [[] for _ in range(grid.size)]
    density: list[float | None] = [None] * grid.size
    for i, s in enumerate(samples):
        if not s:
            continue
        parts = [(k, records[k]["pop"] * hits / total_hits[k]) for k, hits in Counter(x for x in s if x >= 0).items() if records[k]]
        parts += [(k, records[k]["pop"]) for k in small_by_cell.get(i, [])]
        land = sum(1 for x in s if x >= 0) or 1  # a hex whose samples all miss counties still counts its centre
        weights[i] = parts
        if parts:
            density[i] = round(sum(p for _, p in parts) / (hex_area * land / len(s)), 2)
    return weights, density, moved, lost


def county_lens_values(defn: dict, records: list[dict | None], weights: list) -> list[float | None]:
    """Je Hex der nach Einwohnern gewichtete Mittelwert des Kreiswerts `key`; Kreise ohne Wert zählen nicht mit,
    ein Hex ohne jeden Wert bekommt None (nie 0). Eine Kategorie-Linse nimmt stattdessen die Kategorie mit dem
    größten Einwohnergewicht (bei Gleichstand den kleineren Index)."""
    key, fmt = defn["key"], defn["format"]
    values: list[float | None] = [None] * len(weights)
    for i, parts in enumerate(weights):
        vals = [(records[k][key], p) for k, p in parts if records[k].get(key) is not None]
        wsum = sum(p for _, p in vals)
        if not wsum:
            continue
        if fmt == "category":
            by_cat: dict[int, float] = {}
            for v, p in vals:
                by_cat[int(v)] = by_cat.get(int(v), 0.0) + p
            values[i] = max(sorted(by_cat), key=lambda c: by_cat[c])
        else:
            values[i] = round_value(sum(v * p for v, p in vals) / wsum, fmt)
    return values


def land_lens_values(defn: dict, world: dict) -> list[float | None]:
    """Anteil der Landbedeckung je Hex (0..1); ohne Landbedeckungsdaten (`cover` 0) und außerhalb: None."""
    pct, owner = world["pct"][defn["key"]], world["owner"]
    cover = world.get("cover") or [1] * len(owner)
    return [round(pct[i] / 100, 2) if owner[i] >= 0 and cover[i] else None for i in range(len(owner))]


# ---------------------------------------------------------------- Bau


def build() -> None:
    world = load_interim("_world")
    gisco = load_interim("gisco_nuts")
    stats_payload = load_interim_payload("nuts_stats")
    stats = stats_payload["data"]
    extra, missing_sources = kreiswerte.extra_values(world, gisco)
    stands = kreiswerte.source_stands()
    if missing_sources:
        print(f"    fehlende Quellen (ihre Linsen entfallen): {', '.join(missing_sources)}")
    records = county_records(world, gisco, stats, extra=extra)
    weights, density, moved, lost = spread(world, records)

    no_pop = [g for g, r in zip(world["counties"], records) if r is None]
    total_counties = sum(r["pop"] for r in records if r)
    total_hexes = sum(p for parts in weights for _, p in parts)
    print(f"    Bevölkerung auf Hexen {_de(total_hexes)} von {_de(total_counties)} ({_de(100 * total_hexes / total_counties, 4)} %)")
    if no_pop:
        print(f"    {len(no_pop)} Kreise ohne Einwohnerzahl (weder Dichte noch Gewicht): {', '.join(no_pop)}")
    if moved:
        print(f"    {len(moved)} unbeprobte Kreise aufs Land verschoben: {', '.join(moved)}")
    if lost:
        print(f"    {len(lost)} Kreise nicht platziert: {', '.join(lost)}")
    homeless, homeless_pop = counties_without_hex(world["counties"], world["county"], stats)
    print(f"    {len(homeless)} Kreise ohne eigenes Hex ({_de(homeless_pop)} Einwohner)")
    caveat = kreis_vorbehalt(homeless, homeless_pop)
    raster_check = None
    if extra:
        check_pop = kreiswerte.population_check(extra, stats.get("regions") or {})
        if check_pop.get("n"):
            raster_check = raster_check_doc(check_pop, {r["geoid"]: r["name"] for r in records if r},
                                            (stats.get("years") or {}).get("population"), boundary_scale(gisco))
            print(f"    Gegenprobe Rasterbevölkerung (Zensus 2022) gegen Kreisbevölkerung (Eurostat {stats['years'].get('population')}): "
                  f"Abweichung Median {100 * check_pop['median']:+.1f} %, 5.–95. Perzentil {100 * check_pop['p5']:+.1f} % bis "
                  f"{100 * check_pop['p95']:+.1f} %, Spannweite {100 * check_pop['min']:+.1f} % bis {100 * check_pop['max']:+.1f} %; "
                  f"{check_pop['over10']} von {check_pop['n']} Kreisen über ±10 %")
            names = {r["geoid"]: r["name"] for r in records if r}
            for code, ras, ref, dev in check_pop["outliers"]:
                print(f"        {code} {names.get(code) or code}: Raster {_de(ras)}, Eurostat {_de(ref)}, {100 * dev:+.1f} %")

    active = {d["id"]: d for d in LENS_DEFS}
    lenses = []
    skipped: dict[str, str] = {}
    for lid in profile.get().lenses:
        defn = active.get(lid)
        if defn is None:
            continue
        if defn["group"] == "land":
            if not world.get("pct"):
                print(f"    _world hat noch keine Landbedeckungsanteile (pct): Linse {lid} übersprungen")
                continue
            values = land_lens_values(defn, world)
        elif lid == "density":
            values = density
        else:
            values = county_lens_values(defn, records, weights)
        cov = coverage_summary(lid, records) if defn["source"] == "zensus_grid" else None
        if cov is not None:
            have = cov["counties_with_value"] / (cov["counties_with_value"] + cov["counties_null"])
            print(f"    Linse {lid}: Abdeckung Median {100 * cov['median']:.1f} %, Minimum {100 * cov['min']:.1f} %; "
                  f"{cov['counties_with_value']} Kreise mit Wert, {cov['counties_null']} ohne (Schwelle {100 * cov['threshold']:.0f} %)")
            if have < MIN_COUNTIES_WITH_VALUE:
                reason = (f"Linse {lid} nicht gebaut: nur {cov['counties_with_value']} von "
                          f"{cov['counties_with_value'] + cov['counties_null']} Kreisen erreichen die Abdeckungsschwelle")
                print(f"    {reason}")
                skipped[lid] = reason
                continue
        if defn["format"] == "category":
            domain = [0, len(defn["categories"]) - 1] if any(v is not None for v in values) else None
        else:
            domain = percentile_domain(values, defn["scale"] == "log")
        if domain is None:
            print(f"    Linse {lid}: kein Hex mit Wert, Linse übersprungen")
            continue
        if lid in SYMMETRIC:
            m = max(abs(domain[0]), abs(domain[1]))
            domain = [-m, m]
        stand = stands.get(defn["source"])
        year = stand["text"] if stand else lens_year(lid, stats)
        lens = {k: v for k, v in defn.items() if k not in ("key", "note", "description")}
        lens["year"] = lens_year_int(lid, defn["source"], stats, stands)
        lens["domain"] = domain
        description = (f"Datenstand {year}: " if year else "") + defn["description"]
        if cov is not None:
            description += coverage_sentence(cov)
        if defn["format"] != "category":
            description += DOMAIN_NOTE
        lens["description"] = description
        note = defn.get("note", "")
        if lid == "pop_change":
            note = pop_change_note(records, stats, note)
        if raster_check and defn["resolution"] == "raster_1km":
            note = f"{note.rstrip('.')}. {polygon_sentence(raster_check)}"
        if caveat and defn["resolution"] != "hex":
            note = f"{note.rstrip('.')}. {caveat}" if note else caveat
        if note:
            lens["note"] = note
        if cov is not None:
            lens["coverage"] = cov
        lens["values"] = values
        lenses.append(lens)

    groups = [g for g in GROUPS if any(l["group"] == g["id"] for l in lenses)]
    vintage = stats_payload.get("vintage") or "Eurostat"
    used = {l["source"] for l in lenses}
    if "zensus_grid" in used:
        vintage += f"; Zensus 2022 (Stichtag {stands['zensus_grid']['text']})" if "zensus_grid" in stands else "; Zensus 2022"
    if "breitband" in used and "breitband" in stands:
        vintage += f"; Breitbandatlas, Stand {stands['breitband']['text']}"
    if "vgrdl" in used and "vgrdl" in stands:
        vintage += f"; VGR der Länder {stands['vgrdl']['text']}"
    if any(l["group"] == "land" for l in lenses):
        vintage += f"; {WORLDCOVER}"
    doc = {"vintage": vintage, "groups": groups, "lenses": lenses}
    if skipped:
        doc["skipped"] = skipped
    if raster_check and any(l["resolution"] == "raster_1km" for l in lenses):
        doc["raster_check"] = raster_check
    write_web("lenses.json", doc)


# ---------------------------------------------------------------- Builder-Prüfung (pipeline check, Teil 3)


def check(web_dir: Path) -> list[tuple[str, str]]:
    """Fehlende Linsen (NOTE), resolution und note je Linse, Kreise ohne eigenes Hex und Kreise ohne Wert."""
    web_dir = Path(web_dir)
    path = web_dir / "lenses.json"
    if not path.exists():
        return [("NOTE", "lenses.json fehlt")]
    doc = json.loads(path.read_text())
    rows = [l for l in doc.get("lenses") or [] if isinstance(l, dict)]
    present = {l.get("id"): l for l in rows}
    out: list[tuple[str, str]] = []

    skipped = doc.get("skipped") or {}
    for lid in profile.get().lenses:
        if lid not in present:
            why = f": {skipped[lid]}" if lid in skipped else ""
            out.append(("NOTE", f"Linse {lid} fehlt (Quelle {LENS_SOURCES.get(lid, '?')}){why}"))

    bad = [f"Linse {l.get('id')}: resolution fehlt" for l in rows if "resolution" not in l]
    bad += [f"Linse {l.get('id')}: note fehlt (resolution {l['resolution']} braucht einen Hinweis)" for l in rows
            if l.get("resolution") in ("nuts2", "raster_1km") and not str(l.get("note") or "").strip()]
    bad += [f"Linse {l.get('id')}: coverage fehlt (resolution raster_1km braucht die Abdeckung je Kreis)" for l in rows
            if l.get("resolution") == "raster_1km" and not isinstance(l.get("coverage"), dict)]
    bad += [f"Linse {l.get('id')}: year muss eine ganze Zahl oder null sein, nicht {l['year']!r}" for l in rows
            if "year" in l and l["year"] is not None and (isinstance(l["year"], bool) or not isinstance(l["year"], int))]
    missing_year = [l.get("id") for l in rows if "year" not in l]  # Vertrag v3: Pflichtfeld (P10d: FAIL statt NOTE)
    if missing_year:
        bad.append(f"year fehlt (ganze Zahl oder null) bei: {', '.join(map(str, missing_year))}")
    out += [("FAIL", m) for m in bad]
    if not bad:
        count = Counter(l["resolution"] for l in rows)
        out.append(("PASS", f"{len(rows)} Linsen mit resolution: " + ", ".join(f"{k} ×{n}" for k, n in sorted(count.items()))))

    for l in rows:
        cov = l.get("coverage")
        if isinstance(cov, dict) and cov.get("by_county"):
            out.append(("NOTE", f"Linse {l['id']}: Abdeckung (Einwohner in Zellen mit Wert) Median {_de(100 * cov['median'], 1)} %, "
                        f"Minimum {_de(100 * cov['min'], 1)} %; {cov['counties_null']} Kreise unter der Schwelle von "
                        f"{_de(100 * cov['threshold'])} % ohne Wert"))

    rc = doc.get("raster_check")
    if isinstance(rc, dict) and rc.get("outliers"):
        out.append(("NOTE", raster_check_note(rc)))

    world_path = web_dir / "world.json"
    stats = _stats_or_none()
    if not world_path.exists() or stats is None:
        out.append(("NOTE", "world.json oder nuts_stats fehlt: Kreise ohne eigenes Hex und ohne Wert nicht gezählt"))
        return out
    world = json.loads(world_path.read_text())
    geoids = [c["geoid"] if isinstance(c, dict) else c for c in world.get("counties") or []]
    codes, pop = counties_without_hex(geoids, world.get("county") or [], stats)
    if codes:
        names = [((stats.get("regions") or {}).get(g) or {}).get("name") or g for g in codes]
        out.append(("NOTE", f"{len(codes)} Kreis{'e' if len(codes) != 1 else ''} ohne eigenes Hex "
                    f"({_de(pop)} Einwohner), in einer Hex-Färbung nie einzeln sichtbar; ihre Werte bleiben in den Daten: "
                    + "; ".join(names)))
    else:
        out.append(("PASS", "jeder Kreis besitzt mindestens ein Hex"))

    records = county_records({"counties": geoids}, {"counties": []}, stats, extra=kreiswerte.ags_values(quiet=True))
    by_key = {d["id"]: d["key"] for d in LENS_DEFS}
    missing = []
    for lid, lens in present.items():
        key = by_key.get(lid)
        if key is None or lens.get("resolution") == "hex":
            continue
        if isinstance(lens.get("coverage"), dict):  # Zensus-Linse: Kreise unter der Abdeckungsschwelle stehen im Bau
            n = len(geoids) - lens["coverage"].get("counties_with_value", 0)
        else:
            n = sum(1 for r in records if r is None or r.get(key) is None)
        if n:
            missing.append(f"{lid} {n}")
    out.append(("NOTE", f"Kreise ohne Wert (in der Linse „keine Daten“, nie 0) von {len(records)}: "
                + (", ".join(missing) if missing else "keine")))
    return out


def _stats_or_none() -> dict | None:
    try:
        return load_interim("nuts_stats")
    except FileNotFoundError:
        return None
