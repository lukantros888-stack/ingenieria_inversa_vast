"""Esquemas Pydantic v2 para peticiones y respuestas de ComputeGrid."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=4, max_length=128)


class LoginRequest(BaseModel):
    username_or_email: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=4, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    credit: float
    total_spend: float
    is_host: bool
    spend_rate_per_hour: float = 0.0
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CreditTopUpRequest(BaseModel):
    amount: float = Field(..., gt=0.0, le=10000.0)


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    description: str
    docker_image: str
    tag: str
    default_disk_gb: float
    recommended_ports: str
    env_defaults: str
    onstart_cmd: str
    runtype: str
    category: str


class OfferOut(BaseModel):
    id: int
    machine_id: int
    host_id: int
    hostname: str
    gpu_name: str
    num_gpus: int
    gpu_ram_mb: int
    gpu_total_ram_mb: int
    cpu_name: str
    cpu_cores: int
    cpu_ram_mb: int
    disk_space_gb: float
    inet_up_mbps: float
    inet_down_mbps: float
    geolocation: str
    cuda_version: float
    reliability: float
    verified: bool
    dph_base: float
    storage_cost_gb_month: float
    storage_dph: float
    dph_total: float
    dph_per_gpu: float
    score: float
    rentable: bool
    rented: bool


class OfferListResponse(BaseModel):
    offers: list[OfferOut]
    total: int
    gpu_models: list[str]


class MachineCreateRequest(BaseModel):
    hostname: str = Field(..., min_length=3, max_length=100)
    gpu_name: str = Field(..., min_length=2, max_length=64)
    num_gpus: int = Field(..., ge=1, le=16)
    gpu_ram_mb: int = Field(..., ge=4096, le=262144)
    cpu_name: str = Field(default="AMD EPYC 7543P", min_length=2, max_length=100)
    cpu_cores: int = Field(default=32, ge=2, le=512)
    cpu_ram_mb: int = Field(default=131072, ge=4096, le=4194304)
    disk_space_gb: float = Field(default=500.0, ge=20.0, le=50000.0)
    inet_up_mbps: float = Field(default=1000.0, ge=10.0, le=100000.0)
    inet_down_mbps: float = Field(default=1000.0, ge=10.0, le=100000.0)
    geolocation: str = Field(default="US-East", min_length=2, max_length=64)
    cuda_version: float = Field(default=12.4, ge=11.0, le=14.0)
    reliability: float = Field(default=0.985, ge=0.5, le=1.0)
    verified: bool = True
    dph_base: float = Field(..., gt=0.01, le=500.0)
    storage_cost_gb_month: float = Field(default=0.15, ge=0.0, le=10.0)

    @model_validator(mode="before")
    @classmethod
    def normalize_host_aliases(cls, data: Any) -> Any:
        """Permite aceptar nombres alternativos (name, vram_gb, vcpu, ram_gb, disk_nvme_gb, net_speed_mbps, price_per_hour)."""
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "hostname" not in normalized and "name" in normalized:
            normalized["hostname"] = normalized["name"]
        if "gpu_ram_mb" not in normalized and "vram_gb" in normalized:
            normalized["gpu_ram_mb"] = int(float(normalized["vram_gb"]) * 1024)
        if "cpu_cores" not in normalized and "vcpu" in normalized:
            normalized["cpu_cores"] = int(normalized["vcpu"])
        if "cpu_ram_mb" not in normalized and "ram_gb" in normalized:
            normalized["cpu_ram_mb"] = int(float(normalized["ram_gb"]) * 1024)
        if "disk_space_gb" not in normalized:
            if "disk_nvme_gb" in normalized:
                normalized["disk_space_gb"] = float(normalized["disk_nvme_gb"])
            elif "disk_gb" in normalized:
                normalized["disk_space_gb"] = float(normalized["disk_gb"])
        if "net_speed_mbps" in normalized:
            speed = float(normalized["net_speed_mbps"])
            normalized.setdefault("inet_up_mbps", speed)
            normalized.setdefault("inet_down_mbps", speed)
        if "dph_base" not in normalized and "price_per_hour" in normalized:
            normalized["dph_base"] = float(normalized["price_per_hour"])
        return normalized


class MachineUpdateRequest(BaseModel):
    dph_base: float | None = Field(default=None, gt=0.01, le=500.0)
    rentable: bool | None = None
    is_online: bool | None = None


class MachineOut(BaseModel):
    id: int
    host_id: int
    hostname: str
    gpu_name: str
    num_gpus: int
    gpu_ram_mb: int
    cpu_name: str
    cpu_cores: int
    cpu_ram_mb: int
    disk_space_gb: float
    inet_up_mbps: float
    inet_down_mbps: float
    geolocation: str
    cuda_version: float
    reliability: float
    verified: bool
    is_online: bool
    offer_id: int | None
    dph_base: float | None
    storage_cost_gb_month: float | None
    rentable: bool
    rented: bool
    total_earnings: float = 0.0
    active_instances_count: int = 0
    created_at: datetime


class InstanceCreateRequest(BaseModel):
    offer_id: int
    template_id: int
    disk_gb: float | None = Field(default=None, ge=10.0, le=2000.0)
    allocated_storage_gb: float | None = Field(default=None, ge=10.0, le=2000.0)
    label: str | None = Field(default=None, max_length=120)

    def requested_disk_gb(self, default_disk_gb: float) -> float:
        """Resuelve la capacidad de disco priorizando disk_gb > allocated_storage_gb > default de plantilla."""
        if self.disk_gb is not None:
            return float(self.disk_gb)
        if self.allocated_storage_gb is not None:
            return float(self.allocated_storage_gb)
        return float(default_disk_gb)


class InstanceStateUpdateRequest(BaseModel):
    status: Literal["running", "stopped"] | None = None
    label: str | None = Field(default=None, max_length=120)


class InstanceOut(BaseModel):
    id: int
    user_id: int
    offer_id: int
    template_id: int
    label: str | None
    docker_image: str
    template_name: str
    runtype: str
    hostname: str
    gpu_name: str
    num_gpus: int
    gpu_ram_mb: int
    geolocation: str
    allocated_storage_gb: float
    disk_gb: float
    dph_base: float
    storage_dph: float
    dph_total: float
    status: str
    total_cost: float
    ssh_host: str
    ssh_port: int
    jupyter_url: str | None
    stopped_reason: str | None
    created_at: datetime
    last_billed_at: datetime | None


class InstanceLogsOut(BaseModel):
    instance_id: int
    status: str
    docker_image: str
    gpu_summary: str
    generated_at: datetime
    nvidia_smi: str
    logs: str
    lines: list[str]


class BillingTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    instance_id: int | None
    kind: str
    amount: float
    balance_after: float
    description: str
    created_at: datetime


class BillingSummaryOut(BaseModel):
    credit: float
    total_spend: float
    spend_rate: float
    spend_rate_per_hour: float
    running_instances_count: int
    billing_interval_seconds: int
    transactions: list[BillingTransactionOut]


class BillingTransactionsResponse(BaseModel):
    credit: float
    total_spend: float
    spend_rate: float
    spend_rate_per_hour: float
    running_instances_count: int
    billing_interval_seconds: int
    total_transactions: int
    transactions: list[BillingTransactionOut]


class TopUpResponse(BaseModel):
    success: bool = True
    amount_added: float
    credit: float
    total_spend: float
    spend_rate: float
    transaction: BillingTransactionOut
    user: UserOut
