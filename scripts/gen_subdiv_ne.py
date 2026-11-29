#!/usr/bin/env python3
"""Subdivisiones REALES de los 111 países desde Natural Earth admin-1.

Uso:
    python3 scripts/gen_subdiv_ne.py ne_10m_admin_1_states_provinces.zip      # (o .shp, o .geojson/.json)
    python3 scripts/gen_subdiv_ne.py archivo --preview carpeta_png            # además guarda un PNG por país

Archivo (gratis): https://www.naturalearthdata.com/downloads/10m-cultural-vectors/  ->  "Admin 1 – States, Provinces".
  Sirve la versión 10m o 50m, en shapefile (zip) o GeoJSON. Solo usa la librería estándar + numpy + Pillow.

Salida: web/frontend/js/subdiv.js (mismo formato que gen_subdiv.py: el visor no cambia).
  * países con >= 2 subdivisiones en el archivo  -> mapa real (src = "ne");
  * el resto (o si falta el país en el archivo)   -> si gen_subdiv.py tiene versión a mano, esa (src = "mano");
  * si no, la ventana sigue mostrando el país ampliado de la grilla mundial.
Los territorios muy lejanos (Alaska/Hawái salvo recuadro, ultramar de Francia, isla de Pascua...) se omiten del recuadro.
"""
import argparse, csv, json, math, os, struct, sys, zipfile
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "web", "frontend", "js", "subdiv.js")
NODES = os.path.join(ROOT, "data", "mundo_municipios.csv")
SS = 4

# nombre en el motor -> códigos adm0_a3 de Natural Earth (y filtro opcional por nombre de subdivisión)
ISO = {
 "Estados Unidos":"USA","Canadá":"CAN","Groenlandia":"GRL","México":"MEX","Brasil":"BRA","Argentina":"ARG","Perú":"PER",
 "Colombia":"COL","Venezuela":"VEN","Bolivia":"BOL","Paraguay":"PRY","Uruguay":"URY","Ecuador":"ECU","Chile":"CHL",
 "Guyana":"GUY","Surinam":"SUR","Guayana Francesa":"FRA","Islandia":"ISL","Reino Unido":"GBR","Irlanda":"IRL",
 "Noruega":"NOR","Suecia":"SWE","Finlandia":"FIN","Alemania":"DEU","Polonia":"POL","Francia":"FRA","España":"ESP",
 "Portugal":"PRT","Italia":"ITA","Ucrania":"UKR","Bielorrusia":"BLR","Rumania":"ROU","Rusia":"RUS","Turquía":"TUR",
 "Irak":"IRQ","Arabia Saudita":"SAU","Irán":"IRN","Afganistán":"AFG","Pakistán":"PAK","Kazajistán":"KAZ","Mongolia":"MNG",
 "China":"CHN","India":"IND","Japón":"JPN","Birmania":"MMR","Filipinas":"PHL","Indonesia":"IDN","Marruecos":"MAR",
 "Argelia":"DZA","Libia":"LBY","Egipto":"EGY","Malí":"MLI","Níger":"NER","Chad":"TCD","Sudán":"SDN","Nigeria":"NGA",
 "Etiopía":"ETH","Somalia":"SOM,SOL","Kenia":"KEN","Tanzania":"TZA","RD Congo":"COD","Rep. Centroafricana":"CAF",
 "Angola":"AGO","Zambia":"ZMB","Namibia":"NAM","Botsuana":"BWA","Sudáfrica":"ZAF","Madagascar":"MDG","Australia":"AUS",
 "Nueva Zelanda":"NZL","Papúa Nueva Guinea":"PNG","Mauritania":"MRT","Mozambique":"MOZ","Turkmenistán":"TKM",
 "Uzbekistán":"UZB","Yemen":"YEM","Camerún":"CMR","Tailandia":"THA","Sáhara Occidental":"SAH,ESH","Costa de Marfil":"CIV",
 "Zimbabue":"ZWE","Laos":"LAO","Kirguistán":"KGZ","Guinea":"GIN","Ghana":"GHA","Rep. del Congo":"COG","Omán":"OMN",
 "Burkina Faso":"BFA","Bulgaria":"BGR","Siria":"SYR","Gabón":"GAB","Lituania":"LTU","Hungría":"HUN","Túnez":"TUN",
 "Senegal":"SEN","Serbia":"SRB","Grecia":"GRC","Tayikistán":"TJK","Nicaragua":"NIC","Camboya":"KHM","Corea del Sur":"KOR",
 "Bangladés":"BGD","Vietnam":"VNM","Guatemala":"GTM","Honduras":"HND","Malasia":"MYS","Estonia":"EST",
 "Corea del Norte":"PRK","Nepal":"NPL","Malaui":"MWI","Nueva Caledonia":"NCL"}
ONLY_NAMES = {"Guayana Francesa": {"guyane", "guyane française", "french guiana", "guayana francesa"}}      # Francia metropolitana no entra
EXCLUDE_NAMES = {"Francia": {"guyane", "guyane française", "guayana francesa", "guadeloupe", "guadalupe", "martinique", "martinica",
                                "la réunion", "reunion", "reunión", "mayotte"}}
GAP = {"MYS": 8.0, "IDN": 12.0, "PHL": 6.0, "JPN": 8.0}   # países de islas separadas por mar: se une todo el archipiélago
SHIFT360 = {"RUS", "NZL", "FJI"}                       # países que cruzan el antimeridiano
MAIN_CITY = {"Bolivia": ("La Paz", -68.15, -16.5), "Brasil": ("São Paulo", -46.6, -23.5),
             "Argentina": ("Buenos Aires", -58.4, -34.6), "Estados Unidos": ("Nueva York", -74.0, 40.7),
             "México": ("Ciudad de México", -99.13, 19.43)}
# Alaska y Hawái como recuadros (escala, esquina inferior izquierda lon/lat del mapa principal)
INSETS = {"USA": {"alaska": (0.33, (-124.5, 24.6)), "hawaii": (1.6, (-117.0, 24.6)), "hawái": (1.6, (-117.0, 24.6))}}
KIND = {}
for k, codes in {"departamentos": "BOL COL PER PRY URY GTM HND NIC SLV FRA", "estados": "USA MEX BRA VEN IND NGA AUS DEU MYS MMR SDN SOM ETH IRQ",
                 "provincias": "ARG CAN CHN ESP ITA PAK ZMB ZAF PHL THA KEN AGO CMR CAF GIN BFA IRN TUR AFG MNG TZA NPL",
                 "regiones": "CHL GBR ISL NOR SWE FIN PRT MAR TUN SEN GHA CIV MRT RUS KAZ UKR POL BGR LTU EST HUN"}.items():
    for c in codes.split(): KIND[c] = k


# ------------------------------------------------------------------ lectura del archivo
def read_shapefile(shp, dbf):
    nrec = struct.unpack("<I", dbf[4:8])[0]; hlen, rlen = struct.unpack("<HH", dbf[8:12])
    fields, pos = [], 32
    while dbf[pos] != 0x0D:
        fields.append((dbf[pos:pos + 11].split(b"\0")[0].decode("ascii", "ignore").lower(), dbf[pos + 16])); pos += 32
    recs = []
    for i in range(nrec):
        off = hlen + i * rlen + 1; row = {}
        for name, fl in fields:
            raw = dbf[off:off + fl]; off += fl
            try: s = raw.decode("utf-8")
            except UnicodeDecodeError: s = raw.decode("latin-1")
            row[name] = s.replace("\x00", "").strip()
        recs.append(row)
    shapes, pos = [], 100
    while pos + 8 <= len(shp):
        _, cl = struct.unpack(">ii", shp[pos:pos + 8]); body = shp[pos + 8:pos + 8 + cl * 2]; pos += 8 + cl * 2
        if len(body) < 44 or struct.unpack("<i", body[:4])[0] not in (5, 15, 25):
            shapes.append([]); continue
        npart, npts = struct.unpack("<ii", body[36:44])
        parts = list(struct.unpack("<%di" % npart, body[44:44 + 4 * npart]))
        q = struct.unpack("<%dd" % (2 * npts), body[44 + 4 * npart:44 + 4 * npart + 16 * npts])
        xy = [(q[2 * j], q[2 * j + 1]) for j in range(npts)]
        shapes.append([xy[parts[k]:(parts[k + 1] if k + 1 < npart else npts)] for k in range(npart)])
    return [(r, s) for r, s in zip(recs, shapes)]


def outer_rings(rings):
    def sa(r): return 0.5 * sum(r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1] for i in range(len(r) - 1))
    out = [r for r in rings if len(r) >= 4 and sa(r) < 0]            # anillos exteriores = horario
    return out or [r for r in rings if len(r) >= 4]


def load(path):
    feats = []
    if path.lower().endswith((".geojson", ".json")):
        for f in json.load(open(path, encoding="utf-8"))["features"]:
            g = f.get("geometry") or {}; polys = g.get("coordinates", [])
            if g.get("type") == "Polygon": polys = [polys]
            rings = [[(p[0], p[1]) for p in poly[0]] for poly in polys if poly]
            feats.append(({k.lower(): ("" if v is None else str(v)) for k, v in f["properties"].items()}, rings))
    else:
        if path.lower().endswith(".zip"):
            z = zipfile.ZipFile(path); names = z.namelist()
            shp = next(n for n in names if n.lower().endswith(".shp")); dbf = shp[:-4] + ".dbf"
            dbf = next(n for n in names if n.lower() == dbf.lower())
            shp_b, dbf_b = z.read(shp), z.read(dbf)
        else:
            shp_b, dbf_b = open(path, "rb").read(), open(path[:-4] + ".dbf", "rb").read()
        for row, rings in read_shapefile(shp_b, dbf_b): feats.append((row, outer_rings(rings)))
    out = []
    for props, rings in feats:
        a3 = (props.get("adm0_a3") or props.get("iso_a3") or "").upper()
        nm = props.get("name_es") or props.get("name") or props.get("name_en") or "?"
        out.append(dict(a3=a3, name=nm, name_en=(props.get("name") or "").lower(), rings=rings))
    return out


# ------------------------------------------------------------------ construcción por país
def ring_area(r):
    a = abs(0.5 * sum(r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1] for i in range(len(r) - 1)))
    return a * math.cos(math.radians(max(-85.0, min(85.0, sum(p[1] for p in r) / len(r)))))     # área en grados corregida por latitud


def bbox(r):
    xs = [p[0] for p in r]; ys = [p[1] for p in r]
    return min(xs), min(ys), max(xs), max(ys)


def build(es_name, feats, nodes):
    code = ISO[es_name].split(",")[0]
    shift = code in SHIFT360
    fs = []
    for f in feats:
        nm = f["name"].lower()
        if es_name in ONLY_NAMES and nm not in ONLY_NAMES[es_name] and f["name_en"] not in ONLY_NAMES[es_name]: continue
        if es_name in EXCLUDE_NAMES and (nm in EXCLUDE_NAMES[es_name] or f["name_en"] in EXCLUDE_NAMES[es_name]): continue
        rs = [[((x + 360 if shift and x < 0 else x), y) for x, y in r] for r in f["rings"]]
        fs.append(dict(name=f["name"], rings=rs, inset=INSETS.get(code, {}).get(nm) or INSETS.get(code, {}).get(f["name_en"])))
    if len(fs) < 2: return None
    # anillos del recuadro principal: crecer desde el mayor uniendo los cercanos (descarta ultramar)
    allr = [(i, r) for i, f in enumerate(fs) if not f["inset"] for r in f["rings"]]
    if not allr: return None
    mi, mr = max(allr, key=lambda t: ring_area(t[1]))
    bx = list(bbox(mr)); ext = max(bx[2] - bx[0], bx[3] - bx[1]); gap = max(GAP.get(code, 2.0), 0.15 * ext)
    keep = {id(mr)}; changed = True
    while changed:
        changed = False
        for i, r in allr:
            if id(r) in keep: continue
            b = bbox(r)
            if b[0] <= bx[2] + gap and b[2] >= bx[0] - gap and b[1] <= bx[3] + gap and b[3] >= bx[1] - gap:
                keep.add(id(r)); changed = True
                bx = [min(bx[0], b[0]), min(bx[1], b[1]), max(bx[2], b[2]), max(bx[3], b[3])]
    for f in fs:
        if not f["inset"]: f["rings"] = [r for r in f["rings"] if id(r) in keep]
    fs = [f for f in fs if f["rings"]]
    if len(fs) < 2: return None
    pts = [p for f in fs if not f["inset"] for r in f["rings"] for p in r]
    latm = sum(p[1] for p in pts) / len(pts); k = math.cos(math.radians(latm))
    pr = lambda lon, lat: (lon * k, -lat)
    polys = []                                         # (índice de subdivisión, anillo proyectado)
    for i, f in enumerate(fs):
        if f["inset"]:
            sc, (olon, olat) = f["inset"]
            kk = math.cos(math.radians(sum(p[1] for r in f["rings"] for p in r) / sum(len(r) for r in f["rings"])))
            rr = [[(x * kk, -y) for x, y in r] for r in f["rings"]]
            minx = min(p[0] for r in rr for p in r); maxy = max(p[1] for r in rr for p in r); ox, oy = pr(olon, olat)
            polys += [(i, [(ox + (x - minx) * sc, oy + (y - maxy) * sc) for x, y in r]) for r in rr]
        else:
            polys += [(i, [pr(x, y) for x, y in r]) for r in f["rings"]]
    allp = [p for _, r in polys for p in r]
    x0, x1 = min(p[0] for p in allp), max(p[0] for p in allp); y0, y1 = min(p[1] for p in allp), max(p[1] for p in allp)
    maxside = min(90, 50 + len(fs)); cs = max(x1 - x0, y1 - y0) / maxside
    W = int(math.ceil((x1 - x0) / cs)) + 2; H = int(math.ceil((y1 - y0) / cs)) + 2
    cell = lambda x, y: ((x - x0) / cs + 1, (y - y0) / cs + 1)
    im = Image.new("I", (W * SS, H * SS), 0); d = ImageDraw.Draw(im)
    for i, r in sorted(polys, key=lambda t: -ring_area(t[1])):          # grandes primero; los pequeños quedan encima
        d.polygon([(cell(*p)[0] * SS, cell(*p)[1] * SS) for p in r], fill=i + 1)
    a = np.array(im)[SS // 2::SS, SS // 2::SS][:H, :W]
    grid = a.astype(int) - 1                                            # -1 = mar
    # toda subdivisión con al menos 1 celda
    for i, f in enumerate(fs):
        if (grid == i).any(): continue
        big = max((r for j, r in polys if j == i), key=ring_area)
        cx, cy = cell(*np.mean(big, axis=0))
        land = [(abs(x + .5 - cx) + abs(y + .5 - cy), x, y) for y, x in zip(*np.nonzero(grid >= 0))]
        land = [t for t in land if (grid == grid[t[2], t[1]]).sum() > 1]
        if land: _, x, y = min(land); grid[y, x] = i
    # origen del contagio: ciudad principal (si la hay) o el punto del nodo del motor, ajustado a una celda de tierra
    if es_name in MAIN_CITY: cn, lon, lat = MAIN_CITY[es_name]
    else: cn, (lat, lon) = "centro del país", nodes.get(es_name, (latm, sum(p[0] for p in pts) / len(pts) / k))
    if shift and lon < 0: lon += 360
    cx, cy = cell(*pr(lon, lat))
    land = np.argwhere(grid >= 0)
    if not (0 <= int(cy) < H and 0 <= int(cx) < W and grid[int(cy), int(cx)] >= 0):
        yy, xx = land[np.abs(land[:, 0] + .5 - cy).__add__(np.abs(land[:, 1] + .5 - cx)).argmin()]; cx, cy = xx + .5, yy + .5
    B = "0123456789abcdefghijklmnopqrstuvwxyz"; code2 = lambda t: B[t // 36] + B[t % 36]
    rows = ["".join(".." if v < 0 else code2(v) for v in r) for r in grid]
    return dict(kind=KIND.get(code, "divisiones"), w=W, h=H, names=[f["name"] for f in fs], rows=rows,
                city=[round(float(cx), 2), round(float(cy), 2)], cityName=cn, src="ne", note=""), grid


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("archivo"); ap.add_argument("--preview"); ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    feats = load(a.archivo)
    by = {}
    for f in feats: by.setdefault(f["a3"], []).append(f)
    nodes = {}
    for r in csv.DictReader(open(NODES, encoding="utf-8")): nodes[r["nombre"]] = (float(r["lat"]), float(r["lon"]))
    sys.path.insert(0, HERE)
    import gen_subdiv                                                     # versiones a mano (respaldo)
    data, grids, missing = {}, {}, []
    for nm, codes in ISO.items():
        fl = [f for c in codes.split(",") for f in by.get(c, [])]
        res = build(nm, fl, nodes) if fl else None
        if res: data[nm], grids[nm] = res
        elif nm in gen_subdiv.COUNTRIES:
            data[nm], grids[nm] = gen_subdiv.build(nm, gen_subdiv.COUNTRIES[nm]); data[nm]["src"] = "mano"; data[nm].pop("cells", None)
        else: missing.append(nm)
    for nm, d in data.items(): print(f"{nm:<22} {d['w']:>3}x{d['h']:<3} {len(d['names']):>3} {d['kind']:<13} [{d['src']}]")
    print(f"\nCon subdivisiones: {len(data)} de {len(ISO)} · sin subdivisiones (siguen con el país ampliado): {len(missing)}")
    if missing: print("   ", ", ".join(missing))
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("// GENERADO por scripts/gen_subdiv_ne.py — no editar a mano.\n")
        f.write("// src 'ne' = Natural Earth admin-1 rasterizado; src 'mano' = aproximado (gen_subdiv.py).\n")
        f.write("const SUBDIV = " + json.dumps(data, ensure_ascii=False) + ";\n")
    print("OK ->", os.path.abspath(a.out), f"({os.path.getsize(a.out) // 1024} KB)")
    if a.preview:
        import colorsys; os.makedirs(a.preview, exist_ok=True)
        for nm, g in grids.items():
            n = int(g.max()) + 1; S = 5; im = Image.new("RGB", (g.shape[1] * S, g.shape[0] * S), (11, 23, 48)); px = im.load()
            cols = [tuple(int(c * 255) for c in colorsys.hsv_to_rgb((i * .381966) % 1, .55, .9)) for i in range(n)]
            for y in range(g.shape[0]):
                for x in range(g.shape[1]):
                    if g[y, x] >= 0:
                        for yy in range(S):
                            for xx in range(S): px[x * S + xx, y * S + yy] = cols[g[y, x]]
            im.save(os.path.join(a.preview, nm.replace(" ", "_") + ".png"))


if __name__ == "__main__":
    main()
