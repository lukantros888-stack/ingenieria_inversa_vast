import argparse
import json
import urllib.error
import urllib.parse
import urllib.request


def consultar_ofertas(gpu_name="RTX 3090", num_gpus=None, limit=64, quiet=False):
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
        "type": "ask",
        "order": [["dph_total", "asc"]],
        "sort_option": {"0": ["dph_total", "asc"]},
        "limit": limit,
        "resource_type": "gpu",
    }

    if num_gpus is not None:
        query_payload["num_gpus"] = {"eq": int(num_gpus)}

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

    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            status_code = response.getcode()
            raw_body = response.read().decode("utf-8")
            data = json.loads(raw_body)

            offers = data.get("offers", [])
            if not quiet:
                filtro_gpus = f"{num_gpus}x " if num_gpus is not None else ""
                print(f"HTTP Status: {status_code} OK")
                print(f"Filtro aplicado: {filtro_gpus}{gpu_name}")
                print(f"Total de ofertas recibidas: {len(offers)} (truncated={data.get('truncated')})\n")

                if offers:
                    header = (
                        f"{'ID':<10} | {'Config':<13} | {'Total ($/h)':<11} | "
                        f"{'$/GPU (/h)':<10} | {'Up/Down (Mbps)':<16} | {'Fiabilidad':<10}"
                    )
                    print(header)
                    print("-" * len(header))
                    for offer in offers:
                        offer_id = offer.get("id", "N/A")
                        gpu = offer.get("gpu_name", "N/A")
                        n_gpus = offer.get("num_gpus") or 1
                        dph_total = float(offer.get("dph_total") or 0.0)
                        dph_per_gpu = dph_total / n_gpus if n_gpus else 0.0
                        inet_up = float(offer.get("inet_up") or 0.0)
                        inet_down = float(offer.get("inet_down") or 0.0)
                        rel_pct = float(offer.get("reliability2") or 0.0) * 100.0

                        config_str = f"{n_gpus}x {gpu}"
                        bw_str = f"{inet_up:.0f} / {inet_down:.0f}"
                        print(
                            f"{offer_id:<10} | {config_str:<13} | ${dph_total:<10.4f} | "
                            f"${dph_per_gpu:<9.4f} | {bw_str:<16} | {rel_pct:>8.2f}%"
                        )
                else:
                    print("No se encontraron máquinas disponibles con esos criterios.")

            return status_code, data

    except urllib.error.HTTPError as e:
        print(f"HTTPError: {e.code} - {e.reason}")
        print(e.read().decode("utf-8", errors="replace"))
        raise
    except urllib.error.URLError as e:
        print(f"URLError: {e.reason}")
        raise


def main():
    parser = argparse.ArgumentParser(
        description="Consulta ofertas de GPUs en Vast.ai ordenadas por precio."
    )
    parser.add_argument(
        "--gpu-name",
        type=str,
        default="RTX 3090",
        help="Nombre de la GPU a buscar (por defecto: 'RTX 3090').",
    )
    parser.add_argument(
        "--num-gpus",
        type=int,
        default=None,
        help="Cantidad exacta de GPUs por máquina (ej. 1, 6).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=64,
        help="Cantidad máxima de ofertas a devolver (por defecto: 64).",
    )
    args = parser.parse_args()

    consultar_ofertas(
        gpu_name=args.gpu_name,
        num_gpus=args.num_gpus,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
