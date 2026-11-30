// ============================================================
//  Simulador Epidemias — MAPA DEL MUNDO en PIXEL ART (2D)
//  Mapa dibujado celda por celda desde js/mundo_pixelmap.js
//  (generado por scripts/gen_pixel_map_mundo.py: 111 países).
//  Conexión con motor C++ via /api/game/mundo
// ============================================================

// ---- Nodos del mapa ----------------------------------------
// Construidos desde PIX_NAMES / PIX_SEEDS / PIX_MUNI_PROV que
// vienen de mundo_pixelmap.js.  "municipio" = país, "provincia" = continente.
const MUNI_META = PIX_NAMES.map((name, id) => ({
  id,
  name,
  shortName: name.length > 10 ? name.slice(0, 9) + '.' : name,
  pop: 1,   // sin datos de población en el pixelmap; se usa solo para getDotCount
  prov: PIX_PROVINCES[PIX_MUNI_PROV[id]]
}));
const MUNIS = MUNI_META.map(m => ({
  ...m,
  cx: PIX_SEEDS[m.id][0],
  cy: PIX_SEEDS[m.id][1]
}));

// Cantidad de puntos (personas simbólicas) por país
function getDotCount() { return 6; }   // uniforme: el mundo es muy grande

// Colores base por continente (mismo orden que PIX_PROVINCES)
// Norteamérica · Sudamérica · Europa · África · Asia · Oceanía
const PROV_COLORS = [
  '#2eb4dc',  // Norteamérica — celeste
  '#62cf6e',  // Sudamérica   — verde
  '#a66fc9',  // Europa       — púrpura
  '#e3c21a',  // África       — amarillo
  '#dba3b4',  // Asia         — rosado
  '#b39468',  // Oceanía      — café/tierra
];

// PRNG determinista (Mulberry32)
function mulberry32(seed) {
  return function () {
    seed |= 0; seed = seed + 0x6D2B79F5 | 0;
    let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

let rawFrames    = null;
let frames       = null;
let currentFrame = null;
let selectedEpi  = null;
let isPlaying    = false;
let playInterval = null;
let playSpeedIndex = 1;
const PLAY_SPEEDS = [
  { label: '0.5x', delay: 240 },
  { label: '1x',   delay: 120 },
  { label: '2x',   delay: 60 },
  { label: '4x',   delay: 30 }
];
let ageShares    = [35, 32, 21, 12];
let clusterInfo  = null;
let muniOwner    = null;
let ownerLayer   = null, ownerKey = '';

const DEFAULT_MORTALITY = {
  "0_19": 0.0005, "20_39": 0.003, "40_59": 0.02, "60_mas": 0.08
};

const C_S = '#22c55e';
const C_I = '#ef4444';
const C_R = '#3b82f6';
const C_D = '#09090b';

function dotColor(idx, n, s, i, r, d) {
  const tot = s + i + r + d || 1;
  const nI = Math.round(i / tot * n);
  const nD = Math.round(d / tot * n);
  const nR = Math.round(r / tot * n);
  if (idx < nI)           return C_I;
  if (idx < nI + nD)      return C_D;
  if (idx < nI + nD + nR) return C_R;
  return C_S;
}

function getEpidemicMortality() {
  const mTable = selectedEpi?.mortalidad_por_edad || DEFAULT_MORTALITY;
  const rates = [
    mTable["0_19"]   ?? 0.0005,
    mTable["20_39"]  ?? 0.003,
    mTable["40_59"]  ?? 0.02,
    mTable["60_mas"] ?? 0.08
  ];
  let wSum = 0;
  for (let k = 0; k < 4; k++) wSum += (ageShares[k] / 100.0) * rates[k];
  return wSum;
}

function processFramesWithDemographics(sourceFrames) {
  if (!sourceFrames) return null;
  const mortProb = getEpidemicMortality();
  return sourceFrames.map(fr => {
    const newNodes = fr.nodes.map(nd => {
      const s = nd[0] + nd[3];
      const i = nd[1];
      const rawR = nd[2];
      const newInf = nd[4];
      const dead = Math.round(rawR * mortProb);
      const recovered = Math.max(0, rawR - dead);
      return [s, i, recovered, newInf, dead];
    });
    return { day: fr.day, nodes: newNodes, links: fr.links || [],
             workers: fr.workers, master: fr.master, cum: fr.cum };
  });
}

// ---- Grilla pixelada ----------------------------------------
// PIX_IDW = 2: cada celda ocupa 2 caracteres en base-36. '..' = mar.
const _IDW = (typeof PIX_IDW !== 'undefined') ? PIX_IDW : 1;
const GRID = PIX_ROWS.map(r => {
  const row = [];
  for (let i = 0; i < r.length; i += _IDW) {
    const chunk = r.slice(i, i + _IDW);
    row.push(chunk === '.'.repeat(_IDW) ? -1 : parseInt(chunk, 36));
  }
  return row;
});
const BAYER4 = [0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5];

function gridAt(x, y) {
  return (x < 0 || y < 0 || x >= PIX_W || y >= PIX_H) ? -1 : GRID[y][x];
}
function provOf(id) { return id < 0 ? -1 : PIX_MUNI_PROV[id]; }

function hexToRgb(h) {
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function shade(hex, f) {
  const [r, g, b] = hexToRgb(hex);
  const c = v => Math.max(0, Math.min(255, Math.round(v)));
  return `rgb(${c(r*f)},${c(g*f)},${c(b*f)})`;
}

// Color de cada país: color de su continente con un tono distinto
const MUNI_COLOR = {};
(function () {
  const seen = {};
  MUNIS.forEach(m => {
    const p = PIX_MUNI_PROV[m.id];
    const k = seen[p] = (seen[p] === undefined ? 0 : seen[p] + 1);
    MUNI_COLOR[m.id] = shade(PROV_COLORS[p], [1.0, 0.86, 1.12][k % 3]);
  });
})();

// Tipo de borde: 0=interior, 1=límite entre países, 2=límite entre continentes, 3=costa
const EDGE = GRID.map((row, y) => row.map((id, x) => {
  if (id < 0) return 0;
  let kind = 0;
  for (const [dx, dy] of [[1,0],[-1,0],[0,1],[0,-1]]) {
    const nid = gridAt(x+dx, y+dy);
    if (nid < 0) return 3;
    if (nid !== id) {
      if (provOf(nid) !== provOf(id)) { if (provOf(id) > provOf(nid)) kind = Math.max(kind, 2); }
      else if (id > nid) kind = Math.max(kind, 1);
    }
  }
  return kind;
}));

// Celdas de cada país
const MUNI_CELLS = {};
MUNIS.forEach(m => MUNI_CELLS[m.id] = []);
for (let y = 0; y < PIX_H; y++)
  for (let x = 0; x < PIX_W; x++)
    if (GRID[y][x] >= 0) MUNI_CELLS[GRID[y][x]].push([x, y]);

// ---- Fuente bitmap 3x5 pixel-art ----------------------------
const FONT = {
  A:'010101111101101', B:'110101110101110', C:'011100100100011', D:'110101101101110',
  E:'111100110100111', F:'111100110100100', G:'011100101101011', H:'101101111101101',
  I:'111010010010111', J:'001001001101010', K:'101101110101101', L:'100100100100111',
  M:'101111111101101', N:'110101101101101', O:'010101101101010', P:'110101110100100',
  Q:'010101101110011', R:'110101110101101', S:'011100010001110', T:'111010010010010',
  U:'101101101101111', V:'101101101101010', W:'101101111111101', X:'101101010101101',
  Y:'101101010010010', Z:'111001010100111',
  '0':'111101101101111', '1':'010110010010111', '2':'110001010100111', '3':'110001010001110',
  '4':'101101111001001', '5':'111100110001110', '6':'011100111101111', '7':'111001010010010',
  '8':'111101111101111', '9':'111101111001110',
  '%':'101001010100101', '.':'000000000000010', '/':'001001010100100', ' ':'000000000000000'
};

function layoutText(text) {
  const out = [];
  for (const ch of text.toUpperCase().normalize('NFD')) {
    if (/[̀-ͯ]/.test(ch)) { if (out.length) out[out.length-1].acc = true; continue; }
    out.push({ g: FONT[ch] || FONT[' '], acc: false });
  }
  return out;
}

function paintGlyphs(ctx, glyphs, ox, oy, S, color) {
  ctx.fillStyle = color;
  glyphs.forEach((gl, i) => {
    const bx = ox + i * 4 * S;
    for (let k = 0; k < 15; k++)
      if (gl.g[k] === '1') ctx.fillRect(bx + (k%3)*S, oy + Math.floor(k/3)*S, S, S);
    if (gl.acc) ctx.fillRect(bx + 2*S, oy - S, S, S);
  });
}

const labelCache = new Map();
function getLabel(text, color, S) {
  const key = text+'|'+color+'|'+S;
  let c = labelCache.get(key);
  if (c) return c;
  const glyphs = layoutText(text);
  const w = (glyphs.length * 4 - 1) * S + 2 * S;
  const h = 5 * S + 3 * S;
  c = document.createElement('canvas');
  c.width = w; c.height = h;
  const cx = c.getContext('2d');
  for (let dy = -1; dy <= 1; dy++)
    for (let dx = -1; dx <= 1; dx++)
      if (dx || dy) paintGlyphs(cx, glyphs, S+dx*S, 2*S+dy*S, S, '#050a16');
  paintGlyphs(cx, glyphs, S, 2*S, S, color);
  labelCache.set(key, c);
  return c;
}

// ---- Puntos (personas simbólicas) ---------------------------
let DOTS = {};

function initDots() {
  const rng = mulberry32(99999);
  MUNIS.forEach(m => {
    const want = getDotCount();
    const cand = (MUNI_CELLS[m.id] || [])
      .filter(([x, y]) => EDGE[y][x] === 0 && !(x === m.cx && y === m.cy))
      .map(([x, y]) => ({ x, y, k: Math.hypot(x-m.cx, y-m.cy) * (0.6 + rng()*0.8) }))
      .sort((a, b) => a.k - b.k)
      .slice(0, want);
    DOTS[m.id] = cand.map(c => [c.x, c.y]);
  });
}

// ---- Render -------------------------------------------------
let CELL = 4;
let baseLayer = null;

function buildBaseLayer() {
  const W = PIX_W * CELL, H = PIX_H * CELL;
  const c = document.createElement('canvas');
  c.width = W; c.height = H;
  const g = c.getContext('2d');

  g.fillStyle = '#0b1730';
  g.fillRect(0, 0, W, H);
  g.fillStyle = '#0e1d3b';
  for (let y = 0; y < PIX_H; y++)
    for (let x = (y & 1); x < PIX_W; x += 2)
      g.fillRect(x*CELL, y*CELL, CELL, CELL);

  g.fillStyle = '#050a16';
  for (let y = 0; y < PIX_H; y++)
    for (let x = 0; x < PIX_W; x++)
      if (GRID[y][x] >= 0) g.fillRect((x+1)*CELL, (y+1)*CELL, CELL, CELL);

  for (let y = 0; y < PIX_H; y++) {
    for (let x = 0; x < PIX_W; x++) {
      const id = GRID[y][x];
      if (id < 0) continue;
      const e = EDGE[y][x];
      let col;
      if      (e === 3) col = '#1a1033';
      else if (e === 2) col = '#2b1d47';
      else if (e === 1) col = shade(PROV_COLORS[PIX_MUNI_PROV[id]], 0.48);
      else {
        col = MUNI_COLOR[id];
        const h = (x * 73856093 ^ y * 19349663) >>> 0;
        if      (h % 11 === 0) col = shade(PROV_COLORS[PIX_MUNI_PROV[id]], 0.80);
        else if (h % 17 === 0) col = shade(PROV_COLORS[PIX_MUNI_PROV[id]], 1.18);
      }
      g.fillStyle = col;
      g.fillRect(x*CELL, y*CELL, CELL, CELL);
    }
  }
  baseLayer = c;
}

// ---- Saltos de contagio (líneas pixeladas) ------------------
const LINK_DAYS = 4;

function bresenham(x0, y0, x1, y1) {
  const pts = [];
  let dx = Math.abs(x1-x0), dy = -Math.abs(y1-y0);
  const sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1;
  let err = dx + dy, x = x0, y = y0;
  for (;;) {
    pts.push([x, y]);
    if (x === x1 && y === y1) break;
    const e2 = 2 * err;
    if (e2 >= dy) { err += dy; x += sx; }
    if (e2 <= dx) { err += dx; y += sy; }
  }
  return pts;
}

function drawSpreadLinks(ctx, frame) {
  if (!frame || !frames) return;
  const sz  = Math.max(2, Math.round(CELL * 0.6));
  const off = Math.floor((CELL - sz) / 2);
  for (let k = LINK_DAYS - 1; k >= 0; k--) {
    const fr = frames[frame.day - k];
    if (!fr || !fr.links) continue;
    const alpha = 1 - k * 0.22;
    fr.links.forEach(([a, b,, cross]) => {
      const A = MUNIS[a], B = MUNIS[b];
      if (!A || !B) return;
      const pts = bresenham(A.cx, A.cy, B.cx, B.cy);
      ctx.globalAlpha = alpha;
      pts.forEach(([x, y], idx) => {
        if (idx % 2) return;
        ctx.fillStyle = '#050a16';
        ctx.fillRect(x*CELL+off-1, y*CELL+off-1, sz+2, sz+2);
        ctx.fillStyle = cross ? '#22d3ee' : '#fbbf24';
        ctx.fillRect(x*CELL+off, y*CELL+off, sz, sz);
      });
      const pi = Math.min(pts.length-1, Math.round((k+1)/LINK_DAYS * (pts.length-1)));
      const [px, py] = pts[pi];
      ctx.fillStyle = '#050a16';
      ctx.fillRect(px*CELL-2, py*CELL-2, CELL+4, CELL+4);
      ctx.fillStyle = cross ? '#22d3ee' : '#ef4444';
      ctx.fillRect(px*CELL, py*CELL, CELL, CELL);
      if (cross) {
        ctx.fillStyle = '#ef4444';
        ctx.fillRect(px*CELL+2, py*CELL+2, Math.max(1,CELL-4), Math.max(1,CELL-4));
      }
      if (k < 2) {
        ctx.strokeStyle = '#ef4444'; ctx.lineWidth = 2;
        const r = (k+2)*CELL;
        ctx.strokeRect(B.cx*CELL+CELL/2-r, B.cy*CELL+CELL/2-r, 2*r, 2*r);
      }
      ctx.globalAlpha = 1;
    });
  }
  ctx.globalAlpha = 1;
}

function setCanvasSize(w, h) {
  const canvas = document.getElementById('map');
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  canvas.style.width  = w + 'px';
  canvas.style.height = h + 'px';
}

function render(frame) {
  const canvas = document.getElementById('map');
  const ctx    = canvas.getContext('2d');
  ctx.imageSmoothingEnabled = false;
  if (!baseLayer) return;
  setCanvasSize(PIX_W * CELL, PIX_H * CELL);

  ctx.drawImage(baseLayer, 0, 0);

  // Overlay de worker (modo MPI)
  if (clusterInfo && clusterInfo.mode === 'mpi' && muniOwner) {
    const key = CELL + '|' + JSON.stringify(muniOwner);
    if (!ownerLayer || ownerKey !== key) { ownerLayer = buildOwnerLayer(); ownerKey = key; }
    ctx.drawImage(ownerLayer, 0, 0);
  }

  // Relleno rojo tramado según % infectados (dithering Bayer)
  if (frame) {
    ctx.fillStyle = 'rgba(110,18,18,0.55)';
    MUNIS.forEach(m => {
      const nd  = frame.nodes[m.id];
      if (!nd) return;
      const tot = nd[0] + nd[1] + nd[2] + (nd[4] || 0);
      const pct = tot > 0 ? nd[1] / tot : 0;
      if (pct <= 0.002) return;
      const t = Math.min(1, pct * 3);
      MUNI_CELLS[m.id].forEach(([x, y]) => {
        if (EDGE[y][x] !== 0) return;
        if ((BAYER4[(y & 3)*4 + (x & 3)] + 0.5) / 16 < t) ctx.fillRect(x*CELL, y*CELL, CELL, CELL);
      });
    });
  }

  // Puntos (personas simbólicas)
  const pad = Math.max(1, Math.floor(CELL / 6));
  MUNIS.forEach(m => {
    const offsets = DOTS[m.id] || [];
    const n = offsets.length;
    let s = 1, i = 0, r = 0, d = 0;
    if (frame) { const nd = frame.nodes[m.id]; if (nd) { s=nd[0]; i=nd[1]; r=nd[2]; d=nd[4]||0; } }
    offsets.forEach(([x, y], idx) => {
      const col = frame ? dotColor(idx, n, s, i, r, d) : C_S;
      const px  = x*CELL + pad, py = y*CELL + pad, sz = CELL - 2*pad;
      ctx.fillStyle = '#050a16';
      ctx.fillRect(px-1, py-1, sz+2, sz+2);
      if (col === C_D) {
        ctx.fillStyle = '#e2e8f0'; ctx.fillRect(px, py, sz, sz);
        ctx.fillStyle = C_D;      ctx.fillRect(px+1, py+1, Math.max(1,sz-2), Math.max(1,sz-2));
      } else {
        ctx.fillStyle = col; ctx.fillRect(px, py, sz, sz);
      }
    });
  });

  drawSpreadLinks(ctx, frame);

  // Contorno blanco del país cuya ventana está abierta
  if (popId >= 0 && MUNI_CELLS[popId]) {
    ctx.fillStyle = '#ffffff';
    const t = Math.max(1, Math.floor(CELL / 4));
    MUNI_CELLS[popId].forEach(([x, y]) => {
      if (gridAt(x, y-1) !== popId) ctx.fillRect(x*CELL, y*CELL, CELL, t);
      if (gridAt(x, y+1) !== popId) ctx.fillRect(x*CELL, (y+1)*CELL - t, CELL, t);
      if (gridAt(x-1, y) !== popId) ctx.fillRect(x*CELL, y*CELL, t, CELL);
      if (gridAt(x+1, y) !== popId) ctx.fillRect((x+1)*CELL - t, y*CELL, t, CELL);
    });
  }

  // Marcadores de ciudad y etiquetas
  const S = Math.max(1, Math.floor(CELL / 3));
  MUNIS.forEach(m => {
    const px = m.cx*CELL, py = m.cy*CELL;
    ctx.fillStyle = '#050a16'; ctx.fillRect(px-2, py-2, CELL+4, CELL+4);
    ctx.fillStyle = '#ffffff'; ctx.fillRect(px, py, CELL, CELL);
    ctx.fillStyle = '#facc15'; ctx.fillRect(px+2, py+2, CELL-4, CELL-4);
  });
  MUNIS.forEach(m => {
    const lab = getLabel(m.shortName, '#ffffff', S);
    let lx = Math.round(m.cx*CELL + CELL/2 - lab.width/2);
    lx = Math.max(2, Math.min(PIX_W*CELL - lab.width - 2, lx));
    ctx.drawImage(lab, lx, m.cy*CELL - lab.height - 2);

    if (frame) {
      const nd  = frame.nodes[m.id];
      if (!nd) return;
      const tot = nd[0] + nd[1] + nd[2] + (nd[4] || 0);
      const pct = tot > 0 ? (nd[1] / tot * 100) : 0;
      if (pct > 0.1) {
        const pl = getLabel(pct.toFixed(1)+'%', '#fca5a5', S);
        let px2 = Math.round(m.cx*CELL + CELL/2 - pl.width/2);
        px2 = Math.max(2, Math.min(PIX_W*CELL - pl.width - 2, px2));
        ctx.drawImage(pl, px2, m.cy*CELL + CELL + 2);
      }
    }
  });
}

function setDay(d) {
  if (!frames || !frames[d]) return;
  const frame = frames[d];
  currentFrame = frame;
  document.getElementById('dayLbl').textContent = `Día ${frame.day}`;
  document.getElementById('daySlider').value = d;
  let S=0, I=0, R=0, D=0;
  frame.nodes.forEach(nd => { if (!nd) return; S+=nd[0]; I+=nd[1]; R+=nd[2]; D+=nd[4]||0; });
  document.getElementById('ss').textContent = fmtN(S);
  document.getElementById('si').textContent = fmtN(I);
  document.getElementById('sr').textContent = fmtN(R);
  document.getElementById('sd').textContent = fmtN(D);
  updateClusterPanel(frame);
  render(frame);
  updateCountryPopup(frame);
}

function fmtN(n) {
  return n >= 1e9 ? (n/1e9).toFixed(2)+'B'
       : n >= 1e6 ? (n/1e6).toFixed(2)+'M'
       : n >= 1e3 ? (n/1e3).toFixed(1)+'k'
       : n.toString();
}

// ---- Cargar epidemias ---------------------------------------
async function loadEpidemics() {
  try {
    const r = await fetch('/api/epidemics');
    const d = await r.json();
    const list = d.epidemias || [];
    const grid = document.getElementById('epiGrid');
    grid.innerHTML = '';
    list.forEach(epi => {
      const btn = document.createElement('button');
      btn.className = 'epi-btn';
      const climaPill = epi.clima_afinidad && epi.clima_afinidad !== 'global' 
        ? `<span style="font-size:9px;background:#1e3a5f;color:#38bdf8;padding:1px 4px;border-radius:3px;margin-top:2px">🌍 ${epi.clima_afinidad}</span>` 
        : '';
      btn.innerHTML = `<span class="ico">${epi.icono}</span><span class="lbl">${epi.nombre}</span><span class="r0">R₀ ≈ ${epi.r0}</span>${climaPill}`;
      btn.title = (epi.descripcion || '') + (epi.clima_desc ? ' · ' + epi.clima_desc : '');
      btn.onclick = () => {
        document.querySelectorAll('.epi-btn').forEach(b => b.classList.remove('sel'));
        btn.classList.add('sel');
        selectedEpi = epi;
        applyHistorical();
        const bInput = document.getElementById('s-beta');
        if (bInput && epi.beta) {
          bInput.value = epi.beta;
          document.getElementById('v-beta').textContent = parseFloat(epi.beta).toFixed(3);
        }
        if (rawFrames) {
          frames = processFramesWithDemographics(rawFrames);
          setDay(parseInt(document.getElementById('daySlider').value));
        }
      };
      grid.appendChild(btn);
    });
    if (grid.children.length) grid.children[0].click();
  } catch(e) {
    document.getElementById('status').textContent = '❌ Error cargando epidemias.';
  }
}

// ---- Alcance histórico: nota y foco histórico -------------------
function applyHistorical() {
  const h = selectedEpi && selectedEpi.historico;
  const note = document.getElementById('histNote');
  const bypass = document.getElementById('chkBypassHistorical')?.checked || false;
  if (note) {
    note.textContent = !h ? '' :
      `${h.periodo}. ` + (h.alcance ? `Por defecto solo puede infectar los ${h.alcance.length} países donde llegó históricamente. ` : 'Llegó a todo el mundo: no hay restricción. ') + (h.nota || '');
  }
  if (h && h.foco && !bypass) {            // el foco pasa al lugar histórico de origen (se puede cambiar a mano)
    const m = MUNIS.find(x => x.name === h.foco);
    const sel = document.getElementById('seedNode');
    if (m && sel) sel.value = String(m.id);
  }
}
document.addEventListener('change', e => { if (e.target && e.target.id === 'chkBypassHistorical') applyHistorical(); });

// ---- Cargar países en selector de foco ----------------------
async function loadMunis() {
  const sel = document.getElementById('seedNode');
  sel.innerHTML = '';
  MUNIS.forEach(m => {
    const o = document.createElement('option');
    o.value = m.id;
    o.textContent = `${m.name} (${m.prov})`;
    sel.appendChild(o);
  });
  // Por defecto: China (id=41) — el más grande
  sel.value = "41";
}

// ---- Simulación ---------------------------------------------
async function runSim() {
  if (!selectedEpi) {
    document.getElementById('status').textContent = '⚠️ Elige una epidemia primero.';
    return;
  }
  const btn      = document.getElementById('btnRun');
  btn.disabled   = true;
  const execMode = document.getElementById('execMode').value;
  document.getElementById('status').textContent = execMode === 'mpi'
    ? '⏳ Ejecutando en el clúster MPI (Master + 2 Workers)...'
    : '⏳ Ejecutando motor C++ (simulando brote mundial)...';

  stopPlay();

  // Semilla PRNG: si está marcada nueva semilla automática, genera una distinta
  const autoSeed = document.getElementById('chkAutoSeed')?.checked ?? true;
  let seedVal = parseInt(document.getElementById('s-seed')?.value || '42');
  if (autoSeed) {
    seedVal = Math.floor(Math.random() * 2147483640) + 1;
    const seedInput = document.getElementById('s-seed');
    if (seedInput) seedInput.value = seedVal;
    const seedDisp = document.getElementById('v-seed');
    if (seedDisp) seedDisp.textContent = seedVal;
  }

  const betaVal = parseFloat(document.getElementById('s-beta')?.value || selectedEpi.beta || 0.035);
  const bypassRestrictions = document.getElementById('chkBypassRestrictions')?.checked || false;

  const payload = {
    seed_node:            parseInt(document.getElementById('seedNode').value),
    days:                 parseInt(document.getElementById('s-days').value),
    infected:             parseInt(document.getElementById('s-inf').value),
    contacts:             parseInt(document.getElementById('s-con').value),
    beta:                 betaVal,
    infectious_min:       selectedEpi.infeccioso_min,
    infectious_max:       selectedEpi.infeccioso_max,
    vaccination:          0.0,
    mask:                 parseFloat(document.getElementById('s-msk').value),
    mobility:             parseFloat(document.getElementById('s-mob').value),
    seed:                 seedVal,
    mode:                 execMode,
    threads:              execMode === 'mpi' ? 2 : 4,
    bypass_restrictions:  bypassRestrictions,
    bypass_historical:    document.getElementById('chkBypassHistorical')?.checked || false,
    epidemic_id:          selectedEpi.id,
    clima_afinidad:       selectedEpi.clima_afinidad || 'global'
  };

  try {
    const res  = await fetch('/api/game/mundo', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(payload)
    });
    const data = await res.json();

    if (!data.success) {
      document.getElementById('status').textContent =
        '❌ Error en motor: ' + (data.error || 'falló simulación');
      if (data.details) console.error(data.details);
      btn.disabled = false;
      return;
    }

    rawFrames = data.frames;
    setupCluster(data.cluster, rawFrames);
    frames = processFramesWithDemographics(rawFrames);

    const nDays  = frames.length - 1;
    const pk     = data.summary;
    const slider = document.getElementById('daySlider');
    slider.max     = nDays;
    slider.value   = 0;
    slider.disabled = false;

    document.getElementById('btnPlay').disabled = false;
    document.getElementById('peakInfo').textContent =
      `Pico: ${fmtN(pk.peak_infected)} infectados (Día ${pk.peak_day}) · ${data.elapsed_ms.toFixed(0)} ms` + clusterTimeText() + (data.warning ? ' · ⚠️ ' + data.warning : '');
    document.getElementById('status').textContent =
      `✅ Simulación completada: ${nDays} días (${selectedEpi.nombre} · Semilla #${seedVal}).`;

    setDay(0);
    startPlay();

  } catch(err) {
    document.getElementById('status').textContent = '❌ Error de conexión: ' + err.message;
  }
  btn.disabled = false;
}

// ---- Reproducción -------------------------------------------
function getPlayDelay() {
  return PLAY_SPEEDS[playSpeedIndex]?.delay || 120;
}

function cyclePlaySpeed() {
  playSpeedIndex = (playSpeedIndex + 1) % PLAY_SPEEDS.length;
  const btn = document.getElementById('btnSpeed');
  if (btn) btn.textContent = PLAY_SPEEDS[playSpeedIndex].label;
  if (isPlaying) {
    if (playInterval) clearInterval(playInterval);
    playInterval = setInterval(() => {
      let curr = parseInt(document.getElementById('daySlider').value);
      if (curr >= frames.length - 1) { stopPlay(); return; }
      setDay(curr + 1);
    }, getPlayDelay());
  }
}

function startPlay() {
  if (!frames || frames.length === 0) return;
  isPlaying = true;
  document.getElementById('btnPlay').textContent = '⏸ Pausar';
  if (playInterval) clearInterval(playInterval);
  playInterval = setInterval(() => {
    let curr = parseInt(document.getElementById('daySlider').value);
    if (curr >= frames.length - 1) { stopPlay(); return; }
    setDay(curr + 1);
  }, getPlayDelay());
}

function stopPlay() {
  isPlaying = false;
  if (playInterval) clearInterval(playInterval);
  playInterval = null;
  const btn = document.getElementById('btnPlay');
  if (btn) btn.textContent = '▶ Reproducir';
}

function togglePlay() {
  if (isPlaying) {
    stopPlay();
  } else {
    let curr = parseInt(document.getElementById('daySlider').value);
    if (curr >= (frames?.length || 0) - 1) setDay(0);
    startPlay();
  }
}

// ---- Tooltip ------------------------------------------------
let isCanvasDragging = false;

function setupTooltip() {
  const canvas = document.getElementById('map');
  const tt     = document.getElementById('tt');

  canvas.addEventListener('mousemove', e => {
    if (isCanvasDragging || !currentFrame) { tt.style.display = 'none'; return; }
    const rect = canvas.getBoundingClientRect();
    const cx   = Math.floor((e.clientX - rect.left) / rect.width  * PIX_W);
    const cy   = Math.floor((e.clientY - rect.top)  / rect.height * PIX_H);
    const id   = gridAt(cx, cy);
    const best = id >= 0 ? MUNIS[id] : null;

    if (best) {
      const nd  = currentFrame.nodes[best.id];
      if (!nd) { tt.style.display = 'none'; return; }
      const tot = nd[0] + nd[1] + nd[2] + (nd[4] || 0);
      const pct = tot > 0 ? (nd[1] / tot * 100).toFixed(1) : '0.0';
      document.getElementById('tt-name').textContent = `${best.name} (${best.prov})`;
      document.getElementById('tt-s').textContent = nd[0].toLocaleString();
      document.getElementById('tt-i').textContent = nd[1].toLocaleString();
      document.getElementById('tt-r').textContent = nd[2].toLocaleString();
      document.getElementById('tt-d').textContent = (nd[4]||0).toLocaleString();
      document.getElementById('tt-n').textContent = nd[3].toLocaleString();
      document.getElementById('tt-pct').textContent = pct + ' %';
      const wrow = document.getElementById('tt-wrow');
      if (clusterInfo && clusterInfo.mode === 'mpi' && muniOwner) {
        document.getElementById('tt-w').textContent = 'Worker ' + muniOwner[best.id];
        wrow.style.display = 'flex';
      } else wrow.style.display = 'none';
      tt.style.display = 'block';
      tt.style.left    = (e.clientX + 15) + 'px';
      tt.style.top     = (e.clientY - 15) + 'px';
    } else {
      tt.style.display = 'none';
    }
  });
  canvas.addEventListener('mouseleave', () => { tt.style.display = 'none'; });
}

// ---- Ventana emergente por país -----------------------------
// Clic en un país -> ventana pequeña junto al clic con el país ampliado: cada celda del país es un
// bloque de población que pasa de verde a rojo (infectado), azul (recuperado) o negro (fallecido) a
// medida que avanzan los días. Incluye cifras, curva de infectados y de dónde le llegó el contagio.
let popId = -1;
let popLayout = null;
let popCache = null;
const CP_MAX = 300;                       // px máximos del lado mayor del país ampliado

const $ = id => document.getElementById(id);

// Si el país tiene subdivisiones (js/subdiv.js) la ventana muestra departamentos/estados/provincias
function buildSubLayout(id, sd) {
  const B = '0123456789abcdefghijklmnopqrstuvwxyz';
  const sub = new Int16Array(sd.w * sd.h).fill(-1);
  const cells = [];
  sd.rows.forEach((r, y) => {
    for (let x = 0; x < sd.w; x++) {
      if (r[2 * x] === '.') continue;
      sub[y * sd.w + x] = B.indexOf(r[2 * x]) * 36 + B.indexOf(r[2 * x + 1]);
      cells.push([x, y]);
    }
  });
  const scale = Math.max(3, Math.min(6, Math.floor(310 / Math.max(sd.w, sd.h))));
  const rng = mulberry32(id * 7919 + 13);
  const [cx, cy] = sd.city;
  const order = cells
    .map(([x, y]) => ({ x, y, k: Math.hypot(x + 0.5 - cx, y + 0.5 - cy) * (0.7 + rng() * 0.6) }))
    .sort((a, b) => a.k - b.k);
  return { id, sd, sub, w: sd.w, h: sd.h, scale, order, x0: 0, y0: 0, hover: -1, tally: null };
}

function buildPopLayout(id) {
  const m = MUNIS[id];
  if (typeof SUBDIV !== 'undefined' && SUBDIV[m.name]) return buildSubLayout(id, SUBDIV[m.name]);
  const cells = MUNI_CELLS[id];
  let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1;
  cells.forEach(([x, y]) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); });
  const pad = 1;
  const bw = x1 - x0 + 1 + 2 * pad, bh = y1 - y0 + 1 + 2 * pad;
  const scale = Math.max(3, Math.min(36, Math.floor(CP_MAX / Math.max(bw, bh))));
  const rng = mulberry32(id * 7919 + 13);
  // las celdas se "infectan" desde la ciudad principal hacia afuera (con algo de ruido)
  const order = cells
    .map(([x, y]) => ({ x, y, k: Math.hypot(x - m.cx, y - m.cy) * (0.7 + rng() * 0.6) }))
    .sort((a, b) => a.k - b.k);
  return { id, x0: x0 - pad, y0: y0 - pad, w: bw, h: bh, scale, order };
}

// Cuántas celdas de cada estado (garantiza >=1 si existe al menos 1 persona en ese estado)
function popCounts(n, nd) {
  if (!nd) return { nI: 0, nD: 0, nR: 0 };
  const s = nd[0], i = nd[1], r = nd[2], d = nd[4] || 0;
  const tot = s + i + r + d || 1;
  const q = v => v > 0 ? Math.max(1, Math.round(v / tot * n)) : 0;
  let nI = q(i), nD = q(d), nR = q(r);
  let over = nI + nD + nR - n;
  for (const k of ['nR', 'nD', 'nI']) {           // si sobran, se recorta primero lo que más pesa
    if (over <= 0) break;
    const cur = { nI, nD, nR }[k], cut = Math.min(over, Math.max(0, cur - 1));
    if (k === 'nR') nR -= cut; else if (k === 'nD') nD -= cut; else nI -= cut;
    over -= cut;
  }
  return { nI, nD, nR };
}

function drawSubMap(frame) {
  const L = popLayout, S = L.scale, w = L.w, h = L.h, cv = $('cpMap');
  const W = w * S, H = h * S;
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  const g = cv.getContext('2d');
  g.imageSmoothingEnabled = false;
  g.fillStyle = '#0b1730'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#0e1d3b';
  for (let y = 0; y < h; y++) for (let x = (y & 1); x < w; x += 2) g.fillRect(x * S, y * S, S, S);

  const nd = frame ? frame.nodes[popId] : null;
  const { nI, nD, nR } = popCounts(L.order.length, nd);
  const st = new Int8Array(w * h).fill(-1);                       // 0 sano, 1 infectado, 2 recuperado, 3 fallecido
  const tally = L.sd.names.map(() => [0, 0, 0, 0]);
  L.order.forEach((c, idx) => {
    const s = !nd ? 0 : idx < nI ? 1 : idx < nI + nD ? 3 : idx < nI + nD + nR ? 2 : 0;
    st[c.y * w + c.x] = s; tally[L.sub[c.y * w + c.x]][s]++;
  });
  L.tally = tally;
  const COL = [C_S, C_I, C_R, C_D];
  const at = (x, y) => (x < 0 || y < 0 || x >= w || y >= h) ? -1 : L.sub[y * w + x];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const s = st[y * w + x];
    if (s < 0) continue;
    if (s === 3) { g.fillStyle = '#e2e8f0'; g.fillRect(x * S, y * S, S, S); g.fillStyle = C_D; g.fillRect(x * S + 1, y * S + 1, S - 2, S - 2); }
    else { g.fillStyle = COL[s]; g.fillRect(x * S, y * S, S, S); }
  }
  // límites: línea entre subdivisiones (derecha/abajo) y borde exterior del país
  g.fillStyle = '#050a16';
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const a = at(x, y); if (a < 0) continue;
    if (at(x + 1, y) !== a) g.fillRect((x + 1) * S - 1, y * S, 1, S);
    if (at(x, y + 1) !== a) g.fillRect(x * S, (y + 1) * S - 1, S, 1);
    if (at(x - 1, y) < 0) g.fillRect(x * S, y * S, 1, S);
    if (at(x, y - 1) < 0) g.fillRect(x * S, y * S, S, 1);
  }
  // subdivisión bajo el cursor: contorno blanco
  if (L.hover >= 0) {
    g.fillStyle = '#ffffff';
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      if (at(x, y) !== L.hover) continue;
      if (at(x + 1, y) !== L.hover) g.fillRect((x + 1) * S - 1, y * S, 1, S);
      if (at(x - 1, y) !== L.hover) g.fillRect(x * S, y * S, 1, S);
      if (at(x, y + 1) !== L.hover) g.fillRect(x * S, (y + 1) * S - 1, S, 1);
      if (at(x, y - 1) !== L.hover) g.fillRect(x * S, y * S, S, 1);
    }
  }
  // ciudad principal (de donde parte el contagio)
  const [cx, cy] = L.sd.city, q = Math.max(2, Math.floor(S / 2)), X = cx * S, Y = cy * S;
  g.fillStyle = '#050a16'; g.fillRect(X - q - 1, Y - q - 1, 2 * q + 2, 2 * q + 2);
  g.fillStyle = '#ffffff'; g.fillRect(X - q, Y - q, 2 * q, 2 * q);
  g.fillStyle = '#facc15'; g.fillRect(X - q + 1, Y - q + 1, Math.max(1, 2 * q - 2), Math.max(1, 2 * q - 2));
}

function updateSubHover() {
  const L = popLayout, el = $('cpHover');
  if (!L || !L.sd) { el.style.display = 'none'; return; }
  el.style.display = 'block';
  const note = `<small>${L.sd.names.length} ${L.sd.kind} · reparto visual de los totales del país · ` +
               (L.sd.src === 'ne' ? 'límites de Natural Earth' : 'límites aproximados') +
               (L.sd.note ? ' · ' + L.sd.note : '') + `</small>`;
  if (L.hover < 0 || !L.tally) { el.innerHTML = `Pasa el cursor sobre un mapa para ver cada subdivisión (ciudad principal: ${L.sd.cityName}).` + note; return; }
  const t = L.tally[L.hover], n = t[0] + t[1] + t[2] + t[3] || 1, p = v => Math.round(v / n * 100) + '%';
  el.innerHTML = `<b>${L.sd.names[L.hover]}</b> · infect. ${p(t[1])} · recup. ${p(t[2])} · fallec. ${p(t[3])} · sanos ${p(t[0])}` + note;
}

function drawPopMap(frame) {
  if (popLayout.sd) return drawSubMap(frame);
  const L = popLayout, S = L.scale, cv = $('cpMap');
  const W = L.w * S, H = L.h * S;
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  const g = cv.getContext('2d');
  g.imageSmoothingEnabled = false;
  g.fillStyle = '#0b1730'; g.fillRect(0, 0, W, H);
  g.fillStyle = '#0e1d3b';
  for (let y = 0; y < L.h; y++) for (let x = (y & 1); x < L.w; x += 2) g.fillRect(x * S, y * S, S, S);

  // países vecinos, atenuados (contexto)
  g.fillStyle = '#17274a';
  for (let y = 0; y < L.h; y++) for (let x = 0; x < L.w; x++) {
    const id = gridAt(L.x0 + x, L.y0 + y);
    if (id >= 0 && id !== popId) g.fillRect(x * S, y * S, S, S);
  }
  // sombra del país
  g.fillStyle = '#050a16';
  L.order.forEach(c => g.fillRect((c.x - L.x0 + 1) * S, (c.y - L.y0 + 1) * S, S, S));

  const nd = frame ? frame.nodes[popId] : null;
  const { nI, nD, nR } = popCounts(L.order.length, nd);
  const gap = S >= 12 ? 2 : 1;
  L.order.forEach((c, idx) => {
    const px = (c.x - L.x0) * S, py = (c.y - L.y0) * S;
    let col = C_S;
    if (nd) col = idx < nI ? C_I : idx < nI + nD ? C_D : idx < nI + nD + nR ? C_R : C_S;
    g.fillStyle = col === C_D ? '#e2e8f0' : '#050a16';       // marco: oscuro, o claro para fallecidos
    g.fillRect(px, py, S, S);
    g.fillStyle = col;
    g.fillRect(px + gap, py + gap, S - 2 * gap, S - 2 * gap);
  });

  // ciudad principal
  const m = MUNIS[popId];
  const cx = (m.cx - L.x0) * S, cy = (m.cy - L.y0) * S, q = Math.max(2, Math.floor(S / 3));
  g.fillStyle = '#050a16'; g.fillRect(cx + S / 2 - q - 1, cy + S / 2 - q - 1, 2 * q + 2, 2 * q + 2);
  g.fillStyle = '#ffffff'; g.fillRect(cx + S / 2 - q, cy + S / 2 - q, 2 * q, 2 * q);
  g.fillStyle = '#facc15'; g.fillRect(cx + S / 2 - q + 1, cy + S / 2 - q + 1, Math.max(1, 2 * q - 2), Math.max(1, 2 * q - 2));
}

function drawPopChart(frame) {
  const cv = $('cpChart'), g = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  g.clearRect(0, 0, W, H);
  g.fillStyle = '#081020'; g.fillRect(0, 0, W, H);
  if (!frames || !frames.length) {
    const l = getLabel('SIMULA PARA VER LA CURVA', '#64748b', 1);
    g.drawImage(l, 8, H / 2 - l.height / 2);
    return;
  }
  const ser = frames.map(f => (f.nodes[popId] ? f.nodes[popId][1] : 0));
  const mx = Math.max(1, ...ser);
  const n = frames.length, x = i => 4 + (W - 8) * (n > 1 ? i / (n - 1) : 0), y = v => H - 6 - (H - 22) * v / mx;
  g.strokeStyle = '#1e3a5f'; g.lineWidth = 1;
  g.beginPath(); g.moveTo(4, H - 5.5); g.lineTo(W - 4, H - 5.5); g.stroke();
  g.beginPath(); g.moveTo(x(0), H - 6);
  ser.forEach((v, i) => g.lineTo(x(i), y(v)));
  g.lineTo(x(n - 1), H - 6); g.closePath();
  g.fillStyle = 'rgba(239,68,68,0.28)'; g.fill();
  g.beginPath(); ser.forEach((v, i) => i ? g.lineTo(x(i), y(v)) : g.moveTo(x(i), y(v)));
  g.strokeStyle = C_I; g.lineWidth = 2; g.stroke();
  const pk = ser.indexOf(mx);
  if (mx > 1) { g.fillStyle = '#fbbf24'; g.fillRect(x(pk) - 2, y(mx) - 2, 5, 5); }
  if (frame) {                                         // día actual
    const cx = x(Math.min(frame.day, n - 1));
    g.fillStyle = '#e2e8f0'; g.fillRect(Math.round(cx), 4, 1, H - 9);
  }
  const lab = getLabel('PICO ' + fmtN(mx) + ' DIA ' + pk, '#fca5a5', 1);
  g.drawImage(lab, 6, 0);
}

// De dónde le llegó el contagio y cuándo: foco inicial, o el primer salto que lo infectó
function popArrival() {
  if (!frames) return null;
  if (popCache && popCache.frames === frames && popCache.id === popId) return popCache.info;
  let info = { day: null, from: null };
  for (let d = 0; d < frames.length; d++) {
    const nd = frames[d].nodes[popId];
    if (nd && (nd[1] > 0 || nd[2] > 0)) {
      info.day = d;
      const ln = (frames[d].links || []).find(l => l[1] === popId);
      if (ln && MUNIS[ln[0]]) info.from = MUNIS[ln[0]].name;
      break;
    }
  }
  popCache = { frames, id: popId, info };
  return info;
}

function updateCountryPopup(frame) {
  if (popId < 0 || !popLayout) return;
  const m = MUNIS[popId];
  const nd = frame ? frame.nodes[popId] : null;
  drawPopMap(frame);
  drawPopChart(frame);

  const mpi = clusterInfo && clusterInfo.mode === 'mpi' && muniOwner && muniOwner[popId];
  const wc = mpi ? W_COL[muniOwner[popId]] : '#3b82f6';
  $('cpop').style.setProperty('--c', wc);
  $('cpName').textContent = m.name;
  $('cpSub').textContent = m.prov + (popLayout.sd ? ' · ' + popLayout.sd.names.length + ' ' + popLayout.sd.kind : '') + (mpi ? ' · ' + W_NAME[muniOwner[popId]] : '');
  updateSubHover();

  if (!nd) {
    ['cpS', 'cpI', 'cpR', 'cpD'].forEach(id => $(id).textContent = '—');
    $('cpPct').textContent = '—'; $('cpBar').innerHTML = '';
    $('cpInfo').textContent = 'Pulsa Simular: aquí verás cómo se infecta este país día a día.';
    return;
  }
  const s = nd[0], i = nd[1], r = nd[2], d = nd[4] || 0, tot = s + i + r + d || 1;
  $('cpS').textContent = s.toLocaleString(); $('cpI').textContent = i.toLocaleString();
  $('cpR').textContent = r.toLocaleString(); $('cpD').textContent = d.toLocaleString();
  $('cpPct').textContent = (i / tot * 100).toFixed(2) + ' % infectado · ' + nd[3].toLocaleString() + ' nuevos hoy';
  const w = v => (v / tot * 100).toFixed(2) + '%';
  $('cpBar').innerHTML = `<i style="width:${w(i)};background:${C_I}"></i><i style="width:${w(d)};background:#e2e8f0"></i>` +
                         `<i style="width:${w(r)};background:${C_R}"></i><i style="width:${w(s)};background:${C_S}"></i>`;
  const a = popArrival();
  let txt;
  if (!a || a.day === null) txt = 'La epidemia aún no llega a este país en toda la simulación.';
  else if (a.day === 0) txt = 'Foco inicial del brote (día 0).';
  else txt = `Primer contagio el día ${a.day}` + (a.from ? ` · llegó por un salto desde ${a.from}.` : '.');
  if (a && a.day !== null && frame.day < a.day) txt = `Aún sano: el primer contagio llega el día ${a.day}` + (a.from ? ` desde ${a.from}.` : '.');
  $('cpInfo').textContent = txt;
}

function openCountryPopup(id, clientX, clientY) {
  popId = id;
  popLayout = buildPopLayout(id);
  popCache = null;
  const el = $('cpop');
  el.style.display = 'block';
  updateCountryPopup(currentFrame);
  // junto al clic: a la derecha, o a la izquierda si no cabe
  const w = el.offsetWidth, h = el.offsetHeight;
  let left = clientX + 28;
  if (left + w > window.innerWidth - 8) left = clientX - w - 28;
  left = Math.max(8, left);
  const top = Math.max(8, Math.min(window.innerHeight - h - 8, clientY - 60));
  el.style.left = left + 'px'; el.style.top = top + 'px';
  render(currentFrame);
}

function closeCountryPopup() {
  popId = -1; popLayout = null;
  $('cpop').style.display = 'none';
  render(currentFrame);
}

function setupCountryPopup() {
  const canvas = $('map'), el = $('cpop');
  let down = null;
  canvas.addEventListener('mousedown', e => { if (e.button === 0) down = [e.clientX, e.clientY]; });
  canvas.addEventListener('mouseup', e => {
    if (!down || e.button !== 0) return;
    const moved = Math.hypot(e.clientX - down[0], e.clientY - down[1]);
    down = null;
    if (moved > 5) return;                                   // fue un arrastre del mapa, no un clic
    const rect = canvas.getBoundingClientRect();
    const cx = Math.floor((e.clientX - rect.left) / rect.width * PIX_W);
    const cy = Math.floor((e.clientY - rect.top) / rect.height * PIX_H);
    const id = gridAt(cx, cy);
    if (id >= 0) openCountryPopup(id, e.clientX, e.clientY);
    else if (popId >= 0) closeCountryPopup();
  });
  const cpm = $('cpMap');
  const setHover = h => { if (popLayout && popLayout.sd && popLayout.hover !== h) { popLayout.hover = h; updateCountryPopup(currentFrame); } };
  cpm.addEventListener('mousemove', e => {
    if (!popLayout || !popLayout.sd) return;
    const r = cpm.getBoundingClientRect();
    const x = Math.floor((e.clientX - r.left) / r.width * popLayout.w), y = Math.floor((e.clientY - r.top) / r.height * popLayout.h);
    setHover(x < 0 || y < 0 || x >= popLayout.w || y >= popLayout.h ? -1 : popLayout.sub[y * popLayout.w + x]);
  });
  cpm.addEventListener('mouseleave', () => setHover(-1));
  $('cpClose').addEventListener('click', closeCountryPopup);
  window.addEventListener('keydown', e => { if (e.key === 'Escape' && popId >= 0) closeCountryPopup(); });
  // mover la ventana arrastrando la cabecera
  let drag = null;
  $('cpHead').addEventListener('mousedown', e => {
    if (e.target.id === 'cpClose') return;
    drag = [e.clientX - el.offsetLeft, e.clientY - el.offsetTop];
    e.preventDefault();
  });
  window.addEventListener('mousemove', e => {
    if (!drag) return;
    el.style.left = Math.max(0, Math.min(window.innerWidth - 60, e.clientX - drag[0])) + 'px';
    el.style.top = Math.max(0, Math.min(window.innerHeight - 40, e.clientY - drag[1])) + 'px';
  });
  window.addEventListener('mouseup', () => { drag = null; });
}

// ---- Panel de clúster ---------------------------------------
const W_COL  = { 0: '#e2e8f0', 1: '#fb923c', 2: '#f472b6' };
const W_NAME = { 0: 'Master',  1: 'Worker 1', 2: 'Worker 2' };

function fmtMs(x) { return x == null ? '—' : (x < 10 ? x.toFixed(2) : x.toFixed(1)) + ' ms'; }

function setupCluster(cl, fr) {
  clusterInfo = cl || null;
  muniOwner = null; ownerLayer = null;
  if (cl && cl.mode === 'mpi' && cl.workers) {
    muniOwner = {};
    cl.workers.forEach(w => (w.municipios || []).forEach(id => { muniOwner[id] = w.rank; }));
  }
  const cum = {
    1: {c:0,m:0,ms:0,mr:0,js:0,jr:0,bs:0,br:0},
    2: {c:0,m:0,ms:0,mr:0,js:0,jr:0,bs:0,br:0},
    0: {w:0,a:0,recv:0}
  };
  fr.forEach(f => {
    if (f.workers) {
      f.workers.forEach(w => {
        const c = cum[w.rank];
        c.c  += w.compute_ms; c.m  += w.comm_ms;
        c.ms += w.msgs_enviados; c.mr += w.msgs_recibidos;
        c.js += w.saltos_enviados; c.jr += w.saltos_recibidos;
        c.bs += w.bytes_enviados;  c.br += w.bytes_recibidos;
        cum[0].recv += 3;
      });
      if (f.master) { cum[0].w += f.master.wait_ms||0; cum[0].a += f.master.assemble_ms||0; }
    }
    f.cum = JSON.parse(JSON.stringify(cum));
  });
  document.getElementById('cluster').classList.add('on');
  const ban = document.getElementById('clusterBanner');
  ban.className = 'k-' + (cl ? cl.kind : 'local');
  ban.textContent = cl ? '⚙ ' + cl.label : '';
  document.getElementById('legendWorkers').style.display = muniOwner ? 'inline' : 'none';
}

function clusterTimeText() {
  const s = clusterInfo?.summary;
  if (!s) return '';
  if (clusterInfo.mode === 'mpi')
    return ` · MPI: total ${s.total_ms?.toFixed(1)} ms = cómputo ${s.compute_ms?.toFixed(1)} + comunicación ${s.comm_ms?.toFixed(1)} · ${s.saltos_mpi}/${s.saltos} saltos cruzaron de worker`;
  return ` · cómputo ${s.compute_ms?.toFixed(1)} ms`;
}

function nodeNames(ids) {
  return (ids || []).map(i => MUNI_META[i] ? MUNI_META[i].shortName : i).join(', ');
}

function buildOwnerLayer() {
  const c = document.createElement('canvas');
  c.width = PIX_W * CELL; c.height = PIX_H * CELL;
  const g = c.getContext('2d');
  for (let y = 0; y < PIX_H; y++) {
    for (let x = 0; x < PIX_W; x++) {
      const id  = GRID[y][x];
      if (id < 0) continue;
      const col = W_COL[muniOwner[id]] || '#fff';
      g.globalAlpha = EDGE[y][x] !== 0 ? 0.95 : 0.10;
      g.fillStyle   = col;
      g.fillRect(x*CELL, y*CELL, CELL, CELL);
    }
  }
  g.globalAlpha = 1;
  return c;
}

function updateClusterPanel(frame) {
  const box = document.getElementById('clusterCards');
  if (!clusterInfo) { box.innerHTML = ''; return; }
  const cum  = frame.cum || null;
  const last = frames && frame.day >= frames[frames.length-1].day;
  if (clusterInfo.mode !== 'mpi') {
    const s = clusterInfo.summary || {};
    box.style.gridTemplateColumns = '1fr';
    box.innerHTML = `<div class="ncard" style="--c:#fbbf24"><div class="nh"><span class="led"></span>Proceso local
      <span class="st">${last ? 'terminado' : 'simulando día ' + frame.day}</span></div>
      <div class="mun">Simula los ${MUNI_META.length} países en un solo proceso</div>
      <div class="nr"><span>Cómputo total</span><b>${fmtMs(s.compute_ms)}</b></div>
      <div class="nr"><span>Mensajes MPI</span><b>0 (no hay red)</b></div></div>`;
    return;
  }
  box.style.gridTemplateColumns = 'repeat(3,1fr)';
  const wk   = {}; (frame.workers || []).forEach(w => { wk[w.rank] = w; });
  const wait = frame.master ? frame.master.wait_ms : 0;
  let html   = '';
  const mc   = cum ? cum[0] : {w:0,a:0,recv:0};
  html += `<div class="ncard" style="--c:${W_COL[0]}"><div class="nh"><span class="led"></span>Master · rank 0
    <span class="st">${frame.day === 0 ? 'Bcast config + partición' : last ? 'terminado' : 'coordinando día '+frame.day}</span></div>
    <div class="mun">No simula: reparte la partición, recibe métricas y arma el frame</div>
    <div class="nr"><span>Espera a workers (día)</span><b>${frame.master ? fmtMs(wait) : '—'}</b></div>
    <div class="nr"><span>Ensamblar frame (día)</span><b>${frame.master ? fmtMs(frame.master.assemble_ms) : '—'}</b></div>
    <div class="nr"><span>MPI recibidos / enviados</span><b>${mc.recv} / ${frame.day===0?0:1} (Bcast)</b></div>
    <div class="nr"><span>Barreras (MPI_Barrier)</span><b>${frame.day}</b></div></div>`;
  [1, 2].forEach(r => {
    const info  = (clusterInfo.workers || []).find(w => w.rank === r) || {};
    const w     = wk[r];
    const c     = cum ? cum[r] : {c:0,m:0,ms:0,mr:0,js:0,jr:0,bs:0,br:0};
    const busyC = w && wait > 0 ? Math.min(100, w.compute_ms / wait * 100) : 0;
    const busyM = w && wait > 0 ? Math.min(100-busyC, w.comm_ms / wait * 100) : 0;
    const state = !w ? 'esperando' : (w.compute_ms >= w.comm_ms ? 'calculando' : 'comunicando');
    html += `<div class="ncard" style="--c:${W_COL[r]}"><div class="nh"><span class="led"></span>${W_NAME[r]} · rank ${r}
      <span class="st">${last ? 'terminado' : state}</span></div>
      <div class="mun">🌍 ${nodeNames(info.municipios)} <span style="color:#64748b">(host ${info.host||'?'})</span></div>
      <div class="nr"><span>Cómputo día / acum.</span><b>${w ? fmtMs(w.compute_ms) : '—'} / ${fmtMs(c.c)}</b></div>
      <div class="nr"><span>Comunic. día / acum.</span><b>${w ? fmtMs(w.comm_ms) : '—'} / ${fmtMs(c.m)}</b></div>
      <div class="nr"><span>Mensajes MPI env/rec</span><b>${c.ms} / ${c.mr}</b></div>
      <div class="nr"><span>Saltos MPI env/rec</span><b>${c.js} / ${c.jr}</b></div>
      <div class="nr"><span>Bytes env/rec</span><b>${fmtN(c.bs)} / ${fmtN(c.br)}</b></div>
      <div class="bar"><i class="bc" style="width:${busyC}%"></i><i class="bm" style="width:${busyM}%"></i></div></div>`;
  });
  box.innerHTML = html;
}

// ---- Selector de modo de ejecución --------------------------
function setupExecSelector() {
  const sel  = document.getElementById('execMode');
  const note = document.getElementById('execNote');
  const upd  = () => {
    note.textContent = sel.value === 'mpi'
      ? 'Master + Worker 1 (mitad occidental) + Worker 2 (mitad oriental). Partición geográfica real.'
      : `Un solo proceso simula los ${MUNI_META.length} países.`;
  };
  sel.addEventListener('change', upd);
  upd();
}

// ---- Control acoplado de edades -----------------------------
function setupAgeSliders() {
  const inputs = document.querySelectorAll('.age-slider');

  function updateDisplay() {
    for (let k = 0; k < 4; k++) {
      document.getElementById(`v-age-${k}`).textContent = Math.round(ageShares[k]) + '%';
      inputs[k].value = Math.round(ageShares[k]);
    }
    const sum    = Math.round(ageShares.reduce((a,b) => a+b, 0));
    const sumEl  = document.getElementById('ageSum');
    sumEl.textContent = sum + '%';
    sumEl.style.color = sum === 100 ? '#22c55e' : '#f87171';
  }

  inputs.forEach(input => {
    input.addEventListener('input', e => {
      const idx    = parseInt(e.target.dataset.idx);
      let newVal   = parseFloat(e.target.value);
      newVal = Math.max(0, Math.min(100, newVal));
      const diff   = newVal - ageShares[idx];
      ageShares[idx] = newVal;
      const others = [0,1,2,3].filter(i => i !== idx);
      const otherSum = others.reduce((acc,i) => acc + ageShares[i], 0);
      if (otherSum > 0) {
        others.forEach(i => { ageShares[i] = Math.max(0, ageShares[i] - diff * ageShares[i]/otherSum); });
      } else {
        const share = (100 - newVal) / others.length;
        others.forEach(i => { ageShares[i] = Math.max(0, share); });
      }
      const total = ageShares.reduce((a,b) => a+b, 0);
      if (total > 0) for (let k = 0; k < 4; k++) ageShares[k] = ageShares[k]/total*100;
      updateDisplay();
      if (rawFrames) {
        frames = processFramesWithDemographics(rawFrames);
        setDay(parseInt(document.getElementById('daySlider').value));
      }
    });
  });
  updateDisplay();
}

// ---- Sliders de parámetros ----------------------------------
function setupControls() {
  [
    ['s-days', 'v-days', v => v],
    ['s-inf',  'v-inf',  v => v],
    ['s-beta', 'v-beta', v => parseFloat(v).toFixed(3)],
    ['s-msk',  'v-msk',  v => Math.round(v*100)+' %'],
    ['s-con',  'v-con',  v => v],
    ['s-mob',  'v-mob',  v => Math.round(v*100)+' %'],
  ].forEach(([id, vid, fmt]) => {
    const el = document.getElementById(id);
    if (!el) return;
    const vEl = document.getElementById(vid);
    if (vEl) vEl.textContent = fmt(el.value);
    el.addEventListener('input', () => {
      const vEl = document.getElementById(vid);
      if (vEl) vEl.textContent = fmt(el.value);
    });
  });

  const seedInput = document.getElementById('s-seed');
  if (seedInput) {
    seedInput.addEventListener('input', () => {
      const vSeed = document.getElementById('v-seed');
      if (vSeed) vSeed.textContent = seedInput.value;
    });
  }
  document.getElementById('btnRandSeed')?.addEventListener('click', () => {
    const s = Math.floor(Math.random() * 2147483640) + 1;
    if (seedInput) seedInput.value = s;
    const vSeed = document.getElementById('v-seed');
    if (vSeed) vSeed.textContent = s;
  });

  document.getElementById('daySlider').addEventListener('input', e => {
    stopPlay(); setDay(+e.target.value);
  });
  document.getElementById('btnRun').addEventListener('click', runSim);
  document.getElementById('btnPlay').addEventListener('click', togglePlay);
  document.getElementById('btnSpeed')?.addEventListener('click', cyclePlaySpeed);

  setupAgeSliders();
  setupExecSelector();
}

// ---- Dimensionamiento del canvas, Zoom y Desplazamiento (Pan) ----
let zoom = 1.0;
let panX = 0, panY = 0;
let hasCustomView = false;

function applyTransform() {
  const canvas = document.getElementById('map');
  if (canvas) {
    canvas.style.transform = `translate(${panX}px, ${panY}px) scale(${zoom})`;
    canvas.style.transformOrigin = '0 0';
  }
}

function resetView() {
  const wrap = document.querySelector('.canvas-wrap');
  const canvas = document.getElementById('map');
  if (!wrap || !canvas) return;
  const w = wrap.clientWidth || 980;
  const h = wrap.clientHeight || 654;
  const mapW = PIX_W * CELL;
  const mapH = PIX_H * CELL;

  // Escala inicial: que el mapa se vea grande, cerca y centrado
  const fitScale = Math.min(w / mapW, h / mapH);
  zoom = Math.max(1.0, fitScale * 1.08);
  panX = Math.round((w - mapW * zoom) / 2);
  panY = Math.round((h - mapH * zoom) / 2);
  applyTransform();
}

function setupCanvas() {
  const wrap = document.querySelector('.canvas-wrap');
  const canvas = document.getElementById('map');

  function resize() {
    const w    = wrap.clientWidth  || 980;
    const h    = wrap.clientHeight || 654;
    const cell = Math.min(w / PIX_W, h / PIX_H);
    const newCell = Math.max(3, Math.floor(cell));
    if (newCell !== CELL || !baseLayer) {
      CELL = newCell;
      buildBaseLayer();
      render(currentFrame);
    }
    if (!hasCustomView) {
      resetView();
    } else {
      applyTransform();
    }
  }

  new ResizeObserver(resize).observe(wrap);
  resize();

  // Zoom con rueda del ratón (centrado en el cursor)
  wrap.addEventListener('wheel', e => {
    e.preventDefault();
    hasCustomView = true;
    const rect = wrap.getBoundingClientRect();
    const mouseX = e.clientX - rect.left;
    const mouseY = e.clientY - rect.top;

    const factor = e.deltaY < 0 ? 1.18 : 0.85;
    const newZoom = Math.min(Math.max(0.5, zoom * factor), 10.0);

    panX = mouseX - (mouseX - panX) * (newZoom / zoom);
    panY = mouseY - (mouseY - panY) * (newZoom / zoom);
    zoom = newZoom;
    applyTransform();
  }, { passive: false });

  // Arrastre con clic izquierdo / central
  let dragStartX = 0, dragStartY = 0;
  wrap.addEventListener('mousedown', e => {
    if (e.button === 0 || e.button === 1) {
      isCanvasDragging = true;
      hasCustomView = true;
      dragStartX = e.clientX - panX;
      dragStartY = e.clientY - panY;
      wrap.style.cursor = 'grabbing';
    }
  });

  window.addEventListener('mousemove', e => {
    if (isCanvasDragging) {
      panX = e.clientX - dragStartX;
      panY = e.clientY - dragStartY;
      applyTransform();
    }
  });

  window.addEventListener('mouseup', () => {
    if (isCanvasDragging) {
      isCanvasDragging = false;
      wrap.style.cursor = 'grab';
    }
  });

  // Botones de interfaz para zoom
  document.getElementById('btnZoomIn')?.addEventListener('click', () => {
    hasCustomView = true;
    const w = wrap.clientWidth / 2, h = wrap.clientHeight / 2;
    const newZoom = Math.min(zoom * 1.3, 10.0);
    panX = w - (w - panX) * (newZoom / zoom);
    panY = h - (h - panY) * (newZoom / zoom);
    zoom = newZoom;
    applyTransform();
  });

  document.getElementById('btnZoomOut')?.addEventListener('click', () => {
    hasCustomView = true;
    const w = wrap.clientWidth / 2, h = wrap.clientHeight / 2;
    const newZoom = Math.max(zoom / 1.3, 0.5);
    panX = w - (w - panX) * (newZoom / zoom);
    panY = h - (h - panY) * (newZoom / zoom);
    zoom = newZoom;
    applyTransform();
  });

  document.getElementById('btnZoomReset')?.addEventListener('click', () => {
    hasCustomView = false;
    resetView();
  });
}

// ---- Inicialización -----------------------------------------
window.addEventListener('DOMContentLoaded', async () => {
  initDots();
  setupControls();
  setupTooltip();
  setupCanvas();
  setupCountryPopup();
  await Promise.all([loadEpidemics(), loadMunis()]);
  applyHistorical();
});
