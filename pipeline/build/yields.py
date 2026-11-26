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
