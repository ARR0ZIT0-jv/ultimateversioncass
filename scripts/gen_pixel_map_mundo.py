#!/usr/bin/env python3
"""
Genera la grilla "pixel-art" del MUNDO a partir de data/ref/world_map.jpg
con la misma estructura que tarija_pixelmap.js:

    Tarija:  municipio (unidad simulada)  ->  provincia (color base)
    Mundo :  país      (unidad simulada)  ->  continente (color base)

Salida : web/frontend/js/mundo_pixelmap.js
         data/mundo_territorios.csv        (id, nombre, continente, worker, celdas)
         data/mundo_particion_geo.txt      (lista "1,2,2,..." para --partition, en orden de id)
Uso    : python3 -I scripts/gen_pixel_map_mundo.py [preview.png]

Método
  1. Cada bloque de 6x6 px se clasifica: mar o uno de los 5 colores de país de la imagen
     (el texto oscuro de las etiquetas se ignora y sus huecos se rellenan con los vecinos).
  2. Componentes conexas (8 vecinos) por color = países o fragmentos de país.
  3. Cada país se identifica con la posición de su etiqueta en la imagen (tabla LABELS).
     Un país puede tener varios puntos (Alaska, Chile, ...). Los fragmentos pequeños
     (islas) pasan al territorio del MISMO color más cercano.
  4. Componentes grandes sin etiqueta quedan como territorios "Sin nombre NN" (continente por posición).
  5. Partición Worker 1 / Worker 2: mitad izquierda / mitad derecha del mapa; cada país
     completo va al worker donde cae su semilla (un país nunca se parte).
"""
import json
import os
import sys
from collections import Counter, deque

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data/ref/world_map.jpg")
OUT_JS = os.path.join(ROOT, "web/frontend/js/mundo_pixelmap.js")
OUT_CSV = os.path.join(ROOT, "data/mundo_territorios.csv")
OUT_PART = os.path.join(ROOT, "data/mundo_particion_geo.txt")
PREVIEW = next((a for a in sys.argv[1:] if not a.startswith('--')), None)
SHOW_NAMES = '--names' in sys.argv

C = 6                      # px de la imagen por celda
MIN_OWN = 3                # celdas mínimas para ser territorio propio
ATTACH_R = 8               # radio (celdas) para pegar fragmentos al territorio del mismo color

LAND = [(248, 224, 16), (104, 184, 148), (168, 128, 176), (248, 136, 152), (248, 168, 72)]
OCEAN = np.array([128, 222, 236])

CONTINENTS = ["Norteamérica", "Sudamérica", "Europa", "África", "Asia", "Oceanía"]
NA, SA, EU, AF, AS, OC = range(6)

# (nombre, continente, x, y) en px de la imagen 1470x980: posición de la etiqueta del país.
LABELS = [
    ("Estados Unidos", NA, 335, 444), ("Estados Unidos", NA, 146, 310),
    ("Canadá", NA, 283, 335), ("Groenlandia", NA, 558, 233), ("México", NA, 331, 505),
    ("Brasil", SA, 518, 640), ("Argentina", SA, 475, 741), ("Perú", SA, 430, 634),
    ("Colombia", SA, 441, 587), ("Venezuela", SA, 465, 570), ("Bolivia", SA, 475, 670),
    ("Paraguay", SA, 493, 692), ("Uruguay", SA, 500, 735), ("Ecuador", SA, 424, 606),
    ("Chile", SA, 456, 700), ("Chile", SA, 447, 753), ("Chile", SA, 445, 795), ("Chile", SA, 457, 826),
    ("Guyana", SA, 495, 591), ("Surinam", SA, 505, 589), ("Guayana Francesa", SA, 515, 589),
    ("Islandia", EU, 642, 305), ("Reino Unido", EU, 679, 384), ("Irlanda", EU, 655, 386),
    ("Noruega", EU, 735, 309), ("Suecia", EU, 747, 327), ("Finlandia", EU, 777, 316),
    ("Alemania", EU, 722, 390), ("Polonia", EU, 753, 385), ("Francia", EU, 695, 412),
    ("España", EU, 672, 440), ("Portugal", EU, 657, 447), ("Italia", EU, 723, 423),
    ("Ucrania", EU, 793, 398), ("Bielorrusia", EU, 783, 381), ("Rumania", EU, 771, 417),
    ("Rusia", AS, 1031, 326),
    ("Turquía", AS, 808, 447), ("Irak", AS, 837, 471), ("Arabia Saudita", AS, 846, 513),
    ("Irán", AS, 878, 477), ("Afganistán", AS, 921, 470), ("Pakistán", AS, 925, 492),
    ("Kazajistán", AS, 917, 406), ("Mongolia", AS, 1049, 412), ("China", AS, 1042, 467),
    ("India", AS, 967, 518), ("Japón", AS, 1201, 464), ("Birmania", AS, 1027, 520),
    ("Filipinas", AS, 1141, 543), ("Indonesia", AS, 1085, 621), ("Indonesia", AS, 1053, 618),
    ("Marruecos", AF, 662, 485), ("Argelia", AF, 691, 492), ("Libia", AF, 748, 496),
    ("Egipto", AF, 788, 498), ("Malí", AF, 677, 531), ("Níger", AF, 717, 535),
    ("Chad", AF, 750, 543), ("Sudán", AF, 790, 545), ("Nigeria", AF, 715, 563),
    ("Etiopía", AF, 825, 570), ("Somalia", AF, 857, 570), ("Kenia", AF, 816, 598),
    ("Tanzania", AF, 806, 626), ("RD Congo", AF, 766, 614), ("Rep. Centroafricana", AF, 762, 578),
    ("Angola", AF, 747, 654), ("Zambia", AF, 776, 655), ("Namibia", AF, 740, 684),
    ("Botsuana", AF, 770, 692), ("Sudáfrica", AF, 765, 712), ("Madagascar", AF, 850, 672),
    ("Australia", OC, 1158, 698), ("Nueva Zelanda", OC, 1300, 765), ("Papúa Nueva Guinea", OC, 1203, 628),
    # --- paso 3: los 50 que estaban 'Sin nombre' (identificados con la imagen de referencia, posición = semilla del fragmento)
    ("Canadá", NA, 411, 201),  # era Sin nombre 01
    ("Mauritania", AF, 645, 525),  # era Sin nombre 02
    ("Mozambique", AF, 819, 657),  # era Sin nombre 03
    ("Turkmenistán", AS, 897, 447),  # era Sin nombre 04
    ("Uzbekistán", AS, 915, 435),  # era Sin nombre 05
    ("Yemen", AS, 861, 537),  # era Sin nombre 06
    ("Camerún", AF, 729, 579),  # era Sin nombre 07
    ("Tailandia", AS, 1041, 543),  # era Sin nombre 08
    ("Indonesia", AS, 1179, 615),  # era Sin nombre 09
    ("Sáhara Occidental", AF, 639, 501),  # era Sin nombre 10
    ("Costa de Marfil", AF, 663, 573),  # era Sin nombre 11
    ("Zimbabue", AF, 789, 675),  # era Sin nombre 12
    ("Laos", AS, 1047, 525),  # era Sin nombre 13
    ("Kirguistán", AS, 951, 435),  # era Sin nombre 14
    ("Japón", AS, 1179, 459),  # era Sin nombre 15
    ("Guinea", AF, 645, 561),  # era Sin nombre 16
    ("Ghana", AF, 681, 573),  # era Sin nombre 17
    ("Rep. del Congo", AF, 741, 603),  # era Sin nombre 18
    ("Omán", AS, 885, 525),  # era Sin nombre 19
    ("Burkina Faso", AF, 681, 555),  # era Sin nombre 20
    ("Bulgaria", EU, 771, 429),  # era Sin nombre 21
    ("Siria", AS, 819, 465),  # era Sin nombre 22
    ("Somalia", AF, 837, 591),  # era Sin nombre 23
    ("Gabón", AF, 729, 603),  # era Sin nombre 24
    ("Lituania", EU, 771, 369),  # era Sin nombre 25
    ("Hungría", EU, 753, 411),  # era Sin nombre 26
    ("Túnez", AF, 717, 471),  # era Sin nombre 27
    ("Senegal", AF, 633, 549),  # era Sin nombre 28
    ("Noruega", EU, 771, 207),  # era Sin nombre 29
    ("Serbia", EU, 753, 423),  # era Sin nombre 30
    ("Grecia", EU, 765, 447),  # era Sin nombre 31
    ("Tayikistán", AS, 939, 447),  # era Sin nombre 32
    ("Nicaragua", NA, 399, 555),  # era Sin nombre 33
    ("Camboya", AS, 1065, 555),  # era Sin nombre 34
    ("Corea del Sur", AS, 1143, 459),  # era Sin nombre 35
    ("Bangladés", AS, 1005, 507),  # era Sin nombre 36
    ("Vietnam", AS, 1059, 525),  # era Sin nombre 37
    ("Guatemala", NA, 381, 543),  # era Sin nombre 38
    ("Honduras", NA, 393, 543),  # era Sin nombre 39
    ("Camboya", AS, 1059, 555),  # era Sin nombre 40
    ("Malasia", AS, 1095, 585),  # era Sin nombre 41
    ("Estonia", EU, 777, 351),  # era Sin nombre 42
    ("Estados Unidos", NA, 225, 369),  # era Sin nombre 43
    ("Japón", AS, 1191, 429),  # era Sin nombre 44
    ("Corea del Norte", AS, 1137, 441),  # era Sin nombre 45
    ("Nepal", AS, 981, 489),  # era Sin nombre 46
    ("Filipinas", AS, 1113, 537),  # era Sin nombre 47
    ("Filipinas", AS, 1131, 573),  # era Sin nombre 48
    ("Malaui", AF, 801, 651),  # era Sin nombre 49
    ("Nueva Caledonia", OC, 1281, 669),  # era Sin nombre 50
]

# ---------------------------------------------------------------- 1. clasificación
im = np.array(Image.open(SRC).convert("RGB")).astype(int)
H0, W0, _ = im.shape
GW, GH = W0 // C, H0 // C
pal = np.array(LAND)
grid = np.full((GH, GW), -1, dtype=int)
for gy in range(GH):
    for gx in range(GW):
        px = im[gy * C:(gy + 1) * C, gx * C:(gx + 1) * C].reshape(-1, 3)
        d = ((px[:, None, :] - pal[None]) ** 2).sum(2)
        ok = d.min(1) < 45 ** 2
        oc = (((px - OCEAN) ** 2).sum(1) < 35 ** 2).sum()
        if ok.sum() > oc and ok.sum() >= 8:
            grid[gy, gx] = Counter(d.argmin(1)[ok]).most_common(1)[0][0]

# huecos de texto oscuro dentro de un país
N8 = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
for it in range(3):
    new = grid.copy()
    for gy in range(GH):
        for gx in range(GW):
            if grid[gy, gx] >= 0:
                continue
            px = im[gy * C:(gy + 1) * C, gx * C:(gx + 1) * C].reshape(-1, 3)
            if (px.max(1) < 120).sum() < 3:
                continue
            cnt = Counter(grid[gy + dy, gx + dx] for dy, dx in N8
                          if 0 <= gy + dy < GH and 0 <= gx + dx < GW and grid[gy + dy, gx + dx] >= 0)
            if sum(cnt.values()) >= 4:
                new[gy, gx] = cnt.most_common(1)[0][0]
    grid = new

# ---------------------------------------------------------------- 2. componentes
comp = np.full((GH, GW), -1, dtype=int)
sizes = []
for y in range(GH):
    for x in range(GW):
        if grid[y, x] >= 0 and comp[y, x] < 0:
            n = len(sizes); q = deque([(y, x)]); comp[y, x] = n; s = 0
            while q:
                cy, cx = q.popleft(); s += 1
                for dy, dx in N8:
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < GH and 0 <= nx < GW and grid[ny, nx] == grid[y, x] and comp[ny, nx] < 0:
                        comp[ny, nx] = n; q.append((ny, nx))
            sizes.append(s)
NC = len(sizes)
comp_color = {}
for i in range(NC):
    ys, xs = np.where(comp == i); comp_color[i] = int(grid[ys[0], xs[0]])
comp_cells = {i: np.argwhere(comp == i) for i in range(NC)}

# ---------------------------------------------------------------- 3. etiquetas -> componentes
def nearest_land(gx, gy, r=3):
    best = None
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            y, x = gy + dy, gx + dx
            if 0 <= y < GH and 0 <= x < GW and comp[y, x] >= 0:
                d = dx * dx + dy * dy
                if best is None or d < best[0]:
                    best = (d, comp[y, x])
    return None if best is None else int(best[1])

terr_names, terr_cont = [], []
comp_owner = {}
for (name, cont, px_, py_) in LABELS:
    c = nearest_land(px_ // C, py_ // C)
    if c is None:
        print(f"  AVISO: etiqueta sin tierra cerca: {name} ({px_},{py_})"); continue
    if c in comp_owner and terr_names[comp_owner[c]] != name:
        print(f"  AVISO: {name} cae en la componente de {terr_names[comp_owner[c]]}: se ignora ese punto")
        continue
    if name not in terr_names:
        terr_names.append(name); terr_cont.append(cont)
    comp_owner[c] = terr_names.index(name)


def cont_by_position(c):
    ys, xs = np.where(comp == c); x = xs.mean() * C; y = ys.mean() * C
    if x < 600:
        return NA if y < 548 else SA
    if x > 1090 and y > 560:
        return OC
    if y > 462 and x < 870 and not (x > 800 and y < 540):
        return AF
    if x < 830 and y < 462:
        return EU
    return AS

def touches_other_land(c):
    for (y, x) in comp_cells[c]:
        for dy, dx in N8:
            ny, nx = y + dy, x + dx
            if 0 <= ny < GH and 0 <= nx < GW and comp[ny, nx] >= 0 and comp[ny, nx] != c:
                return True
    return False


def nearest_named_same_color(c, radius):
    best = None
    for o in list(comp_owner):
        if comp_color[o] != comp_color[c]:
            continue
        d = np.sqrt(((comp_cells[c][:, None, :] - comp_cells[o][None, :, :]) ** 2).sum(2)).min()
        if d <= radius and (best is None or d < best[0]):
            best = (d, o)
    return best


# islas aisladas sin etiqueta (p. ej. el Ártico canadiense): pasan al país nombrado del mismo color
island_assigned = {}
for c in range(NC):
    if c not in comp_owner and sizes[c] >= MIN_OWN and not touches_other_land(c):
        b = nearest_named_same_color(c, 10)
        if b:
            island_assigned[c] = comp_owner[b[1]]

# territorios propios sin etiqueta (componentes grandes)
k = 0
for c in sorted(range(NC), key=lambda i: -sizes[i]):
    if c not in comp_owner and c not in island_assigned and sizes[c] >= MIN_OWN:
        k += 1
        terr_names.append(f"Sin nombre {k:02d}"); terr_cont.append(cont_by_position(c))
        comp_owner[c] = len(terr_names) - 1

# fragmentos pequeños: al territorio más cercano del mismo color
frag_assigned = {}
for c in range(NC):
    if c in comp_owner or c in island_assigned:
        continue
    best = None
    for o in comp_owner:
        if comp_color[o] != comp_color[c]:
            continue
        a, b = comp_cells[c], comp_cells[o]
        d = np.sqrt(((a[:, None, :] - b[None, :, :]) ** 2).sum(2)).min()
        if d <= ATTACH_R and (best is None or d < best[0]):
            best = (d, o)
    if best:
        frag_assigned[c] = comp_owner[best[1]]
owner_of_comp = {**comp_owner, **island_assigned, **frag_assigned}

NT = len(terr_names)
tid = np.full((GH, GW), -1, dtype=int)
for c, t in owner_of_comp.items():
    for (y, x) in comp_cells[c]:
        tid[y, x] = t

# ---------------------------------------------------------------- semillas (celda más interior de la componente mayor)
def interior_cell(cells):
    S = set(map(tuple, cells)); dist = {}
    q = deque()
    for (y, x) in S:
        if any((y + dy, x + dx) not in S for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            dist[(y, x)] = 0; q.append((y, x))
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p = (y + dy, x + dx)
            if p in S and p not in dist:
                dist[p] = dist[(y, x)] + 1; q.append(p)
    cy, cx = np.mean([p[0] for p in S]), np.mean([p[1] for p in S])
    return max(S, key=lambda p: (dist[p], -((p[0] - cy) ** 2 + (p[1] - cx) ** 2)))

seeds = []
for t in range(NT):
    own = [c for c, tt in comp_owner.items() if tt == t]
    big = max(own, key=lambda c: sizes[c])
    y, x = interior_cell(comp_cells[big])
    seeds.append((int(x), int(y)))

# ---------------------------------------------------------------- 5. workers: mitad izquierda / derecha
MID = GW / 2
owner = [1 if seeds[t][0] < MID else 2 for t in range(NT)]
cells_of = [int((tid == t).sum()) for t in range(NT)]
w1 = sum(cells_of[t] for t in range(NT) if owner[t] == 1)
w2 = sum(cells_of[t] for t in range(NT) if owner[t] == 2)

print(f"Grilla {GW}x{GH}, {NT} territorios ({sum(1 for n in terr_names if not n.startswith('Sin nombre'))} con nombre, "
      f"{sum(1 for n in terr_names if n.startswith('Sin nombre'))} sin nombre)")
print(f"Worker 1: {sum(1 for o in owner if o == 1)} territorios, {w1} celdas | Worker 2: {sum(1 for o in owner if o == 2)} territorios, {w2} celdas")
for i, c in enumerate(CONTINENTS):
    print(f"  {c:<13} {sum(1 for t in range(NT) if terr_cont[t] == i):>3} territorios")

# ---------------------------------------------------------------- salida
B36 = "0123456789abcdefghijklmnopqrstuvwxyz"
def code(t): return B36[t // 36] + B36[t % 36]
rows = ["".join(".." if tid[y, x] < 0 else code(tid[y, x]) for x in range(GW)) for y in range(GH)]
with open(OUT_JS, "w", encoding="utf-8") as f:
    f.write("// GENERADO por scripts/gen_pixel_map_mundo.py — no editar a mano.\n")
    f.write("// Cada celda = 2 caracteres (id del territorio en base 36, PIX_IDW = 2); '..' = mar.\n")
    f.write("// Mismo contrato que tarija_pixelmap.js: territorio = 'municipio', continente = 'provincia'.\n")
    f.write(f"const PIX_W = {GW};\nconst PIX_H = {GH};\nconst PIX_IDW = 2;\nconst PIX_ROWS = [\n")
    for r in rows:
        f.write(f'  "{r}",\n')
    f.write("];\n")
    f.write("const PIX_SEEDS = " + json.dumps([list(s) for s in seeds]) + ";\n")
    f.write("const PIX_PROVINCES = " + json.dumps(CONTINENTS, ensure_ascii=False) + ";\n")
    f.write("const PIX_MUNI_PROV = " + json.dumps(terr_cont) + ";\n")
    f.write("const PIX_NAMES = " + json.dumps(terr_names, ensure_ascii=False) + ";\n")
    f.write("// Worker que simula cada territorio (1 = mitad occidental del mapa, 2 = mitad oriental)\n")
    f.write("const PIX_WORKER = " + json.dumps(owner) + ";\n")
    f.write(f"const PIX_SPLIT_COL = {MID};\n")
with open(OUT_CSV, "w", encoding="utf-8") as f:
    f.write("id,nombre,continente,worker,celdas\n")
    for t in range(NT):
        f.write(f"{t},{terr_names[t]},{CONTINENTS[terr_cont[t]]},{owner[t]},{cells_of[t]}\n")
with open(OUT_PART, "w") as f:
    f.write(",".join(str(o) for o in owner) + "\n")
print("OK ->", OUT_JS, OUT_CSV, OUT_PART)

if PREVIEW:
    from PIL import ImageDraw
    PC = ["#2eb4dc", "#62cf6e", "#a66fc9", "#e3c21a", "#dba3b4", "#b39468"]   # = PROV_COLORS de Tarija, uno por continente
    def hexrgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    def shade(c, f): return tuple(max(0, min(255, round(v * f))) for v in c)
    S = 6
    img = Image.new("RGB", (GW * S, GH * S), hexrgb("#0b1730")); d = ImageDraw.Draw(img)
    for y in range(GH):
        for x in range(GW):
            if (x + y) & 1 == 0:
                d.rectangle([x * S, y * S, x * S + S - 1, y * S + S - 1], fill=hexrgb("#0e1d3b"))
    for y in range(GH):
        for x in range(GW):
            if tid[y, x] >= 0:
                d.rectangle([(x + 1) * S, (y + 1) * S, (x + 1) * S + S - 1, (y + 1) * S + S - 1], fill=hexrgb("#050a16"))
    seen = {}; tone = {}
    for t in range(NT):
        p = terr_cont[t]; seen[p] = seen.get(p, -1) + 1; tone[t] = [1.0, 0.86, 1.12][seen[p] % 3]
    for y in range(GH):
        for x in range(GW):
            t = tid[y, x]
            if t < 0:
                continue
            kind = 0
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                nt = tid[ny, nx] if 0 <= ny < GH and 0 <= nx < GW else -1
                if nt < 0: kind = 3; break
                if nt != t:
                    if terr_cont[nt] != terr_cont[t]:
                        if terr_cont[t] > terr_cont[nt]: kind = max(kind, 2)
                    elif t > nt: kind = max(kind, 1)
            base = hexrgb(PC[terr_cont[t]])
            if kind == 3: col = hexrgb("#1a1033")
            elif kind == 2: col = hexrgb("#2b1d47")
            elif kind == 1: col = shade(base, 0.48)
            else:
                col = shade(base, tone[t]); h = (x * 73856093 ^ y * 19349663) & 0xFFFFFFFF
                if h % 11 == 0: col = shade(base, 0.80)
                elif h % 17 == 0: col = shade(base, 1.18)
            d.rectangle([x * S, y * S, x * S + S - 1, y * S + S - 1], fill=col)
    # línea de partición Worker 1 | Worker 2 y semillas
    xm = int(MID * S)
    for yy in range(0, GH * S, 8):
        d.line([(xm, yy), (xm, yy + 3)], fill=(255, 255, 255))
    for t, (sx, sy) in enumerate(seeds):
        c = (251, 146, 60) if owner[t] == 1 else (244, 114, 182)   # W1 naranja, W2 rosa (paleta del proyecto)
        d.rectangle([sx * S, sy * S, sx * S + S - 1, sy * S + S - 1], fill=c, outline=(255, 255, 255))
    if SHOW_NAMES:
        from PIL import ImageFont
        f = ImageFont.load_default(size=9)
        for t, (sx, sy) in enumerate(seeds):
            if not terr_names[t].startswith('Sin nombre'):
                d.text((sx * S + 7, sy * S - 3), terr_names[t], fill=(255, 255, 255), font=f)
            else:
                d.text((sx * S + 7, sy * S - 3), terr_names[t][-2:], fill=(255, 120, 120), font=f)
    img.save(PREVIEW); print("preview ->", PREVIEW)
