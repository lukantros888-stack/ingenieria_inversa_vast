"""API principal de ComputeGrid (FastAPI + SQLAlchemy + Simulador de facturación)."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from backend.auth import generate_api_key, get_current_user, hash_password, verify_password
from backend.billing import (
    BILLING_INTERVAL_SECONDS,
    billing_loop,
    compute_storage_dph,
    run_billing_tick,
)
from backend.database import Base, SessionLocal, engine, ensure_schema_migrations, get_db
from backend.logs_sim import build_instance_logs
from backend.models import BillingTransaction, Instance, Machine, Offer, Template, User
from backend.schemas import (
    AuthResponse,
    BillingSummaryOut,
    BillingTransactionsResponse,
    CreditTopUpRequest,
    InstanceCreateRequest,
    InstanceLogsOut,
    InstanceOut,
    InstanceStateUpdateRequest,
    LoginRequest,
    MachineCreateRequest,
    MachineOut,
    MachineUpdateRequest,
    OfferListResponse,
    OfferOut,
    RegisterRequest,
    TemplateOut,
    TopUpResponse,
    UserOut,
)
from backend.seed import seed_database


def get_user_spend_rate(db: Session, user_id: int) -> float:
    """Suma el dph_total de todas las instancias actualmente en estado 'running'."""
    running = (
        db.query(Instance)
        .filter(Instance.user_id == user_id, Instance.status == "running")
        .all()
    )
    return round(sum(i.dph_total for i in running), 6)


def build_user_out(db: Session, user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        credit=round(user.credit, 6),
        total_spend=round(user.total_spend, 6),
        is_host=user.is_host,
        spend_rate_per_hour=get_user_spend_rate(db, user.id),
        created_at=user.created_at,
    )


def serialize_offer(offer: Offer, allocated_storage_gb: float = 32.0) -> OfferOut:
    m = offer.machine
    storage_dph = compute_storage_dph(allocated_storage_gb, offer.storage_cost_gb_month)
    dph_total = round(offer.dph_base + storage_dph, 6)
    dph_per_gpu = round(dph_total / m.num_gpus, 6)
    gpu_total_ram_mb = m.gpu_ram_mb * m.num_gpus

    # Puntaje sintético calidad/precio (mayor confiabilidad y VRAM a menor precio)
    perf_factor = (gpu_total_ram_mb / 24576.0) * (m.reliability ** 2)
    score = round((perf_factor / max(dph_total, 0.01)) * 10.0, 2)

    return OfferOut(
        id=offer.id,
        machine_id=m.id,
        host_id=m.host_id,
        hostname=m.hostname,
        gpu_name=m.gpu_name,
        num_gpus=m.num_gpus,
        gpu_ram_mb=m.gpu_ram_mb,
        gpu_total_ram_mb=gpu_total_ram_mb,
        cpu_name=m.cpu_name,
        cpu_cores=m.cpu_cores,
        cpu_ram_mb=m.cpu_ram_mb,
        disk_space_gb=m.disk_space_gb,
        inet_up_mbps=m.inet_up_mbps,
        inet_down_mbps=m.inet_down_mbps,
        geolocation=m.geolocation,
        cuda_version=m.cuda_version,
        reliability=m.reliability,
        verified=m.verified,
        dph_base=offer.dph_base,
        storage_cost_gb_month=offer.storage_cost_gb_month,
        storage_dph=storage_dph,
        dph_total=dph_total,
        dph_per_gpu=dph_per_gpu,
        score=score,
        rentable=offer.rentable,
        rented=offer.rented,
    )


def serialize_instance(inst: Instance) -> InstanceOut:
    machine = inst.offer.machine
    template = inst.template
    return InstanceOut(
        id=inst.id,
        user_id=inst.user_id,
        offer_id=inst.offer_id,
        template_id=inst.template_id,
        label=inst.label,
        docker_image=inst.docker_image,
        template_name=template.name if template else "Custom",
        runtype=template.runtype if template else "ssh",
        hostname=machine.hostname,
        gpu_name=machine.gpu_name,
        num_gpus=machine.num_gpus,
        gpu_ram_mb=machine.gpu_ram_mb,
        geolocation=machine.geolocation,
        allocated_storage_gb=inst.allocated_storage_gb,
        disk_gb=inst.allocated_storage_gb,
        dph_base=inst.dph_base,
        storage_dph=inst.storage_dph,
        dph_total=inst.dph_total,
        status=inst.status,
        total_cost=round(inst.total_cost, 6),
        ssh_host=inst.ssh_host,
        ssh_port=inst.ssh_port,
        jupyter_url=inst.jupyter_url,
        stopped_reason=inst.stopped_reason,
        created_at=inst.created_at,
        last_billed_at=inst.last_billed_at,
    )


def serialize_machine(machine: Machine, db: Session | None = None) -> MachineOut:
    offer = machine.offers[0] if machine.offers else None
    active_instances_count = 0
    if db is not None and machine.offers:
        offer_ids = [o.id for o in machine.offers]
        active_instances_count = (
            db.query(Instance)
            .filter(Instance.offer_id.in_(offer_ids), Instance.status == "running")
            .count()
        )
    return MachineOut(
        id=machine.id,
        host_id=machine.host_id,
        hostname=machine.hostname,
        gpu_name=machine.gpu_name,
        num_gpus=machine.num_gpus,
        gpu_ram_mb=machine.gpu_ram_mb,
        cpu_name=machine.cpu_name,
        cpu_cores=machine.cpu_cores,
        cpu_ram_mb=machine.cpu_ram_mb,
        disk_space_gb=machine.disk_space_gb,
        inet_up_mbps=machine.inet_up_mbps,
        inet_down_mbps=machine.inet_down_mbps,
        geolocation=machine.geolocation,
        cuda_version=machine.cuda_version,
        reliability=machine.reliability,
        verified=machine.verified,
        is_online=machine.is_online,
        offer_id=offer.id if offer else None,
        dph_base=offer.dph_base if offer else None,
        storage_cost_gb_month=offer.storage_cost_gb_month if offer else None,
        rentable=offer.rentable if offer else False,
        rented=offer.rented if offer else False,
        total_earnings=round(machine.total_earnings or 0.0, 6),
        active_instances_count=active_instances_count,
        created_at=machine.created_at,
    )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_schema_migrations()
    db = SessionLocal()
    try:
        seed_database(db, reset=False)
    finally:
        db.close()

    stop_event = asyncio.Event()
    billing_task = asyncio.create_task(billing_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        billing_task.cancel()
        try:
            await billing_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="ComputeGrid API",
    version="1.0.0",
    description="Plataforma académica de alquiler y hosting de GPUs en la nube.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
def health_check():
    return {"status": "ok", "service": "ComputeGrid API", "billing_interval_seconds": BILLING_INTERVAL_SECONDS}


# ==============================================================================
# AUTH & USUARIOS
# ==============================================================================
@app.post("/api/v1/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    username = payload.username.strip()
    email = payload.email.strip().lower()

    existing = (
        db.query(User)
        .filter(or_(User.username == username, User.email == email))
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El nombre de usuario o el correo ya están registrados",
        )

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(payload.password),
        api_key=generate_api_key(),
        credit=25.0,
        total_spend=0.0,
        is_host=True,
    )
    db.add(user)
    db.flush()
    db.add(
        BillingTransaction(
            user_id=user.id,
            kind="topup",
            amount=25.0,
            balance_after=25.0,
            description="Crédito inicial de bienvenida",
        )
    )
    db.commit()
    db.refresh(user)

    return AuthResponse(access_token=user.api_key, user=build_user_out(db, user))


@app.post("/api/v1/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    identifier = payload.username_or_email.strip()
    user = (
        db.query(User)
        .filter(or_(User.username == identifier, User.email == identifier.lower()))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales inválidas",
        )

    return AuthResponse(access_token=user.api_key, user=build_user_out(db, user))


@app.get("/api/v1/users/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_user_out(db, current_user)


# ==============================================================================
# PLANTILLAS Y MARKETPLACE DE OFERTAS
# ==============================================================================
@app.get("/api/v1/templates", response_model=list[TemplateOut])
def list_templates(db: Session = Depends(get_db)):
    return db.query(Template).order_by(Template.id.asc()).all()


@app.get("/api/v1/offers", response_model=OfferListResponse)
def list_offers(
    gpu_name: str | None = Query(default=None),
    num_gpus: int | None = Query(default=None, ge=1),
    only_verified: bool = Query(default=False),
    max_price: float | None = Query(default=None, gt=0.0),
    allocated_storage: float = Query(default=32.0, ge=1.0, le=2000.0),
    sort_by: str = Query(
        default="price_asc",
        pattern="^(price_asc|price_desc|price_per_gpu_asc|reliability_desc|vram_desc|score_desc)$",
    ),
    db: Session = Depends(get_db),
):
    all_available = (
        db.query(Offer)
        .join(Machine, Offer.machine_id == Machine.id)
        .options(joinedload(Offer.machine))
        .filter(
            Offer.rentable.is_(True),
            Offer.rented.is_(False),
            Machine.is_online.is_(True),
        )
        .all()
    )

    gpu_models = sorted({o.machine.gpu_name for o in all_available})

    results: list[OfferOut] = []
    for offer in all_available:
        m = offer.machine
        if gpu_name and gpu_name.lower() != "all" and m.gpu_name.lower() != gpu_name.lower():
            continue
        if num_gpus is not None and m.num_gpus != num_gpus:
            continue
        if only_verified and not m.verified:
            continue
        if m.disk_space_gb < allocated_storage:
            continue

        item = serialize_offer(offer, allocated_storage_gb=allocated_storage)
        if max_price is not None and item.dph_total > max_price:
            continue
        results.append(item)

    if sort_by == "price_asc":
        results.sort(key=lambda x: x.dph_total)
    elif sort_by == "price_desc":
        results.sort(key=lambda x: x.dph_total, reverse=True)
    elif sort_by == "price_per_gpu_asc":
        results.sort(key=lambda x: x.dph_per_gpu)
    elif sort_by == "reliability_desc":
        results.sort(key=lambda x: x.reliability, reverse=True)
    elif sort_by == "vram_desc":
        results.sort(key=lambda x: x.gpu_total_ram_mb, reverse=True)
    elif sort_by == "score_desc":
        results.sort(key=lambda x: x.score, reverse=True)

    return OfferListResponse(offers=results, total=len(results), gpu_models=gpu_models)


# ==============================================================================
# INSTANCIAS (ALQUILER Y CICLO DE VIDA)
# ==============================================================================
@app.get("/api/v1/instances", response_model=list[InstanceOut])
def list_instances(
    include_destroyed: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Instance)
        .options(
            joinedload(Instance.offer).joinedload(Offer.machine),
            joinedload(Instance.template),
        )
        .filter(Instance.user_id == current_user.id)
    )
    if not include_destroyed:
        query = query.filter(Instance.status != "destroyed")

    instances = query.order_by(Instance.created_at.desc(), Instance.id.desc()).all()
    return [serialize_instance(inst) for inst in instances]


@app.post("/api/v1/instances", response_model=InstanceOut, status_code=status.HTTP_200_OK)
def rent_offer(
    payload: InstanceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.credit <= 0.0:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Saldo insuficiente. Recargá créditos antes de alquilar una instancia.",
        )

    offer = (
        db.query(Offer)
        .options(joinedload(Offer.machine))
        .filter(Offer.id == payload.offer_id)
        .first()
    )
    if not offer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Oferta no encontrada")

    if not offer.rentable or offer.rented or not offer.machine.is_online:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La oferta ya fue alquilada o no está disponible",
        )

    template = db.get(Template, payload.template_id)
    if not template:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plantilla no encontrada")

    requested_disk = payload.requested_disk_gb(template.default_disk_gb)
    if requested_disk > offer.machine.disk_space_gb:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"El almacenamiento solicitado ({requested_disk} GB) supera "
                f"el disco disponible ({offer.machine.disk_space_gb} GB)"
            ),
        )

    storage_dph = compute_storage_dph(requested_disk, offer.storage_cost_gb_month)
    dph_total = round(offer.dph_base + storage_dph, 6)

    offer.rented = True
    offer.rentable = False

    instance = Instance(
        user_id=current_user.id,
        offer_id=offer.id,
        template_id=template.id,
        label=(payload.label.strip() if payload.label and payload.label.strip() else None),
        docker_image=f"{template.docker_image}:{template.tag}",
        allocated_storage_gb=requested_disk,
        dph_base=offer.dph_base,
        storage_dph=storage_dph,
        dph_total=dph_total,
        status="running",
        total_cost=0.0,
        ssh_host="ssh.computegrid.local",
        ssh_port=22000 + offer.id,
        jupyter_url=(
            f"https://jupyter.computegrid.local/lab/{offer.id}?token={current_user.api_key[:12]}"
            if template.runtype == "jupyter"
            else None
        ),
        stopped_reason=None,
        last_billed_at=datetime.now(timezone.utc),
    )
    db.add(instance)
    db.commit()
    db.refresh(instance)

    loaded = (
        db.query(Instance)
        .options(
            joinedload(Instance.offer).joinedload(Offer.machine),
            joinedload(Instance.template),
        )
        .filter(Instance.id == instance.id)
        .first()
    )
    return serialize_instance(loaded)


@app.patch("/api/v1/instances/{instance_id}", response_model=InstanceOut)
def update_instance(
    instance_id: int,
    payload: InstanceStateUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    instance = (
        db.query(Instance)
        .options(
            joinedload(Instance.offer).joinedload(Offer.machine),
            joinedload(Instance.template),
        )
        .filter(Instance.id == instance_id, Instance.user_id == current_user.id)
        .first()
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instancia no encontrada")

    if instance.status == "destroyed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se puede modificar una instancia destruida",
        )

    if payload.label is not None:
        instance.label = payload.label.strip() or None

    if payload.status is not None:
        if payload.status == "running":
            if current_user.credit <= 0.0:
                raise HTTPException(
                    status_code=status.HTTP_402_PAYMENT_REQUIRED,
                    detail="Saldo insuficiente para iniciar la instancia. Recargá créditos primero.",
                )
            instance.status = "running"
            instance.stopped_reason = None
            instance.last_billed_at = datetime.now(timezone.utc)
        elif payload.status == "stopped":
            instance.status = "stopped"
            instance.stopped_reason = "Detenida manualmente por el usuario"

    db.commit()
    db.refresh(instance)
    return serialize_instance(instance)


@app.delete("/api/v1/instances/{instance_id}", status_code=status.HTTP_200_OK)
def destroy_instance(
    instance_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    instance = (
        db.query(Instance)
        .options(joinedload(Instance.offer))
        .filter(Instance.id == instance_id, Instance.user_id == current_user.id)
        .first()
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instancia no encontrada")

    if instance.status == "destroyed":
        return {"success": True, "msg": "La instancia ya estaba destruida"}

    instance.status = "destroyed"
    instance.stopped_reason = "Destruida por el usuario"
    if instance.offer:
        instance.offer.rented = False
        instance.offer.rentable = True

    db.commit()
    return {"success": True, "id": instance.id, "msg": "Instancia destruida y oferta liberada"}


@app.get("/api/v1/instances/{instance_id}/logs", response_model=InstanceLogsOut)
def get_instance_logs(
    instance_id: int,
    tail: int = Query(default=120, ge=10, le=1000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Devuelve logs realistas de consola del contenedor y salida simulada de nvidia-smi."""
    instance = (
        db.query(Instance)
        .options(
            joinedload(Instance.offer).joinedload(Offer.machine),
            joinedload(Instance.template),
        )
        .filter(Instance.id == instance_id, Instance.user_id == current_user.id)
        .first()
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instancia no encontrada")

    logs_payload = build_instance_logs(instance, tail=tail)
    return InstanceLogsOut(**logs_payload)


# ==============================================================================
# MÁQUINAS (HOSTING)
# ==============================================================================
@app.get("/api/v1/machines", response_model=list[MachineOut])
def list_host_machines(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    machines = (
        db.query(Machine)
        .options(joinedload(Machine.offers))
        .filter(Machine.host_id == current_user.id)
        .order_by(Machine.id.desc())
        .all()
    )
    return [serialize_machine(m, db) for m in machines]


@app.post("/api/v1/machines", response_model=MachineOut, status_code=status.HTTP_200_OK)
def publish_machine(
    payload: MachineCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.is_host = True
    machine = Machine(
        host_id=current_user.id,
        hostname=payload.hostname.strip(),
        gpu_name=payload.gpu_name.strip(),
        num_gpus=payload.num_gpus,
        gpu_ram_mb=payload.gpu_ram_mb,
        cpu_name=payload.cpu_name.strip(),
        cpu_cores=payload.cpu_cores,
        cpu_ram_mb=payload.cpu_ram_mb,
        disk_space_gb=payload.disk_space_gb,
        inet_up_mbps=payload.inet_up_mbps,
        inet_down_mbps=payload.inet_down_mbps,
        geolocation=payload.geolocation.strip(),
        cuda_version=payload.cuda_version,
        reliability=payload.reliability,
        verified=payload.verified,
        is_online=True,
    )
    db.add(machine)
    db.flush()

    offer = Offer(
        machine_id=machine.id,
        dph_base=round(payload.dph_base, 6),
        storage_cost_gb_month=round(payload.storage_cost_gb_month, 4),
        min_duration_sec=604800,
        rentable=True,
        rented=False,
    )
    db.add(offer)
    db.commit()

    loaded = (
        db.query(Machine)
        .options(joinedload(Machine.offers))
        .filter(Machine.id == machine.id)
        .first()
    )
    return serialize_machine(loaded, db)


@app.patch("/api/v1/machines/{machine_id}", response_model=MachineOut)
def update_host_machine(
    machine_id: int,
    payload: MachineUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    machine = (
        db.query(Machine)
        .options(joinedload(Machine.offers))
        .filter(Machine.id == machine_id, Machine.host_id == current_user.id)
        .first()
    )
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Máquina no encontrada")

    offer = machine.offers[0] if machine.offers else None
    if payload.is_online is not None:
        machine.is_online = payload.is_online
    if offer:
        if payload.dph_base is not None:
            offer.dph_base = round(payload.dph_base, 6)
        if payload.rentable is not None:
            if offer.rented and payload.rentable:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="La máquina está alquilada actualmente",
                )
            offer.rentable = payload.rentable

    db.commit()
    db.refresh(machine)
    return serialize_machine(machine, db)


@app.delete("/api/v1/machines/{machine_id}")
def delete_host_machine(
    machine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    machine = (
        db.query(Machine)
        .options(joinedload(Machine.offers))
        .filter(Machine.id == machine_id, Machine.host_id == current_user.id)
        .first()
    )
    if not machine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Máquina no encontrada")

    offer = machine.offers[0] if machine.offers else None
    if offer and offer.rented:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No podés eliminar una máquina que tiene un contrato activo",
        )

    db.delete(machine)
    db.commit()
    return {"success": True, "msg": "Máquina eliminada correctamente"}


# ==============================================================================
# FACTURACIÓN Y CRÉDITOS
# ==============================================================================
@app.get("/api/v1/billing/summary", response_model=BillingSummaryOut)
def get_billing_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    running_count = (
        db.query(Instance)
        .filter(Instance.user_id == current_user.id, Instance.status == "running")
        .count()
    )
    transactions = (
        db.query(BillingTransaction)
        .filter(BillingTransaction.user_id == current_user.id)
        .order_by(BillingTransaction.created_at.desc(), BillingTransaction.id.desc())
        .limit(50)
        .all()
    )
    spend_rate = get_user_spend_rate(db, current_user.id)
    return BillingSummaryOut(
        credit=round(current_user.credit, 6),
        total_spend=round(current_user.total_spend, 6),
        spend_rate=spend_rate,
        spend_rate_per_hour=spend_rate,
        running_instances_count=running_count,
        billing_interval_seconds=BILLING_INTERVAL_SECONDS,
        transactions=transactions,
    )


@app.get("/api/v1/billing/transactions", response_model=BillingTransactionsResponse)
def list_billing_transactions(
    kind: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Devuelve historial de movimientos (recargas y cobros) junto con la tasa de gasto actual."""
    running_count = (
        db.query(Instance)
        .filter(Instance.user_id == current_user.id, Instance.status == "running")
        .count()
    )
    tx_query = db.query(BillingTransaction).filter(BillingTransaction.user_id == current_user.id)
    if kind:
        tx_query = tx_query.filter(BillingTransaction.kind == kind)

    total_tx = tx_query.count()
    transactions = (
        tx_query.order_by(BillingTransaction.created_at.desc(), BillingTransaction.id.desc())
        .limit(limit)
        .all()
    )
    spend_rate = get_user_spend_rate(db, current_user.id)
    return BillingTransactionsResponse(
        credit=round(current_user.credit, 6),
        total_spend=round(current_user.total_spend, 6),
        spend_rate=spend_rate,
        spend_rate_per_hour=spend_rate,
        running_instances_count=running_count,
        billing_interval_seconds=BILLING_INTERVAL_SECONDS,
        total_transactions=total_tx,
        transactions=transactions,
    )


@app.post("/api/v1/billing/topup", response_model=TopUpResponse)
def top_up_balance(
    payload: CreditTopUpRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Recarga créditos virtuales ($10, $25, $50, etc.) actualizando el saldo en SQLite."""
    amount = round(payload.amount, 6)
    current_user.credit = round(current_user.credit + amount, 6)
    tx = BillingTransaction(
        user_id=current_user.id,
        kind="topup",
        amount=amount,
        balance_after=current_user.credit,
        description=f"Recarga de créditos (+${amount:.2f} USD)",
    )
    db.add(tx)
    db.commit()
    db.refresh(current_user)
    db.refresh(tx)

    user_out = build_user_out(db, current_user)
    return TopUpResponse(
        success=True,
        amount_added=amount,
        credit=user_out.credit,
        total_spend=user_out.total_spend,
        spend_rate=user_out.spend_rate_per_hour,
        transaction=tx,
        user=user_out,
    )


@app.post("/api/v1/billing/credits", response_model=UserOut)
def top_up_credits(
    payload: CreditTopUpRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.credit = round(current_user.credit + payload.amount, 6)
    db.add(
        BillingTransaction(
            user_id=current_user.id,
            kind="topup",
            amount=round(payload.amount, 6),
            balance_after=current_user.credit,
            description=f"Recarga de créditos (+${payload.amount:.2f} USD)",
        )
    )
    db.commit()
    db.refresh(current_user)
    return build_user_out(db, current_user)


@app.post("/api/v1/billing/tick")
def trigger_billing_tick(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permite ejecutar manualmente un ciclo de 60s de facturación para demostraciones."""
    summary = run_billing_tick(db)
    return {"success": True, **summary}


# ==============================================================================
# MODO UNIFICADO: SERVIR SPA COMPILADA (frontend/dist) DESDE FASTAPI
# ==============================================================================
FRONTEND_DIST_DIR = (ROOT_DIR / "frontend" / "dist").resolve()

if (FRONTEND_DIST_DIR / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=str(FRONTEND_DIST_DIR / "assets")),
        name="frontend-assets",
    )


if (FRONTEND_DIST_DIR / "index.html").is_file():
    @app.get("/", include_in_schema=False)
    def serve_spa_root():
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa_fallback(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ruta no encontrada")

        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if candidate.is_relative_to(FRONTEND_DIST_DIR) and candidate.is_file():
            return FileResponse(str(candidate))

        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
