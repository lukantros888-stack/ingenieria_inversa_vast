"""Generador realista de logs de consola y salida nvidia-smi para instancias ComputeGrid."""

from datetime import datetime, timedelta, timezone

from backend.models import Instance


def _resolve_gpu_profile(gpu_name: str) -> tuple[str, int]:
    """Devuelve nombre completo estilo nvidia-smi y TDP en Watts según el modelo de GPU."""
    upper = gpu_name.upper()
    if "4090" in upper:
        return "NVIDIA GeForce RTX 4090", 450
    if "3090" in upper:
        return "NVIDIA GeForce RTX 3090", 350
    if "A100" in upper:
        return "NVIDIA A100-SXM4-80GB", 400
    if "H100" in upper:
        return "NVIDIA H100-SXM5-80GB", 700
    return f"NVIDIA {gpu_name}", 300


def build_nvidia_smi_output(inst: Instance, now: datetime) -> str:
    """Construye una tabla ASCII realista de nvidia-smi acorde a las GPUs y estado de la instancia."""
    machine = inst.offer.machine
    num_gpus = max(1, machine.num_gpus)
    vram_total = machine.gpu_ram_mb
    cuda_ver = f"{machine.cuda_version:.1f}"
    gpu_label, tdp_watts = _resolve_gpu_profile(machine.gpu_name)
    is_running = inst.status == "running"

    ts_header = now.strftime("%a %b %d %H:%M:%S %Y")
    lines = [
        ts_header,
        "+-----------------------------------------------------------------------------------------+",
        f"| NVIDIA-SMI 550.90.07              Driver Version: 550.90.07      CUDA Version: {cuda_ver:<8} |",
        "|-----------------------------------------+------------------------+----------------------+",
        "| GPU  Name                 Persistence-M | Bus-Id          Disp.A | Volatile Uncorr. ECC |",
        "| Fan  Temp   Perf          Pwr:Usage/Cap |           Memory-Usage | GPU-Util  Compute M. |",
        "|                                         |                        |               MIG M. |",
        "|=========================================+========================+======================|",
    ]

    for idx in range(num_gpus):
        bus_id = f"00000000:{idx + 1:02X}:00.0"
        if is_running:
            fan = "38%" if "A100" not in gpu_label else "N/A"
            temp = f"{44 + (idx % 4) * 3}C"
            perf = "P2"
            pwr_use = int(tdp_watts * (0.58 + (idx % 3) * 0.07))
            mem_used = int(vram_total * (0.42 + (idx % 3) * 0.08))
            util = f"{68 + (idx % 4) * 6}%"
        else:
            fan = "0%" if "A100" not in gpu_label else "N/A"
            temp = "31C"
            perf = "P8"
            pwr_use = 18
            mem_used = 4
            util = "0%"

        name_col = gpu_label[:23].ljust(23)
        mem_col = f"{mem_used:>6}MiB / {vram_total:>6}MiB"
        pwr_col = f"{pwr_use:>3}W / {tdp_watts:>3}W"

        lines.append(f"| {idx:>3}  {name_col}          On  |   {bus_id} Off |                    0 |")
        lines.append(f"| {fan:>3}  {temp:>4}    {perf:<2}            {pwr_col:<11} | {mem_col} |     {util:>4}      Default |")
        lines.append("|                                         |                        |                  N/A |")
        lines.append("+-----------------------------------------+------------------------+----------------------+")

    lines.append("")
    lines.append("+-----------------------------------------------------------------------------------------+")
    lines.append("| Processes:                                                                              |")
    lines.append("|  GPU   GI   CI        PID   Type   Process name                              GPU Memory |")
    lines.append("|        ID   ID                                                               Usage      |")
    lines.append("|=========================================================================================|")

    if is_running:
        proc_name = "jupyter-lab" if (inst.template and inst.template.runtype == "jupyter") else "python3"
        for idx in range(num_gpus):
            pid = 1420 + inst.id * 10 + idx
            mem_proc = int(vram_total * (0.41 + (idx % 3) * 0.08))
            lines.append(
                f"|  {idx:>3}   N/A  N/A     {pid:>5}      C   {proc_name:<35} {mem_proc:>7}MiB |"
            )
    else:
        lines.append("|  No running processes found                                                             |")

    lines.append("+-----------------------------------------------------------------------------------------+")
    return "\n".join(lines)


def build_instance_logs(inst: Instance, tail: int = 120) -> dict:
    """Genera salida completa de consola de arranque y estado del contenedor + nvidia-smi."""
    now = datetime.now(timezone.utc)
    t_boot = inst.created_at or (now - timedelta(seconds=45))
    if t_boot.tzinfo is None:
        t_boot = t_boot.replace(tzinfo=timezone.utc)

    machine = inst.offer.machine
    template = inst.template
    runtype = template.runtype if template else "ssh"
    onstart_cmd = (template.onstart_cmd if template and template.onstart_cmd else "/usr/sbin/sshd -D")

    smi_text = build_nvidia_smi_output(inst, now)

    ts0 = t_boot.strftime("%Y-%m-%dT%H:%M:%SZ")
    ts1 = (t_boot + timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ts2 = (t_boot + timedelta(seconds=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ts3 = (t_boot + timedelta(seconds=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ts_now = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    log_lines = [
        f"[{ts0}] [computegrid-agent] Iniciando contrato #{inst.id} en nodo {machine.hostname} ({machine.geolocation})",
        f"[{ts0}] [docker] Verificando imagen {inst.docker_image}...",
        f"[{ts1}] [docker] Imagen lista. Montando volumen NVMe /workspace ({inst.allocated_storage_gb:.0f} GB)",
        f"[{ts1}] [network] SSH daemon enlazado en {inst.ssh_host}:{inst.ssh_port}",
        f"[{ts2}] [gpu-runtime] Asignando {machine.num_gpus}x {machine.gpu_name} ({machine.gpu_ram_mb} MiB VRAM/GPU, CUDA {machine.cuda_version:.1f})",
        f"[{ts2}] [exec] $ nvidia-smi",
        *smi_text.splitlines(),
        f"[{ts3}] [onstart] Ejecutando comando de plantilla: {onstart_cmd}",
    ]

    img_lower = (inst.docker_image or "").lower()
    if "comfyui" in img_lower or "ollama" in img_lower:
        log_lines.append(
            f"[{ts3}] [ollama] Listening on 0.0.0.0:11434 | [comfyui] UI activa en http://0.0.0.0:8188"
        )
    elif "tensorflow" in img_lower:
        log_lines.append(
            f"[{ts3}] [tensorflow] PhysicalDevice(GPU) detectadas: {machine.num_gpus} | Jupyter activo en :8888"
        )
    elif runtype == "jupyter" and inst.jupyter_url:
        log_lines.append(
            f"[{ts3}] [jupyter] ServerApp activo en http://0.0.0.0:8888/lab ({inst.jupyter_url})"
        )
    elif "vllm" in img_lower:
        log_lines.append(
            f"[{ts3}] [vllm] Uvicorn OpenAI-compatible server escuchando en http://0.0.0.0:8000/v1"
        )
    else:
        log_lines.append(
            f"[{ts3}] [sshd] Server listening on 0.0.0.0 port 22 (mapped -> {inst.ssh_port})."
        )

    if inst.status == "running":
        log_lines.append(
            f"[{ts_now}] [status] Instancia RUNNING | Tarifa=${inst.dph_total:.4f}/h | Costo acumulado=${inst.total_cost:.6f}"
        )
    else:
        reason = inst.stopped_reason or "Detenida"
        log_lines.append(
            f"[{ts_now}] [status] Instancia {inst.status.upper()} | Motivo: {reason}"
        )

    if tail > 0 and len(log_lines) > tail:
        log_lines = log_lines[-tail:]

    return {
        "instance_id": inst.id,
        "status": inst.status,
        "docker_image": inst.docker_image,
        "gpu_summary": f"{machine.num_gpus}x {machine.gpu_name} ({machine.gpu_ram_mb} MB VRAM)",
        "generated_at": now,
        "nvidia_smi": smi_text,
        "logs": "\n".join(log_lines),
        "lines": log_lines,
    }
