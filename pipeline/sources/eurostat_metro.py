from ..core import nuts, profile
from ..core.source import Source, SourceInfo
from ..core.xlsx import xlsx_records

URL = "https://ec.europa.eu/eurostat/documents/4313761/4311719/Metro-regions-NUTS-2016.xlsx"
FILE = "Metro-regions-NUTS-2016.xlsx"
SHEET = "List of 2016 metroregions"


class EurostatMetro(Source):
    info = SourceInfo(
        id="eurostat_metro",
        title="Metropolregionen nach NUTS 3 (Stand NUTS 2016)",
        publisher="Eurostat",
        homepage="https://ec.europa.eu/eurostat/web/metropolitan-regions/methodology",
        license="nicht geprüft",
        description="Ordnet jede NUTS-3-Region einer Metropolregion zu (Datei Metro-regions-NUTS-2016.xlsx). "
        "Die Kennungen werden auf NUTS 2024 übersetzt (DEG0F wird DEG0T); Werte bleiben unverändert.",
        used_for=["Metropolregionen als Stadtbanner", "Mitglieder (Kreise) je Metropolregion"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        p = profile.get()
        names: dict[str, str] = {}
        raw: dict[str, set[str]] = {}
        for r in xlsx_records(self.raw_dir / FILE, "NUTS_ID", sheet=SHEET):
            code, metro = r.get("NUTS_ID", ""), r.get("MREG_CODE", "")
            # Nach Kennung des Mitglieds, nicht nach „Country code“: Basel (CH003M) hat das deutsche Mitglied DE139.
            if not metro or not p.in_area(code):
                continue
            raw.setdefault(metro, set()).add(code)
            names.setdefault(metro, r.get("Name of the metro region", ""))
        metros, owner = {}, {}
        for metro in sorted(raw):
            members = nuts.codes_to_2024(raw[metro])
            for m in members:
                if owner.setdefault(m, metro) != metro:
                    raise ValueError(f"{m} gehört zu zwei Metropolregionen: {owner[m]} und {metro}")
            metros[metro] = {"name": names[metro], "members": members}
        return {"vintage": "Metropolregionen, NUTS 2016 (Kennungen auf NUTS 2024 übersetzt)", "_files": [FILE],
                "metros": metros}
