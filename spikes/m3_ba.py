"""M3: Wegwerf-Skript, Machbarkeit BA-Beschäftigte nach Wirtschaftsabschnitt je Kreis.

Nur Standardbibliothek. Aufruf (Dateien in eigenem Ordner, Skript liegt woanders):
    python3 -I spikes/m3_ba.py sheets <xlsx>
    python3 -I spikes/m3_ba.py dump   <xlsx> <Blattname> [maxzeilen]
    python3 -I spikes/m3_ba.py list   <ordner>            # Regionalreport-Liste (alle Seiten) -> <ordner>/urls.json
    python3 -I spikes/m3_ba.py fetch  <ordner>            # lädt alle Kreis-Dateien (nur 5-stellige Schlüssel)
    python3 -I spikes/m3_ba.py count  <ordner>            # liest Tabelle 2.3 je Kreis, zählt Abdeckung/Geheimhaltung
    python3 -I spikes/m3_ba.py laender <ordner>           # wz-heft Länder + Deutschland laden und Abteilungen J/M/R summieren
    python3 -I spikes/m3_ba.py selftest
Die Dateien kommen von statistik.arbeitsagentur.de, ohne Anmeldung, ohne Cookies, mit generischem User-Agent.
"""
import json
import os
import re
import sys
import time
import urllib.request
import urllib.parse
import urllib.error
import html
import zipfile
import xml.etree.ElementTree as ET

UA = "Mozilla/5.0 (compatible; research-script)"
BASE = "https://statistik.arbeitsagentur.de"
LIST_URL = (BASE + "/SiteGlobals/Forms/Suche/Einzelheftsuche/Einzelheftsuche_Formular.html"
            "?gtp=37408_list%253D{page}&topic_f=beschaeftigung-reg-bst-reg")

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
RELNS = "{http://schemas.openxmlformats.org/package/2006/relationships}"

# Zeichenerklärung BA: "*" = Geheimhaltung (Wert 1 oder 2 und rechnerisch ableitbare Werte, auch Dominanzfälle),
# "." = Zahlenwert unbekannt / nicht sinnvoll, "x" = Tabellenfeld gesperrt. "-" = nichts vorhanden (= echte Null).
GEHEIM = {"*", ".", "x", "X", "/", "..", "...", "(*)"}
NULLZEICHEN = {"-"}


def parse_de_number(s):
    """Deutsche Zahl ("1.234,56", "12.345") -> int/float. Sperrzeichen -> None, "-" -> 0. Nie 0 für gesperrt."""
    if s is None:
        return None
    if isinstance(s, bool):
        return None
    if isinstance(s, (int, float)):
        return s
    t = str(s).strip().replace(" ", "")
    if t == "" or t in GEHEIM:
        return None
    if t in NULLZEICHEN:
        return 0
    t = t.replace(" ", "")
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", t):
        t = t.replace(".", "")
    if "," in t:
        t = t.replace(",", ".")
        try:
            return float(t)
        except ValueError:
            return None
    try:
        return int(t)
    except ValueError:
        return None


def col_index(ref):
    letters = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


class Xlsx:
    """Minimaler XLSX-Leser (Standardbibliothek). Gibt Zellwerte als str/int/float zurück, Text bleibt Text."""

    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        self.shared = []
        if "xl/sharedStrings.xml" in self.z.namelist():
            root = ET.fromstring(self.z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                self.shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
        wb = ET.fromstring(self.z.read("xl/workbook.xml"))
        rels = ET.fromstring(self.z.read("xl/_rels/workbook.xml.rels"))
        target = {r.get("Id"): r.get("Target") for r in rels.findall(RELNS + "Relationship")}
        self.sheets = []
        for s in wb.find("m:sheets", NS).findall("m:sheet", NS):
            t = target[s.get("{%s}id" % NS["r"])].lstrip("/")
            self.sheets.append((s.get("name"), t if t.startswith("xl/") else "xl/" + t))

    def rows(self, name):
        root = ET.fromstring(self.z.read(dict(self.sheets)[name]))
        out = []
        for row in root.iter("{%s}row" % NS["m"]):
            cells = {}
            for c in row.findall("m:c", NS):
                v = c.find("m:v", NS)
                t = c.get("t")
                if t == "s" and v is not None:
                    val = self.shared[int(v.text)]
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
                elif v is not None:
                    val = v.text
                    if t in (None, "n"):
                        f = float(val)
                        val = int(f) if f == int(f) else f
                else:
                    continue
                cells[col_index(c.get("r"))] = val
            if cells:
                out.append((int(row.get("r")), [cells.get(i) for i in range(max(cells) + 1)]))
        return out


def http_get(url, timeout=90):
    """GET mit generischem User-Agent; bei 429 (Rate-Limit der BA) mit wachsender Wartezeit wiederholen."""
    wait = 30
    for attempt in range(6):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.headers.get("Content-Type"), r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 5:
                raise
            print(f"429, warte {wait} s", flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 240)


def cmd_list(d):
    os.makedirs(d, exist_ok=True)
    found = {}
    stichtag_max = None
    for page in range(1, 60):
        st, ct, body = http_get(LIST_URL.format(page=page))
        t = body.decode("utf-8", "replace")
        items = re.findall(r'href="([^"]*bst-reg-(\w+)-0-(\d{6})-xlsx\.xlsx[^"]*)"[^>]*>(.*?)</a>', t, re.S)
        if not items:
            break
        for href, code, ym, label in items:
            if stichtag_max is None:
                stichtag_max = ym
            if ym != stichtag_max:
                continue
            found[code] = {"url": html.unescape(href), "label": re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", label))).strip(), "ym": ym}
        newest_here = {ym for _, _, ym, _ in items}
        print(f"Seite {page}: {len(items)} Einträge, Stände {sorted(newest_here)}", flush=True)
        if newest_here != {stichtag_max}:
            break
        time.sleep(0.3)
    kreise = {c: v for c, v in found.items() if len(c) == 5}
    json.dump({"stichtag_ym": stichtag_max, "alle": found}, open(os.path.join(d, "urls.json"), "w"), ensure_ascii=False, indent=1)
    print("Stichtag (JJJJMM):", stichtag_max, "| Regionen:", len(found), "| davon 5-stellig (Kreise):", len(kreise),
          "| 3-stellig (Agenturen):", len([c for c in found if len(c) == 3]))


def cmd_fetch(d):
    u = json.load(open(os.path.join(d, "urls.json")))["alle"]
    os.makedirs(os.path.join(d, "kreise"), exist_ok=True)
    n = 0
    for code, v in sorted(u.items()):
        if len(code) != 5:
            continue
        p = os.path.join(d, "kreise", code + ".xlsx")
        if os.path.exists(p) and os.path.getsize(p) > 1000:
            continue
        for attempt in range(3):
            try:
                st, ct, body = http_get(v["url"])
                break
            except Exception as e:  # noqa
                print("Fehler", code, e, flush=True)
                time.sleep(2)
        else:
            continue
        open(p, "wb").write(body)
        n += 1
        if n % 25 == 0:
            print("geladen", n, flush=True)
        time.sleep(1.5)
    print("neu geladen:", n)


def label0(cells):
    return re.sub(r"\s+", " ", str(cells[0])).strip() if cells and cells[0] is not None else ""


def read_tab23(path):
    """-> dict(code, name, stichtag, rows{label: wert_Mrz26}) aus Tabelle 2.3 (Spalte 1 = aktueller Stichtag)."""
    x = Xlsx(path)
    rows = x.rows("Tabelle 2.3")
    head = {rn: c for rn, c in rows}
    name_line = str(head.get(4, [""])[0])
    m = re.search(r"\((\d{5})\)", name_line)
    out = {"name_line": name_line, "code": m.group(1) if m else None, "stichtag": str(head.get(5, [""])[0]),
           "header": [str(c) for c in head.get(8, [])], "vals": {}, "labels": {}}
    for rn, c in rows:
        if rn < 11:
            continue
        lab = label0(c)
        if lab == "" and len(c) > 1 and c[1]:
            lab = "?" + re.sub(r"\s+", " ", str(c[1]))[:30]
        if lab in ("davon nach Sektoren:",) or lab.startswith("©") or lab.startswith("1)") or lab.startswith("*)"):
            break
        v = c[3] if len(c) > 3 else None
        out["vals"].setdefault(lab, []).append(parse_de_number(v) if not isinstance(v, (int, float)) else v)
        out["labels"].setdefault(lab, re.sub(r"\s+", " ", str(c[1])).strip() if len(c) > 1 and c[1] else "")
    return out


def cmd_count(d):
    kd = os.path.join(d, "kreise")
    files = sorted(f for f in os.listdir(kd) if f.endswith(".xlsx"))
    urls = json.load(open(os.path.join(d, "urls.json")))["alle"]
    print("Dateien:", len(files))
    keys = ["Insgesamt", "J", "L,M", "R,S,T"]
    stat = {k: {"wert": 0, "geheim": 0, "null": 0, "fehlt": 0} for k in keys}
    stichtage = {}
    spaltenkopf = {}
    other_labels = {}
    summen_abw = []
    geheim_codes = {k: [] for k in keys}
    schluessel = []
    for f in files:
        code = f[:-5]
        r = read_tab23(os.path.join(kd, f))
        schluessel.append(code)
        if r["code"] != code:
            summen_abw.append((code, r["code"], r["name_line"][:60]))
        stichtage[r["stichtag"]] = stichtage.get(r["stichtag"], 0) + 1
        spaltenkopf[tuple(r["header"][3:5])] = spaltenkopf.get(tuple(r["header"][3:5]), 0) + 1
        for lab in r["vals"]:
            other_labels[lab] = other_labels.get(lab, 0) + 1
        for k in keys:
            vv = r["vals"].get(k)
            if vv is None:
                stat[k]["fehlt"] += 1
            else:
                v = vv[0]
                if v is None:
                    stat[k]["geheim"] += 1
                    geheim_codes[k].append(code)
                elif v == 0:
                    stat[k]["null"] += 1
                else:
                    stat[k]["wert"] += 1
    n = len(files)
    print("Dateiname != Schlüssel in der Kopfzeile von Tabelle 2.3:", summen_abw)
    print("Stichtage laut Kopfzeile:", stichtage)
    print("Spaltenköpfe (Spalte 1/2):", spaltenkopf)
    print(f"\nKreise gelesen: {n}")
    for k in keys:
        s = stat[k]
        print(f"  {k:8s} mit Wert {s['wert']:3d} | geheim {s['geheim']:3d} ({100*s['geheim']/n:.1f} %) | '-'/0 {s['null']:3d} | Zeile fehlt {s['fehlt']}")
    # Kombination
    print("\nZeilenlabels (Zahl Kreise):")
    for lab, c in sorted(other_labels.items(), key=lambda kv: -kv[1])[:40]:
        print(f"  {lab!r}: {c}")
    # Schlüssel: Länder-Präfixe, Zahl je Land
    pref = {}
    for c in schluessel:
        pref[c[:2]] = pref.get(c[:2], 0) + 1
    print("\nKreise je Land (Präfix):", dict(sorted(pref.items())), "| Summe:", sum(pref.values()))
    # Summe der Kreise je Land gegen Landeswert (wz-heft, Länder-Dateien aus `laender`)
    print("\nSumme der Kreise je Land gegen Landeswert (Abteilungssummen aus wz-heft):")
    kreiswerte = {c: read_tab23(os.path.join(kd, c + ".xlsx"))["vals"] for c in schluessel}
    abw = []
    de_sum = {k: 0 for k in keys}
    for lp in sorted(pref):
        lf = os.path.join(d, "laender", f"wz-heft-{lp}-0-202603-xlsx.xlsx")
        if not os.path.exists(lf):
            continue
        ins, abt = land_abteilungen(lf)
        land = {"Insgesamt": ins, "J": abt_summe(abt, 58, 63), "L,M": abt_summe(abt, 68, 75), "R,S,T": abt_summe(abt, 90, 98)}
        zeile = []
        for k in keys:
            vv = [kreiswerte[c].get(k, [None])[0] for c in schluessel if c[:2] == lp]
            if any(v is None for v in vv):
                zeile.append(f"{k}: Kreis gesperrt")
                continue
            sk = sum(vv)
            de_sum[k] += sk
            if land[k] is None:
                zeile.append(f"{k}: Land gesperrt (Kreise {sk})")
            else:
                zeile.append(f"{k}: {'=' if sk == land[k] else 'ABW'} ({sk} vs {land[k]})")
                if sk != land[k]:
                    abw.append((lp, k, sk, land[k]))
        print(" ", lp, " | ".join(zeile))
    print("Abweichungen Kreissumme != Landeswert:", abw)
    json.dump({"stat": stat, "geheim_codes": geheim_codes, "n": n, "stichtage": stichtage, "pref": pref,
               "summe_kreise_insgesamt": de_sum["Insgesamt"]}, open(os.path.join(d, "count.json"), "w"), indent=1)
    print("Summe aller Kreise Insgesamt:", de_sum["Insgesamt"])


def land_abteilungen(path):
    """wz-heft-Datei (Land/Deutschland) -> (Insgesamt, {Abteilung(2-stellig): Wert|None})."""
    rows = Xlsx(path).rows("SVB - Tabelle I")
    ins, abt = None, {}
    for rn, c in rows:
        if not c or c[0] is None:
            continue
        lab = str(c[0]).strip()
        m = re.match(r"^(\d{2})\s", lab)
        if lab == "Insgesamt":
            ins = parse_de_number(c[1])
        elif m:
            abt[m.group(1)] = parse_de_number(c[1])
    return ins, abt


def abt_summe(abt, a, b):
    """Summe der Abteilungen a..b; None, wenn eine fehlt oder gesperrt ist."""
    vs = [abt.get(f"{i:02d}", "fehlt") for i in range(a, b + 1)]
    return None if any(v is None or v == "fehlt" for v in vs) else sum(vs)


def cmd_laender(d):
    """Länder-Dateien wz-heft: Abteilungen summieren (J = 58-63, M = 69-75, R = 90-93) und gegen Abschnittszeilen prüfen."""
    os.makedirs(os.path.join(d, "laender"), exist_ok=True)
    LAENDER = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12", "13", "14", "15", "16"]
    res = {}
    for code in ["d-0"] + [c + "-0" for c in LAENDER]:
        fn = f"wz-heft-{code}-202603-xlsx.xlsx"
        p = os.path.join(d, "laender", fn)
        if not os.path.exists(p):
            url = f"{BASE}/Statistikdaten/Detail/202603/iiia6/beschaeftigung-sozbe-wz-heft/{fn}?__blob=publicationFile&v=1"
            st, ct, body = http_get(url)
            open(p, "wb").write(body)
            time.sleep(1.5)
        x = Xlsx(p)
        rows = x.rows("SVB - Tabelle I")
        ins = None
        abt = {}
        for rn, c in rows:
            if not c or c[0] is None:
                continue
            lab = str(c[0]).strip()
            m = re.match(r"^(\d{2})\s", lab)
            if lab == "Insgesamt":
                ins = parse_de_number(c[1])
            elif m:
                abt[m.group(1)] = parse_de_number(c[1])
        def summe(a, b):
            ks = [f"{i:02d}" for i in range(a, b + 1)]
            gesperrt = [k for k in ks if k in abt and abt[k] is None]
            fehlt = [k for k in ks if k not in abt]
            teil = sum(abt[k] for k in ks if abt.get(k) is not None)
            return {"wert": None if (gesperrt or fehlt) else teil, "teilsumme": teil, "gesperrt": gesperrt, "fehlt": fehlt}
        res[code] = {"total": ins, "J": summe(58, 63), "M": summe(69, 75), "R": summe(90, 93)}
        print(code, res[code], flush=True)
    s = sum(res[c + "-0"]["total"] for c in LAENDER)
    print("Summe Länder total:", s, "| Deutschland total:", res["d-0"]["total"], "| gleich:", s == res["d-0"]["total"],
          "| Differenz:", res["d-0"]["total"] - s)
    for k in "JMR":
        voll = [c for c in LAENDER if res[c + "-0"][k]["wert"] is not None]
        sl = sum(res[c + "-0"][k]["wert"] for c in voll)
        print(f"{k}: Länder mit vollständiger Abteilungssumme {len(voll)}/16 | Summe dieser Länder {sl} | Deutschland {res['d-0'][k]['wert']}")
    print("Länder mit gesperrter Abteilung:", {c: {k: res[c + '-0'][k]['gesperrt'] for k in 'JMR' if res[c + '-0'][k]['gesperrt']} for c in LAENDER if any(res[c + '-0'][k]['gesperrt'] for k in 'JMR')})
    # Anteile: wie weit tragen die Sammelgruppen des Regionalreports (L,M und R,S,T) die gesuchten Abschnitte M bzw. R?
    ins, abt = land_abteilungen(os.path.join(d, "laender", "wz-heft-d-0-202603-xlsx.xlsx"))
    L, M, R, ST = (abt_summe(abt, 68, 68), abt_summe(abt, 69, 75), abt_summe(abt, 90, 93), abt_summe(abt, 94, 98))
    print(f"Deutschland: L {L} | M {M} -> M-Anteil an L,M = {100*M/(L+M):.1f} %; R {R} | S+T {ST} -> R-Anteil an R,S,T = {100*R/(R+ST):.1f} %")
    for lp in LAENDER:
        i2, a2 = land_abteilungen(os.path.join(d, "laender", f"wz-heft-{lp}-0-202603-xlsx.xlsx"))
        l2, m2, r2, st2 = (abt_summe(a2, 68, 68), abt_summe(a2, 69, 75), abt_summe(a2, 90, 93), abt_summe(a2, 94, 98))
        print(f"  Land {lp}: M-Anteil an L,M {100*m2/(l2+m2):.1f} % | R-Anteil an R,S,T " + (f"{100*r2/(r2+st2):.1f} %" if st2 is not None else "n/a (S/T gesperrt)"))



def cmd_selftest():
    t = [("1.234.567", 1234567), ("1.234,56", 1234.56), ("12", 12), ("*", None), (".", None), ("x", None), ("-", 0), (" ", None), (None, None), ("0", 0), ("−", None)]
    bad = [(a, parse_de_number(a), e) for a, e in t if parse_de_number(a) != e]
    print("selftest:", "OK" if not bad else bad)
    return not bad


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds = {"selftest": lambda: cmd_selftest()}
    if not a:
        print(__doc__)
    elif a[0] == "sheets":
        x = Xlsx(a[1])
        for n, _ in x.sheets:
            r = x.rows(n)
            print(f"{n!r}: {len(r)} Zeilen")
    elif a[0] == "dump":
        for rn, cells in Xlsx(a[1]).rows(a[2])[: int(a[3]) if len(a) > 3 else 40]:
            print(rn, cells)
    elif a[0] == "list":
        cmd_list(a[1])
    elif a[0] == "fetch":
        cmd_fetch(a[1])
    elif a[0] == "count":
        cmd_count(a[1])
    elif a[0] == "laender":
        cmd_laender(a[1])
    elif a[0] == "selftest":
        sys.exit(0 if cmd_selftest() else 1)
    else:
        print(__doc__)
