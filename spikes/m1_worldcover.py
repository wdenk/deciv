#!/usr/bin/env python3
"""M1 Machbarkeit: ESA WorldCover 2021 (AWS-COG) nur mit der Standardbibliothek.

Wegwerf-Skript, kein Produktcode. Aufruf (isolierter Modus, kein Eintrag aus dem
aktuellen Verzeichnis im Importpfad):

    python3 -I spikes/m1_worldcover.py [ifd|points|codes|size|all] [--cache-dir DIR]

Liest per HTTP-Range nur TIFF-Kopfdaten und einzelne Kacheln. Jeder Netzabruf
wird mit URL, Status, Bytes und Datum protokolliert (Ausgabe am Ende).
"""
import argparse
import collections
import datetime
import hashlib
import json
import math
import os
import struct
import time
import urllib.error
import urllib.request
import zlib

BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021"
GRID_URL = BASE + "/esa_worldcover_grid.geojson"
UA = "Mozilla/5.0 (compatible; geodata-feasibility-check)"
TILE_DEG = 3.0
VALID_CODES = {0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100}
KM_PER_DEG = math.pi / 180.0 * 6371.0  # Kugelradius 6371 km

# Tag-Nummern
T_NEWSUBFILE, T_WIDTH, T_HEIGHT, T_BITS = 254, 256, 257, 258
T_COMPRESSION, T_SAMPLES, T_PLANAR = 259, 277, 284
T_PREDICTOR = 317
T_TILEW, T_TILEH, T_TILEOFF, T_TILECNT = 322, 323, 324, 325
T_SAMPLEFMT = 339
T_PIXELSCALE, T_TIEPOINT, T_GEOKEYS, T_NODATA = 33550, 33922, 34735, 42113

TYPE_FMT = {1: "B", 2: "s", 3: "H", 4: "I", 6: "b", 7: "B", 8: "h", 9: "i",
            11: "f", 12: "d", 16: "Q"}
TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8,
             11: 4, 12: 8, 16: 8}

LOG = []  # (url, range, status, bytes, iso-datum)


def tile_name(lon, lat):
    la = math.floor(lat / TILE_DEG) * 3
    lo = math.floor(lon / TILE_DEG) * 3
    return "%s%02d%s%03d" % ("N" if la >= 0 else "S", abs(la),
                             "E" if lo >= 0 else "W", abs(lo))


def tile_url(name):
    return "%s/map/ESA_WorldCover_10m_2021_v200_%s_Map.tif" % (BASE, name)


# ----------------------------------------------------------------- HTTP

class Http:
    def __init__(self, cache_dir=None):
        self.cache_dir = cache_dir
        if cache_dir:
            os.makedirs(cache_dir, exist_ok=True)

    def _cache_path(self, url, rng):
        key = hashlib.sha256((url + "|" + str(rng)).encode()).hexdigest()[:32]
        return os.path.join(self.cache_dir, key + ".bin")

    def get(self, url, start=None, length=None, method="GET"):
        """Gibt (status, bytes_body, headers) zurück; protokolliert jeden Abruf."""
        rng = None
        headers = {"User-Agent": UA}
        if start is not None:
            rng = "bytes=%d-%d" % (start, start + length - 1)
            headers["Range"] = rng
        if self.cache_dir and method == "GET":
            p = self._cache_path(url, rng)
            if os.path.exists(p):
                with open(p, "rb") as fh:
                    body = fh.read()
                return 206 if rng else 200, body, {}
        last = None
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers=headers, method=method)
                with urllib.request.urlopen(req, timeout=60) as r:
                    status = r.status
                    body = r.read() if method == "GET" else b""
                    hdrs = dict(r.headers.items())
                break
            except urllib.error.HTTPError as e:
                # 4xx sind endgültig, 5xx wiederholen
                if e.code < 500:
                    LOG.append((url, rng, e.code, 0, _now()))
                    return e.code, b"", dict(e.headers.items())
                last = e
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                last = e
            time.sleep(1.5 * (attempt + 1))
        else:
            raise RuntimeError("Abruf gescheitert: %s (%s)" % (url, last))
        LOG.append((url, rng, status, len(body), _now()))
        if rng and status != 206:
            raise RuntimeError("Server ignoriert Range: %s status %s" % (url, status))
        if self.cache_dir and method == "GET":
            with open(self._cache_path(url, rng), "wb") as fh:
                fh.write(body)
        return status, body, hdrs


def _now():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S%z")


class RangeFile:
    """Dateiähnlicher Zugriff per Range; die ersten HEAD_BYTES werden einmal geholt."""
    HEAD_BYTES = 262144

    def __init__(self, http, url):
        self.http, self.url = http, url
        self.head = None
        self.size = None

    def read(self, off, n):
        if self.head is None:
            st, body, hdrs = self.http.get(self.url, 0, self.HEAD_BYTES)
            self.head = body
            cr = hdrs.get("Content-Range") or hdrs.get("content-range")
            if cr and "/" in cr:
                self.size = int(cr.rsplit("/", 1)[1])
        if off + n <= len(self.head):
            return self.head[off:off + n]
        st, body, _ = self.http.get(self.url, off, n)
        if len(body) != n:
            raise RuntimeError("Range lieferte %d statt %d Bytes (%s @%d)" % (len(body), n, self.url, off))
        return body


# ----------------------------------------------------------------- TIFF

def read_ifds(f):
    """Liest alle IFDs der Kette. Rückgabe: Liste von Dicts {tag: wert}; Werte sind
    Listen (ASCII: str). Nur klassisches TIFF (BigTIFF wird abgelehnt)."""
    hdr = f.read(0, 8)
    if hdr[:2] == b"II":
        bo = "<"
    elif hdr[:2] == b"MM":
        bo = ">"
    else:
        raise ValueError("kein TIFF: %r" % hdr[:2])
    magic = struct.unpack(bo + "H", hdr[2:4])[0]
    if magic != 42:
        raise ValueError("Magic %d (BigTIFF?) nicht unterstützt" % magic)
    off = struct.unpack(bo + "I", hdr[4:8])[0]
    ifds = []
    seen = set()
    while off and off not in seen:
        seen.add(off)
        n = struct.unpack(bo + "H", f.read(off, 2))[0]
        raw = f.read(off + 2, 12 * n + 4)
        nxt = struct.unpack(bo + "I", raw[12 * n:12 * n + 4])[0]
        tags = {}
        for i in range(n):
            tag, typ, cnt = struct.unpack(bo + "HHI", raw[12 * i:12 * i + 8])
            vraw = raw[12 * i + 8:12 * i + 12]
            size = TYPE_SIZE.get(typ)
            if size is None:
                continue
            tot = size * cnt
            data = vraw[:tot] if tot <= 4 else f.read(struct.unpack(bo + "I", vraw)[0], tot)
            if typ == 2:
                tags[tag] = data.rstrip(b"\0").decode("latin-1")
            elif typ in (5, 10):
                fmt = bo + ("II" if typ == 5 else "ii") * cnt
                v = struct.unpack(fmt, data)
                tags[tag] = [v[2 * k] / v[2 * k + 1] for k in range(cnt)]
            else:
                tags[tag] = list(struct.unpack(bo + TYPE_FMT[typ] * cnt, data))
        tags["_bo"] = bo
        ifds.append(tags)
        off = nxt
    return ifds


def parse_geokeys(ifd):
    """GeoKeyDirectory (34735) -> {key_id: wert}; Schlüssel mit Verweis auf andere Tags
    (Doubles/ASCII) werden als ('tag', ...) markiert."""
    d = ifd.get(T_GEOKEYS)
    if not d:
        return {}
    ver, rev, minor, n = d[:4]
    keys = {}
    for i in range(n):
        kid, loc, cnt, val = d[4 + 4 * i:8 + 4 * i]
        keys[kid] = val if loc == 0 else ("tag%d" % loc, cnt, val)
    keys["_header"] = (ver, rev, minor, n)
    return keys


GEOKEY_NAMES = {1024: "GTModelTypeGeoKey", 1025: "GTRasterTypeGeoKey",
                2048: "GeographicTypeGeoKey", 2049: "GeogCitationGeoKey",
                2054: "GeogAngularUnitsGeoKey", 3072: "ProjectedCSTypeGeoKey"}


class Cog:
    """Eine WorldCover-Kachel (COG) mit Georeferenz je Stufe."""

    def __init__(self, http, name):
        self.name = name
        self.url = tile_url(name)
        self.f = RangeFile(http, self.url)
        self.ifds = read_ifds(self.f)
        i0 = self.ifds[0]
        self.keys = parse_geokeys(i0)
        self.w0, self.h0 = i0[T_WIDTH][0], i0[T_HEIGHT][0]
        sx, sy, _sz = i0[T_PIXELSCALE]
        i, j, k, x, y, z = i0[T_TIEPOINT]
        self.tiepoint = (i, j, k, x, y, z)
        self.x0, self.y0 = x, y  # Pixelecke oben links (RasterPixelIsArea, Tiepoint 0,0)
        self.sx, self.sy = sx, sy
        self._tilecache = {}

    def level_info(self, lvl):
        ifd = self.ifds[lvl]
        w, h = ifd[T_WIDTH][0], ifd[T_HEIGHT][0]
        return {"level": lvl, "w": w, "h": h,
                "tw": ifd[T_TILEW][0], "th": ifd[T_TILEH][0],
                "dx": self.sx * self.w0 / w, "dy": self.sy * self.h0 / h}

    def tile_bytes_total(self, lvl):
        return sum(self.ifds[lvl][T_TILECNT])

    def n_tiles(self, lvl):
        return len(self.ifds[lvl][T_TILEOFF])

    def tile(self, lvl, tx, ty):
        """Dekomprimierte Kachel als bytes (tw*th, 8 Bit, 1 Band)."""
        key = (lvl, tx, ty)
        if key in self._tilecache:
            return self._tilecache[key]
        ifd = self.ifds[lvl]
        for tag, want in ((T_COMPRESSION, (8, 32946)), (T_BITS, (8,)), (T_SAMPLES, (1,))):
            if ifd.get(tag, [None])[0] not in want:
                raise NotImplementedError("Tag %d = %r" % (tag, ifd.get(tag)))
        tw, th = ifd[T_TILEW][0], ifd[T_TILEH][0]
        across = -(-ifd[T_WIDTH][0] // tw)
        idx = ty * across + tx
        off, cnt = ifd[T_TILEOFF][idx], ifd[T_TILECNT][idx]
        if cnt == 0:
            raw = bytes(tw * th)
        else:
            _, comp, _ = self.f.http.get(self.url, off, cnt)
            raw = zlib.decompress(comp)
        pred = ifd.get(T_PREDICTOR, [1])[0]
        if pred == 2:
            rows = []
            for r in range(th):
                row = bytearray(raw[r * tw:(r + 1) * tw])
                for c in range(1, tw):
                    row[c] = (row[c] + row[c - 1]) & 255
                rows.append(bytes(row))
            raw = b"".join(rows)
        elif pred != 1:
            raise NotImplementedError("Predictor %d" % pred)
        if len(raw) != tw * th:
            raise ValueError("Kachelgröße %d != %d" % (len(raw), tw * th))
        self._tilecache[key] = raw
        return raw

    def pixel(self, lon, lat, lvl):
        """Code des Pixels, das (lon, lat) enthält. x0/y0 ist die Pixelecke (PixelIsArea):
        Spalte = floor((lon - x0)/dx), Zeile = floor((y0 - lat)/dy)."""
        li = self.level_info(lvl)
        col = math.floor((lon - self.x0) / li["dx"])
        row = math.floor((self.y0 - lat) / li["dy"])
        if not (0 <= col < li["w"] and 0 <= row < li["h"]):
            raise ValueError("Punkt %.5f,%.5f liegt nicht in Kachel %s" % (lon, lat, self.name))
        tx, ty = col // li["tw"], row // li["th"]
        raw = self.tile(lvl, tx, ty)
        return raw[(row % li["th"]) * li["tw"] + (col % li["tw"])], (col, row, tx, ty)

    def footprint_hist(self, lon, lat, lvl):
        """Histogramm der Stufe-0-Pixel unter dem Stufe-lvl-Pixel, das (lon, lat) enthält,
        plus der Wert des Stufe-lvl-Pixels und der Wert des Stufe-0-Pixels in der
        Fußabdruckmitte."""
        li = self.level_info(lvl)
        l0 = self.level_info(0)
        col = math.floor((lon - self.x0) / li["dx"])
        row = math.floor((self.y0 - lat) / li["dy"])
        c0a = math.floor(col * li["dx"] / l0["dx"] + 1e-9)
        c0b = math.ceil((col + 1) * li["dx"] / l0["dx"] - 1e-9)
        r0a = math.floor(row * li["dy"] / l0["dy"] + 1e-9)
        r0b = math.ceil((row + 1) * li["dy"] / l0["dy"] - 1e-9)
        c0b, r0b = min(c0b, l0["w"]), min(r0b, l0["h"])
        h = collections.Counter()
        for r in range(r0a, r0b):
            for c in range(c0a, c0b):
                raw = self.tile(0, c // l0["tw"], r // l0["th"])
                h[raw[(r % l0["th"]) * l0["tw"] + (c % l0["tw"])]] += 1
        mid_c, mid_r = (c0a + c0b) // 2, (r0a + r0b) // 2
        mid = self.tile(0, mid_c // l0["tw"], mid_r // l0["th"])[(mid_r % l0["th"]) * l0["tw"] + (mid_c % l0["tw"])]
        ov = self.pixel(lon, lat, lvl)[0]
        return h, ov, mid, (c0a, c0b, r0a, r0b)

    def histogram(self, lvl):
        """Zählt die Codes über alle Kacheln der Stufe (nur gültiger Bildbereich)."""
        li = self.level_info(lvl)
        across = -(-li["w"] // li["tw"])
        down = -(-li["h"] // li["th"])
        cnt = collections.Counter()
        for ty in range(down):
            for tx in range(across):
                raw = self.tile(lvl, tx, ty)
                vw = min(li["tw"], li["w"] - tx * li["tw"])
                vh = min(li["th"], li["h"] - ty * li["th"])
                for r in range(vh):
                    cnt.update(raw[r * li["tw"]:r * li["tw"] + vw])
        return cnt


# ----------------------------------------------------------------- Aufgaben

POINTS = [
    ("Bodensee", 9.40, 47.60, 80),
    ("Innenstadt München", 11.575, 48.137, 50),
    ("Harz, Wald", 10.70, 51.75, 10),
    ("Hamburg Innenstadt", 9.99, 53.55, 50),
    ("Magdeburger Börde (Acker)", 11.30, 52.05, 40),
]
LEVELS = (3, 4, 5, 6)


def task1(http, name="N51E009"):
    print("## Task 1: Kopf und Georeferenz, Kachel %s" % name)
    cog = Cog(http, name)
    print("URL:", cog.url)
    print("Dateigröße (Content-Range):", cog.f.size)
    print("Byte-Order:", "little-endian" if cog.ifds[0]["_bo"] == "<" else "big-endian")
    print("IFDs:", len(cog.ifds))
    print("GeoKeyDirectory (Version, Revision, Minor, Anzahl):", cog.keys.get("_header"))
    for k, v in sorted((k, v) for k, v in cog.keys.items() if k != "_header"):
        print("  GeoKey %5d %-24s = %r" % (k, GEOKEY_NAMES.get(k, "?"), v))
    model = cog.keys.get(1024)
    raster = cog.keys.get(1025)
    geog = cog.keys.get(2048)
    proj = cog.keys.get(3072)
    print("-> ModelType=%r (2=Geographic), RasterType=%r (1=PixelIsArea, 2=PixelIsPoint), "
          "GeographicType=%r (4326=WGS84), ProjectedCSType=%r" % (model, raster, geog, proj))
    print("ModelTiepoint (I,J,K,X,Y,Z):", cog.tiepoint)
    print("ModelPixelScale (IFD 0):", (cog.sx, cog.sy))
    print("NoData-Tag 42113:", cog.ifds[0].get(T_NODATA))
    print("SampleFormat 339:", cog.ifds[0].get(T_SAMPLEFMT), " Bits:", cog.ifds[0].get(T_BITS),
          " Compression:", cog.ifds[0].get(T_COMPRESSION), " Predictor:", cog.ifds[0].get(T_PREDICTOR),
          " Planar:", cog.ifds[0].get(T_PLANAR))
    print()
    print("| Stufe | Breite x Höhe | Kachel | Kacheln | dx (Grad) | dy (Grad) | dy km | dx km @51N | Bytes (Summe) | NewSubfileType | eigene Geotags |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for lvl, ifd in enumerate(cog.ifds):
        li = cog.level_info(lvl)
        print("| %d | %d x %d | %d | %d | %.7f | %.7f | %.3f | %.3f | %d | %s | %s |" % (
            lvl, li["w"], li["h"], li["tw"], cog.n_tiles(lvl), li["dx"], li["dy"],
            li["dy"] * KM_PER_DEG, li["dx"] * KM_PER_DEG * math.cos(math.radians(51)),
            cog.tile_bytes_total(lvl), ifd.get(T_NEWSUBFILE),
            "ja" if T_PIXELSCALE in ifd else "nein"))
    ext_x = cog.x0 + cog.sx * cog.w0
    ext_y = cog.y0 - cog.sy * cog.h0
    print("\nAusdehnung Stufe 0: lon %.6f..%.6f, lat %.6f..%.6f" % (cog.x0, ext_x, ext_y, cog.y0))
    for lvl in range(1, len(cog.ifds)):
        li = cog.level_info(lvl)
        print("Ausdehnung Stufe %d: lon %.6f..%.6f, lat %.6f..%.6f" % (
            lvl, cog.x0, cog.x0 + li["dx"] * li["w"], cog.y0 - li["dy"] * li["h"], cog.y0))
    return cog


def task2(http, cog_cache):
    print("\n## Task 2: Stichprobe an bekannten Punkten")
    print("| Punkt | lon, lat | Kachel | erwartet | Stufe 0 (10 m) | Stufe 3 | Stufe 4 | Stufe 5 | Stufe 6 | Spalte/Zeile Stufe 6 |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    all_ok = True
    for label, lon, lat, exp in POINTS:
        nm = tile_name(lon, lat)
        if nm not in cog_cache:
            cog_cache[nm] = Cog(http, nm)
        cog = cog_cache[nm]
        vals = {}
        for lvl in (0,) + LEVELS:
            v, pos = cog.pixel(lon, lat, lvl)
            vals[lvl] = v
            if lvl == 6:
                pos6 = pos
        ok = all(vals[l] == exp for l in LEVELS)
        all_ok = all_ok and ok
        print("| %s | %.3f, %.3f | %s | %d | %d | %d | %d | %d | %d | %s%s |" % (
            label, lon, lat, nm, exp, vals[0], vals[3], vals[4], vals[5], vals[6],
            "%d/%d" % pos6[:2], "" if ok else " (ABWEICHUNG)"))
    print("\nalle fünf Punkte auf Stufe 3-6 wie erwartet:", all_ok)

    print("\n### Kachelkante (Review-Fokus 4)")
    # Punkte dicht beiderseits 12.0 E bei 51.5 N (Halle/Leipzig: Kachelkante N51E009 | N51E012)
    # und dicht beiderseits 51.0 N bei 10.0 E (Kante N48E009 | N51E009).
    edge = [("westlich 12E", 11.9990, 51.4800), ("östlich 12E", 12.0010, 51.4800),
            ("südlich 51N", 10.0000, 50.9990), ("nördlich 51N", 10.0000, 51.0010)]
    print("| Punkt | lon, lat | Kachel (aus Koordinate) | Stufe 0 | Stufe 6 | Spalte/Zeile/Kachelindex Stufe 6 | Kachelursprung (x0,y0) |")
    print("|---|---|---|---|---|---|---|")
    for label, lon, lat in edge:
        nm = tile_name(lon, lat)
        if nm not in cog_cache:
            cog_cache[nm] = Cog(http, nm)
        cog = cog_cache[nm]
        v0, _ = cog.pixel(lon, lat, 0)
        v6, p6 = cog.pixel(lon, lat, 6)
        print("| %s | %.4f, %.4f | %s | %d | %d | %s | %.1f, %.1f |" % (
            label, lon, lat, nm, v0, v6, p6, cog.x0, cog.y0))
    print("\n### Offene See (Kodierung von Nord- und Ostsee, keine Erwartung vorgegeben)")
    print("| Punkt | lon, lat | Kachel | Stufe 0 | Stufe 3 | Stufe 6 |")
    print("|---|---|---|---|---|---|")
    for label, lon, lat in (("Nordsee westlich Sylt", 7.50, 54.90), ("Ostsee nördlich Rügen", 13.50, 54.90),
                            ("Nordsee bei Helgoland", 7.90, 54.18)):
        nm = tile_name(lon, lat)
        if nm not in cog_cache:
            cog_cache[nm] = Cog(http, nm)
        c = cog_cache[nm]
        print("| %s | %.2f, %.2f | %s | %d | %d | %d |" % (
            label, lon, lat, nm, c.pixel(lon, lat, 0)[0], c.pixel(lon, lat, 3)[0], c.pixel(lon, lat, 6)[0]))
    print("\n### Fußabdruck-Test: Stufe-0-Pixel unter dem Übersichtspixel (Ground Truth für Georeferenz und Resampling)")
    print("| Punkt | Stufe | Übersichtswert | Modus der Stufe-0-Pixel | Stufe-0-Pixel in der Mitte | Histogramm Stufe 0 im Fußabdruck | Spalten/Zeilen (Stufe 0) |")
    print("|---|---|---|---|---|---|---|")
    fp_pts = POINTS + [("Kante 51N, südlich", 10.0000, 50.9990, None)]
    mode_ok = True
    for label, lon, lat, exp in fp_pts:
        cog = cog_cache[tile_name(lon, lat)]
        for lvl in (5, 6):
            h, ov, mid, box = cog.footprint_hist(lon, lat, lvl)
            top = h.most_common(1)[0][0]
            mode_ok = mode_ok and (ov == top)
            print("| %s | %d | %d | %d | %d | %s | %d-%d / %d-%d |" % (
                label, lvl, ov, top, mid,
                ", ".join("%d:%d" % (c, h[c]) for c in sorted(h)), *box))
    print("\nÜbersichtswert == Modus der Stufe-0-Pixel in allen Fällen:", mode_ok)
    return all_ok


def task2_codes(http, cog_cache):
    print("\n## Task 2 Step 3: vorkommende Codes je gelesener Kachel (ganze Stufe, nur gültiger Bildbereich)")
    names = sorted({tile_name(lon, lat) for _, lon, lat, _ in POINTS})
    print("| Kachel | Stufe | Pixel gezählt | Codes (Anzahl) | nur gültige Codes |")
    print("|---|---|---|---|---|")
    all_valid = True
    for nm in names:
        if nm not in cog_cache:
            cog_cache[nm] = Cog(http, nm)
        for lvl in (3, 4, 5, 6):
            h = cog_cache[nm].histogram(lvl)
            codes = sorted(h)
            ok = set(codes) <= VALID_CODES
            all_valid = all_valid and ok
            print("| %s | %d | %d | %s | %s |" % (
                nm, lvl, sum(h.values()), ", ".join("%d:%d" % (c, h[c]) for c in codes),
                "ja" if ok else "NEIN, fremd: %s" % sorted(set(codes) - VALID_CODES)))
    print("\nkein Mittelwert-Resampling (nur Codes aus %s): %s" % (sorted(VALID_CODES), all_valid))
    print("\n### Klassenanteile je Stufe (Folge des Resamplings: Minderheitsklassen verschwinden)")
    print("| Kachel | Code | " + " | ".join("Stufe %d" % l for l in (3, 4, 5, 6)) + " |")
    print("|---|---|---|---|---|---|")
    for nm in names:
        hs = {l: cog_cache[nm].histogram(l) for l in (3, 4, 5, 6)}
        for code in (10, 30, 40, 50, 80):
            print("| %s | %d | %s |" % (nm, code, " | ".join(
                "%.2f %%" % (100.0 * hs[l][code] / sum(hs[l].values())) for l in (3, 4, 5, 6))))
    return all_valid


def task3(http, cog_cache):
    print("\n## Task 3: Größe Deutschland + Rand (lon 5,5..15,5, lat 47..55,5)")
    st, body, hdrs = http.get(GRID_URL)
    grid = json.loads(body)
    print("Kachelliste: %s, Status %s, %d Bytes, %d Kacheln weltweit" % (GRID_URL, st, len(body), len(grid["features"])))
    lon_min, lon_max, lat_min, lat_max = 5.5, 15.5, 47.0, 55.5
    tiles = []
    for ft in grid["features"]:
        xs = [p[0] for p in ft["geometry"]["coordinates"][0]]
        ys = [p[1] for p in ft["geometry"]["coordinates"][0]]
        if min(xs) < lon_max and max(xs) > lon_min and min(ys) < lat_max and max(ys) > lat_min:
            tiles.append(ft["properties"]["ll_tile"])
    tiles.sort()
    print("Kacheln im Rechteck: %d: %s" % (len(tiles), ", ".join(tiles)))
    sums = collections.defaultdict(int)
    print("\n| Kachel | Dateigröße | Status HEAD | " + " | ".join("Stufe %d Bytes" % l for l in range(0, 7)) + " |")
    print("|---|---|---|" + "---|" * 7)
    for nm in tiles:
        st, _, hd = http.get(tile_url(nm), method="HEAD")
        if st != 200:
            print("| %s | - | %s | (nicht vorhanden) |" % (nm, st))
            continue
        if nm not in cog_cache:
            cog_cache[nm] = Cog(http, nm)
        c = cog_cache[nm]
        row = []
        for lvl in range(0, 7):
            b = c.tile_bytes_total(lvl)
            sums[lvl] += b
            row.append(b)
        print("| %s | %s | %s | %s |" % (nm, hd.get("Content-Length"), st, " | ".join(str(b) for b in row)))
    sig = collections.Counter()
    for nm in tiles:
        c = cog_cache.get(nm)
        if c is None:
            continue
        sig[(tuple(i[T_WIDTH][0] for i in c.ifds), c.keys.get(1024), c.keys.get(1025), c.keys.get(2048),
             c.sx, c.sy,
             tuple((i.get(T_COMPRESSION, [None])[0], i.get(T_PREDICTOR, [1])[0], i.get(T_BITS, [None])[0],
                    i.get(T_TILEW, [None])[0]) for i in c.ifds))] += 1
        exp_name = tile_name(c.x0 + 0.5, c.y0 - 0.5)
        if exp_name != nm:
            print("ABWEICHUNG Kachelursprung: %s hat Tiepoint %.3f,%.3f" % (nm, c.x0, c.y0))
    print("\nKonsistenz der Köpfe (Breiten je Stufe, ModelType, RasterType, GeographicType, Pixelgröße) über alle Kacheln:")
    for k, n in sig.items():
        print("  %d Kacheln: %s" % (n, k))
    print("\n| Stufe | Summe Kachelbytes (komprimiert) | MiB | Pixelgröße dy km | dx km @51N | Pixel Mosaik Deutschland+Rand (roh, 1 Byte/Pixel) |")
    print("|---|---|---|---|---|---|")
    c0 = next(iter(cog_cache.values()))
    out = {}
    for lvl in range(0, 7):
        li = c0.level_info(lvl)
        npx = (lon_max - lon_min) / li["dx"] * (lat_max - lat_min) / li["dy"]
        out[lvl] = (sums[lvl], li, npx)
        print("| %d | %d | %.2f | %.3f | %.3f | %.0f |" % (
            lvl, sums[lvl], sums[lvl] / 1048576, li["dy"] * KM_PER_DEG,
            li["dx"] * KM_PER_DEG * math.cos(math.radians(51)), npx))
    return tiles, out


def interim(http, cog_cache, tiles, lvl):
    """Lädt Stufe lvl aller Kacheln, setzt sie zu einem Mosaik zusammen (Raster lon 3..18,
    lat 45..57, fehlende Kacheln = 0), schneidet lon 5,5..15,5 / lat 47..55,5 aus und misst
    Rohgröße und zlib-Größe."""
    c0 = next(iter(cog_cache.values()))
    li = c0.level_info(lvl)
    w = li["w"]
    dx = li["dx"]
    gx0, gy0 = 3.0, 57.0
    cols, rows = 5 * w, 4 * w
    mosaic = [bytearray(cols) for _ in range(rows)]
    before = sum(x[3] for x in LOG)
    for nm in tiles:
        c = cog_cache[nm]
        ox = int(round((c.x0 - gx0) / 3.0)) * w
        oy = int(round((gy0 - c.y0) / 3.0)) * w
        across = -(-li["w"] // li["tw"])
        down = -(-li["h"] // li["th"])
        for ty in range(down):
            for tx in range(across):
                raw = c.tile(lvl, tx, ty)
                vw = min(li["tw"], w - tx * li["tw"])
                vh = min(li["th"], w - ty * li["th"])
                for r in range(vh):
                    gr = oy + ty * li["th"] + r
                    gc = ox + tx * li["tw"]
                    mosaic[gr][gc:gc + vw] = raw[r * li["tw"]:r * li["tw"] + vw]
    ca, cb = math.floor((5.5 - gx0) / dx), math.ceil((15.5 - gx0) / dx)
    ra, rb = math.floor((gy0 - 55.5) / dx), math.ceil((gy0 - 47.0) / dx)
    crop = b"".join(bytes(mosaic[r][ca:cb]) for r in range(ra, rb))
    cnt = collections.Counter(crop)
    print("Stufe %d: Mosaik %d x %d, Ausschnitt Spalten %d..%d, Zeilen %d..%d = %d x %d Pixel; "
          "roh %d Bytes, zlib(9) %d Bytes; zusätzlich geladen %d Bytes; Codeverteilung %s; Anteil Code 0: %.2f %%" % (
              lvl, cols, rows, ca, cb, ra, rb, cb - ca, rb - ra, len(crop), len(zlib.compress(crop, 9)),
              sum(x[3] for x in LOG) - before, dict(sorted(cnt.items())), 100.0 * cnt[0] / len(crop)))
    print("  Raster: x0 = %.1f + %d * dx, y0 = %.1f - %d * dy, dx = dy = %.9f Grad (3/%d)" % (gx0, ca, gy0, ra, dx, w))
    return crop


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task", nargs="?", default="all", choices=["ifd", "points", "codes", "size", "all"])
    ap.add_argument("--cache-dir", default=None, help="Ordner für Rohdaten (nicht im Repository)")
    a = ap.parse_args()
    http = Http(a.cache_dir)
    cache = {}
    if a.task in ("ifd", "all"):
        cache["N51E009"] = task1(http)
    if a.task in ("points", "all"):
        task2(http, cache)
    if a.task in ("codes", "all"):
        task2_codes(http, cache)
    if a.task in ("size", "all"):
        tiles, _ = task3(http, cache)
        print("\n## Interimgröße (Ausschnitt lon 5,5..15,5 / lat 47..55,5)")
        for lvl in (6, 5):
            interim(http, cache, tiles, lvl)
    print("\n## Abrufprotokoll (%d Abrufe, %d Bytes Nutzlast)" % (len(LOG), sum(x[3] for x in LOG)))
    agg = collections.OrderedDict()
    for url, rng, st, nb, ts in LOG:
        k = (url, st)
        e = agg.setdefault(k, [0, 0, ts])
        e[0] += 1
        e[1] += nb
    print("| URL | Status | Abrufe | Bytes | erster Abruf |")
    print("|---|---|---|---|---|")
    for (url, st), (n, nb, ts) in agg.items():
        print("| %s | %s | %d | %d | %s |" % (url, st, n, nb, ts))


if __name__ == "__main__":
    main()
