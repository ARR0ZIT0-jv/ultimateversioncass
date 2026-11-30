# Simulador Distribuido de Epidemias — Mapa del Mundo (2D Pixel-Art)

**TEL-420 Sistemas Paralelos y Distribuidos** · C++20 · OpenMP · OpenMPI 4 · Docker · Python 3

Simulador/juego de propagación de enfermedades sobre **111 países** (un país = un nodo de la red), con motor C++ real
y visor web 2D pixel-art. Nació como simulador de los 11 municipios de Tarija (Bolivia); esa versión sigue en el repo
(datos y generador), pero **el visor y el servidor actuales trabajan con el mundo**.
Tres hitos: diseño (H1), implementación (H2) y evaluación (H3).

---

## Arranque rápido

```bash
# Opción 1 — script automático (elige Docker > mpirun local > shim)
./scripts/start.sh
# Abre: http://localhost:8088/game2d.html   (http://localhost:8088/ redirige ahí)

# Opción 2 — manual con OpenMPI local
make && make mpi
python3 web/backend/server.py
```

`./scripts/start.sh --no-server` solo prepara el motor e informa qué modo MPI quedó disponible.

El modo **Clúster MPI** del visor usa, en este orden (el servidor lo detecta en cada simulación):

| Prioridad | Forma | Banner en el visor |
|---|---|---|
| 1 | Docker real (`master` + `worker1` + `worker2`) | verde |
| 2 | `mpirun --oversubscribe -np 3` local (clúster simulado en 1 máquina) | ámbar |
| 3 | **Shim** de pruebas (`epidemic_sim_mpi_shim`, procesos `fork`, **NO es MPI real**) | rojo |

---

## El visor (`web/frontend/game2d.html`)

* Mapa mundial pixel-art (grilla **245×163**) con zoom (rueda y botones ➕➖↺) y arrastre; tooltip por país.
* Controles: epidemia (`data/epidemics.json`), β, semilla PRNG, 4 grupos de edad (suman siempre 100 %), modo de ejecución
  (Local OpenMP / Clúster MPI).
* Panel **Master / Worker 1 / Worker 2**: ms de cómputo y comunicación, mensajes y bytes MPI, saltos, ocupación.
* **Ventana emergente por país** (clic; un arrastre no cuenta): país ampliado con bloques sano/infectado/recuperado/fallecido,
  cifras del día, curva de infectados con pico, origen del contagio (foco inicial o "llegó por un salto desde X"),
  worker que lo simula. Se cierra con ✕, `Esc` o clic en el mar.
* **Subdivisiones** (`js/subdiv.js`): para **109 de los 111 países** (2 838 subdivisiones, fuente Natural Earth admin-1)
  la ventana muestra departamentos/estados/provincias. Sin subdivisión: Guayana Francesa y Sáhara Occidental.

> ⚠️ **Las subdivisiones son visuales, no nodos del motor.** El motor simula 111 nodos (países). Los bloques de cada
> subdivisión se colorean a partir de las cifras del país (la infección avanza desde la ciudad principal hacia afuera),
> por lo que no son un resultado epidemiológico por departamento/estado.

---

## Modos de ejecución del motor

| Modo | Comando | Descripción |
|------|---------|-------------|
| `net` local | `./epidemic_sim --mode net [--threads T]` | Un proceso, OpenMP, red de nodos |
| `net` MPI | `mpirun -np 3 ./epidemic_sim_mpi --mode net` | Master + Worker 1 + Worker 2 |
| `seq` | `./epidemic_sim --mode seq` | Secuencial de agentes (línea base H3) |
| `omp` | `./epidemic_sim --mode omp --threads T` | OpenMP de agentes (dos regiones, H3) |
| `agents` (MPI) | `mpirun -np 3 ./epidemic_sim_mpi --mode agents` | Modelo antiguo de agentes A/B, conservado como línea base |

### Parámetros principales

```
--pop N          Población total, solo modos de agentes (defecto: 50000)
--days N         Días a simular (defecto: 60)
--infected N     Infectados iniciales (defecto: 100)
--beta FLOAT     Tasa de transmisión (defecto del motor: 0.35; el visor envía 0.035)
--gamma FLOAT    Tasa de recuperación (el visor envía 0)
--min-days N     Duración mínima del período infeccioso (defecto: 10)
--max-days N     Duración máxima del período infeccioso (defecto: 20)
--contacts K     Contactos esperados por persona/día
--mobility FLOAT Probabilidad de movilidad entre nodos
--vaccination F  Fracción vacunada (defecto: 0.10)
--mask FLOAT     Fracción de uso de mascarillas
--seed UINT64    Semilla PRNG (defecto: 42)
--nodes CSV      CSV de nodos (defecto del CLI: data/tarija_municipios.csv; el servidor pasa data/mundo_municipios.csv)
--climate PERFIL global | tropical | tropical_calido | templado | frio_templado (modo net, defecto: global)
--allowed ID,ID  Alcance histórico (modo net): solo esos nodos pueden infectarse (defecto: todos)
--seed-node ID   Nodo donde empieza el brote (defecto del CLI: 1 = Yacuiba; en el mundo, 0 = Estados Unidos)
--partition P    geo | balanced | lista | archivo (modo MPI, defecto: geo)
--replicas R     Clona la red R veces — CARGA SINTÉTICA para escalabilidad
--threads T      Hilos OpenMP (por worker en MPI). Si no se pasa, se usa OMP_NUM_THREADS (MPI: 2 por defecto)
--output CSV     Ruta de salida
```

Los valores por defecto del CLI y los que manda el visor/servidor **no son los mismos** (p. ej. β, `--nodes`,
`--seed-node`): para reproducir una corrida del visor pasa explícitamente los mismos argumentos.

---

## Red de nodos (modo `net`)

| Mapa | Nodos | Datos | Generador | Archivo del visor |
|------|-------|-------|-----------|-------------------|
| **Mundo** (activo) | 111 países | `data/mundo_municipios.csv`, `data/mundo_territorios.csv` | `scripts/gen_pixel_map_mundo.py` | `js/mundo_pixelmap.js` |
| Tarija (histórico) | 11 municipios | `data/tarija_municipios.csv` | `scripts/gen_pixel_map.py` | `js/tarija_pixelmap.js` (ya no se carga en el visor) |

**Contrato del mapa:** país = "municipio", continente = "provincia" (6: Norteamérica, Sudamérica, Europa, África, Asia, Oceanía).

**Paleta fija:** 🟢 `#22c55e` Susceptible · 🔴 `#ef4444` Infectado · 🔵 `#3b82f6` Recuperado · ⚫ `#09090b` con borde `#e2e8f0` Fallecido  
**Saltos:** ámbar (internos al mismo worker) · cian (mensaje MPI entre workers)  
**Workers:** Master blanco · W1 naranja `#fb923c` · W2 rosa `#f472b6`

### Motor de contagio (NO se modifica)

* Contagio intra/inter nodo: mezcla por residencia, gravedad `w_ij ~ N_j/d_ij²`.
* Saltos entre nodos: `λ_ij = P_ij·I_i·(1−mascarilla·eficacia)²·kImportEfficiency`, `p = 1−exp(−λ)`,
  `kImportEfficiency = 0.4`, 1 caso por salto; un nodo sano solo se infecta por un salto.
* RNG de saltos por nodo de **origen** (semilla determinista) y resolución en el dueño del destino en orden canónico ⇒
  el resultado **no depende de la partición ni de los hilos**.
* Capacidad: `kNetMaxBase = 512` nodos base (suficiente para 111 países).

### Clima de cada epidemia (lo calcula el motor)

Cada epidemia de `data/epidemics.json` tiene un `clima_afinidad`, que el servidor pasa al motor como `--climate`.
El motor (`src/core/Climate.hpp`) calcula un **factor de receptividad por país según su |latitud|** y lo aplica dentro
de la simulación: multiplica el contagio local y la probabilidad de que un salto establezca la enfermedad en ese destino.
Factor 1 = comportamiento original; **factor 0 = la enfermedad no puede transmitirse ni establecerse allí**.

| Perfil | Epidemias | Factor según \|lat\| (interpolación lineal) |
|---|---|---|
| `tropical` | Dengue, Ébola | 1.0 hasta 25° → 0.35 a 35° → 0.05 a 45° (casos locales esporádicos en Italia/Francia) → **0 desde 50°** |
| `tropical_calido` | Cólera | 1.0 hasta 35° → 0.4 a 50° → **0 desde 65°** |
| `templado` | Peste Negra | 1.0 hasta 55° → 0.3 a 65° → **0 desde 70°** |
| `frio_templado` | Gripe, Influenza | 0.6 en el trópico → 1.0 a 40° → 1.2 a 55° (favorecida por el frío) |
| `global` | COVID-19, Viruela | 1.0 en todas partes |

Ejemplo medido (dengue, foco en Brasil, 180 días, semilla 42): Rusia, Canadá, Groenlandia, Islandia, Noruega, Mongolia,
Kazajistán, Polonia, Alemania y Reino Unido quedan con **0** infectados/recuperados; India, Indonesia y Nigeria se infectan casi por completo;
Francia, Italia y España quedan con infección mínima (hay casos locales esporádicos reales, ECDC) y EE. UU., Chile y Argentina parcialmente. Con `global` los 111 países se infectan.

* La casilla "ignorar restricciones" del visor envía `--climate global`.
* Si el foco inicial está en un país con factor 0, la respuesta trae un `warning` que el visor muestra.
* El clima depende solo de la latitud, así que 1 proceso == 3 procesos sigue dando CSV idéntico (probado también con clima).
* **Limitación:** se usa la latitud del centroide del país (aproximación gruesa); países grandes con climas mixtos
  (EE. UU., China, Argentina) quedan con un factor intermedio. No es temperatura real por región.

### Alcance histórico de cada epidemia (lo calcula el motor)

Cada epidemia de `data/epidemics.json` tiene un bloque `historico` (`periodo`, `foco`, `alcance`, `nota`). El servidor traduce
`alcance` (nombres de países) a ids y los pasa al motor con `--allowed`; los países fuera de la lista quedan con receptividad 0
(igual que un clima imposible: ni contagian ni se infectan). `alcance: null` = llegó a todo el mundo, sin restricción.
Al elegir una epidemia, el visor mueve el foco al lugar histórico de origen (se puede cambiar a mano).

| Epidemia | Foco | Alcance histórico usado | Fuentes consultadas |
|---|---|---|---|
| Peste Negra (1346–1353) | Ucrania (Caffa) | 35 países: Europa (sin Islandia ni Finlandia), Oriente Medio, norte de África, Asia Central | Cambridge (Benedictow); National Geographic |
| Ébola (2014–2016) | Guinea | 4 países: Guinea, Malí, Senegal, Nigeria (Liberia y Sierra Leona no están entre los 111 nodos) | OMS; CDC |
| Cólera (7.ª pandemia, 1961–hoy) | Indonesia | 82 países: Asia, África, Latinoamérica continental, y Rusia/Ucrania (URSS 1970) e Italia (1973) | Wikipedia (Seventh cholera pandemic); CDC EID |
| COVID-19, Gripe Española, Influenza, Viruela | — | Sin restricción (mundiales; origen de 1918 discutido) | PMC340389 |
| Dengue | — | Sin lista; limita el clima | ECDC; EEA Climate-ADAPT |

Las URLs están en el campo `fuentes` de cada epidemia en `data/epidemics.json`.

* **Switch** "🔓 Ignorar alcance histórico" (independiente del switch de clima): la epidemia puede llegar a cualquier país.
* Si el foco queda fuera del alcance, la respuesta trae un `warning` que el visor muestra.
* Medido (300 días, semilla 42, movilidad 0.08): Peste Negra toca 35 países con la restricción y 110 sin ella; Ébola 4 frente a 97; Cólera 65 frente a 71 (de los 82 permitidos, el clima y el azar dejan fuera a algunos).
* 1 proceso == 3 procesos también con alcance activo (probado con el shim).
* ⚠️ Las fuentes confirman países/regiones y quiénes se libraron, pero **la lista de países sobre 111 nodos modernos es una interpretación**, no un dataset epidemiológico: verifícala antes de citarla. Polonia (Peste Negra) y el origen de 1918 son puntos discutidos. El motor restringe dónde puede llegar; no reproduce fechas ni mortalidad real.

### Partición MPI

El servidor pasa `--partition data/mundo_particion_geo.txt`: **Worker 1 = mitad occidental (44 países), Worker 2 = mitad
oriental (67 países)**; un país nunca se parte. Con la red de Tarija: `geo` (W1 = Yacuiba, Villamontes, Entre Ríos,
Caraparí; W2 = resto) o `balanced` (reparto voraz por población).

El protocolo está fijo en **2 workers** (`for (w = 1; w <= 2; ++w)` en `NetMaster.cpp`).

---

## Reproducibilidad

```bash
make test_net_equal   # 1 proceso (local) == 3 procesos (shim/MPI): CSV byte a byte idéntico (clima global)
python3 tests/test_subdiv_ne.py   # prueba del lector/rasterizador de subdivisiones (shapefile sintético)
```

`make test_net_equal` usa la red de Tarija (nodos por defecto del CLI) y debe quedar en verde tras cualquier cambio al motor.
Con el shim **no** se valida OpenMPI real.

---

## Clúster Docker (Hito 2)

```bash
docker compose up -d --build              # construye la imagen epidemic-node una vez; la usan los 3 contenedores
docker compose exec -T master bash scripts/smoke_test.sh
docker compose exec -T master bash -c "cd /workspace && make clean-obj && make && make mpi"
# Abre el visor y selecciona "Clúster MPI" (banner verde = Docker real)
```

La clave SSH (ed25519) se genera en `Dockerfile.cluster` durante el build; no se versiona ninguna clave privada.

---

## Benchmarks (Hito 3)

```bash
./scripts/benchmark.sh                # modo net: 1 proceso vs OpenMP vs MPI, réplicas R ∈ {1,10,100,1000}
python3 scripts/benchmark_net.py      # lo mismo, sin Docker (--reps N, --mpi auto|cluster|none)
python3 scripts/run_benchmarks.py     # modo agentes: Secuencial / OpenMP 1,2,4 hilos / MPI, N ∈ {10k,50k,100k,250k}
```

* Agentes: `results/benchmarks/scalability_report.csv` e `INFORME_HITO3_EVALUACION.md`
  (Ryzen 5 5600G, Docker Ubuntu 24.04, 25 días, semilla 42).
* Modo `net`: `benchmark_net.py` escribe `results/benchmarks/net_scalability.csv` (**ese archivo aún no está en el repo**).
* `results/simulations/bench_*.csv` son salidas de referencia: no borrar.

**Regla:** cada tiempo y speedup viene de una ejecución medida con hardware y semilla indicados. Las réplicas (`--replicas`) son
carga **sintética** y los tiempos del shim **no** cuentan para el Hito 3.

---

## Estructura del proyecto

```
ultimateversioncass/
├── docker-compose.yml              # master, worker1, worker2 (imagen epidemic-node)
├── Makefile                        # all / mpi / epidemic_sim_mpi_shim / test_net_equal / clean / clean-obj (vigila los .hpp)
├── README.md
├── PROMPT_PROYECTO.md              # prompt maestro original (histórico)
├── PROMPT_PROYECTO_V4.md           # motor net, modo MPI, API, hitos 2/3 (vigente para esas partes)
├── PROMPT_PROYECTO_V5.md           # mapa mundial, ventana por país y subdivisiones
├── PROMPT_PROYECTO_V6.md           # ESTADO ACTUAL: clima y alcance histórico en el motor, switches, fuentes, pendientes
├── PROMPT_LIMPIEZA_2D.md           # plan de limpieza 3D/Godot/claves (ver V5.B.3 para su estado)
│
├── infrastructure/                 # Dockerfile.cluster, entrypoint.sh, hosts.ini, ssh/config
├── src/
│   ├── core/                       # Individual, SimulationConfig, SpatialGrid, Climate (perfiles climáticos)
│   ├── utils/                      # PRNG, Timer, CSVWriter
│   ├── sequential/                 # SequentialEngine (línea base T1)
│   ├── parallel/
│   │   ├── OpenMPEngine.*          # agentes A/B con OpenMP
│   │   ├── NetworkEngine.*         # metapoblación SIR por nodos (NO SE TOCA)
│   │   └── distributed/            # NetTypes/NetPartition/NetMaster/NetWorker (modo net) y MPIMaster/MPIWorker (agentes)
│   ├── main.cpp                    # CLI local: --mode seq|omp|net
│   └── mpi_main.cpp                # CLI MPI: --mode net|agents
│
├── tests/                          # mpi_shim/mpi.h, smoke/, test_subdiv_ne.py
├── web/
│   ├── backend/server.py           # :8088 — /api/epidemics, /api/game/mundo (alias /api/game/tarija)
│   └── frontend/                   # game2d.html, index.html (redirige), js/{game2d,mundo_pixelmap,subdiv,tarija_pixelmap}.js
├── data/                           # mundo_*.csv/txt, tarija_municipios.csv, epidemics.json
├── results/                        # simulations/bench_*.csv, benchmarks/ (informe H3 y CSV)
├── scripts/
│   ├── start.sh, smoke_test.sh, benchmark.sh, benchmark_net.py, run_benchmarks.py
│   ├── gen_pixel_map_mundo.py      # genera mundo_pixelmap.js + data/mundo_*
│   ├── gen_pixel_map.py            # genera tarija_pixelmap.js
│   ├── gen_subdiv_ne.py            # subdiv.js desde Natural Earth admin-1 (shapefile/GeoJSON)
│   └── gen_subdiv.py               # subdiv.js a mano (respaldo aproximado)
└── docs/hito2-checklist.md
```

---

## Prompts de continuidad

Los `PROMPT_*.md` de la raíz se pegan al inicio de una conversación nueva junto con el zip para retomar el proyecto sin
perder contexto. **Orden de lectura:** V6 (estado actual: clima, alcance histórico, pendientes) → V5 (mapa mundial, ventana por país, subdivisiones) → V4 (motor y MPI, que V5/V6 no repiten) → `PROMPT_LIMPIEZA_2D.md` (solo si se va a limpiar). `PROMPT_PROYECTO.md` es la versión inicial, solo histórica.

---

## Reglas permanentes

1. **2D pixel-art:** sin 3D (Three.js/Godot) ni imágenes estiradas; cada país/subdivisión es una región de la grilla.
2. **El contagio no se toca:** `NetworkEngine` y `kImportEfficiency=0.4` solo cambian con justificación epidemiológica.
3. **Edades:** los 4 grupos suman siempre 100 %.
4. **Paleta fija** (ver arriba).
5. **Datos reales:** cada tiempo/speedup/eficiencia sale de una corrida medida; los del shim no valen.
6. **`make test_net_equal` en verde** tras cualquier cambio al motor.
7. **No borrar nada sin que se pida.**

## Estado conocido / pendiente

Ver `PROMPT_PROYECTO_V6.md` (B.1) para la lista completa de hallazgos de la revisión. Resumen:


- [ ] Validar con OpenMPI/Docker reales (hasta ahora el modo MPI se probó solo con el shim en el entorno de desarrollo).
- [ ] Correr `benchmark_net.py` y publicar `net_scalability.csv`; actualizar el informe H3 con el modo `net`.
- [ ] Subdivisiones como nodos reales del motor (hoy solo visuales).
- [ ] Informe IEEE final.
- [ ] Corregir `INFORME_HITO3_EVALUACION.md` (cita un dato de 200k que no se midió) (las rutas fijas de `server.py` y el puerto de `docker-compose.yml` ya están corregidos).
- [ ] Abrir el visor en un navegador y probar los switches y la ventana por país (esta sesión solo se probó la API).
