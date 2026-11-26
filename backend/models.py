"""Modelos relacionales SQLAlchemy de ComputeGrid."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from backend.database import Base


def utc_now() -> datetime:
    """Retorna timestamp actual en UTC."""
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    api_key = Column(String(64), unique=True, nullable=False, index=True)
    credit = Column(Float, default=25.0, nullable=False)
    total_spend = Column(Float, default=0.0, nullable=False)
    is_host = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    machines = relationship("Machine", back_populates="host", cascade="all, delete-orphan")
    instances = relationship("Instance", back_populates="user", cascade="all, delete-orphan")
    transactions = relationship(
        "BillingTransaction", back_populates="user", cascade="all, delete-orphan"
    )


class Machine(Base):
    __tablename__ = "machines"

    id = Column(Integer, primary_key=True, index=True)
    host_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    hostname = Column(String(100), nullable=False)
    gpu_name = Column(String(64), nullable=False, index=True)
    num_gpus = Column(Integer, nullable=False, default=1)
    gpu_ram_mb = Column(Integer, nullable=False, default=24576)
    cpu_name = Column(String(100), nullable=False, default="AMD EPYC 7543P")
    cpu_cores = Column(Integer, nullable=False, default=32)
    cpu_ram_mb = Column(Integer, nullable=False, default=131072)
    disk_space_gb = Column(Float, nullable=False, default=500.0)
    inet_up_mbps = Column(Float, nullable=False, default=1000.0)
    inet_down_mbps = Column(Float, nullable=False, default=1000.0)
    geolocation = Column(String(64), nullable=False, default="US-East")
    cuda_version = Column(Float, nullable=False, default=12.4)
    reliability = Column(Float, nullable=False, default=0.985)
    verified = Column(Boolean, nullable=False, default=True)
    is_online = Column(Boolean, nullable=False, default=True)
    total_earnings = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    host = relationship("User", back_populates="machines")
    offers = relationship("Offer", back_populates="machine", cascade="all, delete-orphan")


class Offer(Base):
    __tablename__ = "offers"

    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), nullable=False, index=True)
    dph_base = Column(Float, nullable=False)
    storage_cost_gb_month = Column(Float, nullable=False, default=0.15)
    min_duration_sec = Column(Integer, nullable=False, default=604800)
    rentable = Column(Boolean, nullable=False, default=True, index=True)
    rented = Column(Boolean, nullable=False, default=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    machine = relationship("Machine", back_populates="offers")
    instances = relationship("Instance", back_populates="offer")


class Template(Base):
    __tablename__ = "templates"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    description = Column(String(500), nullable=False)
    docker_image = Column(String(200), nullable=False)
    tag = Column(String(80), nullable=False, default="latest")
    default_disk_gb = Column(Float, nullable=False, default=32.0)
    recommended_ports = Column(String(64), nullable=False, default="22,8888")
    env_defaults = Column(String(256), nullable=False, default="")
    onstart_cmd = Column(String(256), nullable=False, default="")
    runtype = Column(String(32), nullable=False, default="jupyter")
    category = Column(String(64), nullable=False, default="Deep Learning")

    instances = relationship("Instance", back_populates="template")


class Instance(Base):
    __tablename__ = "instances"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    offer_id = Column(Integer, ForeignKey("offers.id"), nullable=False, index=True)
    template_id = Column(Integer, ForeignKey("templates.id"), nullable=False, index=True)
    label = Column(String(120), nullable=True)
    docker_image = Column(String(260), nullable=False)
    allocated_storage_gb = Column(Float, nullable=False, default=32.0)
    dph_base = Column(Float, nullable=False)
    storage_dph = Column(Float, nullable=False)
    dph_total = Column(Float, nullable=False)
    status = Column(String(24), nullable=False, default="running", index=True)
    total_cost = Column(Float, nullable=False, default=0.0)
    ssh_host = Column(String(120), nullable=False, default="ssh.computegrid.local")
    ssh_port = Column(Integer, nullable=False, default=22022)
    jupyter_url = Column(String(256), nullable=True)
    stopped_reason = Column(String(256), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_billed_at = Column(DateTime(timezone=True), default=utc_now, nullable=True)

    user = relationship("User", back_populates="instances")
    offer = relationship("Offer", back_populates="instances")
    template = relationship("Template", back_populates="instances")


class BillingTransaction(Base):
    __tablename__ = "billing_transactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    instance_id = Column(Integer, ForeignKey("instances.id"), nullable=True, index=True)
    kind = Column(String(32), nullable=False)  # topup | usage_charge | host_earning
    amount = Column(Float, nullable=False)
    balance_after = Column(Float, nullable=False)
    description = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    user = relationship("User", back_populates="transactions")
