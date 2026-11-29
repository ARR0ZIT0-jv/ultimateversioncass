# PROMPT MAESTRO DE CONTINUIDAD — V5
## PROYECTO: SIMULADOR DISTRIBUIDO DE EPIDEMIAS (MAPA DEL MUNDO, PIXEL-ART 2D)

> **Cómo usar:** pega este archivo al inicio de una conversación nueva junto con el zip del proyecto.
> Partes: **(A)** estado real hoy · **(B)** lo que falta / decisiones abiertas · **(C)** reglas permanentes.
> Reemplaza a la V4. Los detalles del motor y del modo MPI `net` siguen en `PROMPT_PROYECTO_V4.md`
> (A.3, A.4, A.6, A.7, A.9, A.10): no han cambiado y no se repiten aquí.

## 0. ROL
Ingeniero de software senior y docente de **Computación Paralela y Distribuida** (C++20, OpenMP, OpenMPI 4, Docker), con modelado epidemiológico (SIR / metapoblaciones) y desarrollo web full-stack. Español, estilo directo, código completo y probado, explicando el porqué.
**Regla de oro: no inventar datos, métricas ni tiempos.** Todo número sale de una ejecución real. Si algo no se pudo ejecutar, decirlo.

---

# PARTE A — ESTADO ACTUAL

## A.1 Qué es
Simulador/juego de infección sobre el **mundo**: **111 países** (un país = un nodo de la red), motor C++ real y visor web 2D pixel-art. Nació como simulador de los 11 municipios de Tarija (Bolivia); esa versión (`tarija_pixelmap.js`, `gen_pixel_map.py`, `data/tarija_municipios.csv`) sigue en el repo. Hitos 1 (diseño), 2 (implementación), 3 (evaluación).

## A.2 Mapa mundial (ya existía al empezar esta sesión)
* `scripts/gen_pixel_map_mundo.py` → `web/frontend/js/mundo_pixelmap.js` (grilla **245×163**, 2 caracteres base-36 por celda, `PIX_IDW=2`), `data/mundo_territorios.csv` (id, nombre, continente, worker, celdas) y `data/mundo_particion_geo.txt`.
* Mismo contrato que Tarija: **país = "municipio"**, **continente = "provincia"** (6: Norteamérica, Sudamérica, Europa, África, Asia, Oceanía).
* Nodos del motor: `data/mundo_municipios.csv` (111 filas: id, nombre, población, lat, lon).
* Partición MPI "geo" del mundo: **Worker 1 = mitad occidental (44 países), Worker 2 = mitad oriental (67 países)**; un país nunca se parte. El servidor pasa `--partition data/mundo_particion_geo.txt`.
* API: `POST /api/game/mundo` (`mode:"net"` local o `mode:"mpi"` clúster). Selección de ejecución docker > mpirun local > shim, igual que en V4.A.5.
* Visor `web/frontend/game2d.html` + `js/game2d.js`: mapa con zoom (rueda, botones ➕➖↺) y arrastre, selector de epidemia, β, semilla PRNG automática, 4 grupos de edad (suman 100 %), panel Master/Worker 1/Worker 2, tooltip por país.

## A.3 NUEVO en esta sesión — ventana emergente por país (hecho y probado)
Al hacer **clic** en un país (un arrastre del mapa NO cuenta como clic) se abre una ventana pequeña junto al clic (a la derecha, o a la izquierda si no cabe):
* **País ampliado:** cada celda del país es un bloque de población; pasa de verde a rojo (infectado), azul (recuperado) o negro con borde claro (fallecido) según los datos reales del frame del día. Los bloques se infectan desde la ciudad principal hacia afuera (orden por distancia + ruido determinista). Se garantiza ≥1 bloque de cada estado que exista. Vecinos atenuados como contexto; marcador de la ciudad principal.
* **Cifras del día:** sanos, infectados, recuperados, fallecidos, % infectado, casos nuevos hoy; barra apilada.
* **Curva de infectados** del país (todos los días de la simulación) con pico (cuadro ámbar) y marca del día actual.
* **Origen del contagio:** "Foco inicial", o "primer contagio el día N, llegó por un salto desde X" (sale del primer enlace `links` cuyo destino es el país), o "aún sano" si el día actual es anterior.
* **Modo clúster:** muestra "Worker N" y el borde/cabecera toman su color (W1 `#fb923c`, W2 `#f472b6`).
* En el mapa grande el país seleccionado queda **contorneado en blanco**. Se mueve arrastrando la cabecera; se cierra con ✕, `Esc` o clic en el mar. Antes de simular muestra el país en verde y pide pulsar Simular. Se actualiza en cada `setDay`.
* Archivos tocados: **solo** `web/frontend/js/game2d.js` (bloque "Ventana emergente por país", `setupCountryPopup()`, 2 ganchos en `render()` y `setDay()`) y `web/frontend/game2d.html` (CSS `.cpop`, `<div id="cpop">`, texto del hint). **El motor C++, el servidor y los datos no se modificaron.**
* Probado en Chromium headless (Playwright): clic antes de simular, simulación en modo clúster con el **shim**, `setDay(40)`, clic en otro país; 0 errores de JS ni de consola. Capturas revisadas a ojo.

## A.4 Qué NO se verificó (sé honesto con el usuario)
* Sigue sin validarse con **OpenMPI real ni Docker** (ver V4.A.8 y V4.B.1). La prueba de esta sesión usó el shim (banner rojo).
* No se probó el modo "Local" con la ventana (el código no depende del modo, pero no se ejecutó), ni pantallas distintas de 1500×900, ni táctil.
* No se corrió `make test_net_equal` en esta sesión porque el motor no cambió.
* Pendiente cosmético observado: con el panel del clúster abierto el mapa grande queda recortado abajo (Australia/sur de África tapados) por `resetView()` (`fitScale*1.08` + alto reducido del contenedor). No se tocó porque no se pidió.

## A.5 Trabajo paralelo de esta conversación que NO está en este zip
Antes de recibir el zip "ultimateversioncass" se hizo, sobre el zip anterior (solo Tarija), una versión **América** (36 nodos: 35 países + Guayana Francesa; grilla 66×104 dibujada a mano con coordenadas lon/lat porque no había internet; `scripts/gen_america_map.py`, `data/america_paises.csv` con columnas extra `iso3,region,worker`; registro de mapas `js/maps.js`, selector de mapa y `/api/game/<region>` en el servidor). Quedó **sin terminar y sin probar en el navegador** y **superada** por el mapa mundial de 111 países. No usar salvo que el usuario lo pida.

---

# PARTE B — DECISIÓN ABIERTA Y LO QUE FALTA

## B.1 Siguiente funcionalidad pedida: ver municipios / departamentos / estados de cada país
El usuario quiere, como en la primera versión de Tarija, ver las subdivisiones de cada país (en la ventana emergente). Pregunta que hizo: *"¿hay que implementar otro worker?"* **Respuesta dada (recomendación):** **no**. Los workers solo reparten nodos; ver subdivisiones = más nodos, no más workers.
Plan recomendado (acordado como propuesta, **aún sin implementar y sin confirmar por el usuario**):
1. **Red plana** con todas las subdivisiones como nodos (CSV con país asignado); el mapa mundial suma los nodos de cada país; la ventana muestra las subdivisiones con datos reales del mismo motor (nada de simulación aparte por país: los totales no cuadrarían).
2. **Partición por país:** todas las subdivisiones de un país al mismo worker; solo los saltos internacionales cruzan por MPI.
3. **Mapa fino por país**, generado como `gen_pixel_map.py` (Voronoi sobre división administrativa real) y cargado al hacer clic; la grilla mundial es demasiado gruesa.
4. **Empezar con pocos países:** Bolivia (9 departamentos, con Tarija → sus 11 municipios), Brasil (27 estados), EEUU (50), Argentina (23).
Puntos técnicos a tocar: `kNetMaxBase` está en **512** (subir si hay miles); la matriz de movilidad crece con B² (≈128 MB con ~4000 nodos); recalibrar `kImportEfficiency`/movilidad con muchos nodos (ver regla C.2); datos necesarios (nombres, población, centroides; p. ej. Natural Earth admin-1) que **el asistente no pudo descargar** en el sandbox (sin internet): el usuario debe aportarlos, o se dibujan a mano como en América.
**Pregunta pendiente al usuario:** ¿mapa fino a mano (como América) o datos reales aportados por él? ¿Empezar por Bolivia?

## B.2 Más workers (opcional, después de B.1)
El protocolo está fijo en 2 workers (`for (w = 1; w <= 2; ++w)` en `NetMaster.cpp`; partición con rangos 1/2; `peer` en `NetWorker`). Generalizar a W workers (Allgather de infectados + intercambio de saltos todos-con-todos) solo se justifica con miles de nodos y como mejora para el Hito 3. No mezclarlo con B.1.

## B.3 Pendientes heredados (sin cambios desde V4)
Validar con OpenMPI/Docker reales (V4.B.1) · benchmarks del modo `net` con datos reales e informe Hito 3 (V4.B.2) · limpieza del 3D/Godot/claves (V4.B.3, `PROMPT_LIMPIEZA_2D.md`; el README aún describe solo Tarija) · informe IEEE.

## B.4 Checklist de aceptación
- [x] Clic en un país abre ventana con país ampliado, cifras, curva y origen del contagio (probado con shim).
- [x] Contagio y `kImportEfficiency=0.4` intactos; motor sin cambios.
- [ ] Subdivisiones por país (B.1).
- [ ] Probado con OpenMPI/Docker reales.
- [ ] README reescrito para el mundo; limpieza V4.B.3.

---

# PARTE C — REGLAS PERMANENTES
1. **2D pixel-art:** nada de 3D ni imágenes estiradas; cada país/subdivisión es una región de la grilla.
2. **El contagio no se toca:** solo se calibra `kImportEfficiency` si el salto parece rápido/lento, con justificación.
3. **Edades:** los 4 grupos suman siempre 100 %.
4. **Calibración realista:** mascarilla y β moderados.
5. **Paleta fija:** verde S, rojo I, azul R, negro con borde claro fallecido. Saltos: ámbar (internos) / cian (mensaje MPI entre workers). Workers: Master blanco, W1 naranja `#fb923c`, W2 rosa `#f472b6`.
6. **Datos reales siempre:** cada tiempo/speedup/eficiencia sale de una corrida medida, con hardware y semilla; los tiempos del shim NO cuentan.
7. **Reproducibilidad:** cualquier cambio al motor debe mantener `make test_net_equal` en verde (1 proceso == 3 procesos; 1 hilo == N hilos).
8. **Ejecución:** `./scripts/start.sh` o `make` → `python3 web/backend/server.py` → `http://localhost:8088/game2d.html`. Sin MPI: `make epidemic_sim_mpi_shim` (solo pruebas). Los binarios no van en el zip.
9. **No borrar nada sin que el usuario lo pida.**
10. **Sin internet en el sandbox del asistente:** no puede bajar mapas ni datasets; pedir los archivos al usuario o dibujar a mano y decirlo.
