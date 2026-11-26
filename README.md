# ComputeGrid — Plataforma Académica de GPU Cloud

**ComputeGrid** es una implementación académica limpia de un marketplace descentralizado de GPUs en la nube (alquiler de instancias Docker/GPU, portal de proveedores Host y facturación proporcional por minuto), diseñada a partir del análisis previo de ingeniería inversa de tráfico HTTP/HAR y código frontend documentado en este repositorio.

---

## 1. Origen: Análisis de Ingeniería Inversa

Antes de construir ComputeGrid, el proyecto relevó la estructura real de una plataforma GPU Cloud comercial mediante capturas de red (`.har`) y análisis estático de bundles JavaScript:

1. **Extracción y Sanitización de Tráfico (`scripts/parse_har.py`, `scripts/procesar_captura_completa.py`):**
   - Filtrado de peticiones `fetch`/`xhr`/JSON excluyendo recursos estáticos y anonimizando cookies y cabeceras sensibles (`<REDACTED>`).
   - Extracción automatizada de rutas de API y módulos del frontend mediante expresiones regulares (`scripts/buscar_rutas_js.py` → `docs/rutas_extraidas_js.txt`).
2. **Documentación y Contratos Obtenidos:**
   - [docs/api_vast.md](docs/api_vast.md): Estructura del DSL de búsqueda (`q`) y los 100 campos de cada oferta de GPU.
   - [docs/arquitectura_general.md](docs/arquitectura_general.md): Mapa de 6 módulos funcionales (Autenticación/Sesión, Marketplace/Instancias, Serverless, Máquinas Host, Facturación/Pagos y Cuenta/RBAC).
   - [docs/flujo_frontend.md](docs/flujo_frontend.md): Stack React + Vite, gestión de sesión por Bearer Token y secuencia de arranque.
   - [docs/openapi_completo.yaml](docs/openapi_completo.yaml): Especificación OpenAPI 3.0 completa que sirvió como referencia de diseño para los endpoints propios de ComputeGrid.

---

## 2. Arquitectura Cliente–Servidor de ComputeGrid

```mermaid
flowchart LR
    subgraph Frontend["Frontend SPA (frontend/)"]
        UI["React 18 + TypeScript + Tailwind CSS v3"]
        Views["Marketplace · Mis Instancias · Host · Facturación"]
        Modals["LaunchModal (Plantillas + NVMe) · InstanceLogsModal (Terminal / nvidia-smi)"]
        Client["API Client (fetch + Bearer Token)"]
        UI --> Views --> Modals --> Client
    end

    subgraph Backend["Backend REST (backend/) — Puerto 8000"]
        API["FastAPI + Pydantic v2 + Static SPA"]
        Auth["Autenticación scrypt + Bearer 64-hex"]
        Logs["Simulador de Consola & nvidia-smi (logs_sim.py)"]
        Billing["Simulador de Facturación Background Task (cada 60s)"]
        DB[("SQLite (computegrid.db)\nSQLAlchemy ORM")]

        API --> Auth
        API --> Logs
        API --> DB
        Billing -->|"Descuenta dph_total / 60\nAuto-stop si credit == 0"| DB
    end

    Client -->|"HTTP JSON /api/v1/*"| API
```

---

## 3. Funcionalidades Implementadas

### Backend (`backend/`)
- **Base de Datos SQLite con SQLAlchemy ([backend/models.py](backend/models.py), [backend/database.py](backend/database.py)):**
  - `User`, `Machine` (incluye `total_earnings`), `Offer`, `Template`, `Instance` y `BillingTransaction`.
- **Marketplace y Plantillas ([backend/main.py](backend/main.py), [backend/seed.py](backend/seed.py)):**
  - `GET /api/v1/offers`: Filtrado por modelo (`gpu_name`), cantidad de GPUs (`num_gpus`), hosts verificados (`only_verified`), almacenamiento y ordenamiento por precio, precio/GPU, fiabilidad, VRAM o puntaje.
  - `GET /api/v1/templates`: **4 plantillas Docker** precargadas (*PyTorch 2.4 + JupyterLab*, *TensorFlow 2.17 GPU*, *ComfyUI / Ollama AI Studio* y *Ubuntu Base CUDA 12.4*).
  - **15 ofertas variadas** precargadas (*RTX 3090*, *RTX 4090* y *A100 80GB* en configuraciones de 1x, 2x, 4x, 6x y 8x GPUs).
- **Ciclo de Vida de Instancias y Consola Simulada ([backend/logs_sim.py](backend/logs_sim.py)):**
  - `POST /api/v1/instances`: Alquila una oferta con `template_id` y `disk_gb`, sumando automáticamente el costo proporcional del almacenamiento NVMe (`storage_dph`) a la tarifa base (`dph_base`).
  - `PATCH /api/v1/instances/{id}` y `DELETE /api/v1/instances/{id}`: Iniciar, detener o destruir instancias liberando la oferta en el Marketplace.
  - `GET /api/v1/instances/{id}/logs`: Devuelve logs realistas de arranque Docker y salida simulada de `nvidia-smi` acorde al modelo y cantidad de GPUs de la instancia.
- **Portal de Proveedores (Host):**
  - `GET /api/v1/machines`: Lista nodos propios del usuario junto con `total_earnings` y estado de alquiler.
  - `POST /api/v1/machines`: Registra un nuevo nodo GPU y crea automáticamente su oferta en el Marketplace.
- **Facturación y Simulador en Segundo Plano ([backend/billing.py](backend/billing.py)):**
  - Tarea asíncrona en el `lifespan` de FastAPI que cada **60 segundos** descuenta `dph_total / 60` del saldo de los usuarios con instancias `running`, acredita ganancias a las máquinas Host y detiene automáticamente las instancias si el saldo llega a `$0.00`.
  - `GET /api/v1/billing/transactions`, `POST /api/v1/billing/topup` (`+$10`, `+$25`, `+$50`) y `POST /api/v1/billing/tick`.
- **Modo Unificado Single-Port:**
  - Si existe el bundle de producción `frontend/dist`, FastAPI monta `/assets` y sirve `index.html` directamente en `http://127.0.0.1:8000` sin interferir con `/api/*` ni `/docs`.

### Frontend (`frontend/`)
- Barra lateral de navegación dark con saldo en vivo y tasa de gasto activa.
- **Marketplace:** Filtros por modelo de GPU, cantidad de GPUs, verificación y ordenamiento, más **Modal de Alquiler** con selección de plantilla Docker, slider de almacenamiento NVMe y desglose de tarifa por hora.
- **Mis Instancias:** Botones de control (`Iniciar`, `Detener`, `Destruir`), consumo en tiempo real y modal **Terminal / Logs** con vista de consola completa y tabla `nvidia-smi`.
- **Mis Máquinas (Host):** Formulario de publicación de nodos GPU y tabla con hardware, estado y ganancias acumuladas.
- **Facturación/Créditos:** KPIs de saldo y `spend_rate`, recarga rápida (`+$10`, `+$25`, `+$50`) e historial filtrable de transacciones.

---

## 4. Estructura del Proyecto

```text
Ingenieria_inversa_vast/
├── backend/
│   ├── Dockerfile         # Imagen Python 3.12-slim para despliegue contenedorizado
│   ├── __init__.py
│   ├── auth.py            # Hashing scrypt y autenticación Bearer
│   ├── billing.py         # Simulador de facturación en segundo plano (60s)
│   ├── database.py        # Engine SQLite y migraciones automáticas
│   ├── logs_sim.py        # Generador de logs de consola y nvidia-smi
│   ├── main.py            # API FastAPI (/api/v1/*) + servidor estático SPA
│   ├── models.py          # Modelos SQLAlchemy (User, Machine, Offer, Template, Instance, BillingTransaction)
│   ├── requirements.txt
│   ├── schemas.py         # Validación Pydantic v2
│   ├── seed.py            # Carga inicial de 15 ofertas, 4 plantillas y usuarios demo
│   └── test_api.py        # Suite de pruebas de integración
├── frontend/
│   ├── Dockerfile         # Build multi-etapa Node 20 -> Nginx 1.27 Alpine
│   ├── nginx.conf         # Configuración SPA + proxy inverso /api/ -> backend:8000
│   ├── package.json
│   ├── vite.config.ts     # Proxy de desarrollo /api -> http://127.0.0.1:8000
│   └── src/
│       ├── api/client.ts
│       ├── types/api.ts
│       ├── App.tsx
│       └── components/    # Sidebar, AuthModal, MarketplaceView, LaunchModal, InstancesView, InstanceLogsModal, HostMachinesView, BillingView
├── docs/                  # Documentación técnica, OpenAPI e instructivo de ejecución
├── scripts/               # Scripts de extracción y análisis de tráfico HAR/JS
├── docker-compose.yml     # Orquestación Backend (:8000) + Frontend Nginx (:5173) + volumen SQLite
├── iniciar.ps1            # Lanzador automático de 1 clic para Windows (unificado o dev)
└── README.md
```

---

## 5. Instrucciones para Levantar el Proyecto

Consultá también la guía detallada en [docs/instructivo_ejecucion.md](docs/instructivo_ejecucion.md).

### Opción A — Lanzador de 1 Clic en Windows (Sin Docker, Recomendado)

```powershell
# Levanta Frontend + Backend unificados en http://127.0.0.1:8000 y abre el navegador
.\iniciar.ps1

# O si ExecutionPolicy restringe scripts locales:
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1

# Para abrir modo desarrollo en 2 ventanas con Hot-Reload (:8000 + :5173):
.\iniciar.ps1 -Modo dev
```

### Opción B — Con Docker Compose (Entrega / Multiplataforma)

```powershell
docker compose up --build
```
- **Frontend Web (Nginx):** `http://localhost:5173`
- **Swagger UI (FastAPI):** `http://localhost:8000/docs`

### Opción C — Manual Paso a Paso en 2 Terminales

**Requisitos:** Python `3.11+` y Node.js `18+`.

```powershell
# Terminal 1 — Backend
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
backend\.venv\Scripts\python.exe backend\seed.py --reset
backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
```

### Pruebas Automatizadas y Build

```powershell
# Suite de pruebas de integración del backend
backend\.venv\Scripts\python.exe backend\test_api.py

# Verificación de tipos TypeScript y build de producción del frontend
cd frontend
npm run build
```

---

## 6. Credenciales del Usuario Demo

Podés crear una cuenta nueva desde la UI (recibe `$25.00` de saldo inicial) o iniciar sesión directamente con el botón **"Entrar rápido con cuenta Demo"**:

| Campo | Valor |
| :--- | :--- |
| **Correo electrónico** | `demo@computegrid.edu` |
| **Usuario** | `demo` |
| **Contraseña** | `demo1234` |
| **Saldo inicial** | `$25.00 USD` |
| **Máquinas Host precargadas** | `2` nodos propios (`cg-ar-bue-3090-02` y `cg-eu-fi-4090-02`) |
