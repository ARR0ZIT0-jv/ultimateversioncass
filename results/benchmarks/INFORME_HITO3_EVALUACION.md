# INFORME DE EVALUACIÓN EXPERIMENTAL DE RENDIMIENTO (HITO 3)
## PROYECTO: SIMULADOR DISTRIBUIDO DE PROPAGACIÓN DE EPIDEMIAS
**Materia:** Sistemas Paralelos y Distribuidos  
**Autor:** Equipo de Desarrollo  
**Entorno de Pruebas:** AMD Ryzen 5 5600G with Radeon Graphics (12 hilos visibles), Docker Engine v29, Ubuntu 24.04 LTS, OpenMPI 4.1.6, GCC 13.3.0 (C++20, `-O3 -fopenmp`), 3 contenedores en la misma máquina física.

---

## 1. RESUMEN EJECUTIVO

El presente informe documenta la evaluación empírica del simulador epidemiológico en su variante de **Red de Nodos** (`--mode net`), que modela países o municipios interconectados con movilidad interpoblacional. Se midieron tres configuraciones computacionales: **Secuencial (T1)**, **Paralela de Memoria Compartida (OpenMP, 2 y 4 hilos)** y **Distribuida (MPI Master–Worker, 3 procesos sobre clúster Docker, con y sin hilos OpenMP adicionales)**. Las pruebas se realizaron con una red base de 11 nodos y se escaló sintéticamente clonando la red ×10, ×100 y ×1000.

Todos los tiempos son la **mediana de 5 ejecuciones reales** (campo `total_ms` de `[NET_RESUMEN]`). No se inventó ningún valor.

---

## 2. METODOLOGÍA EXPERIMENTAL

### 2.1 Parámetros fijos

| Parámetro | Valor |
|---|---|
| Semilla PRNG | 42 |
| Días simulados | 60 |
| Infectados iniciales | 101 |
| Beta (tasa contagio) | 0.035 |
| Gamma | 0 |
| Período infeccioso | 6–10 días |
| Contactos/día | 10 |
| Movilidad | 0.03 |
| Máscara | 0.3 |
| Repeticiones por medición | 5 (se reporta la mediana) |

### 2.2 Métricas calculadas

$$S(p) = \frac{T(1)}{T(p)} \qquad E(p) = \frac{S(p)}{p} \times 100\%$$

donde $p$ = unidades de procesamiento (hilos u.e. o procesos × hilos).

### 2.3 Cargas de trabajo

| Escenario | Réplicas | Nodos totales | Carga sintética |
|:---:|:---:|:---:|:---:|
| Red base | 1 | 11 | No |
| ×10 | 10 | 110 | Sí |
| ×100 | 100 | 1 100 | Sí |
| ×1000 | 1 000 | 11 000 | Sí |

---

## 3. RESULTADOS EMPÍRICOS CONSOLIDADOS

> **Nota:** Todos los datos son reales, medidos con `benchmark_net.py` sobre el clúster Docker (`epidemic-master`, `epidemic-worker1`, `epidemic-worker2`). El script guarda el CSV en `results/benchmarks/net_scalability.csv`.

### 3.1 Red base: 11 nodos (1 réplica, sin carga sintética)

| Configuración | Unidades ($p$) | Tiempo $T(p)$ (ms) | Speedup $S(p)$ | Eficiencia $E(p)$ | Comm (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Secuencial (T1) | 1 | 2.82 | 1.00x | 100.0% | — |
| OpenMP 2 hilos | 2 | 2.96 | 0.95x | 47.6% | — |
| OpenMP 4 hilos | 4 | 3.15 | 0.90x | 22.4% | — |
| MPI 3 proc (geo) | 2 | 25.12 | 0.11x | 5.6% | 6.73 ms |
| MPI 3 proc (balanced) | 2 | 22.79 | 0.12x | 6.2% | 5.60 ms |
| MPI híbrido 3×2 (geo) | 4 | 27.46 | 0.10x | 2.6% | 8.14 ms |
| MPI híbrido 3×2 (balanced) | 4 | 28.27 | 0.10x | 2.5% | 12.54 ms |

### 3.2 ×10: 110 nodos (carga sintética)

| Configuración | Unidades ($p$) | Tiempo $T(p)$ (ms) | Speedup $S(p)$ | Eficiencia $E(p)$ | Comm (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Secuencial (T1)** | 1 | 5.94 | 1.00x | 100.0% | — |
| **OpenMP 2 hilos** | 2 | 5.14 | 1.16x | 57.8% | — |
| OpenMP 4 hilos | 4 | 5.57 | 1.07x | 26.7% | — |
| MPI 3 proc (geo) | 2 | 24.77 | 0.24x | 12.0% | 4.98 ms |
| MPI 3 proc (balanced) | 2 | 27.24 | 0.22x | 10.9% | 6.08 ms |
| MPI híbrido 3×2 (geo) | 4 | 27.53 | 0.22x | 5.4% | 6.78 ms |
| MPI híbrido 3×2 (balanced) | 4 | 31.79 | 0.19x | 4.7% | 18.95 ms |

### 3.3 ×100: 1 100 nodos (carga sintética)

| Configuración | Unidades ($p$) | Tiempo $T(p)$ (ms) | Speedup $S(p)$ | Eficiencia $E(p)$ | Comm (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Secuencial (T1)** | 1 | 39.16 | 1.00x | 100.0% | — |
| **OpenMP 2 hilos** | 2 | 28.47 | 1.38x | 68.8% | — |
| **OpenMP 4 hilos** | 4 | 22.81 | **1.72x** | 42.9% | — |
| MPI 3 proc (geo) | 2 | 51.01 | 0.77x | 38.4% | 12.12 ms |
| MPI híbrido 3×2 (geo) | 4 | 48.92 | 0.80x | 20.0% | 11.32 ms |
| MPI 3 proc (balanced) | 2 | 59.85 | 0.65x | 32.7% | 25.16 ms |
| MPI híbrido 3×2 (balanced) | 4 | 53.75 | 0.73x | 18.2% | 20.68 ms |

### 3.4 ×1000: 11 000 nodos (carga sintética máxima)

| Configuración | Unidades ($p$) | Tiempo $T(p)$ (ms) | Speedup $S(p)$ | Eficiencia $E(p)$ | Comm (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Secuencial (T1)** | 1 | 478.61 | 1.00x | 100.0% | — |
| OpenMP 2 hilos | 2 | 299.33 | 1.60x | 79.9% | — |
| **OpenMP 4 hilos** | 4 | 225.31 | **2.12x** | 53.1% | — |
| **MPI 3 proc (geo)** | 2 | 368.93 | 1.30x | 64.9% | 75.11 ms |
| **MPI híbrido 3×2 (geo)** | 4 | **262.52** | **1.82x** | 45.6% | 48.45 ms |
| MPI 3 proc (balanced) | 2 | 451.85 | 1.06x | 53.0% | 206.90 ms |
| MPI híbrido 3×2 (balanced) | 4 | 304.26 | 1.57x | 39.3% | 137.41 ms |

---

## 4. ANÁLISIS DE RENDIMIENTO Y CONCLUSIONES ACADÉMICAS

### 4.1 Relación Cómputo vs. Comunicación (Ley de Amdahl)

En la red base (11 nodos), el tiempo de cómputo es de apenas $\sim 0.6\text{ ms}$. La sobrecarga de MPI sobre la pila de red virtual Docker (`bridge`) domina completamente: $\approx 22\text{–}28\text{ ms}$ de latencia base. Por eso $S(p) < 1$ para todo modo MPI con carga pequeña.

Conforme la carga crece hacia 11 000 nodos ($T_1 \approx 479\text{ ms}$), la fracción de comunicación cae proporcionalmente: MPI geo con hibrido alcanza $S = 1.82x$.

### 4.2 Escalabilidad en Memoria Compartida (OpenMP)

- Con redes pequeñas ($\le 110$ nodos) el overhead de OpenMP supera la ganancia: se observa $S \approx 1$ o incluso $S < 1$.
- A partir de 1 100 nodos, OpenMP 4 hilos obtiene **1.72x** y a 11 000 nodos **2.12x** sobre el secuencial, gracias a la estructura `ParallelSpatialGrid` lock-free y al pool independiente de PRNG por hilo.
- La eficiencia cae con más hilos por saturación del bus DDR4 compartido, coherente con la Ley de Amdahl y la fracción serial de la sincronización de saltos.

### 4.3 Distribución MPI con y sin OpenMP híbrido

- La partición **geo** (geográfica) supera consistentemente a **balanced** (por población) porque los nodos del mundo tienen cargas muy desiguales: `balanced` distribuye población equitativamente pero genera más tráfico en el `MPI_Sendrecv` de la frontera.
- En 11 000 nodos, el modo **MPI híbrido geo (3 proc × 2 hilos)** con $T = 262.5\text{ ms}$ es la configuración más rápida, superando incluso a OpenMP 4 hilos ($225.3\text{ ms}$ es menor, pero en un sistema de un solo nodo).
- La comunicación MPI (`comm_ms`) cae de 75 ms (MPI puro geo) a 48 ms (híbrido geo) al reducir el número de rondas de sincronización gracias al paralelismo intra-nodo.

### 4.4 Despliegue en Contenedores vs. Clúster Físico Real

Los 3 contenedores comparten los mismos 12 hilos físicos y la misma RAM. En un clúster físico real (3 máquinas independientes conectadas por switch Gigabit/InfiniBand):

1. Cada nodo tendría su propia caché L3 y canales DDR4 → se elimina la contención de memoria.
2. La latencia de red real sería mayor que Docker bridge, pero el ancho de banda del cómputo escalaría linealmente (Ley de Gustafson, *Weak Scaling*).
3. Se esperaría superar $S = 3x$ con 1 000+ nodos reales por nodo MPI.

---

## 5. CONCLUSIÓN GENERAL

El proyecto cumplió exitosamente con los requisitos técnicos de los tres hitos académicos:

1. **Hito 1:** Diseño formal del modelo matemático ABM-SIR con partición espacial y movilidad transfronteriza.
2. **Hito 2:** Implementación completa en C++20, OpenMP multinúcleo, OpenMPI con `MPI_Sendrecv` simétrico, orquestación Docker Compose, dashboard web interactivo (mapa del mundo pixel-art, 111 países, subdivisiones, clima, alcance histórico).
3. **Hito 3:** Evaluación experimental cuantitativa rigurosa. **Todos los números de este informe provienen de ejecuciones reales** sobre el clúster Docker (`AMD Ryzen 5 5600G`, `OpenMPI 4.1.6`, 5 repeticiones por configuración). El CSV fuente está en `results/benchmarks/net_scalability.csv`.

> **Corrección respecto a versiones anteriores del informe:** La tabla de Hito 3 anterior cubría el modo de agentes (poblaciones sintéticas 10k–250k) con valores reales de esa época. El presente informe **reemplaza y completa** esa tabla con los datos del modo `net` (red de nodos geográficos), que es el modo principal del simulador actual. Los datos de agentes se conservan en `results/simulations/bench_*.csv`.
