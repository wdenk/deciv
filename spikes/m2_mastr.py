"""M2 Machbarkeit MaStR-Gesamtexport (Wegwerf-Skript, nur Standardbibliothek).

Aufruf (aus einem anderen Ordner als dem der Downloads, mit isoliertem Interpreter):

    python3 -I spikes/m2_mastr.py url
    python3 -I spikes/m2_mastr.py list   [ZIP-URL]
    python3 -I spikes/m2_mastr.py fetch  ZIEL.zip [ZIP-URL]
    python3 -I spikes/m2_mastr.py scan   ZIP-Pfad-oder-URL EINTRAG [EINTRAG ...]
    python3 -I spikes/m2_mastr.py group  ZIP-Pfad GRUPPE   (z. B. EinheitenSolar: alle Teildateien)
"""
import io
import re
import sys
import time
import urllib.request
import zipfile
import resource
import xml.etree.ElementTree as ET
from collections import Counter

UA = "research-script/1.0"
PAGE = "https://www.marktstammdatenregister.de/MaStR/Datendownload"
LINK_RE = re.compile(r'https://download\.marktstammdatenregister\.de/Gesamtdatenexport_\d{8}_[\d.]+\.zip')


def http(url, method="GET", headers=None):
    req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, **(headers or {})})
    return urllib.request.urlopen(req, timeout=60)


def find_url():
    html = http(PAGE).read().decode("utf-8", "replace")
    links = sorted(set(LINK_RE.findall(html)))
    return links, html


def head(url):
    with http(url, "HEAD") as r:
        return r.status, dict(r.headers)


class RangeFile(io.RawIOBase):
    """Seekbare Datei über HTTP-Range, damit zipfile ein entferntes ZIP lesen kann."""

    def __init__(self, url):
        self.url = url
        self.size = int(head(url)[1]["Content-Length"])
        self.pos = 0
        self.requests = 0
        self.bytes = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    BLOCK = 1 << 20

    def _block(self, idx):
        if getattr(self, "_cache", (None,))[0] == idx:
            return self._cache[1]
        start = idx * self.BLOCK
        end = min(start + self.BLOCK, self.size) - 1
        with http(self.url, headers={"Range": f"bytes={start}-{end}"}) as r:
            data = r.read()
        self.requests += 1
        self.bytes += len(data)
        self._cache = (idx, data)
        return data

    def read(self, n=-1):
        if n < 0 or self.pos + n > self.size:
            n = self.size - self.pos
        out = []
        while n > 0:
            idx, off = divmod(self.pos, self.BLOCK)
            chunk = self._block(idx)[off:off + n]
            if not chunk:
                break
            out.append(chunk)
            self.pos += len(chunk)
            n -= len(chunk)
        return b"".join(out)

    def readinto(self, b):
        d = self.read(len(b))
        b[:len(d)] = d
        return len(d)


def cmd_url():
    links, _ = find_url()
    print("Links im statischen HTML (Gesamtdatenexport, ohne Stichtag):")
    for l in links:
        print(" ", l)
    return links


def cmd_list(url):
    st, h = head(url)
    print("HEAD", st, {k: h.get(k) for k in ("Content-Length", "Last-Modified", "Accept-Ranges", "Content-Type")})
    rf = RangeFile(url)
    t = time.time()
    with zipfile.ZipFile(rf) as z:
        infos = z.infolist()
    print(f"Zentralverzeichnis: {len(infos)} Einträge, {rf.requests} Anfragen, {rf.bytes} Bytes, {time.time()-t:.1f}s")
    groups = Counter()
    sizes = Counter()
    comp = Counter()
    for i in infos:
        g = re.sub(r"_\d+\.xml$", "", i.filename)
        groups[g] += 1
        sizes[g] += i.file_size
        comp[g] += i.compress_size
    for g in sorted(sizes, key=lambda k: -sizes[k]):
        print(f"  {g:45s} {groups[g]:3d} Dateien  {sizes[g]/1e6:10.1f} MB entpackt  {comp[g]/1e6:9.1f} MB gepackt")
    print("Summe entpackt MB:", round(sum(sizes.values()) / 1e6, 1), " gepackt MB:", round(sum(comp.values()) / 1e6, 1))
    return infos


def cmd_fetch(dest, url):
    t = time.time()
    n = 0
    with http(url) as r, open(dest, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            n += len(b)
            if (n >> 20) % 100 == 0:
                print(f"{n/1e6:.0f} MB {time.time()-t:.0f}s", flush=True)
    print(f"fertig {n} Bytes in {time.time()-t:.0f}s")


def open_zip(src):
    if src.startswith("http"):
        return zipfile.ZipFile(RangeFile(src))
    return zipfile.ZipFile(src)


def sniff(raw):
    """Kodierung aus der BOM bzw. der XML-Deklaration ableiten."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return "utf-16"
    if raw[:3] == b"\xef\xbb\xbf":
        return "utf-8-sig"
    m = re.match(rb'<\?xml[^>]*encoding=["\']([^"\']+)', raw[:200])
    return m.group(1).decode() if m else "utf-8 (ohne Deklaration)"


CODE_FIELDS = {"EinheitBetriebsstatus", "Energietraeger", "Lage", "Seelage", "Technologie", "ArtDerWasserkraftanlage",
               "Batterietechnologie", "Hauptbrennstoff", "Einsatzort", "EinheitSystemstatus", "Pumpspeichertechnologie",
               "StromspeicherOhneWasserkraft", "Bundesland", "ArtDerSolaranlage", "Einspeisungsart", "Hersteller",
               "SpeicherEinheitTyp", "Land", "Speichertechnologie", "TechnologieStromerzeugung"}


def num(s):
    try:
        return float(s.replace(",", ".")) if s is not None else None
    except ValueError:
        return None


def load_catalog(z):
    """Katalogwerte.xml: Id -> Klartext (Betriebsstatus, Energieträger, Lage, Technologie ...)."""
    cat = {}
    with z.open("Katalogwerte.xml") as f:
        for _, el in ET.iterparse(f):
            if el.tag == "Katalogwert":
                cat[el.findtext("Id")] = el.findtext("Wert")
                el.clear()
    return cat


def scan(z, names, cat=None, show=3, fields=True):
    """Streamt einen oder mehrere Einträge mit iterparse und zählt Felder (aggregiert über alle Teildateien)."""
    t = time.time()
    n = 0
    filled = Counter()
    values = {}                      # Feld -> Counter der Codewerte
    op = Counter()                   # nur Status 35 "In Betrieb"
    op_mw = Counter()                # Energieträger -> MW (>= 1 MW, in Betrieb)
    lokationen = set()
    bands = {b: [0, 0, 0.0, 0.0] for b in (1, 10, 50, 100, 300)}  # n, n mit Koordinate, MW, MW ohne Koordinate
    nocoord = []
    samples = []
    first = True
    for name in names:
        with z.open(name) as f:
            raw = f.read(300)
        if first:
            print(f"\n=== {names[0]} (+{len(names)-1} weitere): Kodierung={sniff(raw)}  Kopf={raw[:60]!r}")
            first = False
        unit_tag = None
        with z.open(name) as f:
            root = None
            for ev, el in ET.iterparse(f, events=("start", "end")):
                if ev == "start":
                    if root is None:
                        root = el
                    continue
                child = {c.tag: (c.text or "").strip() for c in el}
                if "EinheitMastrNummer" not in child:
                    continue
                if unit_tag is None:
                    unit_tag = el.tag
                if el.tag != unit_tag:
                    continue
                n += 1
                for k, v in child.items():
                    if v != "":
                        filled[k] += 1
                        if k in CODE_FIELDS:
                            values.setdefault(k, Counter())[v] += 1
                if child.get("EinheitBetriebsstatus") == "35":
                    op["n"] += 1
                    br = num(child.get("Bruttoleistung"))
                    nn = num(child.get("Nettonennleistung"))
                    kw = br if br is not None else nn
                    mw = kw / 1000 if kw is not None else None   # Einheit kW (Windanlage 3000 = 3 MW)
                    if mw is None or mw < 1:
                        continue
                    has_coord = bool(child.get("Breitengrad") and child.get("Laengengrad"))
                    e = child.get("Energietraeger")
                    op["n>=1MW"] += 1
                    op_mw[e] += mw
                    for b, acc in bands.items():
                        if mw >= b:
                            acc[0] += 1
                            acc[2] += mw
                            if has_coord:
                                acc[1] += 1
                            else:
                                acc[3] += mw
                    if mw >= 50 and not has_coord:
                        nocoord.append((mw, child.get("NameStromerzeugungseinheit"), child.get("Postleitzahl"),
                                        child.get("Ort"), child.get("Gemeindeschluessel"), child.get("Landkreis"), e))
                    if has_coord:
                        op["n>=1MW mit Koordinate"] += 1
                    if child.get("LokationMaStRNummer"):
                        op["n>=1MW mit Lokation"] += 1
                        lokationen.add(child["LokationMaStRNummer"])
                    if child.get("Inbetriebnahmedatum"):
                        op["n>=1MW mit Inbetriebnahme"] += 1
                    if child.get("Seelage") or child.get("Bundesland") == "1416":
                        op["n>=1MW See/AWZ"] += 1
                        if has_coord:
                            op["n>=1MW See/AWZ mit Koordinate"] += 1
                    if len(samples) < show and has_coord:
                        samples.append({k: child.get(k) for k in (
                            "EinheitMastrNummer", "LokationMaStRNummer", "Breitengrad", "Laengengrad", "Bruttoleistung",
                            "Nettonennleistung", "EinheitBetriebsstatus", "Inbetriebnahmedatum", "Energietraeger",
                            "NameStromerzeugungseinheit", "AnlagenbetreiberMastrNummer")})
                el.clear()
                if n % 20000 == 0:
                    root.clear()  # sonst hält die Wurzel alle leeren Kinder im Speicher
    dt = time.time() - t
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(f"Einheiten: {n}  Zeit {dt:.1f}s  maxrss={rss/1e6:.0f} MB (macOS-Bytes)")
    if fields:
        print("Felder (gefüllt / n):")
        for k, c in sorted(filled.items()):
            print(f"   {k:45s} {c:9d} / {n}")
    dec = (lambda v: f"{v}={cat.get(v)}") if cat else (lambda v: v)
    for k, c in sorted(values.items()):
        print(f"Werte {k}:", {dec(v): n_ for v, n_ in c.most_common(14)})
    print("In Betrieb (Status 35):", dict(op), f"verschiedene Lokationen (>=1 MW): {len(lokationen)}")
    for b, (bn, bc, bmw, bmwn) in bands.items():
        print(f"   In Betrieb >= {b} MW: {bn} Einheiten, {bc} mit Koordinate ({100*bc/max(bn,1):.1f} %), "
              f"{bmw:.0f} MW, davon ohne Koordinate {bmwn:.0f} MW ({100*bmwn/max(bmw,1):.1f} %)")
    for row in sorted(nocoord, reverse=True)[:8]:
        print("   ohne Koordinate (>= 50 MW):", row)
    for e, v in op_mw.most_common(10):
        print(f"   In Betrieb >= 1 MW, {dec(e) if e else e}: {v:.0f} MW (Bruttoleistung kW/1000)")
    for smp in samples:
        print("Beispiel:", smp)
    return n, dt


def main(argv):
    cmd = argv[1]
    if cmd == "url":
        cmd_url()
    elif cmd == "list":
        cmd_list(argv[2] if len(argv) > 2 else cmd_url()[-1])
    elif cmd == "fetch":
        cmd_fetch(argv[2], argv[3] if len(argv) > 3 else cmd_url()[-1])
    elif cmd == "scan":
        z = open_zip(argv[2])
        cat = load_catalog(z)
        scan(z, argv[3:], cat=cat)
        if hasattr(z.fp, "requests"):
            print("Range-Anfragen:", z.fp.requests, "Bytes:", z.fp.bytes)
    elif cmd == "group":
        # alle Teildateien einer Gruppe, z. B. EinheitenSolar -> EinheitenSolar_1.xml ... _67.xml
        z = open_zip(argv[2])
        cat = load_catalog(z)
        rx = re.compile(re.escape(argv[3]) + r"(_(\d+))?\.xml")
        names = sorted((i.filename for i in z.infolist() if rx.fullmatch(i.filename)),
                       key=lambda n: int(rx.fullmatch(n).group(2) or 0))
        print(f"{len(names)} Teildateien: {names[0]} ... {names[-1]}")
        scan(z, names, cat=cat, fields=False)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
