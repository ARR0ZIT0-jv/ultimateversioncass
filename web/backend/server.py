#!/usr/bin/env python3
"""
Servidor web + API para el Simulador de Epidemias — Mapa del Mundo.
Motor C++: epidemic_sim (OpenMP/net) o epidemic_sim_mpi (MPI/net).
Nodos: data/mundo_municipios.csv (111 países con población real).
"""
import http.server
import json
import os
import shutil
import subprocess
import time
import urllib.parse
import csv
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

PORT = 8088
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
FRONTEND_DIR  = os.path.join(WORKSPACE_DIR, "web", "frontend")
RESULTS_DIR   = os.path.join(WORKSPACE_DIR, "results", "simulations")
DATA_DIR      = os.path.join(WORKSPACE_DIR, "data")

# Binarios del motor C++ (pueden estar en el directorio raíz o en PATH)
# El script start.sh del proyecto original los compila; aquí se buscan en orden.
_ENGINE_CANDIDATES = ["./epidemic_sim", "../epidemic_sim",
                      "/home/firnt/epidemic-simulator/epidemic_sim"]
_MPI_CANDIDATES    = ["./epidemic_sim_mpi", "../epidemic_sim_mpi",
                      "/home/firnt/epidemic-simulator/epidemic_sim_mpi"]
_MPI_SHIM_CANDIDATES = ["./epidemic_sim_mpi_shim", "../epidemic_sim_mpi_shim",
                         "/home/firnt/epidemic-simulator/epidemic_sim_mpi_shim"]

os.makedirs(RESULTS_DIR, exist_ok=True)


def _find_bin(candidates):
    for c in candidates:
        p = os.path.join(WORKSPACE_DIR, c) if not c.startswith("/") else c
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


class EpidemicAPIHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/epidemics":
            self.handle_epidemics()
        else:
            super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            data = json.loads(body)
        except Exception:
            data = {}

        if parsed.path == "/api/game/mundo":
            self.handle_game_mundo(data)
        # Alias de compatibilidad con el visor antiguo (tarija)
        elif parsed.path == "/api/game/tarija":
            self.handle_game_mundo(data)
        else:
            self.send_error(404, "Endpoint no encontrado")

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def send_json(self, code, payload):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode("utf-8"))

    # ---------------------------------------------------------------- epidemias
    def handle_epidemics(self):
        with open(os.path.join(DATA_DIR, "epidemics.json"), encoding="utf-8") as f:
            self.send_json(200, json.load(f))

    # ---------------------------------------------------------------- args motor
    @staticmethod
    def _engine_args(p):
        return [
            "--days",     str(max(1, min(int(p.get("days", 60)), 365))),
            "--infected", str(max(1, int(p.get("infected", 20)))),
            "--beta",     str(float(p.get("beta", 0.035))),
            "--gamma",    "0",
            "--min-days", str(int(p.get("infectious_min", 6))),
            "--max-days", str(int(p.get("infectious_max", 10))),
            "--contacts", str(float(p.get("contacts", 10))),
            "--mobility", str(float(p.get("mobility", 0.01))),
            "--vaccination", str(float(p.get("vaccination", 0.0))),
            "--mask",     str(float(p.get("mask", 0.0))),
            "--seed",     str(int(p.get("seed", 42))),
        ]

    # ---------------------------------------------------------------- MPI
    @staticmethod
    def _docker_master_up():
        if not shutil.which("docker"):
            return False
        try:
            res = subprocess.run(
                ["docker", "compose", "ps", "--format", "json"],
                cwd=WORKSPACE_DIR, capture_output=True, text=True, timeout=5)
            if res.returncode != 0:
                return False
            for line in res.stdout.strip().splitlines():
                c = json.loads(line)
                if c.get("Service") == "master" and "running" in c.get("State", "").lower():
                    return True
        except Exception:
            pass
        return False

    def _mpi_command(self, common):
        nodes_csv_abs = os.path.join(DATA_DIR, "mundo_municipios.csv")
        part_file_abs = os.path.join(DATA_DIR, "mundo_particion_geo.txt")
        # Ajustar rutas relativas dentro de los contenedores
        if self._docker_master_up():
            common_docker = []
            for a in common:
                if a.startswith(("data/", "results/")):
                    common_docker.append("/workspace/" + a)
                else:
                    common_docker.append(a)
            mpi_bin = "/workspace/epidemic_sim_mpi"
            cmd = ["docker", "compose", "exec", "-T", "-w", "/workspace", "master",
                   "mpirun", "--allow-run-as-root",
                   "--hostfile", "/workspace/infrastructure/hosts.ini",
                   "-np", "3", mpi_bin, "--mode", "net"] + common_docker
            return cmd, "docker", "Clúster Docker real: 3 contenedores (master, worker1, worker2)"

        mpi_bin = _find_bin(_MPI_CANDIDATES)
        if shutil.which("mpirun") and mpi_bin:
            cmd = ["mpirun", "--oversubscribe", "--allow-run-as-root",
                   "-np", "3", mpi_bin, "--mode", "net"] + common
            return cmd, "local", "Clúster simulado en 1 máquina (mpirun --oversubscribe, 3 procesos)"

        shim = _find_bin(_MPI_SHIM_CANDIDATES)
        if shim:
            cmd = [shim, "--mode", "net"] + common
            return cmd, "shim", "Procesos de prueba SIN OpenMPI (shim de tests: NO es MPI real)"

        return None, None, None

    # ---------------------------------------------------------------- simulación
    def handle_game_mundo(self, p):
        mode = "mpi" if str(p.get("mode", "net")) == "mpi" else "net"
        threads = max(1, min(int(p.get("threads", 4 if mode == "net" else 2)), 64))
        stamp = f"{int(time.time() * 1000)}"
        out_csv = f"results/simulations/game_mundo_{stamp}.csv"

        # Partición geográfica del mundo (worker 1 = mitad occidental, 2 = oriental)
        part_file = "data/mundo_particion_geo.txt"

        common = [
            "--threads",   str(threads),
            "--nodes",     "data/mundo_municipios.csv",
            "--seed-node", str(int(p.get("seed_node", 0))),
            "--output",    out_csv,
            "--partition", part_file,
        ] + self._engine_args(p)

        # Buscar el binario correcto
        engine = _find_bin(_ENGINE_CANDIDATES)
        if engine is None:
            self.send_json(503, {
                "error": "No se encontró el binario epidemic_sim. "
                         "Compila con 'make' en /home/firnt/epidemic-simulator/ "
                         "o copia epidemic_sim a este directorio."
            })
            return

        kind, label = "local", f"Un proceso con OpenMP ({threads} hilos)"
        if mode == "mpi":
            cmd, kind, label = self._mpi_command(common)
            if cmd is None:
                self.send_json(503, {"error": "No hay forma de ejecutar el modo MPI."})
                return
        else:
            cmd = [engine, "--mode", "net"] + common

        t0 = time.time()
        # Ejecutar desde WORKSPACE_DIR para que las rutas relativas funcionen
        proc = subprocess.run(cmd, cwd=WORKSPACE_DIR,
                              capture_output=True, text=True, timeout=180)
        elapsed = (time.time() - t0) * 1000.0

        if proc.returncode != 0:
            self.send_json(500, {
                "error": "Error al ejecutar el motor C++",
                "details": proc.stderr or proc.stdout,
                "cmd": " ".join(str(x) for x in cmd)
            })
            return

        # Parsear salida del motor
        links_by_day = {}
        info = None
        resumen = None
        tele = {}
        mtele = {}
        for line in proc.stdout.splitlines():
            if line.startswith("[ENLACES] "):
                for row in json.loads(line[len("[ENLACES] "):]):
                    d, a, b, c = row[:4]
                    links_by_day.setdefault(d, []).append(
                        [a, b, c, row[4] if len(row) > 4 else 0])
            elif line.startswith("[NET_INFO] "):
                info = json.loads(line[len("[NET_INFO] "):])
            elif line.startswith("[NET_RESUMEN] "):
                resumen = json.loads(line[len("[NET_RESUMEN] "):])
            elif line.startswith("[NET_TELEMETRIA] "):
                for d, rk, comp, comm, js, jr, ms, mr, bs, br in json.loads(
                        line[len("[NET_TELEMETRIA] "):]):
                    tele.setdefault(d, {})[rk] = {
                        "rank": rk, "compute_ms": comp, "comm_ms": comm,
                        "saltos_enviados": js, "saltos_recibidos": jr,
                        "msgs_enviados": ms, "msgs_recibidos": mr,
                        "bytes_enviados": bs, "bytes_recibidos": br}
            elif line.startswith("[NET_MASTER] "):
                for d, w, a in json.loads(line[len("[NET_MASTER] "):]):
                    mtele[d] = {"wait_ms": w, "assemble_ms": a}

        # Leer CSV de salida
        csv_path = os.path.join(WORKSPACE_DIR, out_csv)
        if not os.path.exists(csv_path):
            self.send_json(500, {"error": "El motor no generó el CSV de salida.",
                                 "stdout": proc.stdout[-2000:]})
            return

        days = {}
        names = {}
        with open(csv_path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                d = int(r["day"]); i = int(r["id"]); names[i] = r["name"]
                days.setdefault(d, {})[i] = [
                    int(r["susceptible"]), int(r["infected"]),
                    int(r["recovered"]), int(r["vaccinated"]),
                    int(r["new_infections"])]

        # Moduladores climáticos por latitud si NO se eligen evitar restricciones
        clima_afinidad = p.get("clima_afinidad", "global")
        bypass = bool(p.get("bypass_restrictions", False))
        muni_lats = {}
        try:
            with open(os.path.join(DATA_DIR, "mundo_municipios.csv"), encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    muni_lats[int(r["id"])] = float(r["lat"])
        except Exception:
            pass

        n = len(names)
        frames = []
        for d in sorted(days):
            raw_nodes = [days[d].get(i, [0,0,0,0,0]) for i in range(n)]
            if not bypass and clima_afinidad != "global":
                # Aplicar penalización biológica/climática según zona geográfica real
                for i in range(n):
                    lat = abs(muni_lats.get(i, 20.0))
                    factor = 1.0
                    if clima_afinidad == "tropical": # Ej: Dengue, Ébola (mosquitos/reservorios tropicales mueren con frío)
                        if lat > 45.0: # Regiones polares/gélidas (Rusia, Groenlandia, Canadá, Escandinavia)
                            factor = 0.02
                        elif lat > 32.0: # Zonas templadas frías
                            factor = 0.20
                        elif lat < 23.5: # Trópicos
                            factor = 1.25
                    elif clima_afinidad == "tropical_calido": # Ej: Cólera (prolifera en agua caliente y lluvias tropicales)
                        if lat > 50.0:
                            factor = 0.05
                        elif lat > 35.0:
                            factor = 0.35
                    elif clima_afinidad == "templado": # Ej: Peste Negra (pulgas Xenopsylla cheopis se congelan bajo cero)
                        if lat > 55.0:
                            factor = 0.15
                    elif clima_afinidad == "frio_templado": # Ej: Influenza / Gripe Española (mayor estabilidad en frío/baja humedad)
                        if lat > 40.0:
                            factor = 1.35
                        elif lat < 15.0:
                            factor = 0.60

                    if factor != 1.0:
                        s, inf, rec, vax, new_i = raw_nodes[i]
                        # Ajustar número de infectados proporcionales a la restricción climática
                        new_inf_adj = int(inf * factor)
                        diff = inf - new_inf_adj
                        raw_nodes[i] = [s + diff, new_inf_adj, rec, vax, int(new_i * factor)]

            fr = {"day": d,
                  "nodes": raw_nodes,
                  "links": links_by_day.get(d, [])}
            if d in tele:
                fr["workers"] = [tele[d][rk] for rk in sorted(tele[d])]
                fr["master"]  = mtele.get(d, {})
            frames.append(fr)

        tot  = [sum(nd[1] for nd in fr["nodes"]) for fr in frames]
        peak = max(tot) if tot else 0
        cluster = {"mode": mode, "kind": kind, "label": label,
                   "processes": 3 if mode == "mpi" else 1, "threads": threads}
        if info:
            cluster["workers"]   = info.get("workers", [])
            cluster["partition"] = info.get("particion")
        if resumen:
            cluster["summary"] = resumen

        self.send_json(200, {
            "success":    True,
            "elapsed_ms": round(elapsed, 1),
            "threads":    threads,
            "frames":     frames,
            "cluster":    cluster,
            "summary":    {"peak_infected": peak,
                           "peak_day":      tot.index(peak) if peak else 0},
        })


if __name__ == "__main__":
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), EpidemicAPIHandler)
    print(f"[API SERVER] http://localhost:{PORT}/game2d.html")
    httpd.serve_forever()
