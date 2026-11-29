#!/usr/bin/env python3
"""Prueba del lector/rasterizador de gen_subdiv_ne.py con un shapefile SINTÉTICO (no es Natural Earth)."""
import io, json, os, struct, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); GEN = os.path.join(HERE, "..", "scripts", "gen_subdiv_ne.py")

def rect(x0, y0, x1, y1): return [(x0, y0), (x0, y1), (x1, y1), (x1, y0), (x0, y0)]      # horario (exterior)

FEATS = [  # (adm0_a3, name_es, anillos)
 ("BOL", "Norte", [rect(-69, -14, -58, -10)]), ("BOL", "Centro", [rect(-69, -18, -58, -14)]),
 ("BOL", "Sur", [rect(-69, -23, -58, -18)]), ("BOL", "Islote", [rect(-62, -16, -61.5, -15.5)]),
 ("FRA", "Bretaña", [rect(-5, 47, 0, 49)]), ("FRA", "Alsacia", [rect(0, 47, 4, 49)]), ("FRA", "Guyane", [rect(-54, 2, -52, 5)]),
 ("FRA", "Córcega", [rect(4.5, 44.5, 5.5, 46)]),
 ("RUS", "Oeste", [rect(30, 55, 120, 65)]), ("RUS", "Centro", [rect(120, 55, 175, 68)]), ("RUS", "Este", [rect(175, 60, 180, 68), rect(-180, 60, -170, 68)]),
 ("ARG", "Única", [rect(-70, -40, -60, -30)])]

def write_shp(path):
    recs = []
    for a3, nm, rings in FEATS:
        pts = [p for r in rings for p in r]; parts, i = [], 0
        for r in rings: parts.append(i); i += len(r)
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        body = struct.pack("<i4d2i", 5, min(xs), min(ys), max(xs), max(ys), len(rings), len(pts)) + struct.pack("<%di" % len(parts), *parts)
        body += b"".join(struct.pack("<2d", *p) for p in pts); recs.append(body)
    shp = b"".join(struct.pack(">ii", n + 1, len(b) // 2) + b for n, b in enumerate(recs))
    shp = struct.pack(">i", 9994) + b"\0" * 20 + struct.pack(">i", (100 + len(shp)) // 2) + struct.pack("<2i", 1000, 5) + b"\0" * 64 + shp
    fields = [("adm0_a3", 3), ("name", 30), ("name_es", 30)]
    rl = 1 + sum(f[1] for f in fields)
    dbf = struct.pack("<4BIHH", 3, 26, 1, 1, len(FEATS), 33 + 32 * len(fields), rl) + b"\0" * 20
    for n, l in fields: dbf += n.encode().ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([l, 0]) + b"\0" * 14
    dbf += b"\x0d"
    for a3, nm, _ in FEATS:
        dbf += b" " + a3.encode().ljust(3) + nm.encode("utf-8").ljust(30) + nm.encode("utf-8").ljust(30)
    z = zipfile.ZipFile(path, "w"); z.writestr("ne_test.shp", shp); z.writestr("ne_test.dbf", dbf); z.close()

with tempfile.TemporaryDirectory() as d:
    zp = os.path.join(d, "ne_test.zip"); write_shp(zp); out = os.path.join(d, "subdiv.js")
    r = subprocess.run([sys.executable, GEN, zp, "--out", out], capture_output=True, text=True)
    print(r.stdout[-900:]); assert r.returncode == 0, r.stderr
    js = open(out, encoding="utf-8").read(); data = json.loads(js[js.index("{"):js.rindex(";")])
    bol = data["Bolivia"]; assert bol["src"] == "ne" and bol["names"] == ["Norte", "Centro", "Sur", "Islote"], bol["names"]
    B = "0123456789abcdefghijklmnopqrstuvwxyz"; ids = {B.index(r_[i]) * 36 + B.index(r_[i + 1]) for r_ in bol["rows"] for i in range(0, len(r_), 2) if r_[i] != "."}
    assert ids == {0, 1, 2, 3}, ids                                       # incluso el islote de 1 celda existe
    assert "Francia" in data and data["Francia"]["names"] == ["Bretaña", "Alsacia", "Córcega"], data["Francia"]["names"]   # Guyane (ultramar) fuera
    rus = data["Rusia"]; assert rus["names"] == ["Oeste", "Centro", "Este"]       # cruza el antimeridiano pero es un solo bloque
    assert rus["w"] > rus["h"] * 2, (rus["w"], rus["h"])                    # alargado: no quedó partido en dos mitades lejanas
    assert "Argentina" in data and data["Argentina"]["src"] == "mano"     # 1 sola subdivisión -> respaldo a mano
    print("TEST OK")
