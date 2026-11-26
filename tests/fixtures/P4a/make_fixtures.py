"""Erzeugt die Fixtures dieses Ordners aus den echten Abrufen (Stand 2026-11-26).

    uv run python tests/fixtures/P4a/make_fixtures.py [<Bulk-Ordner mit <tabelle>.tsv.gz>]

Liest data/raw/nuts_stats/<tabelle>_L<ebene>.json (die echten JSON-stat-Antworten von `fetch`) und behält nur
ein paar Regionen und die Jahre ab 2021, mit unveränderter Struktur (Kopf, Dimensionen, Flaggen `status`,
dünn besetzte `value`-Indizes). Der Block `extension` (Anmerkungen) entfällt.

Behalten: DE; DE1, DE3, DEG; DE11, DE30, DEG0; DE111, DE300, DE600, DEG0Q, DEG0T, DEG0F (Thüringen 2021 und 2024)
und je Ebene eine österreichische Region (Beweis: ausländische Regionen kommen nicht ins Interim).
Einziger erfundener Wert: Extra-Regio `DEZZZ` in den NUTS-3-Antworten von Bevölkerung und BIP (kommt in den echten
Antworten nicht vor, soll aber wegfallen). Optional wird aus der echten Bulk-Datei von `nama_10r_3gdp` eine
gekürzte `nama_10r_3gdp.tsv.gz` mit denselben Regionen und Jahren erzeugt.
"""

import gzip
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE.parents[2] / "data" / "raw" / "nuts_stats"
KEEP = {
    0: ["DE"],
    1: ["DE1", "DE3", "DEG", "AT1"],
    2: ["DE11", "DE30", "DEG0", "AT13", "DEZZ"],
    3: ["DE111", "DE300", "DE600", "DEG0Q", "DEG0T", "DEG0F", "AT130"],
}
FIRST_YEAR = 2021
EXTRA_REGIO = {("demo_r_pjanaggr3", 3), ("nama_10r_3gdp", 3)}


def shrink(doc: dict, level: int, extra: bool) -> dict:
    ids, size = doc["id"], doc["size"]
    cats = {}
    for d in ids:
        idx = doc["dimension"][d]["category"]["index"]
        cats[d] = sorted(idx, key=idx.__getitem__) if isinstance(idx, dict) else list(idx)
    gi, ti = ids.index("geo"), ids.index("time")
    keep_geo = [g for g in cats["geo"] if g in KEEP[level]]
    keep_time = [t for t in cats["time"] if int(t) >= FIRST_YEAR]
    new_cats = {d: list(c) for d, c in cats.items()}
    new_cats["geo"], new_cats["time"] = keep_geo, keep_time
    if extra:
        new_cats["geo"] = keep_geo + ["DEZZZ"]

    def strides(shape):
        out = [1] * len(shape)
        for i in range(len(shape) - 2, -1, -1):
            out[i] = out[i + 1] * shape[i + 1]
        return out

    old_sh, new_sh = [len(cats[d]) for d in ids], [len(new_cats[d]) for d in ids]
    old_st, new_st = strides(old_sh), strides(new_sh)
    old_pos = [{c: i for i, c in enumerate(cats[d])} for d in ids]
    value, status = {}, {}
    for new_flat, key in enumerate(itertools.product(*[new_cats[d] for d in ids])):
        if "DEZZZ" in key:
            if key[ti] == keep_time[-1]:
                value[str(new_flat)] = 1  # erfundene Extra-Regio-Zelle (jüngstes Jahr)
            continue
        old_flat = sum(old_pos[i][k] * old_st[i] for i, k in enumerate(key))
        if str(old_flat) in doc["value"]:
            value[str(new_flat)] = doc["value"][str(old_flat)]
        if str(old_flat) in doc.get("status", {}):
            status[str(new_flat)] = doc["status"][str(old_flat)]
    dimension = {}
    for d in ids:
        src = doc["dimension"][d]
        labels = src["category"].get("label", {})
        entry = {"label": src["label"], "category": {"index": {c: i for i, c in enumerate(new_cats[d])},
                                                       "label": {c: labels.get(c, "Extra-Regio NUTS 3") for c in new_cats[d]}}}
        dimension[d] = entry
    out = {"version": doc["version"], "class": doc["class"], "label": doc["label"], "source": doc["source"],
           "updated": doc["updated"], "value": value, "status": status, "id": ids, "size": new_sh, "dimension": dimension}
    return out


def main() -> None:
    for src in sorted(RAW.glob("*_L[0-3].json")):
        table, level = src.stem.rsplit("_L", 1)
        doc = json.loads(src.read_text(encoding="utf-8"))
        out = shrink(doc, int(level), (table, int(level)) in EXTRA_REGIO)
        (HERE / src.name).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(src.name, len(out["value"]), "Werte")
    if len(sys.argv) > 1:
        bulk = Path(sys.argv[1]) / "nama_10r_3gdp.tsv.gz"
        keep = {g for gs in KEEP.values() for g in gs}
        with gzip.open(bulk, "rt", encoding="utf-8") as f:
            head = f.readline().rstrip("\n").split("\t")
            cols = [i for i, p in enumerate(head) if i == 0 or int(p) >= FIRST_YEAR]
            lines = ["\t".join(head[i] for i in cols)]
            for line in f:
                cells = line.rstrip("\n").split("\t")
                if cells[0].split(",")[-1] in keep:
                    lines.append("\t".join(cells[i] for i in cols))
        with gzip.GzipFile(HERE / "nama_10r_3gdp.tsv.gz", "wb", mtime=0) as gz:
            gz.write(("\n".join(lines) + "\n").encode("utf-8"))
        print("nama_10r_3gdp.tsv.gz", len(lines) - 1, "Zeilen")


if __name__ == "__main__":
    main()
