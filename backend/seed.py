"""Script de carga inicial (seed) con 15 ofertas variadas de GPUs y 4 plantillas Docker."""

import argparse
from pathlib import Path
import sys

# Permite ejecutar tanto `python backend/seed.py` como `python seed.py` desde backend/
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy.orm import Session

from backend.auth import generate_api_key, hash_password
from backend.database import Base, SessionLocal, engine, ensure_schema_migrations
from backend.models import BillingTransaction, Instance, Machine, Offer, Template, User


TEMPLATES_SEED = [
    {
        "slug": "pytorch-jupyter",
        "name": "PyTorch 2.4 + JupyterLab",
        "description": "Entorno completo con PyTorch 2.4.1, CUDA 12.4, cuDNN 9 y JupyterLab listo para entrenamiento e investigación.",
        "docker_image": "pytorch/pytorch",
        "tag": "2.4.1-cuda12.4-cudnn9-runtime",
        "default_disk_gb": 32.0,
        "recommended_ports": "22,8888",
        "env_defaults": "JUPYTER_ENABLE_LAB=yes",
        "onstart_cmd": "jupyter lab --ip=0.0.0.0 --port=8888 --no-browser",
        "runtype": "jupyter",
        "category": "Deep Learning",
    },
    {
        "slug": "tensorflow-gpu",
        "name": "TensorFlow 2.17 GPU",
        "description": "Stack oficial de TensorFlow 2.17 con soporte cuDNN, Keras 3 y Jupyter Notebook preconfigurado.",
        "docker_image": "tensorflow/tensorflow",
        "tag": "2.17.0-gpu-jupyter",
        "default_disk_gb": 40.0,
        "recommended_ports": "22,8888",
        "env_defaults": "TF_FORCE_GPU_ALLOW_GROWTH=true",
        "onstart_cmd": "jupyter notebook --ip=0.0.0.0 --port=8888 --allow-root",
        "runtype": "jupyter",
        "category": "Deep Learning",
    },
    {
        "slug": "comfyui-ollama",
        "name": "ComfyUI / Ollama AI Studio",
        "description": "Suite multimodal con ComfyUI para generación de imágenes/video y servidor local Ollama para LLMs.",
        "docker_image": "computegrid/comfyui-ollama",
        "tag": "cuda12.4",
        "default_disk_gb": 64.0,
        "recommended_ports": "22,8188,11434",
        "env_defaults": "OLLAMA_HOST=0.0.0.0:11434",
        "onstart_cmd": "ollama serve & python3 /workspace/ComfyUI/main.py --listen 0.0.0.0 --port 8188",
        "runtype": "jupyter",
        "category": "Generative AI / LLMs",
    },
    {
        "slug": "ubuntu-cuda-base",
        "name": "Ubuntu Base (CUDA 12.4 SSH)",
        "description": "Imagen limpia Ubuntu 22.04 con toolkit CUDA 12.4, compiladores nvcc, gcc y acceso directo por SSH.",
        "docker_image": "nvidia/cuda",
        "tag": "12.4.1-devel-ubuntu22.04",
        "default_disk_gb": 24.0,
        "recommended_ports": "22",
        "env_defaults": "NVIDIA_VISIBLE_DEVICES=all",
        "onstart_cmd": "/usr/sbin/sshd -D",
        "runtype": "ssh",
        "category": "Ubuntu Base",
    },
]


# 15 ofertas variadas de GPUs: 5x RTX 3090, 5x RTX 4090, 5x A100
OFFERS_SEED = [
    # --- 5 ofertas RTX 3090 (24 GB VRAM) ---
    {
        "owner": "datacenter_host",
        "hostname": "cg-us-east-3090-01",
        "gpu_name": "RTX 3090",
        "num_gpus": 1,
        "gpu_ram_mb": 24576,
        "cpu_name": "AMD Ryzen 9 5950X",
        "cpu_cores": 16,
        "cpu_ram_mb": 65536,
        "disk_space_gb": 480.0,
        "inet_up_mbps": 920.0,
        "inet_down_mbps": 950.0,
        "geolocation": "US-East",
        "cuda_version": 12.4,
        "reliability": 0.982,
        "verified": True,
        "dph_base": 0.18,
        "storage_cost_gb_month": 0.12,
    },
    {
        "owner": "demo",
        "hostname": "cg-ar-bue-3090-02",
        "gpu_name": "RTX 3090",
        "num_gpus": 1,
        "gpu_ram_mb": 24576,
        "cpu_name": "Intel Xeon E5-2697 v4",
        "cpu_cores": 24,
        "cpu_ram_mb": 65536,
        "disk_space_gb": 350.0,
        "inet_up_mbps": 500.0,
        "inet_down_mbps": 600.0,
        "geolocation": "AR-BuenosAires",
        "cuda_version": 12.2,
        "reliability": 0.955,
        "verified": True,
        "dph_base": 0.21,
        "storage_cost_gb_month": 0.14,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-eu-de-3090-03",
        "gpu_name": "RTX 3090",
        "num_gpus": 2,
        "gpu_ram_mb": 24576,
        "cpu_name": "AMD EPYC 7402P",
        "cpu_cores": 32,
        "cpu_ram_mb": 131072,
        "disk_space_gb": 960.0,
        "inet_up_mbps": 1800.0,
        "inet_down_mbps": 2100.0,
        "geolocation": "DE-Frankfurt",
        "cuda_version": 12.4,
        "reliability": 0.991,
        "verified": True,
        "dph_base": 0.39,
        "storage_cost_gb_month": 0.15,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-eu-nl-3090-04",
        "gpu_name": "RTX 3090",
        "num_gpus": 4,
        "gpu_ram_mb": 24576,
        "cpu_name": "AMD EPYC 7543P",
        "cpu_cores": 64,
        "cpu_ram_mb": 262144,
        "disk_space_gb": 1800.0,
        "inet_up_mbps": 2400.0,
        "inet_down_mbps": 2800.0,
        "geolocation": "NL-Amsterdam",
        "cuda_version": 12.4,
        "reliability": 0.994,
        "verified": True,
        "dph_base": 0.78,
        "storage_cost_gb_month": 0.15,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-ca-qc-3090-05",
        "gpu_name": "RTX 3090",
        "num_gpus": 6,
        "gpu_ram_mb": 24576,
        "cpu_name": "Dual Intel Xeon Gold 6248",
        "cpu_cores": 80,
        "cpu_ram_mb": 393216,
        "disk_space_gb": 2400.0,
        "inet_up_mbps": 4500.0,
        "inet_down_mbps": 5000.0,
        "geolocation": "CA-Montreal",
        "cuda_version": 12.4,
        "reliability": 0.996,
        "verified": True,
        "dph_base": 1.14,
        "storage_cost_gb_month": 0.14,
    },
    # --- 5 ofertas RTX 4090 (24 GB VRAM) ---
    {
        "owner": "datacenter_host",
        "hostname": "cg-us-west-4090-01",
        "gpu_name": "RTX 4090",
        "num_gpus": 1,
        "gpu_ram_mb": 24576,
        "cpu_name": "AMD Ryzen 9 7950X",
        "cpu_cores": 32,
        "cpu_ram_mb": 131072,
        "disk_space_gb": 800.0,
        "inet_up_mbps": 1500.0,
        "inet_down_mbps": 2200.0,
        "geolocation": "US-West",
        "cuda_version": 12.4,
        "reliability": 0.992,
        "verified": True,
        "dph_base": 0.34,
        "storage_cost_gb_month": 0.15,
    },
    {
        "owner": "demo",
        "hostname": "cg-eu-fi-4090-02",
        "gpu_name": "RTX 4090",
        "num_gpus": 1,
        "gpu_ram_mb": 24576,
        "cpu_name": "Intel Core i9-13900K",
        "cpu_cores": 24,
        "cpu_ram_mb": 65536,
        "disk_space_gb": 600.0,
        "inet_up_mbps": 980.0,
        "inet_down_mbps": 1000.0,
        "geolocation": "FI-Helsinki",
        "cuda_version": 12.4,
        "reliability": 0.978,
        "verified": False,
        "dph_base": 0.31,
        "storage_cost_gb_month": 0.12,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-eu-fr-4090-03",
        "gpu_name": "RTX 4090",
        "num_gpus": 2,
        "gpu_ram_mb": 24576,
        "cpu_name": "AMD EPYC 9354P",
        "cpu_cores": 64,
        "cpu_ram_mb": 262144,
        "disk_space_gb": 1500.0,
        "inet_up_mbps": 3200.0,
        "inet_down_mbps": 3500.0,
        "geolocation": "FR-Paris",
        "cuda_version": 12.4,
        "reliability": 0.995,
        "verified": True,
        "dph_base": 0.72,
        "storage_cost_gb_month": 0.16,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-eu-gb-4090-04",
        "gpu_name": "RTX 4090",
        "num_gpus": 4,
        "gpu_ram_mb": 24576,
        "cpu_name": "AMD EPYC 9554P",
        "cpu_cores": 96,
        "cpu_ram_mb": 393216,
        "disk_space_gb": 2200.0,
        "inet_up_mbps": 5000.0,
        "inet_down_mbps": 5000.0,
        "geolocation": "UK-London",
        "cuda_version": 12.4,
        "reliability": 0.997,
        "verified": True,
        "dph_base": 1.48,
        "storage_cost_gb_month": 0.16,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-ap-jp-4090-05",
        "gpu_name": "RTX 4090",
        "num_gpus": 8,
        "gpu_ram_mb": 24576,
        "cpu_name": "Dual AMD EPYC 9654",
        "cpu_cores": 128,
        "cpu_ram_mb": 524288,
        "disk_space_gb": 4000.0,
        "inet_up_mbps": 8200.0,
        "inet_down_mbps": 9000.0,
        "geolocation": "JP-Tokyo",
        "cuda_version": 12.6,
        "reliability": 0.998,
        "verified": True,
        "dph_base": 2.88,
        "storage_cost_gb_month": 0.18,
    },
    # --- 5 ofertas A100 (80 GB VRAM) ---
    {
        "owner": "datacenter_host",
        "hostname": "cg-us-va-a100-01",
        "gpu_name": "A100 80GB",
        "num_gpus": 1,
        "gpu_ram_mb": 81920,
        "cpu_name": "AMD EPYC 7763",
        "cpu_cores": 32,
        "cpu_ram_mb": 262144,
        "disk_space_gb": 1200.0,
        "inet_up_mbps": 5000.0,
        "inet_down_mbps": 5000.0,
        "geolocation": "US-Virginia",
        "cuda_version": 12.4,
        "reliability": 0.996,
        "verified": True,
        "dph_base": 1.19,
        "storage_cost_gb_month": 0.18,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-eu-is-a100-02",
        "gpu_name": "A100 80GB",
        "num_gpus": 1,
        "gpu_ram_mb": 81920,
        "cpu_name": "AMD EPYC 7543",
        "cpu_cores": 32,
        "cpu_ram_mb": 196608,
        "disk_space_gb": 1000.0,
        "inet_up_mbps": 4200.0,
        "inet_down_mbps": 4500.0,
        "geolocation": "IS-Reykjavik",
        "cuda_version": 12.4,
        "reliability": 0.994,
        "verified": True,
        "dph_base": 1.09,
        "storage_cost_gb_month": 0.15,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-us-tx-a100-03",
        "gpu_name": "A100 80GB",
        "num_gpus": 2,
        "gpu_ram_mb": 81920,
        "cpu_name": "AMD EPYC 7763",
        "cpu_cores": 64,
        "cpu_ram_mb": 524288,
        "disk_space_gb": 2400.0,
        "inet_up_mbps": 8000.0,
        "inet_down_mbps": 8500.0,
        "geolocation": "US-Texas",
        "cuda_version": 12.4,
        "reliability": 0.998,
        "verified": True,
        "dph_base": 2.32,
        "storage_cost_gb_month": 0.18,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-eu-se-a100-04",
        "gpu_name": "A100 80GB",
        "num_gpus": 4,
        "gpu_ram_mb": 81920,
        "cpu_name": "Dual AMD EPYC 7763",
        "cpu_cores": 96,
        "cpu_ram_mb": 786432,
        "disk_space_gb": 4800.0,
        "inet_up_mbps": 10000.0,
        "inet_down_mbps": 10000.0,
        "geolocation": "SE-Stockholm",
        "cuda_version": 12.4,
        "reliability": 0.999,
        "verified": True,
        "dph_base": 4.68,
        "storage_cost_gb_month": 0.18,
    },
    {
        "owner": "datacenter_host",
        "hostname": "cg-us-ca-a100-05",
        "gpu_name": "A100 80GB",
        "num_gpus": 8,
        "gpu_ram_mb": 81920,
        "cpu_name": "Dual AMD EPYC 7763",
        "cpu_cores": 128,
        "cpu_ram_mb": 1048576,
        "disk_space_gb": 8000.0,
        "inet_up_mbps": 10000.0,
        "inet_down_mbps": 10000.0,
        "geolocation": "US-California",
        "cuda_version": 12.6,
        "reliability": 0.999,
        "verified": True,
        "dph_base": 9.36,
        "storage_cost_gb_month": 0.20,
    },
]


def seed_database(db: Session, reset: bool = False) -> dict:
    """Puebla la base SQLite con usuarios demo, 3 plantillas Docker y 15 ofertas de GPU."""
    if reset:
        db.query(BillingTransaction).delete()
        db.query(Instance).delete()
        db.query(Offer).delete()
        db.query(Machine).delete()
        db.query(Template).delete()
        db.query(User).delete()
        db.commit()

    if db.query(Offer).count() > 0 and db.query(Template).count() > 0:
        return {"seeded": False, "offers": db.query(Offer).count(), "templates": db.query(Template).count()}

    demo_user = db.query(User).filter(User.username == "demo").first()
    if not demo_user:
        demo_user = User(
            username="demo",
            email="demo@computegrid.edu",
            password_hash=hash_password("demo1234"),
            api_key=generate_api_key(),
            credit=25.0,
            total_spend=0.0,
            is_host=True,
        )
        db.add(demo_user)
        db.flush()
        db.add(
            BillingTransaction(
                user_id=demo_user.id,
                kind="topup",
                amount=25.0,
                balance_after=25.0,
                description="Crédito inicial de bienvenida (Cuenta Demo)",
            )
        )

    host_user = db.query(User).filter(User.username == "datacenter_host").first()
    if not host_user:
        host_user = User(
            username="datacenter_host",
            email="host@computegrid.edu",
            password_hash=hash_password("host1234"),
            api_key=generate_api_key(),
            credit=100.0,
            total_spend=0.0,
            is_host=True,
        )
        db.add(host_user)
        db.flush()

    owners_map = {"demo": demo_user, "datacenter_host": host_user}

    for tpl_data in TEMPLATES_SEED:
        existing_tpl = db.query(Template).filter(Template.slug == tpl_data["slug"]).first()
        if not existing_tpl:
            db.add(Template(**tpl_data))

    for idx, item in enumerate(OFFERS_SEED, start=1):
        owner = owners_map[item["owner"]]
        if item["owner"] == "demo":
            initial_earnings = 18.42 if idx == 2 else 9.15
        else:
            initial_earnings = round(item["dph_base"] * (24.0 + idx * 3.5), 2)

        machine = Machine(
            host_id=owner.id,
            hostname=item["hostname"],
            gpu_name=item["gpu_name"],
            num_gpus=item["num_gpus"],
            gpu_ram_mb=item["gpu_ram_mb"],
            cpu_name=item["cpu_name"],
            cpu_cores=item["cpu_cores"],
            cpu_ram_mb=item["cpu_ram_mb"],
            disk_space_gb=item["disk_space_gb"],
            inet_up_mbps=item["inet_up_mbps"],
            inet_down_mbps=item["inet_down_mbps"],
            geolocation=item["geolocation"],
            cuda_version=item["cuda_version"],
            reliability=item["reliability"],
            verified=item["verified"],
            is_online=True,
            total_earnings=initial_earnings,
        )
        db.add(machine)
        db.flush()

        offer = Offer(
            machine_id=machine.id,
            dph_base=item["dph_base"],
            storage_cost_gb_month=item["storage_cost_gb_month"],
            min_duration_sec=604800,
            rentable=True,
            rented=False,
        )
        db.add(offer)

    db.commit()
    return {
        "seeded": True,
        "users": db.query(User).count(),
        "templates": db.query(Template).count(),
        "offers": db.query(Offer).count(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Inicializa datos de ComputeGrid en SQLite.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Elimina los datos existentes antes de cargar la semilla.",
    )
    args = parser.parse_args()

    ensure_schema_migrations()
    db = SessionLocal()
    try:
        result = seed_database(db, reset=args.reset)
        print(f"Seed ComputeGrid completado: {result}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
