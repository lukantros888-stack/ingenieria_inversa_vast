"""Simulador de facturación en segundo plano para ComputeGrid."""

import asyncio
from datetime import datetime, timezone
import logging
import os

from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.models import BillingTransaction, Instance, User

logger = logging.getLogger("computegrid.billing")

BILLING_INTERVAL_SECONDS = int(os.getenv("BILLING_INTERVAL_SECONDS", "60"))


def compute_storage_dph(allocated_storage_gb: float, storage_cost_gb_month: float) -> float:
    """Convierte el costo mensual por GB a costo horario (USD/hora)."""
    return round((allocated_storage_gb * storage_cost_gb_month) / 730.0, 6)


def run_billing_tick(db: Session) -> dict:
    """
    Ejecuta un ciclo de facturación equivalente a 1 minuto (dph_total / 60).
    Descuenta del saldo de los usuarios con instancias en estado 'running'
    y detiene automáticamente las instancias si el saldo llega a cero.
    """
    now = datetime.now(timezone.utc)
    running_instances = (
        db.query(Instance)
        .filter(Instance.status == "running")
        .order_by(Instance.id.asc())
        .all()
    )

    billed_instances = 0
    stopped_instances = 0
    total_charged = 0.0

    for inst in running_instances:
        user = db.get(User, inst.user_id)
        if not user:
            continue

        if user.credit <= 0.0:
            user.credit = 0.0
            inst.status = "stopped"
            inst.stopped_reason = "Saldo agotado (detenida automáticamente)"
            stopped_instances += 1
            continue

        minute_cost = round(inst.dph_total / 60.0, 6)
        actual_charge = round(min(user.credit, minute_cost), 6)

        user.credit = round(max(0.0, user.credit - actual_charge), 6)
        user.total_spend = round(user.total_spend + actual_charge, 6)
        inst.total_cost = round(inst.total_cost + actual_charge, 6)
        inst.last_billed_at = now

        billed_instances += 1
        total_charged = round(total_charged + actual_charge, 6)

        if actual_charge > 0.0:
            db.add(
                BillingTransaction(
                    user_id=user.id,
                    instance_id=inst.id,
                    kind="usage_charge",
                    amount=-actual_charge,
                    balance_after=user.credit,
                    description=(
                        f"Uso 1 min instancia #{inst.id} "
                        f"({inst.offer.machine.num_gpus}x {inst.offer.machine.gpu_name})"
                    ),
                )
            )

            machine = inst.offer.machine if inst.offer else None
            if machine:
                machine.total_earnings = round((machine.total_earnings or 0.0) + actual_charge, 6)
            host = machine.host if machine else None
            if host and host.id != user.id:
                host.credit = round(host.credit + actual_charge, 6)
                db.add(
                    BillingTransaction(
                        user_id=host.id,
                        instance_id=inst.id,
                        kind="host_earning",
                        amount=actual_charge,
                        balance_after=host.credit,
                        description=f"Ingreso host 1 min por instancia #{inst.id}",
                    )
                )

        if user.credit <= 1e-6:
            user.credit = 0.0
            inst.status = "stopped"
            inst.stopped_reason = "Saldo agotado (detenida automáticamente por el facturador)"
            stopped_instances += 1

    # Garantizar que ninguna instancia en running pertenezca a un usuario sin saldo
    exhausted_running = (
        db.query(Instance)
        .join(User, Instance.user_id == User.id)
        .filter(Instance.status == "running", User.credit <= 0.0)
        .all()
    )
    for inst in exhausted_running:
        inst.status = "stopped"
        if not inst.stopped_reason:
            inst.stopped_reason = "Saldo agotado (detenida automáticamente)"
        stopped_instances += 1

    db.commit()
    return {
        "billed_instances": billed_instances,
        "stopped_instances": stopped_instances,
        "total_charged": total_charged,
    }


async def billing_loop(stop_event: asyncio.Event) -> None:
    """Tarea en segundo plano que ejecuta run_billing_tick cada BILLING_INTERVAL_SECONDS."""
    logger.info("Simulador de facturación iniciado (intervalo=%ss)", BILLING_INTERVAL_SECONDS)
    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=BILLING_INTERVAL_SECONDS)
            break
        except asyncio.TimeoutError:
            pass

        db = SessionLocal()
        try:
            summary = run_billing_tick(db)
            if summary["billed_instances"] > 0 or summary["stopped_instances"] > 0:
                logger.info(
                    "Billing tick: %s facturadas, %s detenidas, total=$%.6f",
                    summary["billed_instances"],
                    summary["stopped_instances"],
                    summary["total_charged"],
                )
        except Exception as exc:
            db.rollback()
            logger.exception("Error en ciclo de facturación: %s", exc)
        finally:
            db.close()
