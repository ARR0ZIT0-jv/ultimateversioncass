#!/usr/bin/env python3
"""Subdivisiones (departamentos / estados / provincias) de 5 países para la ventana emergente.

Salida: web/frontend/js/subdiv.js  (const SUBDIV = {"Bolivia": {...}, ...})
Uso:    python3 scripts/gen_subdiv.py [preview.png]

AVISO HONESTO: el sandbox no tiene internet, así que NO se usó Natural Earth admin-1.
  * el contorno de cada país es un polígono lon/lat dibujado a mano (aproximado);
  * cada subdivisión es una región Voronoi alrededor de su centro (lon/lat aproximados de memoria),
    por eso los límites internos son orientativos, no los reales.
Si se aporta ne_10m_admin_1_states_provinces (GeoJSON) se puede regenerar con límites exactos.
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

MAXSIDE = 90          # celdas del lado mayor de cada mapa
SS = 4                # supermuestreo para rasterizar el contorno
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "web", "frontend", "js", "subdiv.js")

# ------------------------------------------------------------------ datos (lon, lat)
BOLIVIA = dict(
    kind="departamentos", capital=("La Paz", -68.15, -16.5),
    outline=[(-69.6,-11.0),(-68.8,-11.0),(-66.6,-9.9),(-65.4,-9.7),(-65.0,-11.0),(-63.0,-12.3),(-62.2,-13.1),
             (-60.5,-13.7),(-60.0,-15.1),(-58.5,-16.3),(-58.3,-17.5),(-57.6,-17.6),(-58.2,-19.8),(-58.1,-20.2),
             (-62.6,-22.2),(-62.2,-22.0),(-64.3,-22.8),(-65.5,-22.1),(-66.2,-22.5),(-67.2,-22.8),(-67.9,-22.9),
             (-68.2,-21.5),(-68.5,-20.5),(-68.5,-19.5),(-68.9,-19.0),(-69.1,-18.1),(-69.5,-17.5),(-69.5,-16.3),
             (-69.1,-16.2),(-69.4,-15.6),(-69.0,-14.6),(-69.1,-13.2),(-69.6,-12.5)],
    seeds=[("La Paz",-68.5,-15.5),("Beni",-65.5,-13.5),("Pando",-67.5,-11.2),("Santa Cruz",-61.5,-17.0),
           ("Cochabamba",-65.7,-17.3),("Oruro",-67.8,-18.3),("Potosí",-66.5,-20.5),("Chuquisaca",-64.3,-20.5),
           ("Tarija",-64.3,-22.0)])

BRASIL = dict(
    kind="estados", capital=("São Paulo", -46.6, -23.5),
    outline=[(-51.6,4.3),(-51.0,2.0),(-50.0,1.8),(-50.2,0.0),(-50.0,-0.5),(-48.5,-1.0),(-47.0,-0.8),(-44.5,-2.3),
             (-42.0,-2.8),(-39.0,-3.0),(-38.5,-3.7),(-37.0,-4.8),(-35.2,-5.3),(-34.8,-6.0),(-34.9,-8.0),(-35.7,-9.7),
             (-37.0,-11.0),(-38.5,-13.0),(-39.0,-15.5),(-39.2,-17.7),(-40.3,-20.3),(-41.0,-22.0),(-42.0,-22.9),
             (-44.0,-23.0),(-45.5,-23.8),(-47.0,-24.9),(-48.5,-26.0),(-48.6,-28.5),(-49.5,-29.5),(-50.5,-30.8),
             (-52.0,-32.2),(-53.4,-33.7),(-53.2,-32.5),(-54.5,-31.5),(-55.5,-30.9),(-57.6,-30.2),(-56.8,-30.1),
             (-55.7,-28.2),(-54.0,-27.2),(-53.7,-26.2),(-54.5,-25.6),(-54.6,-24.0),(-55.4,-23.9),(-55.8,-22.3),
             (-57.0,-22.1),(-57.9,-22.1),(-58.2,-20.1),(-58.4,-19.0),(-57.6,-17.6),(-58.4,-16.3),(-60.0,-15.2),
             (-60.5,-13.7),(-62.8,-12.6),(-65.3,-10.0),(-65.4,-9.7),(-67.2,-10.4),(-68.5,-11.0),(-70.6,-11.0),
             (-72.5,-9.5),(-73.2,-8.5),(-73.5,-7.4),(-72.0,-6.0),(-70.0,-4.2),(-69.9,-1.0),(-69.4,-1.0),(-70.0,0.5),
             (-69.5,1.0),(-67.0,1.8),(-66.9,1.2),(-65.0,1.2),(-64.0,2.5),(-62.5,3.5),(-60.7,5.2),(-59.8,4.3),
             (-59.8,1.8),(-57.0,1.8),(-55.9,2.0),(-54.5,2.3),(-53.9,2.3),(-52.5,2.4)],
    seeds=[("Acre",-70.5,-9.0),("Amazonas",-64.5,-4.0),("Roraima",-61.5,2.0),("Amapá",-52.0,1.5),("Pará",-52.5,-4.0),
           ("Rondônia",-63.0,-11.0),("Tocantins",-48.3,-10.2),("Maranhão",-45.3,-5.0),("Piauí",-42.8,-7.5),
           ("Ceará",-39.5,-5.2),("Rio Grande do Norte",-36.6,-5.6),("Paraíba",-36.8,-7.1),("Pernambuco",-37.8,-8.3),
           ("Alagoas",-36.6,-9.6),("Sergipe",-37.4,-10.6),("Bahia",-41.7,-12.5),("Mato Grosso",-55.5,-13.0),
           ("Goiás",-49.6,-15.9),("Distrito Federal",-47.8,-15.8),("Mato Grosso do Sul",-54.8,-20.5),
           ("Minas Gerais",-44.7,-18.5),("Espírito Santo",-40.7,-19.6),("Rio de Janeiro",-42.7,-22.2),
           ("São Paulo",-48.8,-22.2),("Paraná",-51.5,-24.8),("Santa Catarina",-50.5,-27.3),
           ("Rio Grande do Sul",-53.5,-29.7)])

ARGENTINA = dict(
    kind="provincias", capital=("Buenos Aires", -58.4, -34.6),
    outline=[(-62.4,-22.1),(-64.3,-22.8),(-65.5,-22.1),(-66.2,-22.5),(-67.0,-22.8),(-67.3,-24.0),(-68.4,-25.0),
             (-68.5,-27.0),(-69.0,-29.0),(-70.0,-31.0),(-70.0,-33.0),(-70.5,-35.0),(-71.0,-36.5),(-71.5,-38.5),
             (-71.8,-40.5),(-71.8,-42.0),(-72.0,-44.0),(-71.5,-46.0),(-72.5,-48.5),(-73.5,-50.5),(-72.5,-52.0),
             (-69.3,-52.5),(-68.4,-52.4),(-69.0,-51.5),(-68.5,-50.0),(-67.6,-46.0),(-65.8,-45.0),(-65.0,-43.0),
             (-63.7,-42.0),(-62.5,-40.5),(-62.3,-38.8),(-58.5,-38.2),(-57.5,-38.0),(-56.7,-36.4),(-57.5,-35.0),
             (-58.4,-34.5),(-58.5,-33.7),(-58.0,-32.0),(-58.0,-30.5),(-57.6,-30.2),(-56.0,-28.8),(-55.7,-28.0),
             (-54.0,-27.2),(-53.7,-26.2),(-54.6,-25.6),(-55.5,-27.0),(-56.5,-27.3),(-58.0,-27.2),(-58.6,-27.3),
             (-58.2,-24.0),(-60.0,-24.0),(-61.0,-23.5)],
    seeds=[("Jujuy",-65.7,-23.3),("Salta",-65.0,-24.8),("Formosa",-60.5,-24.9),("Chaco",-60.8,-26.5),
           ("Tucumán",-65.3,-26.9),("Santiago del Estero",-63.5,-27.8),("Catamarca",-67.0,-27.4),
           ("La Rioja",-67.0,-29.8),("Corrientes",-57.8,-28.8),("Misiones",-54.8,-26.9),("Entre Ríos",-59.0,-32.0),
           ("Santa Fe",-61.0,-31.0),("Córdoba",-64.0,-32.0),("San Juan",-68.5,-30.8),("Mendoza",-68.5,-34.5),
           ("San Luis",-66.0,-33.8),("La Pampa",-65.5,-37.0),("Buenos Aires",-60.5,-36.5),("Neuquén",-70.0,-38.8),
           ("Río Negro",-67.5,-40.0),("Chubut",-68.5,-43.8),("Santa Cruz",-70.0,-48.8)],
    forced=[("Tierra del Fuego", [(-68.6,-52.7),(-65.0,-54.8),(-68.6,-54.9)])],
    note="CABA queda dentro de Buenos Aires")

MEXICO = dict(
    kind="estados", capital=("Ciudad de México", -99.13, 19.43),
    outline=[(-117.1,32.5),(-114.8,32.5),(-111.0,31.3),(-108.2,31.3),(-108.2,31.8),(-106.5,31.8),(-104.5,29.7),
             (-103.2,29.0),(-102.5,29.7),(-101.4,29.8),(-100.5,28.7),(-99.5,27.5),(-99.1,26.4),(-97.2,25.9),
             (-97.7,24.0),(-97.8,22.3),(-97.2,20.5),(-96.1,19.2),(-94.8,18.2),(-93.5,18.4),(-92.0,18.6),
             (-91.0,18.9),(-90.5,19.9),(-90.3,21.0),(-89.5,21.3),(-87.5,21.5),(-86.8,21.2),(-87.4,19.5),
             (-87.5,18.2),(-88.3,18.5),(-89.2,17.9),(-90.9,17.8),(-91.4,17.3),(-90.9,16.0),(-92.2,15.0),
             (-92.2,14.5),(-94.0,16.0),(-95.5,15.9),(-97.5,15.8),(-99.5,16.7),(-101.0,17.3),(-102.2,18.0),
             (-104.0,19.0),(-105.5,20.3),(-105.5,21.5),(-106.0,22.8),(-106.4,23.2),(-109.0,25.5),(-110.5,27.5),
             (-111.0,27.9),(-112.5,29.0),(-113.0,31.0),(-114.7,31.7),(-114.0,30.5),(-112.8,28.0),(-111.5,26.0),
             (-110.3,24.2),(-109.5,22.9),(-110.0,23.4),(-112.0,24.8),(-114.0,27.0),(-114.5,28.0),(-115.8,29.8),
             (-116.8,31.5)],
    seeds=[("Baja California",-115.3,30.0),("Baja California Sur",-111.8,25.8),("Sonora",-110.5,29.6),
           ("Chihuahua",-106.0,28.8),("Coahuila",-102.0,27.3),("Nuevo León",-99.8,25.6),("Tamaulipas",-98.6,24.3),
           ("Sinaloa",-107.4,25.0),("Durango",-104.9,24.8),("Zacatecas",-102.6,23.3),("San Luis Potosí",-100.4,22.5),
           ("Nayarit",-104.9,21.8),("Jalisco",-103.7,20.5),("Aguascalientes",-102.3,21.9),("Guanajuato",-101.0,20.9),
           ("Querétaro",-100.0,20.8),("Hidalgo",-98.9,20.5),("Colima",-103.9,19.1),("Michoacán",-101.9,19.2),
           ("Estado de México",-99.6,19.4),("Ciudad de México",-99.13,19.35),("Morelos",-99.1,18.7),
           ("Puebla",-97.9,19.0),("Tlaxcala",-98.2,19.4),("Veracruz",-96.7,19.5),("Guerrero",-100.0,17.6),
           ("Oaxaca",-96.4,17.0),("Chiapas",-92.6,16.4),("Tabasco",-92.6,17.9),("Campeche",-90.4,18.8),
           ("Yucatán",-88.9,20.7),("Quintana Roo",-88.0,19.4)])

US_ST = [("Alabama",-86.8,32.8),("Arizona",-111.7,34.2),("Arkansas",-92.4,34.9),("California",-119.6,37.2),
 ("Colorado",-105.5,39.0),("Connecticut",-72.7,41.6),("Delaware",-75.5,39.0),("Florida",-82.4,28.6),
 ("Georgia",-83.4,32.7),("Idaho",-114.6,44.4),("Illinois",-89.2,40.0),("Indiana",-86.3,39.9),("Iowa",-93.5,42.1),
 ("Kansas",-98.4,38.5),("Kentucky",-85.3,37.5),("Luisiana",-92.0,31.0),("Maine",-69.2,45.3),("Maryland",-76.8,39.0),
 ("Massachusetts",-71.8,42.3),("Michigan",-84.7,44.3),("Minnesota",-94.3,46.3),("Misisipi",-89.7,32.7),
 ("Misuri",-92.5,38.4),("Montana",-109.6,47.0),("Nebraska",-99.8,41.5),("Nevada",-116.6,39.3),
 ("Nuevo Hampshire",-71.6,43.7),("Nueva Jersey",-74.5,40.1),("Nuevo México",-106.1,34.4),("Nueva York",-75.5,42.9),
 ("Carolina del Norte",-79.4,35.5),("Dakota del Norte",-100.5,47.5),("Ohio",-82.8,40.3),("Oklahoma",-97.5,35.6),
 ("Oregón",-120.6,43.9),("Pensilvania",-77.8,40.9),("Rhode Island",-71.5,41.7),("Carolina del Sur",-80.9,33.9),
 ("Dakota del Sur",-100.2,44.4),("Tennessee",-86.3,35.8),("Texas",-99.3,31.5),("Utah",-111.7,39.3),
 ("Vermont",-72.7,44.0),("Virginia",-78.8,37.5),("Washington",-120.5,47.4),("Virginia Occidental",-80.6,38.6),
 ("Wisconsin",-90.0,44.6),("Wyoming",-107.5,43.0)]
USA = dict(
    kind="estados", capital=("Nueva York", -74.0, 40.7),
    outline=[(-124.7,48.4),(-123.0,49.0),(-95.2,49.0),(-95.2,49.4),(-94.6,48.7),(-93.0,48.6),(-91.5,48.1),
             (-89.6,48.0),(-84.5,46.5),(-83.0,46.0),(-82.4,43.0),(-83.1,42.1),(-82.5,41.7),(-79.0,42.8),
             (-79.0,43.3),(-76.3,44.2),(-75.0,45.0),(-71.5,45.0),(-70.0,46.7),(-69.2,47.4),(-67.8,47.0),
             (-67.8,45.7),(-67.0,44.8),(-70.2,43.6),(-70.8,42.8),(-69.9,41.7),(-71.5,41.4),(-73.7,40.9),
             (-74.0,40.4),(-74.0,39.5),(-75.0,38.5),(-75.5,38.0),(-76.0,36.9),(-75.5,35.3),(-77.0,34.5),
             (-78.9,33.8),(-79.9,32.7),(-81.0,31.9),(-81.4,30.7),(-81.0,29.0),(-80.4,27.0),(-80.1,25.8),
             (-80.4,25.2),(-81.1,25.2),(-81.8,26.2),(-82.7,27.5),(-83.0,29.0),(-84.0,30.0),(-85.3,29.7),
             (-86.5,30.4),(-88.0,30.3),(-89.4,30.2),(-89.0,29.0),(-90.5,29.3),(-92.0,29.5),(-93.8,29.7),
             (-95.0,29.2),(-96.5,28.3),(-97.2,27.6),(-97.2,25.9),(-99.1,26.4),(-99.5,27.5),(-100.5,28.7),
             (-101.4,29.8),(-102.5,29.7),(-103.2,29.0),(-104.5,29.7),(-106.5,31.8),(-108.2,31.8),(-108.2,31.3),
             (-111.0,31.3),(-114.8,32.5),(-117.1,32.5),(-118.5,34.0),(-120.5,34.5),(-121.9,36.6),(-122.5,37.8),
             (-123.8,39.5),(-124.4,40.4),(-124.2,42.0),(-124.5,43.0),(-124.0,46.2)],
    seeds=US_ST,
    # (nombre, polígono, escala, esquina inferior izquierda en lon/lat del mapa principal)
    insets=[("Alaska", [(-166,68.8),(-156.5,71.3),(-141,69.7),(-141,60.3),(-135.5,59.6),(-130,55.5),(-131.5,55.0),
                        (-134.5,57.5),(-137.5,58.5),(-141,60.0),(-146,60.6),(-150,59.2),(-152,58.6),(-155,57.5),
                        (-158,56.0),(-163.5,54.8),(-158.5,58.0),(-162,59.0),(-165,60.5),(-166,62.0),(-161,64.5),
                        (-166,65.6)], 0.33, (-124.5, 24.6)),
            ("Hawái", [(-156.0,20.2),(-154.8,19.7),(-155.6,18.9)], 1.6, (-117.0, 24.6))],
    note="Alaska y Hawái van como recuadros")

COUNTRIES = {"Bolivia": BOLIVIA, "Brasil": BRASIL, "Argentina": ARGENTINA, "Estados Unidos": USA, "México": MEXICO}


def build(name, cfg):
    outline = cfg["outline"]
    lat_m = sum(p[1] for p in outline) / len(outline)
    k = math.cos(math.radians(lat_m))
    # unidades planas: x = lon*k, y = -lat
    pr = lambda lon, lat: (lon * k, -lat)
    groups = [("main", [pr(*p) for p in outline], None)]
    for fname, poly in cfg.get("forced", []):
        groups.append(("forced:" + fname, [pr(*p) for p in poly], fname))
    for iname, poly, sc, (olon, olat) in cfg.get("insets", []):
        kk = math.cos(math.radians(sum(p[1] for p in poly) / len(poly)))
        pts = [(p[0] * kk, -p[1]) for p in poly]
        minx = min(p[0] for p in pts); maxy_ = max(p[1] for p in pts)       # esquina inferior izquierda = (minx, maxy)
        ox, oy = pr(olon, olat)
        groups.append(("inset:" + iname, [(ox + (x - minx) * sc, oy + (y - maxy_) * sc) for x, y in pts], iname))
    allp = [p for _, poly, _ in groups for p in poly]
    x0, x1 = min(p[0] for p in allp), max(p[0] for p in allp)
    y0, y1 = min(p[1] for p in allp), max(p[1] for p in allp)
    cs = max(x1 - x0, y1 - y0) / MAXSIDE
    W = int(math.ceil((x1 - x0) / cs)) + 2; H = int(math.ceil((y1 - y0) / cs)) + 2
    to_cell = lambda x, y: ((x - x0) / cs + 1, (y - y0) / cs + 1)

    def raster(poly):
        im = Image.new("L", (W * SS, H * SS), 0)
        ImageDraw.Draw(im).polygon([(to_cell(*p)[0] * SS, to_cell(*p)[1] * SS) for p in poly], fill=255)
        return np.array(im.resize((W, H), Image.BOX)) >= 128

    seeds = cfg["seeds"]
    names = [s[0] for s in seeds]
    sc_xy = np.array([to_cell(*pr(s[1], s[2])) for s in seeds])
    grid = np.full((H, W), -1, dtype=int)
    main = raster(groups[0][1])
    ys, xs = np.nonzero(main)
    d = (xs[:, None] + 0.5 - sc_xy[None, :, 0]) ** 2 + (ys[:, None] + 0.5 - sc_xy[None, :, 1]) ** 2
    grid[ys, xs] = d.argmin(1)
    for gname, poly, fname in groups[1:]:                        # TdF, Alaska, Hawái: región propia
        names.append(fname)
        m = raster(poly)
        if not m.any():                                           # que no desaparezca
            cx, cy = to_cell(*np.mean(poly, axis=0)); m[int(cy), int(cx)] = True
        grid[m] = len(names) - 1
    # toda subdivisión tiene al menos 1 celda
    for i, s in enumerate(seeds):
        if (grid == i).any(): continue
        cx, cy = sc_xy[i]
        cand = [(abs(x + 0.5 - cx) + abs(y + 0.5 - cy), x, y) for y, x in zip(*np.nonzero(main))
                if (grid == grid[y, x]).sum() > 1]
        _, x, y = min(cand); grid[y, x] = i
    B = "0123456789abcdefghijklmnopqrstuvwxyz"
    code = lambda t: B[t // 36] + B[t % 36]
    rows = ["".join(".." if v < 0 else code(v) for v in r) for r in grid]
    cn, clon, clat = cfg["capital"]
    cx, cy = to_cell(*pr(clon, clat))
    cells = [int((grid == i).sum()) for i in range(len(names))]
    return dict(kind=cfg["kind"], w=W, h=H, names=names, rows=rows, city=[round(cx, 2), round(cy, 2)],
                cityName=cn, note=cfg.get("note", ""), src="mano", cells=cells), grid


def main():
    data, grids = {}, {}
    for nm, cfg in COUNTRIES.items():
        data[nm], grids[nm] = build(nm, cfg)
        d = data[nm]
        print(f"{nm:<15} {d['w']}x{d['h']}  {len(d['names']):>2} {d['kind']:<13} celdas={sum(d['cells'])}  min={min(d['cells'])}")
    for d in data.values(): d.pop("cells")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("// GENERADO por scripts/gen_subdiv.py — no editar a mano.\n")
        f.write("// Subdivisiones APROXIMADAS (contorno y centros dibujados a mano; Voronoi). Ver docstring del script.\n")
        f.write("// Cada celda = 2 caracteres base-36 (índice en names); '..' = fuera del país.\n")
        f.write("const SUBDIV = " + json.dumps(data, ensure_ascii=False) + ";\n")
    print("OK ->", os.path.abspath(OUT))
    if len(sys.argv) > 1:
        import colorsys
        S = 6; pad = 10; imgs = []
        for nm, g in grids.items():
            H, W = g.shape; im = Image.new("RGB", (W * S, H * S), (11, 23, 48)); px = im.load()
            n = int(g.max()) + 1
            cols = [tuple(int(c * 255) for c in colorsys.hsv_to_rgb((i * 0.381966) % 1, 0.55, 0.9)) for i in range(n)]
            for y in range(H):
                for x in range(W):
                    if g[y, x] < 0: continue
                    edge = any(0 <= y + dy < H and 0 <= x + dx < W and g[y + dy, x + dx] != g[y, x]
                               for dy, dx in ((1, 0), (0, 1)))
                    c = cols[g[y, x]]
                    for yy in range(S):
                        for xx in range(S):
                            px[x * S + xx, y * S + yy] = (20, 20, 30) if edge and (xx == S - 1 or yy == S - 1) else c
            imgs.append(im)
        Wt = sum(i.width for i in imgs[:3]) + pad * 4
        sheet = Image.new("RGB", (max(Wt, sum(i.width for i in imgs[3:]) + pad * 3), max(i.height for i in imgs[:3]) + max(i.height for i in imgs[3:]) + pad * 3), (30, 30, 40))
        x = pad
        for i in imgs[:3]: sheet.paste(i, (x, pad)); x += i.width + pad
        x = pad; y0_ = max(i.height for i in imgs[:3]) + 2 * pad
        for i in imgs[3:]: sheet.paste(i, (x, y0_)); x += i.width + pad
        sheet.save(sys.argv[1]); print("preview ->", sys.argv[1])


if __name__ == "__main__":
    main()
