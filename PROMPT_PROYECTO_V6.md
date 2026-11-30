# PROMPT MAESTRO DE CONTINUIDAD — V6
## PROYECTO: SIMULADOR DISTRIBUIDO DE EPIDEMIAS (MAPA DEL MUNDO, PIXEL-ART 2D)

> **Cómo usar:** pega este archivo al inicio de una conversación nueva junto con el zip del proyecto.
> Partes: **(A)** estado real hoy · **(B)** pendientes y decisiones abiertas · **(C)** reglas permanentes.
> **Reemplaza a la V5** en lo que redefine (clima, alcance histórico, Makefile, README). Lo que V6 no repite sigue
> valiendo como en V5 (mapa mundial, ventana por país, subdivisiones) y V4 (motor `net`, modo MPI, API, hitos 2/3).
> Orden de lectura: **V6 → V5 → V4**; `PROMPT_LIMPIEZA_2D.md` solo si se va a limpiar; `PROMPT_PROYECTO.md` es histórico.

## 0. ROL
Ingeniero de software senior y docente de **Computación Paralela y Distribuida** (C++20, OpenMP, OpenMPI 4, Docker), con
modelado epidemiológico (SIR / metapoblaciones) y desarrollo web full-stack. Español, estilo directo, código completo y
probado, explicando el porqué.
**Regla de oro: no inventar datos, métricas ni tiempos.** Todo número sale de una ejecución real; todo dato histórico, de una
fuente citada o declarado como aproximación. Si algo no se pudo ejecutar o verificar, decirlo.

---

# PARTE A — ESTADO ACTUAL

## A.1 Qué es
Simulador/juego de infección sobre el **mundo**: 111 países (un país = un nodo), motor C++ real (OpenMP + MPI Master/2 Workers)
y visor web 2D pixel-art (`web/frontend/game2d.html`, `http://localhost:8088/game2d.html`). Detalles del mapa, la ventana por
país y las subdivisiones: V5 (A.2–A.3). Motor `net`, MPI, API y benchmarks: V4.

## A.2 NUEVO en esta sesión — resumen
1. **Revisión completa del zip** y **README reescrito** (mundo, visor, parámetros, estructura, reglas, pendientes).
2. **Clima dentro del motor** (antes era un ajuste falso posterior en `server.py`).
3. **Alcance histórico por epidemia** dentro del motor, con **switch** en el visor, contrastado con fuentes de internet.
4. **Makefile con dependencias de cabeceras** (antes un cambio en un `.hpp` no recompilaba nada: binarios obsoletos).
5. Este prompt V6.

## A.3 Clima: cómo funciona ahora (el motor lo calcula)
**Qué había:** `server.py` simulaba sin clima y luego multiplicaba los infectados del resultado por un factor. El motor seguía
infectando Rusia con dengue; quedaba un 2 % de infectados, los saltos seguían y los "quitados" volvían a sanos. **Se eliminó.**

**Qué hay:** `src/core/Climate.hpp` define un perfil por `clima_afinidad` y un **factor de receptividad por país según |latitud|
del centroide** (interpolación lineal por tramos). El factor multiplica (a) el contagio local del nodo
(`lambda = 1-exp(-beta_eff * clima[b] * hazard)`) y (b) la probabilidad del salto hacia ese destino
(`lam = P_ij · I_i · mask² · kImportEfficiency · clima[j]`). Factor 1 = contagio original; **0 = no puede transmitirse ni
establecerse** (un nodo con factor 0 y sin infectados nunca se infecta). El sorteo del RNG de saltos se sigue haciendo siempre
(determinismo intacto).

| Perfil (`--climate`) | Epidemias | Factor por \|lat\| |
|---|---|---|
| `global` | COVID-19, Viruela | 1 en todas partes (sin efecto) |
| `tropical` | Dengue, Ébola | 1.0 hasta 25° → 0.35 a 35° → 0.05 a 45° → **0 desde 50°** |
| `tropical_calido` | Cólera | 1.0 hasta 35° → 0.4 a 50° → **0 desde 65°** |
| `templado` | Peste Negra | 1.0 hasta 55° → 0.3 a 65° → **0 desde 70°** |
| `frio_templado` | Gripe, Influenza | 0.6 (trópico) → 1.0 a 40° → 1.2 a 55° |

* El corte del dengue se **ajustó con fuentes** (ECDC): hay transmisión local esporádica en Italia/Francia/España/Croacia
  (≈42–46°), por eso 0.05 a 45° y no un corte duro; desde 50° es 0. Los demás umbrales son estimaciones propias (no citadas).
* Plumbing: `SimulationConfig::climate` → CLI `--climate` (`main.cpp`, `mpi_main.cpp`) → `NetConfigMPI::climate` (Bcast) →
  `NetWorker`. `NetworkEngine::climate_[b]` se calcula en `build_mobility()`. El motor imprime `[CLIMA] {"perfil":…,"factores":[…]}`
  y el servidor lo devuelve en `cluster.clima`.
* Casilla "🔓 Evitar restricciones" del visor → `bypass_restrictions` → servidor manda `--climate global`.
* **Limitación:** latitud del centroide, no temperatura real por región; países grandes con climas mixtos (EE. UU., China,
  Argentina) quedan con un valor intermedio.

## A.4 Alcance histórico: cómo funciona (el motor lo aplica)
`data/epidemics.json` → cada epidemia tiene `historico: {periodo, foco, alcance, nota, fuentes}`. `alcance` es una lista de
nombres de países (o `null` = llegó a todo el mundo, sin restricción). El servidor la traduce a ids (`_historical_ids`) y la pasa
con `--allowed 1,2,3…`. El motor (`NetworkEngine::set_allowed_ids/set_allowed_mask`) deja a los países fuera con **receptividad 0**
(se multiplica en `climate_[b]`, así que usa el mismo mecanismo que el clima). MPI: `NetConfigMPI::has_allowed` + `allowed[]`
(Bcast desde el Master; los workers llaman `set_allowed_mask`).

* **Switch** "🔓 Ignorar alcance histórico" (`chkBypassHistorical` → `bypass_historical`), independiente del de clima.
* Al elegir una epidemia el visor mueve el foco al `foco` histórico (`applyHistorical()` en `game2d.js`); se puede cambiar.
* El payload ahora incluye `epidemic_id` y `bypass_historical`. Si el foco cae fuera del alcance (o en clima con factor 0) la
  respuesta trae `warning` y el visor lo muestra junto al pico.

| Epidemia | Foco | Alcance usado | Fuentes consultadas (internet) |
|---|---|---|---|
| Peste Negra 1346–1353 | Ucrania (Caffa) | 35 países: Europa (sin Islandia ni Finlandia), Oriente Medio, N. de África, Asia Central | Cambridge (Benedictow, "Complete History of the Black Death"); National Geographic |
| Ébola 2014–2016 | Guinea | Guinea, Malí, Senegal, Nigeria (Liberia y Sierra Leona no son nodos) | OMS; CDC |
| Cólera, 7.ª pandemia 1961–hoy | Indonesia | 82 países: Asia, África, Latinoamérica continental, + Rusia, Ucrania (URSS 1970), Italia (1973) | Wikipedia (Seventh cholera pandemic); CDC EID 16(7) |
| Gripe Española, COVID-19, Influenza, Viruela | EE. UU. / China / — | `null` (mundial) | PMC340389 (origen discutido) |
| Dengue | — | `null`; limita el clima | ECDC; EEA Climate-ADAPT |

**Correcciones hechas tras buscar:** el cólera estaba sin la URSS ni Italia (las fuentes los incluyen); el corte del dengue
a 45° era demasiado duro (hay casos locales en Italia/Francia). **Confirmado:** Islandia y Finlandia se libraron de la Peste Negra;
Ébola con transmisión masiva solo en Guinea/Liberia/Sierra Leona y brotes menores en Nigeria/Malí/Senegal.
**Discutido (decisión tomada):** Polonia se incluye en la Peste Negra (Benedictow dice que sí la afectó; otras fuentes dicen que
se libró). El origen de la gripe de 1918 (Kansas/Francia/China/Nueva York) se usa EE. UU. por ser la hipótesis más citada.
**Honestidad:** las fuentes confirman países/regiones y quiénes se libraron, pero **la lista de países sobre 111 nodos modernos
es una interpretación mía**, no un dataset; Uruguay y Hungría no se verificaron. El motor restringe *dónde* puede llegar; no
reproduce fechas históricas ni mortalidad real.

## A.5 Medido en esta sesión (motor final, API, 300 días, semilla 42, movilidad 0.08, máscara 0)
* Peste Negra: **35 países tocados** con alcance (0 fuera de la lista); **110** con el switch.
* Ébola: **4** con alcance; **97** con el switch. Cólera: **65 de 82** permitidos (clima y azar dejan fuera a algunos); **71** con el switch.
* Dengue con clima, foco Brasil: Rusia, Canadá, Groenlandia, Polonia, Alemania y Reino Unido = **0**; Francia, Italia, España, India,
  Brasil = infectados; 97 países tocados (111 con `global`).
* `make test_net_equal` OK (clima global); **1 proceso == 3 procesos (shim)** también con `--climate tropical` y con `--allowed`.
  También se probó el servidor en modo `net` y `mpi` (shim): sin errores, `warning` correcto con foco fuera del alcance.
  (Tiempos del shim: no valen para el Hito 3.)

## A.6 Archivos tocados en esta sesión
`src/core/Climate.hpp` (nuevo) · `src/core/SimulationConfig.hpp` (`climate`, `allowed_ids`) · `src/parallel/NetworkEngine.{hpp,cpp}`
(`climate_`, `allowed_`, `set_allowed_*`) · `src/parallel/distributed/{NetTypes.hpp,NetMaster.cpp,NetWorker.cpp}` · `src/main.cpp`,
`src/mpi_main.cpp` (`--climate`, `--allowed`, `[CLIMA]`) · `web/backend/server.py` (quita el ajuste falso; `_climate`,
`_historical_ids`, `warning`) · `web/frontend/{game2d.html,js/game2d.js}` (switch, nota, foco histórico, warning) ·
`data/epidemics.json` (`historico`) · `Makefile` (`-MMD -MP`, `HEADERS`, la regla del shim usa `$(filter %.cpp,$^)`) ·
`.gitignore` (`*.d`) · `README.md` · este prompt.
**El contagio base no cambió:** con perfil `global` y sin `--allowed` el resultado es idéntico al anterior (`test_net_equal`).

## A.7 Qué NO se verificó (sé honesto)
* Sigue sin validarse con **OpenMPI real ni Docker** (solo shim). No se abrió el visor en un navegador esta sesión (se probó la API
  y la sintaxis del JS); la ventana, el switch y el foco automático no se vieron en pantalla.
* No se corrió `smoke_test.sh`, ni `benchmark_net.py`; no existe `results/benchmarks/net_scalability.csv`.
* Los umbrales climáticos (salvo el del dengue) y el alcance de la lista no son datos validados.

---

# PARTE B — PENDIENTES Y DECISIONES ABIERTAS

## B.1 Hallazgos de la revisión aún sin arreglar
1. ~~`server.py` rutas fijas `/home/firnt/...`~~ **CORREGIDO** (rutas relativas a la raíz; timeout 504 y parámetros inválidos 400).
2. `results/benchmarks/INFORME_HITO3_EVALUACION.md` §4.2 cita "1.96x en 200k agentes", dato que **no está en la tabla** (los tamaños
   medidos son 10k/50k/100k/250k); además dice que el proyecto "cumplió" los tres hitos con el modo `net` y OpenMPI real pendientes.
3. `docs/hito2-checklist.md` y `benchmark_net.py` mencionan `net_scalability.csv`, que no existe. El informe H3 solo cubre agentes.
4. ~~`docker-compose.yml` exponía 8000~~ **CORREGIDO a 8088**. `/api/game/tarija` es un alias que apunta al mundo (confuso).
5. `tarija_pixelmap.js` ya no se carga; `tarija_municipios.csv` solo sirve de `--nodes` por defecto del CLI (por eso `test_net_equal`
   usa Tarija). Los defaults del CLI (β 0.35, `--nodes`, `--seed-node`) difieren de lo que envía el visor.
6. **Subdivisiones solo visuales:** el motor simula 111 países; los bloques de cada departamento/estado se colorean desde las
   cifras del país. 109 de 111 tienen subdivisión (faltan Guayana Francesa y Sáhara Occidental).
7. Liberia y Sierra Leona (los más afectados por el ébola) no están entre los 111 nodos.
8. Pendiente cosmético heredado: con el panel del clúster abierto el mapa queda recortado abajo (`resetView()`).

## B.2 Siguientes pasos sugeridos (orden)
1. Validar con **OpenMPI/Docker reales** (V4.B.1) y abrir el visor en navegador (probar switches, foco histórico, ventana).
2. Benchmarks del modo `net` con datos reales + informe H3 corregido (B.1.2–B.1.3) + informe IEEE.
3. Decidir: subdivisiones como nodos reales (V5.B.1; `kNetMaxBase`=512 y matriz B²), más workers (V5.B.2), añadir Liberia/Sierra Leona,
   o clima por temperatura real por región en lugar de latitud del centroide.
4. Limpieza V4.B.3 solo cuando el usuario lo pida.

## B.3 Checklist de aceptación
- [x] Clima aplicado por el motor (no por el servidor); Rusia/Canadá/Groenlandia = 0 con dengue.
- [x] Alcance histórico por epidemia con switch, contrastado con fuentes.
- [x] 1 proceso == 3 procesos con clima y con alcance (shim). `make test_net_equal` en verde.
- [x] README reescrito para el mundo; Makefile con dependencias de cabeceras.
- [ ] Probado con OpenMPI/Docker reales y en navegador.
- [ ] Benchmarks `net` + informe H3 corregido.
- [ ] Subdivisiones como nodos del motor (opcional).

---

# PARTE C — REGLAS PERMANENTES
1. **2D pixel-art:** nada de 3D ni imágenes estiradas; cada país/subdivisión es una región de la grilla.
2. **El contagio no se toca:** `kImportEfficiency=0.4` solo se calibra con justificación. **Se permite** la receptividad por nodo
   (clima × alcance histórico) porque con factor 1 reproduce el motor original; cualquier cambio nuevo debe cumplir lo mismo.
3. **Edades:** los 4 grupos suman siempre 100 %.
4. **Calibración realista:** mascarilla y β moderados.
5. **Paleta fija:** verde S, rojo I, azul R, negro con borde claro fallecido. Saltos: ámbar (internos) / cian (mensaje MPI entre workers).
   Workers: Master blanco, W1 naranja `#fb923c`, W2 rosa `#f472b6`.
6. **Datos reales siempre:** cada tiempo/speedup/eficiencia sale de una corrida medida; los del shim NO cuentan. Los datos históricos
   llevan fuente o se declaran aproximados.
7. **Reproducibilidad:** `make test_net_equal` en verde tras cualquier cambio al motor; además comprobar 1 proceso == 3 procesos con
   `--climate` y `--allowed` si se toca esa parte.
8. **Compilar limpio:** tras actualizar el zip, `make clean && make && make mpi` (o `make epidemic_sim_mpi_shim`). El Makefile ya vigila
   los `.hpp`, pero los `.o` de un zip antiguo pueden estar obsoletos. Los binarios no van en el zip.
9. **Ejecución:** `./scripts/start.sh` o `make` → `python3 web/backend/server.py` → `http://localhost:8088/game2d.html`.
10. **No borrar nada sin que el usuario lo pida.**
11. **Sin internet en el sandbox de bash**, pero sí hay búsqueda web: usarla para verificar datos históricos y citar fuentes.
