import csv
from datetime import datetime, timezone
import json
import os
import statistics
import urllib.error
import urllib.parse
import urllib.request


def obtener_ofertas_vast(gpu_name="RTX 3090", num_gpus=1, limit=128):
    base_url = "https://cloud.vast.ai/api/v0/bundles/"

    query_payload = {
        "cpu_arch": {"in": ["amd64", "arm64"]},
        "disk_space": {"gte": 16},
        "allocated_storage": 16,
        "duration": {"gte": 604800},
        "rentable": {"eq": True},
        "verified": {"eq": True},
        "reliability2": {"gte": 0.9},
        "gpu_name": {"eq": gpu_name},
        "num_gpus": {"eq": int(num_gpus)},
        "type": "ask",
        "order": [["dph_total", "asc"]],
        "sort_option": {"0": ["dph_total", "asc"]},
        "limit": limit,
        "resource_type": "gpu",
    }

    q_str = json.dumps(query_payload, separators=(",", ":"))
    encoded_q = urllib.parse.quote(q_str)
    full_url = f"{base_url}?q={encoded_q}"

    headers = {
        "Accept": "application/json",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/130.0.0.0 Safari/537.36"
        ),
    }

    req = urllib.request.Request(full_url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=20) as response:
        raw_body = response.read().decode("utf-8")
        data = json.loads(raw_body)
        return data.get("offers", [])


def calcular_estadisticas(offers, num_gpus):
    precios_totales = [
        float(o["dph_total"])
        for o in offers
        if o.get("dph_total") is not None
    ]
    if not precios_totales:
        return {
            "count": 0,
            "min_total": 0.0,
            "avg_total": 0.0,
            "median_total": 0.0,
            "min_per_gpu": 0.0,
            "avg_per_gpu": 0.0,
            "median_per_gpu": 0.0,
        }

    min_t = min(precios_totales)
    avg_t = statistics.mean(precios_totales)
    med_t = statistics.median(precios_totales)

    return {
        "count": len(precios_totales),
        "min_total": round(min_t, 4),
        "avg_total": round(avg_t, 4),
        "median_total": round(med_t, 4),
        "min_per_gpu": round(min_t / num_gpus, 4),
        "avg_per_gpu": round(avg_t / num_gpus, 4),
        "median_per_gpu": round(med_t / num_gpus, 4),
    }


def registrar_mercado(gpu_name="RTX 3090", csv_path=None):
    if csv_path is None:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        csv_path = os.path.join(base_dir, "docs", "historial_precios.csv")

    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")

    ofertas_1x = obtener_ofertas_vast(gpu_name=gpu_name, num_gpus=1)
    ofertas_6x = obtener_ofertas_vast(gpu_name=gpu_name, num_gpus=6)

    stats_1x = calcular_estadisticas(ofertas_1x, num_gpus=1)
    stats_6x = calcular_estadisticas(ofertas_6x, num_gpus=6)

    row = {
        "timestamp": now_iso,
        "gpu_name": gpu_name,
        "1x_ofertas_disponibles": stats_1x["count"],
        "1x_precio_min_usd_h": stats_1x["min_total"],
        "1x_precio_promedio_usd_h": stats_1x["avg_total"],
        "1x_precio_mediano_usd_h": stats_1x["median_total"],
        "6x_ofertas_disponibles": stats_6x["count"],
        "6x_precio_total_min_usd_h": stats_6x["min_total"],
        "6x_precio_total_promedio_usd_h": stats_6x["avg_total"],
        "6x_precio_total_mediano_usd_h": stats_6x["median_total"],
        "6x_precio_por_gpu_min_usd_h": stats_6x["min_per_gpu"],
        "6x_precio_por_gpu_promedio_usd_h": stats_6x["avg_per_gpu"],
        "6x_precio_por_gpu_mediano_usd_h": stats_6x["median_per_gpu"],
    }

    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    file_exists = os.path.exists(csv_path) and os.path.getsize(csv_path) > 0

    with open(csv_path, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)

    print(f"Snapshot de mercado registrado exitosamente en: {csv_path}")
    print(f"Fecha y hora: {now_iso}\n")
    print(
        f"[1x {gpu_name}] Ofertas disponibles: {stats_1x['count']} | "
        f"Mín: ${stats_1x['min_total']:.4f}/h | "
        f"Prom: ${stats_1x['avg_total']:.4f}/h | "
        f"Mediana: ${stats_1x['median_total']:.4f}/h"
    )
    print(
        f"[6x {gpu_name}] Ofertas disponibles: {stats_6x['count']} | "
        f"Total Mín: ${stats_6x['min_total']:.4f}/h (${stats_6x['min_per_gpu']:.4f}/GPU) | "
        f"Total Prom: ${stats_6x['avg_total']:.4f}/h (${stats_6x['avg_per_gpu']:.4f}/GPU) | "
        f"Total Mediana: ${stats_6x['median_total']:.4f}/h (${stats_6x['median_per_gpu']:.4f}/GPU)"
    )


if __name__ == "__main__":
    registrar_mercado()
