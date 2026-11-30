| Nodos | Configuración | Procesos | Hilos | Unidades ($p$) | Tiempo Real $T(p)$ (ms) | Speedup $S(p)$ | Eficiencia $E(p)$ | Comm Master (ms) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **11** | Secuencial (T1) | 1 | 1 | 1 | 2.82 ms | 1.00x | 100.0% | - |
| **11** | OpenMP 2 hilos | 1 | 2 | 2 | 2.96 ms | 0.95x | 47.6% | - |
| **11** | OpenMP 4 hilos | 1 | 4 | 4 | 3.15 ms | 0.90x | 22.4% | - |
| **11** | MPI 3 proc (geo) | 3 | 1 | 2 | 25.12 ms | 0.11x | 5.6% | 6.73 ms |
| **11** | MPI 3 proc + OpenMP 2 (hibrido, geo) | 3 | 2 | 4 | 27.46 ms | 0.10x | 2.6% | 8.14 ms |
| **11** | MPI 3 proc (balanced) | 3 | 1 | 2 | 22.79 ms | 0.12x | 6.2% | 5.60 ms |
| **11** | MPI 3 proc + OpenMP 2 (hibrido, balanced) | 3 | 2 | 4 | 28.27 ms | 0.10x | 2.5% | 12.54 ms |
| **110** | Secuencial (T1) | 1 | 1 | 1 | 5.94 ms | 1.00x | 100.0% | - |
| **110** | OpenMP 2 hilos | 1 | 2 | 2 | 5.14 ms | 1.16x | 57.8% | - |
| **110** | OpenMP 4 hilos | 1 | 4 | 4 | 5.57 ms | 1.07x | 26.7% | - |
| **110** | MPI 3 proc (geo) | 3 | 1 | 2 | 24.77 ms | 0.24x | 12.0% | 4.98 ms |
| **110** | MPI 3 proc + OpenMP 2 (hibrido, geo) | 3 | 2 | 4 | 27.53 ms | 0.22x | 5.4% | 6.78 ms |
| **110** | MPI 3 proc (balanced) | 3 | 1 | 2 | 27.24 ms | 0.22x | 10.9% | 6.08 ms |
| **110** | MPI 3 proc + OpenMP 2 (hibrido, balanced) | 3 | 2 | 4 | 31.79 ms | 0.19x | 4.7% | 18.95 ms |
| **1100** | Secuencial (T1) | 1 | 1 | 1 | 39.16 ms | 1.00x | 100.0% | - |
| **1100** | OpenMP 2 hilos | 1 | 2 | 2 | 28.47 ms | 1.38x | 68.8% | - |
| **1100** | OpenMP 4 hilos | 1 | 4 | 4 | 22.81 ms | 1.72x | 42.9% | - |
| **1100** | MPI 3 proc (geo) | 3 | 1 | 2 | 51.01 ms | 0.77x | 38.4% | 12.12 ms |
| **1100** | MPI 3 proc + OpenMP 2 (hibrido, geo) | 3 | 2 | 4 | 48.92 ms | 0.80x | 20.0% | 11.32 ms |
| **1100** | MPI 3 proc (balanced) | 3 | 1 | 2 | 59.85 ms | 0.65x | 32.7% | 25.16 ms |
| **1100** | MPI 3 proc + OpenMP 2 (hibrido, balanced) | 3 | 2 | 4 | 53.75 ms | 0.73x | 18.2% | 20.68 ms |
| **11000** | Secuencial (T1) | 1 | 1 | 1 | 478.61 ms | 1.00x | 100.0% | - |
| **11000** | OpenMP 2 hilos | 1 | 2 | 2 | 299.33 ms | 1.60x | 79.9% | - |
| **11000** | OpenMP 4 hilos | 1 | 4 | 4 | 225.31 ms | 2.12x | 53.1% | - |
| **11000** | MPI 3 proc (geo) | 3 | 1 | 2 | 368.93 ms | 1.30x | 64.9% | 75.11 ms |
| **11000** | MPI 3 proc + OpenMP 2 (hibrido, geo) | 3 | 2 | 4 | 262.52 ms | 1.82x | 45.6% | 48.45 ms |
| **11000** | MPI 3 proc (balanced) | 3 | 1 | 2 | 451.85 ms | 1.06x | 53.0% | 206.90 ms |
| **11000** | MPI 3 proc + OpenMP 2 (hibrido, balanced) | 3 | 2 | 4 | 304.26 ms | 1.57x | 39.3% | 137.41 ms |
