"""Suite de pruebas integral para ComputeGrid API y el simulador de facturación."""

import os
from pathlib import Path
import sys
import tempfile

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Usar base SQLite temporal para no ensuciar computegrid.db
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["COMPUTEGRID_DATABASE_URL"] = f"sqlite:///{Path(_tmp_db.name).as_posix()}"

from fastapi.testclient import TestClient

from backend.billing import run_billing_tick
from backend.database import SessionLocal, engine, ensure_schema_migrations
from backend.main import app
from backend.models import User
from backend.seed import seed_database


def run_tests() -> None:
    ensure_schema_migrations()
    db = SessionLocal()
    try:
        seed_res = seed_database(db, reset=True)
        assert seed_res["offers"] == 15, f"Se esperaban 15 ofertas, hay {seed_res['offers']}"
        assert seed_res["templates"] == 4, f"Se esperaban 4 plantillas, hay {seed_res['templates']}"
    finally:
        db.close()

    with TestClient(app) as client:
        # 1. Health
        r_health = client.get("/api/v1/health")
        assert r_health.status_code == 200
        assert r_health.json()["billing_interval_seconds"] == 60

        # 2. Listar ofertas sin filtro (15)
        r_offers = client.get("/api/v1/offers")
        assert r_offers.status_code == 200
        offers_data = r_offers.json()
        assert offers_data["total"] == 15
        assert set(offers_data["gpu_models"]) == {"A100 80GB", "RTX 3090", "RTX 4090"}

        # 3. Filtrar por RTX 3090 y num_gpus=6
        r_3090 = client.get("/api/v1/offers?gpu_name=RTX%203090&sort_by=price_asc")
        assert r_3090.status_code == 200
        list_3090 = r_3090.json()["offers"]
        assert len(list_3090) == 5
        prices = [o["dph_total"] for o in list_3090]
        assert prices == sorted(prices)

        r_6x = client.get("/api/v1/offers?gpu_name=RTX%203090&num_gpus=6")
        assert r_6x.status_code == 200
        assert r_6x.json()["total"] == 1
        assert r_6x.json()["offers"][0]["num_gpus"] == 6

        # 4. Listar plantillas (4)
        r_tpl = client.get("/api/v1/templates")
        assert r_tpl.status_code == 200
        templates = r_tpl.json()
        assert len(templates) == 4

        # 5. Registro y Login (también probar cuenta demo y sus ganancias iniciales)
        r_demo = client.post(
            "/api/v1/auth/login",
            json={"username_or_email": "demo", "password": "demo1234"},
        )
        assert r_demo.status_code == 200
        demo_headers = {"Authorization": f"Bearer {r_demo.json()['access_token']}"}
        r_demo_machines = client.get("/api/v1/machines", headers=demo_headers)
        assert r_demo_machines.status_code == 200
        demo_machines = r_demo_machines.json()
        assert len(demo_machines) == 2
        assert all(m["total_earnings"] > 0 for m in demo_machines)

        r_reg = client.post(
            "/api/v1/auth/register",
            json={"username": "tester", "email": "tester@computegrid.edu", "password": "secret123"},
        )
        assert r_reg.status_code == 201
        reg_json = r_reg.json()
        token = reg_json["access_token"]
        assert reg_json["user"]["credit"] == 25.0
        headers = {"Authorization": f"Bearer {token}"}

        r_login = client.post(
            "/api/v1/auth/login",
            json={"username_or_email": "tester", "password": "secret123"},
        )
        assert r_login.status_code == 200
        assert r_login.json()["access_token"] == token

        r_me = client.get("/api/v1/users/me", headers=headers)
        assert r_me.status_code == 200
        assert r_me.json()["username"] == "tester"

        # 6. Alquilar oferta multi-GPU (ej. 6x RTX 3090) usando template_id y disk_gb=120
        offer_6x = r_6x.json()["offers"][0]
        r_rent = client.post(
            "/api/v1/instances",
            headers=headers,
            json={
                "offer_id": offer_6x["id"],
                "template_id": templates[0]["id"],
                "disk_gb": 120,
                "label": "train-6x-3090",
            },
        )
        assert r_rent.status_code == 200, r_rent.text
        inst = r_rent.json()
        assert inst["status"] == "running"
        assert inst["label"] == "train-6x-3090"
        assert inst["disk_gb"] == 120.0
        assert inst["allocated_storage_gb"] == 120.0
        assert inst["storage_dph"] > 0.0
        assert inst["dph_total"] > inst["dph_base"]

        # 6b. Logs simulados con nvidia-smi acorde a las 6 GPUs RTX 3090
        r_logs = client.get(f"/api/v1/instances/{inst['id']}/logs", headers=headers)
        assert r_logs.status_code == 200
        logs_data = r_logs.json()
        assert logs_data["instance_id"] == inst["id"]
        assert "NVIDIA-SMI" in logs_data["nvidia_smi"]
        assert "NVIDIA GeForce RTX 3090" in logs_data["nvidia_smi"]
        assert "00000000:06:00.0" in logs_data["nvidia_smi"]  # GPU 5 (6ta GPU)
        assert "jupyter-lab" in logs_data["logs"]

        # Confirmar que la oferta alquilada ya no sale en el marketplace
        r_offers_after = client.get("/api/v1/offers")
        assert r_offers_after.json()["total"] == 14

        # 7. Simulador de facturación: 1 tick en running descuenta dph_total / 60
        expected_charge = round(inst["dph_total"] / 60.0, 6)
        db = SessionLocal()
        try:
            tick1 = run_billing_tick(db)
            assert tick1["billed_instances"] == 1
            assert abs(tick1["total_charged"] - expected_charge) < 1e-5
        finally:
            db.close()

        r_insts = client.get("/api/v1/instances", headers=headers)
        assert abs(r_insts.json()[0]["total_cost"] - expected_charge) < 1e-5

        # Verificar spend_rate e historial en GET /api/v1/billing/transactions
        r_tx = client.get("/api/v1/billing/transactions", headers=headers)
        assert r_tx.status_code == 200
        tx_data = r_tx.json()
        assert abs(tx_data["spend_rate"] - inst["dph_total"]) < 1e-6
        assert any(t["kind"] == "usage_charge" for t in tx_data["transactions"])
        assert any(t["kind"] == "topup" for t in tx_data["transactions"])

        # 8. Detener instancia y verificar logs en stopped + que el tick NO cobra
        r_stop = client.patch(
            f"/api/v1/instances/{inst['id']}",
            headers=headers,
            json={"status": "stopped"},
        )
        assert r_stop.status_code == 200
        assert r_stop.json()["status"] == "stopped"

        r_logs_stopped = client.get(f"/api/v1/instances/{inst['id']}/logs", headers=headers)
        assert r_logs_stopped.status_code == 200
        assert "No running processes found" in r_logs_stopped.json()["nvidia_smi"]

        db = SessionLocal()
        try:
            tick2 = run_billing_tick(db)
            assert tick2["billed_instances"] == 0
        finally:
            db.close()

        # 9. Reiniciar instancia, dejar saldo mínimo y verificar auto-detención al llegar a 0
        r_start = client.patch(
            f"/api/v1/instances/{inst['id']}",
            headers=headers,
            json={"status": "running"},
        )
        assert r_start.status_code == 200
        assert r_start.json()["status"] == "running"

        db = SessionLocal()
        try:
            u = db.query(User).filter(User.username == "tester").first()
            u.credit = 0.0005  # menor a 1 minuto de ejecución
            db.commit()
            tick3 = run_billing_tick(db)
            assert tick3["stopped_instances"] >= 1
        finally:
            db.close()

        r_inst_after_zero = client.get("/api/v1/instances", headers=headers).json()[0]
        assert r_inst_after_zero["status"] == "stopped"
        assert "Saldo agotado" in (r_inst_after_zero["stopped_reason"] or "")

        r_me_zero = client.get("/api/v1/users/me", headers=headers).json()
        assert r_me_zero["credit"] == 0.0

        # Intentar iniciar sin saldo debe devolver 402
        r_fail_start = client.patch(
            f"/api/v1/instances/{inst['id']}",
            headers=headers,
            json={"status": "running"},
        )
        assert r_fail_start.status_code == 402

        # 10. Recargar créditos con POST /api/v1/billing/topup ($10, $25, $50) y destruir instancia
        for amt in (10.0, 25.0, 50.0):
            r_topup = client.post(
                "/api/v1/billing/topup",
                headers=headers,
                json={"amount": amt},
            )
            assert r_topup.status_code == 200
            assert r_topup.json()["amount_added"] == amt

        r_me_topup = client.get("/api/v1/users/me", headers=headers).json()
        assert r_me_topup["credit"] == 85.0

        r_del = client.delete(f"/api/v1/instances/{inst['id']}", headers=headers)
        assert r_del.status_code == 200

        r_offers_restored = client.get("/api/v1/offers")
        assert r_offers_restored.json()["total"] == 15

        # 11. Publicar nueva máquina Host usando alias (name, vram_gb, vcpu, ram_gb, disk_nvme_gb, net_speed_mbps, price_per_hour)
        r_host = client.post(
            "/api/v1/machines",
            headers=headers,
            json={
                "name": "node-test-lab",
                "gpu_name": "RTX 4090",
                "num_gpus": 2,
                "vram_gb": 24,
                "vcpu": 24,
                "ram_gb": 128,
                "disk_nvme_gb": 1000,
                "net_speed_mbps": 2500,
                "geolocation": "AR-Cordoba",
                "price_per_hour": 0.65,
            },
        )
        assert r_host.status_code == 200, r_host.text
        host_machine = r_host.json()
        assert host_machine["hostname"] == "node-test-lab"
        assert host_machine["gpu_ram_mb"] == 24576
        assert host_machine["cpu_cores"] == 24
        assert host_machine["cpu_ram_mb"] == 131072
        assert host_machine["disk_space_gb"] == 1000.0
        assert host_machine["inet_up_mbps"] == 2500.0
        assert host_machine["dph_base"] == 0.65
        assert host_machine["total_earnings"] == 0.0

        # Verificar GET /api/v1/machines para el usuario tester
        r_my_machines = client.get("/api/v1/machines", headers=headers)
        assert r_my_machines.status_code == 200
        assert len(r_my_machines.json()) == 1

        # Comprobar que su oferta apareció automáticamente en /api/v1/offers
        r_offers_final = client.get("/api/v1/offers").json()
        assert r_offers_final["total"] == 16

        # 12. Verificar /api/v1/billing/summary y /api/v1/billing/transactions
        r_bill = client.get("/api/v1/billing/summary", headers=headers)
        assert r_bill.status_code == 200
        assert r_bill.json()["spend_rate"] == 0.0
        assert len(r_bill.json()["transactions"]) >= 5

    print("TODAS LAS PRUEBAS DE COMPUTEGRID PASARON EXITOSAMENTE (12/12 grupos de aserciones)")


if __name__ == "__main__":
    try:
        run_tests()
    finally:
        engine.dispose()
        if os.path.exists(_tmp_db.name):
            os.remove(_tmp_db.name)
