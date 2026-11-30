#!/usr/bin/env python3
"""
Generador de tablas LaTeX y Markdown a partir de results/benchmarks/net_scalability.csv
Uso: python3 scripts/make_report_tables.py
"""
import csv
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CSV_PATH = os.path.join(ROOT, "results", "benchmarks", "net_scalability.csv")
TEX_OUT = os.path.join(ROOT, "results", "benchmarks", "table_net_scalability.tex")
MD_OUT = os.path.join(ROOT, "results", "benchmarks", "table_net_scalability.md")

def main():
    if not os.path.exists(CSV_PATH):
        print(f"[ERROR] No se encuentra {CSV_PATH}. Corre primero ./scripts/benchmark.sh")
        return

    rows = []
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)

    # 1. Generar tabla LaTeX
    tex_lines = [
        r"\begin{table*}[htbp]",
        r"\centering",
        r"\caption{Evaluación Empírica del Rendimiento en Modo Net (Escalabilidad y Comunicación)}",
        r"\label{tab:net_scalability}",
        r"\begin{tabular}{r l c c c r c c r}",
        r"\hline",
        r"\textbf{Nodos} & \textbf{Configuración} & \textbf{Proc.} & \textbf{Hilos} & \textbf{Unidades ($p$)} & \textbf{Tiempo $T(p)$ (ms)} & \textbf{Speedup $S(p)$} & \textbf{Eficiencia $E(p)$} & \textbf{Comm (ms)} \\",
        r"\hline"
    ]

    last_rep = None
    for r in rows:
        rep = r["replicas"]
        nodos = int(rep) * 11
        if last_rep is not None and last_rep != rep:
            tex_lines.append(r"\hline")
        last_rep = rep

        cfg = r["config"].replace("_", r"\_").replace("&", r"\&")
        procs = r["procesos"]
        hilos = r["hilos"]
        p_units = r["unidades_p"]
        tiempo = f"{float(r['mediana_total_ms']):.2f}"
        sp = f"{float(r['speedup']):.2f}x" if r["speedup"] else "-"
        eff = f"{float(r['eficiencia_pct']):.1f}\\%" if r["eficiencia_pct"] else "-"
        comm = f"{float(r['comm_ms']):.2f}" if r["comm_ms"] else "-"

        tex_lines.append(
            f"{nodos} & {cfg} & {procs} & {hilos} & {p_units} & {tiempo} & {sp} & {eff} & {comm} \\\\"
        )

    tex_lines.extend([
        r"\hline",
        r"\end{tabular}",
        r"\end{table*}"
    ])

    with open(TEX_OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(tex_lines) + "\n")
    print(f"[OK] Tabla LaTeX guardada en: {TEX_OUT}")

    # 2. Generar tabla Markdown
    md_lines = [
        "| Nodos | Configuración | Procesos | Hilos | Unidades ($p$) | Tiempo Real $T(p)$ (ms) | Speedup $S(p)$ | Eficiencia $E(p)$ | Comm Master (ms) |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |"
    ]
    for r in rows:
        nodos = int(r["replicas"]) * 11
        cfg = r["config"]
        procs = r["procesos"]
        hilos = r["hilos"]
        p_units = r["unidades_p"]
        tiempo = f"{float(r['mediana_total_ms']):.2f} ms"
        sp = f"{float(r['speedup']):.2f}x" if r["speedup"] else "-"
        eff = f"{float(r['eficiencia_pct']):.1f}%" if r["eficiencia_pct"] else "-"
        comm = f"{float(r['comm_ms']):.2f} ms" if r["comm_ms"] else "-"
        md_lines.append(f"| **{nodos}** | {cfg} | {procs} | {hilos} | {p_units} | {tiempo} | {sp} | {eff} | {comm} |")

    with open(MD_OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")
    print(f"[OK] Tabla Markdown guardada en: {MD_OUT}")

if __name__ == "__main__":
    main()
