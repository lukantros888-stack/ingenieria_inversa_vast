# Instructivo Paso a Paso: Cómo Levantar ComputeGrid (Estrategia Híbrida)

Este documento explica paso a paso cómo iniciar **ComputeGrid** utilizando cualquiera de las tres modalidades implementadas en el proyecto:

1. **Opción A — Lanzador de 1 Clic en Windows (`iniciar.ps1`):** Ideal para tu PC actual (sin necesidad de instalar Docker), sirviendo Frontend + Backend unificados en un solo puerto (`:8000`) o en modo desarrollo con Hot-Reload.
2. **Opción B — Contenedores con Docker Compose (`docker-compose.yml`):** Lista para entregas académicas, evaluación por terceros o despliegue en servidores Linux/macOS/Windows con Docker.
3. **Opción C — Arranque Manual en 2 Terminales:** Control directo de `uvicorn` y `vite` para depuración paso a paso.

---

## Opción A: Arranque Rápido en 1 Comando (`iniciar.ps1`) — Recomendado en tu PC

El script `iniciar.ps1` verifica automáticamente el entorno virtual `backend\.venv`, la base SQLite `backend\computegrid.db`, las dependencias de `frontend\node_modules` y el bundle estático `frontend\dist`, abriendo el navegador automáticamente.

Abrí una terminal **PowerShell** en la carpeta raíz del proyecto (`Ingenieria_inversa_vast`):

### 1. Modo Unificado (1 solo proceso y 1 solo puerto `:8000`)
```powershell
.\iniciar.ps1
```
> Si Windows bloquea la ejecución de scripts locales (`ExecutionPolicy`), ejecutalo así:
> ```powershell
> powershell -ExecutionPolicy Bypass -File .\iniciar.ps1
> ```

- **¿Qué hace?** FastAPI monta automáticamente `frontend/dist` y sirve tanto la interfaz React como todos los endpoints `/api/v1/*` y el simulador de facturación en un único servidor liviano.
- **URL de la Aplicación:** http://127.0.0.1:8000
- **Documentación Swagger:** http://127.0.0.1:8000/docs
- **Para detenerlo:** Presioná `Ctrl + C` en la terminal.

### 2. Parámetros útiles de `iniciar.ps1`

| Comando | Descripción |
| :--- | :--- |
| `.\iniciar.ps1` | Inicia todo unificado en `http://127.0.0.1:8000` y abre el navegador. |
| `.\iniciar.ps1 -Modo dev` | Abre **2 ventanas** separadas: Backend con `--reload` (`:8000`) y Vite con Hot-Reload (`:5173`). |
| `.\iniciar.ps1 -ResetDb` | Reinicia la base SQLite a cero (15 ofertas GPU, 4 plantillas Docker y `$25.00` en cuenta demo) antes de arrancar. |
| `.\iniciar.ps1 -Rebuild` | Recompila `frontend/dist` (`npm run build`) antes de levantar el modo unificado. |
| `.\iniciar.ps1 -Port 8080` | Cambia el puerto del modo unificado (por defecto `8000`). |
| `.\iniciar.ps1 -NoBrowser` | Inicia el servidor sin abrir una pestaña del navegador automáticamente. |

---

## Opción B: Despliegue con Docker Compose (Entrega / Multiplataforma)

El repositorio incluye configuración completa de contenedores para ejecutar el sistema en cualquier máquina que tenga **Docker Desktop** o **Docker Engine + Compose Plugin**, sin instalar Python ni Node localmente:

- `backend/Dockerfile`: Imagen `python:3.12-slim` con FastAPI, Uvicorn y persistencia SQLite en `/data/computegrid.db`.
- `frontend/Dockerfile` + `frontend/nginx.conf`: Build multi-etapa (`node:20-alpine` → `nginx:1.27-alpine`) que sirve la SPA compilada y redirige `/api/*` hacia `http://backend:8000/api/` por red interna de Docker.
- `docker-compose.yml`: Orquesta ambos servicios con `healthcheck` y volumen persistente `computegrid_sqlite`.

### Comandos de Docker Compose

```powershell
# 1. Construir imágenes y levantar contenedores (en primer plano)
docker compose up --build

# O bien en segundo plano (detached):
docker compose up --build -d
```

- **Aplicación Web (Nginx + React):** http://localhost:5173
- **API Directa / Swagger UI:** http://localhost:8000/docs

```powershell
# Detener los contenedores conservando los datos de SQLite
docker compose down

# Detener y borrar también el volumen de base de datos (reset total)
docker compose down -v
```

---

## Opción C: Arranque Manual Paso a Paso (2 Terminales sin Docker)

Si preferís ejecutar cada servidor manualmente durante el desarrollo:

### Terminal 1 — Backend (FastAPI + Simulador de Facturación cada 60s)
```powershell
# Solo la primera vez en una PC limpia:
# python -m venv backend\.venv
# backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
# backend\.venv\Scripts\python.exe backend\seed.py --reset

backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

### Terminal 2 — Frontend (Vite Dev Server con HMR)
```powershell
cd frontend
# Solo la primera vez en una PC limpia: npm install
npm run dev
```

Luego ingresá a **http://localhost:5173** (Vite redirige `/api/*` hacia `http://127.0.0.1:8000`).

### Reiniciar Base de Datos Manualmente
```powershell
backend\.venv\Scripts\python.exe backend\seed.py --reset
```

---

## Credenciales de Prueba y Verificación Rápida

Al abrir la plataforma podés crear un usuario nuevo o hacer clic en **"Entrar rápido con cuenta Demo"**:

| Campo | Valor |
| :--- | :--- |
| **Email** | `demo@computegrid.edu` |
| **Usuario** | `demo` |
| **Contraseña** | `demo1234` |
| **Saldo inicial** | `$25.00 USD` |
| **Nodos Host propios** | `2` máquinas publicadas (`cg-ar-bue-3090-02` y `cg-eu-fi-4090-02`) |

### Checklist de prueba sugerido (2 minutos)
1. **Marketplace:** Filtrá por `RTX 4090` o `RTX 3090`, hacé clic en **Alquilar**, elegí una plantilla (*PyTorch*, *TensorFlow*, *ComfyUI / Ollama* o *Ubuntu Base*) y ajustá el slider de disco NVMe para ver el desglose de tarifa por hora.
2. **Mis Instancias:** Abrí **Terminal / Logs** en la instancia activa para inspeccionar el arranque del contenedor y la tabla simulada de `nvidia-smi`.
3. **Mis Máquinas (Host):** Publicá un nuevo nodo GPU desde el formulario superior y verificá que aparezca inmediatamente tanto en tu tabla de máquinas como en el Marketplace.
4. **Facturación/Créditos:** Probá los botones de recarga rápida (`+$10`, `+$25`, `+$50`) o esperá 60 segundos con una instancia `running` para observar el descuento automático (`dph_total / 60`) en el historial de movimientos.
