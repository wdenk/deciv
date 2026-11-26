import struct
import unittest
import zlib

from pipeline.core import tiff

# Kachel (tx, ty) des 8x8-Bilds: 4 Zeilen zu je 4 Pixeln. Die Werte sind so gewählt, dass bei
# Predictor 2 negative Differenzen (Überlauf modulo 256) vorkommen.
TILES = {
    (0, 0): [[10, 10, 10, 10]] * 4,
    (1, 0): [[10, 10, 40, 40], [10, 10, 40, 40], [20, 20, 30, 30], [20, 20, 30, 30]],
    (0, 1): [[250, 5, 255, 0], [1, 2, 3, 4], [80, 80, 80, 80], [0, 255, 0, 255]],
    (1, 1): [[90, 90, 90, 90]] * 4,
}
SMALL = [[7, 8, 9, 10], [11, 12, 13, 14], [15, 16, 17, 18], [19, 20, 21, 22]]


def _tile_bytes(rows, predictor):
    if predictor == 2:
        rows = [[(v - (r[i - 1] if i else 0)) & 255 for i, v in enumerate(r)] for r in rows]
    return zlib.compress(bytes(v for r in rows for v in r))


def build_tiff(bo="<", predictor=1):
    """Synthetisches TIFF: IFD 0 = 8x8 Pixel in 2x2 Kacheln zu 4x4, IFD 1 = 4x4 in einer Kachel
    (ohne Geotags, wie die Überblicks-IFDs eines COG). uint8, Deflate, EPSG:4326."""
    E = bo
    geokeys = [1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, 1, 2048, 0, 1, 4326]

    def entries(level):
        w = 8 if level == 0 else 4
        tiles = ([TILES[(0, 0)], TILES[(1, 0)], TILES[(0, 1)], TILES[(1, 1)]] if level == 0 else [SMALL])
        e = [(256, 4, [w]), (257, 4, [w]), (258, 3, [8]), (259, 3, [8]), (277, 3, [1]), (317, 3, [predictor]),
             (322, 4, [4]), (323, 4, [4]), (324, 4, None), (325, 4, None)]
        if level == 0:
            e += [(33550, 12, [0.5, 0.5, 0.0]), (33922, 12, [0.0, 0.0, 0.0, 9.0, 54.0, 0.0]), (34735, 3, geokeys)]
        return sorted(e, key=lambda t: t[0]), [_tile_bytes(r, predictor) for r in tiles]

    levels = [entries(0), entries(1)]
    base = 8 + sum(2 + 12 * len(e) + 4 for e, _ in levels)
    data = bytearray()

    def put(blob):
        off = base + len(data)
        data.extend(blob)
        return off

    ifd_blocks = []
    for e, blobs in levels:
        offs = [put(b) for b in blobs]
        cnts = [len(b) for b in blobs]
        raw = struct.pack(E + "H", len(e))
        for tag, typ, vals in e:
            if tag == 324:
                vals = offs
            elif tag == 325:
                vals = cnts
            fmt = {3: "H", 4: "I", 12: "d"}[typ]
            payload = struct.pack(f"{E}{len(vals)}{fmt}", *vals)
            field = payload.ljust(4, b"\0") if len(payload) <= 4 else struct.pack(E + "I", put(payload))
            raw += struct.pack(E + "HHI", tag, typ, len(vals)) + field
        ifd_blocks.append(raw)
    out = (b"II" if bo == "<" else b"MM") + struct.pack(E + "HI", 42, 8)
    pos = 8
    for i, raw in enumerate(ifd_blocks):
        nxt = pos + len(raw) + 4 if i + 1 < len(ifd_blocks) else 0
        out += raw + struct.pack(E + "I", nxt)
        pos += len(raw) + 4
    assert len(out) == base
    return bytes(out) + bytes(data)


def reader(blob):
    return lambda off, n: blob[off:off + n]


class TiffTest(unittest.TestCase):
    def check(self, bo, predictor):
        blob = build_tiff(bo, predictor)
        ifds = tiff.read_ifds(reader(blob))
        self.assertEqual([(i.width, i.height) for i in ifds], [(8, 8), (4, 4)])
        self.assertEqual((ifds[0].tile_w, ifds[0].tile_h, ifds[0].compression, ifds[0].predictor),
                         (4, 4, 8, predictor))
        self.assertEqual(ifds[0].geokeys[2048], 4326)
        self.assertEqual(ifds[0].geokeys[1025], 1)
        self.assertEqual(ifds[0].tiepoint, (0.0, 0.0, 0.0, 9.0, 54.0, 0.0))
        self.assertEqual(ifds[0].scale, (0.5, 0.5, 0.0))
        self.assertIsNone(ifds[1].geokeys)
        self.assertIsNone(ifds[1].tiepoint)
        self.assertEqual(tiff.tile_index(ifds[0], 1, 0), 1)
        self.assertEqual(tiff.tile_index(ifds[0], 0, 1), 2)
        for (tx, ty), rows in TILES.items():
            k = tiff.tile_index(ifds[0], tx, ty)
            px = tiff.decode_tile(blob[ifds[0].offsets[k]:][:ifds[0].counts[k]], ifds[0])
            self.assertEqual(px, bytes(v for r in rows for v in r), (tx, ty))
        px = tiff.decode_tile(blob[ifds[1].offsets[0]:][:ifds[1].counts[0]], ifds[1])
        self.assertEqual(px, bytes(v for r in SMALL for v in r))

    def test_little_endian(self):
        self.check("<", 1)
        blob = build_tiff("<", 1)
        ifd = tiff.read_ifds(reader(blob))[0]
        px = tiff.decode_tile(blob[ifd.offsets[1]:][:ifd.counts[1]], ifd)
        self.assertEqual(px[:4], bytes([10, 10, 40, 40]))  # bekannte Werte der Kachel (1, 0)

    def test_predictor_2(self):
        self.check("<", 2)

    def test_big_endian(self):
        self.check(">", 1)
        self.check(">", 2)

    def test_tile_index_out_of_range(self):
        ifd = tiff.read_ifds(reader(build_tiff()))[0]
        with self.assertRaises(IndexError):
            tiff.tile_index(ifd, 2, 0)

    def test_rejects_bigtiff_and_garbage(self):
        with self.assertRaises(NotImplementedError):
            tiff.read_ifds(reader(b"II" + struct.pack("<HI", 43, 8)))
        with self.assertRaises(ValueError):
            tiff.read_ifds(reader(b"PNG\r\n\x1a\n\0"))

    def test_rejects_unsupported_tile_encodings(self):
        blob = build_tiff()
        ifd = tiff.read_ifds(reader(blob))[0]
        data = blob[ifd.offsets[0]:][:ifd.counts[0]]
        for field, value in (("compression", 7), ("predictor", 3), ("bits", 16), ("samples", 3)):
            bad = tiff.Ifd(**{**ifd.__dict__, field: value})
            with self.assertRaises(NotImplementedError, msg=field):
                tiff.decode_tile(data, bad)

    def test_wrong_tile_size_raises(self):
        ifd = tiff.read_ifds(reader(build_tiff()))[0]
        with self.assertRaises(ValueError):
            tiff.decode_tile(zlib.compress(b"\0" * 15), ifd)

    def test_short_read_raises(self):
        blob = build_tiff()
        with self.assertRaises(ValueError):  # Kopf nach dem ersten IFD abgeschnitten
            tiff.read_ifds(reader(blob[:60]))


if __name__ == "__main__":
    unittest.main()
