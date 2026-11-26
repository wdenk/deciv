"""build/world.py: relief and land-cover rules from the profile, and a synthetic build."""

import contextlib
import dataclasses
import io
import json
import os
import re
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from pipeline.build import world
from pipeline.build.world import is_valley_floor
from pipeline.core import paths, profile, store
from pipeline.core.geo import MapProjection
from pipeline.core.hexgrid import SQRT3, HexGrid

# --- synthetic mini area around (10° E, 51° N) ------------------------------------------------------
# Two states side by side, a foreign country to the east, sea everywhere else.
DE1 = (9.4, 50.8, 10.0, 51.2)
DE2 = (10.0, 50.8, 10.6, 51.2)
CZ = (10.6, 50.6, 11.4, 51.4)
TINY = (10.30, 51.10, 10.305, 51.105)  # a county far smaller than a hex (Schwabach-sized), inside DE2
ROUGH_W = 10.2  # DE2 is hilly east of this meridian; the gap keeps DE1's border hexes on flat ground
URBAN = (9.60, 50.94, 9.76, 51.06)  # built-up block in DE1, somewhat larger than a hex
SEA_M, DE_M, CZ_M = -200.0, 100.0, 300.0


def inside(box, lon, lat):
    x0, y0, x1, y1 = box
    return x0 <= lon <= x1 and y0 <= lat <= y1


def rect(box, step=0.01):
    """Closed ring along the box edges, densified so the projected polygon follows meridians and parallels."""
    x0, y0, x1, y1 = box
    n = max(1, round((x1 - x0) / step))
    m = max(1, round((y1 - y0) / step))
    ring = [[x0 + (x1 - x0) * k / n, y0] for k in range(n)]
    ring += [[x1, y0 + (y1 - y0) * k / m] for k in range(m)]
    ring += [[x1 - (x1 - x0) * k / n, y1] for k in range(n)]
    ring += [[x0, y1 - (y1 - y0) * k / m] for k in range(m)]
    return [[round(a, 6), round(b, 6)] for a, b in ring] + [[round(x0, 6), round(y0, 6)]]


def hill_amplitude(r):
    """A spread between the hill and mountain thresholds, so the test follows P3d's calibration."""
    return (r.hills_std_m + r.mountains_std_m) / 2


def write_interims(p, wc_west=9.3):
    """Write the five interims of 00 §5.7.1–§5.7.5 for the mini area (store paths must be patched)."""
    store.save_interim("gisco_nuts", {
        "nuts_version": 2024,
        "states": [
            {"fips": "DE2", "abbr": "BY", "name": "Bayern", "rings": [rect(DE2)]},
            {"fips": "DE1", "abbr": "BW", "name": "Baden-Württemberg", "rings": [rect(DE1)]},
        ],
        "counties": [
            {"geoid": "DE212", "name": "Winzigstadt", "state_fips": "DE2", "rings": [rect(TINY, 0.005)],
             "lon": 10.3025, "lat": 51.1025},
            {"geoid": "DE211", "name": "Umland", "state_fips": "DE2", "rings": [rect(DE2), rect(TINY, 0.005)],
             "lon": 10.3, "lat": 51.0},
            {"geoid": "DE111", "name": "Westkreis", "state_fips": "DE1", "rings": [rect(DE1)], "lon": 9.7, "lat": 51.0},
        ],
    })
    store.save_interim("gisco_countries", {"countries": [{"id": "CZ", "name": "Tschechien", "rings": [rect(CZ)]}]})
    store.save_interim("natural_earth", {
        "lakes": [],
        "rivers": [
            {"name": "Werra", "rank": 5, "featurecla": "River", "line": [[9.45, 51.0], [10.0, 51.01], [10.55, 51.0]]},
            {"name": "Nebenbach", "rank": p.river_max_rank + 1, "featurecla": "River",
             "line": [[9.5, 50.9], [10.5, 50.9]]},
        ],
    })
    a = hill_amplitude(p.relief)
    base = p.relief.valley_max_alt_m + 2 * a  # lower samples stay above the valley-floor ceiling
    lat, lon, alt = [], [], []
    for iy in range(121):  # 0.02° lattice over lat 49.8–52.2, lon 8.0–12.6 (the whole map)
        for ix in range(231):
            la, lo = round(49.8 + 0.02 * iy, 4), round(8.0 + 0.02 * ix, 4)
            if inside(DE2, lo, la) and lo >= ROUGH_W:
                v = base + (a if (ix + iy) % 2 else -a)
            elif inside(DE1, lo, la) or inside(DE2, lo, la):
                v = DE_M
            elif inside(CZ, lo, la):
                v = CZ_M
            else:
                v = SEA_M
            lat.append(la)
            lon.append(lo)
            alt.append(v)
    store.save_interim("etopo", {"lat": lat, "lon": lon, "alt": alt})
    d = 0.005
    cols, nrows = round((10.7 - wc_west) / d), round((51.3 - 50.7) / d)
    x0, y0 = wc_west + d / 2, 51.3 - d / 2  # centre of pixel (0, 0)
    rows = []
    for r in range(nrows):
        la = y0 - r * d
        line = []
        for c in range(cols):
            lo = x0 + c * d
            if inside(URBAN, lo, la):
                line.append("u")
            elif inside(DE1, lo, la):
                line.append("c")
            elif inside(DE2, lo, la):
                line.append("f")
            elif inside(CZ, lo, la):
                line.append("n")
            else:
                line.append("w")
        rows.append("".join(line))
    store.save_interim("worldcover", {"scheme": "worldcover", "level": 5, "x0": x0, "y0": y0, "dx": d, "dy": -d,
                                      "cols": cols, "rows": rows,
                                      "legend": {"n": 0, "f": 10, "c": 40, "u": 50, "w": 80}})


def real_outputs():
    """Fingerprints of the real files a leaking test would touch."""
    out = {}
    for path in (paths.WEB_DATA / "world.json", paths.INTERIM / "_world.json"):
        st = path.stat() if path.exists() else None
        out[str(path)] = (st.st_size, st.st_mtime_ns) if st else None
    return out


class SyntheticBuild:
    """Runs world.build() on the mini area in a temp directory; nothing outside it is read or written."""

    def __init__(self, wc_west=9.3, prof=None):
        self.p = prof or profile.get("de")
        before = real_outputs()
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {profile.ENV: "de"}), \
                mock.patch.dict(profile.PROFILES, {"de": self.p}), \
                mock.patch.object(store, "INTERIM", Path(tmp) / "interim"), \
                mock.patch.object(store, "WEB_DATA", Path(tmp) / "web"):
            write_interims(self.p, wc_west)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                world.build()
            self.log = out.getvalue()
            self.w = json.loads((Path(tmp) / "web" / "world.json").read_text())
            self.i = store.load_interim("_world")
            self.tmp_files = sorted(f.name for f in Path(tmp).rglob("*.json"))
        self.leaked = before != real_outputs()
        self.proj = MapProjection(**self.i["projection"])
        self.grid = HexGrid(**self.i["grid"])

    def samples(self, i):
        """lon/lat of the hex's seven sample points (centre first)."""
        cx, cy = self.grid.center(*self.grid.col_row(i))
        return [self.proj.inverse(cx + dx, cy + dy) for dx, dy in world.sample_offsets(self.p.radius_km)]


def kind_of(lon, lat, tol=0.002):
    """'DE1', 'DE2', 'CZ', 'sea', or None when within tol degrees of an outline (ambiguous)."""
    for name, box in (("DE1", DE1), ("DE2", DE2), ("CZ", CZ)):
        x0, y0, x1, y1 = box
        near = min(abs(lon - x0), abs(lon - x1)) < tol and y0 - tol <= lat <= y1 + tol \
            or min(abs(lat - y0), abs(lat - y1)) < tol and x0 - tol <= lon <= x1 + tol
        if near:
            return None
    for name, box in (("DE1", DE1), ("DE2", DE2), ("CZ", CZ)):
        if inside(box, lon, lat):
            return name
    return "sea"


class BuildSyntheticTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = SyntheticBuild()

    def by_state(self, s, arr):
        w = self.b.w
        return Counter(arr[k] for k, o in enumerate(w["owner"]) if o == s)

    def test_no_real_files_touched(self):
        self.assertFalse(self.b.leaked)
        self.assertIn("world.json", self.b.tmp_files)
        self.assertIn("_world.json", self.b.tmp_files)

    def test_plan_assertions(self):
        w, i = self.b.w, self.b.i
        self.assertEqual(w["version"], 3)
        self.assertEqual(w["projection"]["kind"], "laea")
        self.assertEqual(w["projection"]["epsg"], 3035)
        self.assertEqual(w["profile"]["id"], "de")
        self.assertEqual(w["profile"], profile.DE.web_dict())
        self.assertEqual([s["abbr"] for s in w["states"]], ["BW", "BY"])
        self.assertEqual(i["state_abbr"], ["BW", "BY"])
        self.assertEqual(w["grid"]["radius"], 8.0)
        self.assertEqual(w["margin"], profile.DE.margin_km)
        own = Counter(o for o in w["owner"] if o >= 0)
        self.assertEqual(set(own), {0, 1})
        self.assertIn(world.FOREIGN, w["owner"])
        self.assertTrue(all("worldcover" in c for c in w["tables"]["cover"] if c["id"]))
        self.assertFalse(any("nlcd" in c for c in w["tables"]["cover"]))
        self.assertEqual(self.by_state(0, w["cover"]).most_common(1)[0][0], 7)
        self.assertEqual(self.by_state(1, w["cover"]).most_common(1)[0][0], 3)
        self.assertGreater(self.by_state(1, w["relief"])[world.HILLS], 0)
        self.assertEqual(set(self.by_state(0, w["relief"])), {world.FLAT})
        self.assertTrue(w["rivers"])

    def test_world_interim(self):
        i = self.b.i
        self.assertEqual(i["states"], ["DE1", "DE2"])
        self.assertEqual(i["counties"], ["DE111", "DE211", "DE212"])
        self.assertEqual(set(i), {"grid", "projection", "owner", "county", "county_samples", "states", "state_abbr",
                                  "counties", "water", "cover", "pct"})
        self.assertEqual(i["projection"], self.b.w["projection"])
        self.assertEqual(MapProjection(**i["projection"]).to_dict(), i["projection"])  # rekonstruierbar
        self.assertEqual(i["owner"], self.b.w["owner"])

    def test_projection_fits_the_states_with_the_profile_margin(self):
        # P10d: the origin snaps outward onto the profile's anchor lattice, so the left and top margins are at
        # least margin_km and less than one column (√3·R) or two rows (3·R) more; right and bottom are margin_km.
        w, proj, p = self.b.w, self.b.proj, self.b.p
        xs, ys = zip(*(proj(lon, lat) for box in (DE1, DE2) for lon, lat in rect(box)))
        self.assertGreaterEqual(min(xs), p.margin_km - 1e-6)
        self.assertLess(min(xs), p.margin_km + SQRT3 * p.radius_km)
        self.assertGreaterEqual(min(ys), p.margin_km - 1e-6)
        self.assertLess(min(ys), p.margin_km + 3 * p.radius_km)
        self.assertAlmostEqual(w["width"], round(max(xs) + p.margin_km, 1), places=1)
        self.assertAlmostEqual(w["height"], round(max(ys) + p.margin_km, 1), places=1)

    def test_origin_on_the_profile_anchor_lattice(self):
        # Hex (0, 0) is centred on the map origin; in the projection plane it is the anchor moved by whole
        # columns (√3·R) and double rows (3·R), so the odd-r row parity stays the same.
        proj, p = self.b.proj, self.b.p
        ox, oy = proj.min_x - proj.margin, proj.max_y + proj.margin
        k = (p.grid_anchor_km[0] - ox) / (SQRT3 * p.radius_km)
        m = (oy - p.grid_anchor_km[1]) / (3 * p.radius_km)
        self.assertAlmostEqual(k, round(k), places=6)
        self.assertAlmostEqual(m, round(m), places=6)

    def test_rivers_filtered_by_profile_rank(self):
        names = {r["name"] for r in self.b.w["rivers"]}
        self.assertEqual(names, {"Werra"})

    def test_border_hexes_follow_the_sample_majority(self):
        """Review focus 1: own state against foreign land from the same GISCO source, by sample majority."""
        w, checked, mixed = self.b.w, 0, 0
        for i in range(self.b.grid.size):
            kinds = [kind_of(*ll) for ll in self.b.samples(i)]
            if None in kinds or "sea" in kinds or not {"DE2", "CZ"} >= set(kinds):
                continue
            n_de, n_cz = kinds.count("DE2"), kinds.count("CZ")
            self.assertEqual(w["owner"][i], 1 if n_de > n_cz else world.FOREIGN, (i, kinds))
            checked += 1
            mixed += n_de > 0 and n_cz > 0
        self.assertGreater(mixed, 0, "no hex straddles the DE2/CZ border")
        self.assertGreater(checked, mixed)

    def test_tiny_county_only_where_a_sample_hits_it(self):
        """Review focus 2: a county smaller than a hex gets no hex unless one of its seven samples falls in it."""
        w, i = self.b.w, self.b.i
        k_tiny = i["counties"].index("DE212")
        k_rest = i["counties"].index("DE211")
        hits = 0
        for c in range(self.b.grid.size):
            if w["owner"][c] < 0:
                self.assertEqual(i["county_samples"][c], [])
                continue
            hit = any(inside(TINY, lon, lat) for lon, lat in self.b.samples(c))
            self.assertEqual(k_tiny in i["county_samples"][c], hit, c)
            hits += hit
            if w["owner"][c] == 1 and not hit:
                self.assertEqual(w["county"][c], k_rest, c)
        self.assertIn("DE212", [x["geoid"] for x in w["counties"]])
        if not hits:
            self.assertNotIn(k_tiny, w["county"])

    def test_urban_block(self):
        w, p = self.b.w, self.b.p
        urban = [k for k, o in enumerate(w["owner"]) if o == 0 and w["cover"][k] == world.URBAN_ID]
        self.assertTrue(urban)
        for k in urban:
            self.assertGreaterEqual(w["pct"]["developed"][k], p.urban_min_pct)
        self.assertEqual(max(w["pct"]["developed"][k] for k, o in enumerate(w["owner"]) if o == 1), 0)

    def test_shares_only_on_own_land(self):
        w = self.b.w
        for key, arr in w["pct"].items():
            self.assertTrue(all(v == 0 for v, o in zip(arr, w["owner"]) if o < 0), key)
        self.assertTrue(all(c == 0 for c, o in zip(w["cover"], w["owner"]) if o < 0))

    def test_sea_next_to_land_is_coast_even_when_deep(self):
        """Review focus 4: a sea hex deeper than coast_depth_m next to land stays coast."""
        w, g, p = self.b.w, self.b.grid, self.b.p
        deep_coast = 0
        for i in range(g.size):
            if w["water"][i] in (world.OCEAN, world.COAST):
                near_land = any(w["water"][j] == world.LAND for j in g.neighbours(i))
                if near_land:
                    self.assertEqual(w["water"][i], world.COAST, i)
                    deep_coast += w["elev"][i] < p.coast_depth_m
                elif w["elev"][i] <= p.coast_depth_m:
                    self.assertEqual(w["water"][i], world.OCEAN, i)
        self.assertGreater(deep_coast, 0)
        self.assertIn(world.OCEAN, w["water"])


def own_hexes(b):
    """{hex centre in the projection plane (km, rounded): (owner, county, cover, relief)} of a build's own land."""
    w, proj, grid = b.w, b.proj, b.grid
    out = {}
    for i, o in enumerate(w["owner"]):
        if o >= 0:
            x, y = grid.center(*grid.col_row(i))
            xn, yn = x + proj.min_x - proj.margin, proj.max_y + proj.margin - y
            out[(round(xn, 4), round(yn, 4))] = (o, w["county"][i], w["cover"][i], w["relief"][i])
    return out


class MarginKeepsTheGridTest(unittest.TestCase):
    """P10d: the margin only adds whole rows and columns; the hexes over the profile's land stay where they are."""

    def test_two_margins_same_position(self):
        narrow = SyntheticBuild(prof=dataclasses.replace(profile.DE, margin_factor=16.0))
        wide = SyntheticBuild(prof=dataclasses.replace(profile.DE, margin_factor=24.0))
        self.assertFalse(narrow.leaked or wide.leaked)
        self.assertGreater(wide.grid.size, narrow.grid.size)
        a, b = own_hexes(narrow), own_hexes(wide)
        self.assertGreater(len(a), 10)
        self.assertEqual(a, b)

    def test_anchor_on_the_margin_keeps_the_box_corner_exactly(self):
        # Profile de's anchor is the origin the 160 km margin gave before P10d (box corner − 160 km): with that
        # margin the corner comes back bit for bit, so world.json stays byte-identical.
        min_x, max_y = 4031.6162664362396, 3550.094456892732
        self.assertEqual(world.anchored_corner(min_x, max_y, 160.0, (min_x - 160.0, max_y + 160.0), 8.0),
                         (min_x, max_y))

    def test_anchored_corner_moves_outward_by_whole_cells(self):
        w, h2 = SQRT3 * 8.0, 3 * 8.0
        anchor = (1000.0, 2000.0)
        for margin in (0.0, 50.0, 128.0, 160.0, 192.0):
            x, y = world.anchored_corner(1234.5, 1876.25, margin, anchor, 8.0)
            ox, oy = x - margin, y + margin  # origin = centre of hex (0, 0)
            self.assertLessEqual(ox, 1234.5 - margin + 1e-9)
            self.assertGreater(ox, 1234.5 - margin - w)
            self.assertGreaterEqual(oy, 1876.25 + margin - 1e-9)
            self.assertLess(oy, 1876.25 + margin + h2)
            self.assertAlmostEqual((anchor[0] - ox) / w, round((anchor[0] - ox) / w), places=9)
            self.assertAlmostEqual((oy - anchor[1]) / h2, round((oy - anchor[1]) / h2), places=9)

    def test_profile_anchor_is_the_pre_p10d_origin(self):
        self.assertEqual(profile.DE.grid_anchor_km, (3871.6162664362396, 3710.094456892732))


def de_text(v):
    """German number text the way the rules should print it: 2700 → "2.700", 42.5 → "42,5"."""
    return f"{v:,g}".translate(str.maketrans(",.", ".,"))


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


class GermanTextTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = SyntheticBuild()
        cls.tables = cls.b.w["tables"]

    def rule(self, table, rid):
        return next(e["rule"] for e in self.tables[table] if e["id"] == rid)

    def test_no_us_terms(self):
        for text in strings(self.tables):
            for bad in ("Census", "NLCD", "Chesapeake", "49th", "lower 48", "US "):
                self.assertNotIn(bad, text)

    def test_names(self):
        self.assertEqual([e["name"] for e in self.tables["water"]], ["Land", "Meer", "Küste", "See"])
        self.assertEqual([e["name"] for e in self.tables["relief"]], ["Flach", "Hügel", "Berge", "Gipfel"])
        self.assertEqual([e["name"] for e in self.tables["cover"]],
                         ["Keine", "Laubwald", "Nadelwald", "Mischwald", "Gebüsch und Heide", "Grasland", "Grünland",
                          "Acker", "Feuchtgebiet", "Siedlung", "Kahlfläche", "Eis und Schnee"])

    def test_relief_rules_name_the_profile_values(self):
        r = profile.DE.relief
        self.assertIn(f"{de_text(r.hills_std_m)} m", self.rule("relief", world.FLAT))
        self.assertIn(f"{de_text(r.hills_std_m)} m", self.rule("relief", world.HILLS))
        self.assertIn(f"{de_text(r.mountains_std_m)} m", self.rule("relief", world.MOUNTAINS))
        self.assertIn(f"{de_text(r.mountains_mean_m)} m", self.rule("relief", world.MOUNTAINS))
        self.assertIn(f"{de_text(r.peaks_mean_m)} m", self.rule("relief", world.PEAKS))
        note = self.tables["notes"]["relief"]
        self.assertIn(f"{de_text(r.valley_max_alt_m)} m", note)
        self.assertIn(f"{de_text(r.valley_span_m)} m", note)

    def test_coast_rules_name_the_profile_depth(self):
        depth = f"{de_text(abs(profile.DE.coast_depth_m))} m"
        self.assertIn(depth, self.rule("water", world.OCEAN))
        self.assertIn(depth, self.rule("water", world.COAST))

    def test_cover_note(self):
        note = self.tables["notes"]["cover"]
        self.assertIn("ESA WorldCover 2021", note)
        self.assertIn("0,67 km", note)
        self.assertIn(f"{profile.DE.urban_min_pct} %", self.rule("cover", world.URBAN_ID))

    def test_number_format(self):
        self.assertEqual(world.de_number(2300), "2.300")
        self.assertEqual(world.de_number(40.0), "40")
        self.assertEqual(world.de_number(42.5), "42,5")
        self.assertEqual(world.de_number(0.6667, 2), "0,67")
        self.assertEqual(world.de_number(1234.5, 1), "1.234,5")


class OwnerRuleTest(unittest.TestCase):
    F = world.FOREIGN

    def test_majority_against_foreign(self):
        self.assertEqual(world.land_owner([1, 1, 1, 1, self.F, self.F, self.F]), 1)
        self.assertEqual(world.land_owner([self.F, self.F, self.F, self.F, 1, 1, 1]), self.F)

    def test_tie_goes_to_the_centre(self):
        self.assertEqual(world.land_owner([1, 1, 1, self.F, self.F, self.F, "sea"]), 1)
        self.assertEqual(world.land_owner([self.F, 1, 1, 1, self.F, self.F, "sea"]), self.F)
        self.assertEqual(world.land_owner([0, 1, 1, 0, 1, 0, "sea"]), 0)


class MissingCoverTest(unittest.TestCase):
    """Review focus 3: hexes without raster pixels keep cover 0 and shares 0, stay land and are counted."""

    def test_hexes_outside_the_raster(self):
        b = SyntheticBuild(wc_west=10.0)  # raster covers DE2 only
        w = b.w
        self.assertFalse(b.leaked)
        none = [k for k, o in enumerate(w["owner"]) if o >= 0 and w["cover"][k] == 0]
        self.assertTrue(none)
        for k in none:
            self.assertEqual(w["water"][k], world.LAND)
            self.assertTrue(all(arr[k] == 0 for arr in w["pct"].values()))
        m = re.search(r"(\d+) Hexe ohne WorldCover-Pixel, (\d+) nur mit Wasser oder ohne Daten", b.log)
        self.assertIsNotNone(m, b.log)
        self.assertGreater(int(m.group(1)), 0)
        self.assertEqual(int(m.group(1)) + int(m.group(2)), len(none))


class ValleyFloorTest(unittest.TestCase):
    def test_flat_lowland_with_a_range_at_the_edge(self):
        self.assertTrue(is_valley_floor([20, 25, 30, 35, 40, 45, 50, 900, 1500, 2200]))

    def test_real_mountains(self):
        self.assertFalse(is_valley_floor([800, 1100, 1400, 1700, 2000, 2300, 2600, 2900]))

    def test_too_few_samples(self):
        self.assertFalse(is_valley_floor([10, 20, 1500]))

    def test_uses_profile_values(self):
        r = profile.DE.relief
        low = [r.valley_max_alt_m - 10] * r.valley_min_samples
        self.assertTrue(is_valley_floor(low, r))
        self.assertFalse(is_valley_floor(low[:-1], r))  # one sample short of valley_min_samples
        self.assertFalse(is_valley_floor([r.valley_max_alt_m + 1] * r.valley_min_samples, r))


class ClassificationTest(unittest.TestCase):
    def test_relief_uses_profile(self):
        r = profile.DE.relief
        self.assertEqual(world.classify_relief(300, r.hills_std_m - 1), world.FLAT)
        self.assertEqual(world.classify_relief(300, r.hills_std_m), world.HILLS)
        self.assertEqual(world.classify_relief(300, r.mountains_std_m), world.MOUNTAINS)
        self.assertEqual(world.classify_relief(r.mountains_mean_m, 0), world.MOUNTAINS)
        self.assertEqual(world.classify_relief(r.peaks_mean_m, 0), world.PEAKS)

    def test_worldcover_dominant(self):
        self.assertEqual(world.dominant_cover(Counter({40: 60, 10: 40}), 100), 7)
        self.assertEqual(world.dominant_cover(Counter({50: profile.DE.urban_min_pct, 40: 70}), 100), 9)
        self.assertEqual(world.dominant_cover(Counter({50: profile.DE.urban_min_pct - 1, 40: 71}), 100), 7)
        self.assertEqual(world.dominant_cover(Counter({10: 51, 30: 49}), 100), 3)
        self.assertEqual(world.dominant_cover(Counter({90: 30, 95: 30, 40: 40}), 100), 8)
        self.assertEqual(world.dominant_cover(Counter(), 0), 0)

    def test_forest_only_above_open_land(self):
        """Group rule (P3d, Korrekturrunde 1): tree cover must beat cropland and grassland together."""
        self.assertEqual(world.dominant_cover(Counter({10: 45, 40: 30, 30: 25}), 100), 7)  # was forest before
        self.assertEqual(world.dominant_cover(Counter({10: 45, 40: 20, 30: 35}), 100), 6)
        self.assertEqual(world.dominant_cover(Counter({10: 45, 40: 20, 30: 20, 20: 15}), 100), 3)
        self.assertEqual(world.dominant_cover(Counter({10: 50, 40: 30, 30: 20}), 100), 7)  # equal is not more
        self.assertEqual(world.dominant_cover(Counter({10: 40, 40: 10, 30: 10, 90: 40}), 100), 3)  # tie: forest first
        self.assertEqual(world.dominant_cover(Counter({10: 30, 40: 10, 30: 10, 90: 50}), 100), 8)
        self.assertEqual(world.dominant_cover(Counter({10: 40, 50: 60}), 100, urban_min_pct=70), 3)
        self.assertEqual(world.dominant_cover(Counter({50: 10}), 10, urban_min_pct=200), 0)

    def test_forest_rules_name_the_caveats(self):
        b = SyntheticBuild()
        rule = next(c["rule"] for c in b.w["tables"]["cover"] if c["id"] == 3)
        self.assertIn("Acker", rule)
        self.assertIn("zusammen", rule)
        note = b.w["tables"]["notes"]["cover"]
        self.assertIn("Baumbedeckung, nicht Waldfläche", note)
        self.assertIn("Laub- und Nadelwald", note)
        self.assertIn("Überblicksstufe 5", note)
        self.assertIn("32 × 32", note)

    def test_urban_threshold_argument(self):
        self.assertEqual(world.dominant_cover(Counter({50: 20, 40: 80}), 100, urban_min_pct=20), 9)
        self.assertEqual(world.dominant_cover(Counter({50: 20, 40: 80}), 100, urban_min_pct=21), 7)

    def test_cover_table_ids_and_codes(self):
        scheme = world.COVER_SCHEMES["worldcover"]
        ids = [c[0] for c in scheme["cover"]]
        self.assertEqual(ids, list(range(1, 12)))
        codes = {c[0]: c[4] for c in scheme["cover"]}
        self.assertEqual(codes, {1: [], 2: [], 3: [10], 4: [20], 5: [100], 6: [30], 7: [40], 8: [90, 95],
                                 9: [50], 10: [60], 11: [70]})
        self.assertEqual(scheme["ignore"], (0, 80))
        self.assertEqual(scheme["urban"], (50,))
        self.assertEqual(scheme["pct"], {"forest": (10,), "crop": (40,), "pasture": (30,), "grass": (100,),
                                         "shrub": (20,), "wetland": (90, 95), "developed": (50,)})

    def test_each_worldcover_code_alone(self):
        expected = {10: 3, 20: 4, 30: 6, 40: 7, 50: 9, 60: 10, 70: 11, 90: 8, 95: 8, 100: 5}
        for code, cid in expected.items():
            with self.subTest(code=code):
                self.assertEqual(world.dominant_cover(Counter({code: 100}), 100), cid)

    def test_keys_and_colours_unchanged(self):
        keys = [c[1] for c in world.COVER_SCHEMES["worldcover"]["cover"]]
        self.assertEqual(keys, ["forest_deciduous", "forest_evergreen", "forest_mixed", "scrub", "grassland",
                                "pasture", "cropland", "wetland", "urban", "barren", "ice"])
        colours = [c[3] for c in world.COVER_SCHEMES["worldcover"]["cover"]]
        self.assertEqual(colours, ["#4f7a35", "#2f5a3a", "#43703f", "#c9b07a", "#a9b35a", "#8fb04e", "#c2b84e",
                                   "#4f8a6e", "#8a8378", "#bfae95", "#e8eef2"])


class CalibrationCheckTest(unittest.TestCase):
    """world.check(web_dir): the profile's calibration points (Entwurf §6.14) on a hand-made world.json."""

    WANT = {"flat": world.FLAT, "hills+": world.HILLS, "mountains+": world.MOUNTAINS}
    CAL = profile.DE.calibration_relief
    URB = profile.DE.calibration_urban

    def make_world(self):
        """A world.json covering all calibration and city points; every cell own flat land, cropland."""
        p = profile.DE
        pts = [(lon, lat) for _, lon, lat, _ in self.CAL] + [(lon, lat) for _, lon, lat in self.URB]
        probe = MapProjection(0.0, 0.0, 0.0, kind=p.projection, params=p.projection_params, epsg=p.projection_epsg)
        xs, ys = zip(*(probe.native(lon, lat) for lon, lat in pts))
        proj = MapProjection(min(xs), max(ys), p.margin_km, kind=p.projection, params=p.projection_params,
                             epsg=p.projection_epsg)
        grid = HexGrid.covering(max(xs) - min(xs) + 2 * p.margin_km, max(ys) - min(ys) + 2 * p.margin_km, p.radius_km)
        n = grid.size
        self.cell = {name: grid.cell_at(*proj(lon, lat)) for name, lon, lat, _ in self.CAL}
        self.city = {name: grid.cell_at(*proj(lon, lat)) for name, lon, lat in self.URB}
        w = {
            "projection": proj.to_dict(), "grid": grid.to_dict(),
            "owner": [0] * n, "county": [0] * n, "water": [world.LAND] * n, "relief": [world.FLAT] * n,
            "elev": [100] * n, "cover": [7] * n, "pct": {"developed": [0] * n, "forest": [0] * n},
            "tables": {"relief": world.relief_table(p),
                       "cover": [{"id": 0, "name": "Keine"}] + [{"id": c[0], "name": c[2]}
                                                                for c in world.COVER_SCHEMES["worldcover"]["cover"]]},
            "states": [{"fips": "DE3", "abbr": "BE", "name": "Berlin"}],
            "counties": [{"geoid": "DE300", "name": "Berlin"}, {"geoid": "DE999", "name": "Winzigstadt"}],
        }
        for name, _, _, want in self.CAL:
            w["relief"][self.cell[name]] = self.WANT[want]
            w["elev"][self.cell[name]] = 900 if want != "flat" else 20
        for name in self.city.values():
            w["cover"][name] = world.URBAN_ID
            w["pct"]["developed"][name] = 40
        return w

    def run_check(self, w, prof=None):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {profile.ENV: "de"}), \
                mock.patch.dict(profile.PROFILES, {"de": prof or profile.DE}):
            if w is not None:
                (Path(tmp) / "world.json").write_text(json.dumps(w))
            return world.check(Path(tmp))

    def lines(self, out, prefix):
        return [(lvl, msg) for lvl, msg in out if msg.startswith(prefix)]

    def test_points_are_profile_fields(self):
        self.assertEqual([n for n, *_ in self.CAL],
                         ["Brocken", "Feldberg (Schwarzwald)", "Großer Arber", "Zugspitze", "Hamburg", "Berlin"])
        self.assertEqual([n for n, *_ in self.URB], ["Berlin", "Hamburg", "München", "Köln", "Frankfurt"])
        self.assertEqual(profile.DE.lowland_states, ("SH", "HH", "HB", "MV", "BE", "BB"))
        for name in ("CALIBRATION", "URBAN_POINTS", "LOWLAND_STATES"):
            self.assertFalse(hasattr(world, name), name)

    def test_all_pass(self):
        w = self.make_world()
        self.assertEqual(len(set(self.cell.values())), 6)  # six distinct cells
        out = self.run_check(w)
        cal = self.lines(out, "Kalibrierpunkt ")
        self.assertEqual([lvl for lvl, _ in cal], ["PASS"] * 6, cal)
        self.assertEqual(cal[0][1], "Kalibrierpunkt Brocken: Hügel (Mittel 900 m)")
        self.assertEqual(cal[3][1], "Kalibrierpunkt Zugspitze: Berge (Mittel 900 m)")
        self.assertEqual(cal[5][1], "Kalibrierpunkt Berlin: Flach (Mittel 20 m)")
        city = self.lines(out, "Stadtpunkt ")
        self.assertEqual([lvl for lvl, _ in city], ["PASS"] * 5, city)
        self.assertEqual(city[2][1], "Stadtpunkt München: Siedlung (bebaut 40 %)")

    def test_wrong_level_fails(self):
        w = self.make_world()
        w["relief"][self.cell["Zugspitze"]] = world.HILLS
        w["relief"][self.cell["Hamburg"]] = world.HILLS
        w["relief"][self.cell["Brocken"]] = world.MOUNTAINS  # more than hills is still at least hills
        cal = self.lines(self.run_check(w), "Kalibrierpunkt ")
        levels = {msg.split(":")[0].removeprefix("Kalibrierpunkt "): lvl for lvl, msg in cal}
        self.assertEqual(levels, {"Brocken": "PASS", "Feldberg (Schwarzwald)": "PASS", "Großer Arber": "PASS",
                                  "Zugspitze": "FAIL", "Hamburg": "FAIL", "Berlin": "PASS"})
        fails = [msg for lvl, msg in cal if lvl == "FAIL"]
        self.assertEqual(fails, ["Kalibrierpunkt Zugspitze: Hügel (Mittel 900 m), erwartet mindestens Berge",
                                 "Kalibrierpunkt Hamburg: Hügel (Mittel 20 m), erwartet Flach"])

    def test_water_cell_fails(self):
        w = self.make_world()
        w["water"][self.cell["Berlin"]] = world.LAKE
        fails = [m for l, m in self.lines(self.run_check(w), "Kalibrierpunkt ") if l == "FAIL"]
        self.assertEqual(len(fails), 1)
        self.assertTrue(fails[0].startswith("Kalibrierpunkt Berlin: Wasser"), fails)

    def test_city_not_urban_warns(self):
        w = self.make_world()
        w["cover"][self.city["Köln"]] = 7
        w["pct"]["developed"][self.city["Köln"]] = 12
        city = self.lines(self.run_check(w), "Stadtpunkt ")
        self.assertIn(("WARN", "Stadtpunkt Köln: Acker (bebaut 12 %)"), city)
        self.assertEqual(sum(lvl == "PASS" for lvl, _ in city), 4)

    def test_profile_without_points(self):
        bare = dataclasses.replace(profile.DE, calibration_relief=(), calibration_urban=(), lowland_states=())
        out = self.run_check(self.make_world(), bare)
        self.assertIn(("NOTE", "keine Kalibrierpunkte im Profil de"), out)
        self.assertEqual(self.lines(out, "Kalibrierpunkt "), [])
        self.assertEqual(self.lines(out, "Stadtpunkt "), [])
        self.assertEqual(self.lines(out, "Tiefland"), [])
        self.assertEqual([l for l in out if l[0] in ("FAIL", "WARN")], [])

    def test_points_off_the_map_are_notes(self):
        w = self.make_world()
        # The map starts 136 km east of the westernmost point (Köln) instead of margin_km west of it: Feldberg (8° E,
        # about 75 km east of Köln) and Köln fall off. P10c: the shift follows the margin (was 200 at margin 64).
        w["projection"]["min_x"] += profile.DE.margin_km + 136
        out = self.run_check(w)
        self.assertIn(("NOTE", "Kalibrierpunkt Feldberg (Schwarzwald): außerhalb der Karte, nicht geprüft"), out)
        self.assertIn(("NOTE", "Stadtpunkt Köln: außerhalb der Karte, nicht geprüft"), out)
        self.assertEqual([m for l, m in out if l in ("FAIL", "WARN") and "außerhalb" in m], [])

    def test_map_without_any_point(self):
        w = self.make_world()
        w["projection"]["min_x"] += 10_000  # the same grid 10 000 km further east: no point on the map
        out = self.run_check(w)
        pts = self.lines(out, "Kalibrierpunkt ") + self.lines(out, "Stadtpunkt ")
        self.assertEqual(len(pts), 11)
        self.assertEqual({lvl for lvl, _ in pts}, {"NOTE"})

    def test_point_on_a_foreign_hex_is_a_note(self):
        w = self.make_world()
        z, k = self.cell["Zugspitze"], self.city["Köln"]
        w["owner"][z], w["relief"][z] = world.FOREIGN, world.FLAT  # flat would FAIL if it were judged
        w["owner"][k], w["cover"][k] = world.FOREIGN, 0
        out = self.run_check(w)
        self.assertIn(("NOTE", f"Kalibrierpunkt Zugspitze: auf einem Auslands-Hex (Zelle {z}), nicht geprüft"), out)
        self.assertIn(("NOTE", f"Stadtpunkt Köln: auf einem Auslands-Hex (Zelle {k}), nicht geprüft"), out)
        self.assertEqual([l for l in out if l[0] in ("FAIL", "WARN")], [])

    def test_missing_world(self):
        self.assertEqual(self.run_check(None), [("NOTE", "world.json fehlt")])

    def test_relief_distribution_per_land(self):
        w = self.make_world()
        out = self.run_check(w)
        dist = self.lines(out, "Reliefverteilung")
        self.assertEqual(len(dist), 1)
        self.assertEqual(dist[0][0], "NOTE")
        n = len(w["owner"])
        self.assertIn(f"BE {n - 4}/3/1/0", dist[0][1])  # flach/Hügel/Berge/Gipfel: 3 hill points, Zugspitze

    def test_lowland_share(self):
        w = self.make_world()  # the only state is Berlin, a lowland Land of the profile
        low = self.lines(self.run_check(w), "Tiefland (BE)")
        self.assertEqual(low[0][0], "PASS", low)
        for i in range(0, len(w["relief"]), 10):
            w["relief"][i] = world.HILLS
        low = self.lines(self.run_check(w), "Tiefland (BE)")
        self.assertEqual(low[0][0], "WARN", low)

    def test_tree_cover_note(self):
        w = self.make_world()
        n = len(w["owner"])
        for i in range(n):
            w["pct"]["forest"][i] = 40 if i % 2 else 20  # mean 30 %
        for i in range(0, n, 4):
            w["cover"][i] = 3
        forest = sum(1 for c in w["cover"] if c == 3)
        out = self.lines(self.run_check(w), "Baumbedeckung")
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0][0], "NOTE")
        mean = sum(w["pct"]["forest"]) / n
        self.assertIn(f"im Mittel {world.de_number(mean, 1)} %", out[0][1])
        self.assertIn(f"Wald-Hexe (Mischwald): {forest} von {n}", out[0][1])
        self.assertIn("nicht Waldfläche", out[0][1])

    def test_counties_without_own_hex(self):
        out = self.run_check(self.make_world())
        cov = self.lines(out, "Kreise mit eigenem Hex")
        self.assertEqual(cov, [("NOTE", "Kreise mit eigenem Hex: 1 von 2; ohne eigenes Hex (nur über Stichproben "
                                        "anteilig, Kreismitte über counties.json cell): DE999 Winzigstadt")])


if __name__ == "__main__":
    unittest.main()
