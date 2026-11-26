# Instructivo Paso a Paso: Cómo Levantar ComputeGrid y Estrategia de Despliegue

Este documento detalla cómo iniciar **ComputeGrid** paso a paso en tu entorno actual y analiza si conviene ejecutarlo de forma nativa, unificada o mediante **Docker**.

---

## 1. Paso a Paso para Levantar el Proyecto (Estado Actual)

En tu equipo ya se encuentran creados e instalados el entorno virtual de Python (`backend/.venv`), la base de datos SQLite inicializada (`backend/computegrid.db`) y los paquetes de Node (`frontend/node_modules`).

### Arranque Rápido Diario (2 Terminales PowerShell)

Abrí **dos terminales PowerShell** ubicadas en la carpeta raíz del proyecto:
`C:\Users\sfern.DESKTOP-KQTCCVI\Desktop\Ingenieria_inversa_vast`

#### Terminal 1 — Levantar el Backend (FastAPI + Simulador de Facturación)
```powershell
backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```
> **Nota:** Al usar directamente `backend\.venv\Scripts\python.exe` no necesitás ejecutar `Activate.ps1`, evitando errores de permisos de ejecución (`ExecutionPolicy`) en Windows.

Cuando veas en consola:
`Uvicorn running on http://127.0.0.1:8000`
el backend y la tarea automática de facturación (ciclo cada 60 segundos) ya estarán activos.

#### Terminal 2 — Levantar el Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
Vite iniciará el servidor de desarrollo y mostrará:
`Local: http://localhost:5173/`

---

### Acceso y Verificación en el Navegador

1. **Aplicación Web (Frontend):** Abrí http://localhost:5173
   - Vite redirige automáticamente todas las llamadas `/api/*` hacia `http://127.0.0.1:8000`.
2. **Documentación Interactiva Swagger (Backend):** http://127.0.0.1:8000/docs
3. **Health Check de la API:** http://127.0.0.1:8000/api/v1/health

#### Credenciales de Prueba (Cuenta Demo)
Podés hacer clic en el botón **"Entrar rápido con cuenta Demo"** dentro del modal de login o ingresar manualmente:
- **Usuario / Email:** `demo` o `demo@computegrid.edu`
- **Contraseña:** `demo1234`
- **Saldo inicial:** `$25.00 USD` (con 2 máquinas Host ya publicadas)

---

### Instalación desde Cero (Si clonás el proyecto en otra PC sin Docker)

Si llevás el repositorio a otra máquina limpia con **Python 3.11+** y **Node.js 18+**:

```powershell
# 1. Crear entorno virtual e instalar dependencias del backend
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt

# 2. Crear y poblar la base SQLite (15 ofertas GPU + 4 plantillas Docker + usuarios)
backend\.venv\Scripts\python.exe backend\seed.py --reset

# 3. Instalar dependencias del frontend
cd frontend
npm install
```

> **Tip:** Siempre que quieras reiniciar los saldos, instancias y ofertas al estado limpio original, ejecutá:
> `backend\.venv\Scripts\python.exe backend\seed.py --reset`

---

## 2. Evaluación Técnica: ¿Docker o Ejecución Local Mejorada?

### Diagnóstico de tu entorno actual
- **Python `3.13.2` y Node `v18.16.1`** ya están instalados y funcionando.
- **SQLite (`computegrid.db`)** es una base embebida en archivo (no requiere levantar un motor pesado como PostgreSQL o Redis).
- **Docker CLI / Docker Desktop** actualmente **no figura instalado en el `PATH`** de esta PC Windows.

### Comparativa de Alternativas

| Criterio | Opción 1: Script Local + Modo Unificado (Sin Docker) | Opción 2: Docker Compose (`backend` + `frontend` Nginx) | Opción 3: Híbrida (Ambos) |
| :--- | :--- | :--- | :--- |
| **Requisitos extra en tu PC** | Ninguno (funciona hoy mismo). | Instalar **Docker Desktop** + WSL2 (~2–4 GB RAM). | Ninguno para usar local; Docker listo para terceros. |
| **Facilidad de arranque** | **1 clic / 1 comando** (`.\iniciar.ps1` o un único puerto `:8000` sirviendo el frontend compilado). | **1 comando** (`docker compose up --build`). | Ambos disponibles según dónde lo corras. |
| **Consumo de RAM/CPU** | Muy bajo (~120 MB RAM total). | Medio/Alto en Windows por la VM de WSL2 (~2 GB RAM). | Muy bajo en uso local. |
| **Portabilidad / Entrega académica** | Requiere que quien evalúe tenga Python y Node instalados. | **Excelente:** corre idéntico en Windows, Linux o macOS sin instalar Python ni Node. | **Máxima:** sirve tanto para desarrollo rápido como para entrega/producción. |
| **Persistencia SQLite** | Directa en `backend/computegrid.db`. | Mediante volumen montado (`./backend/data:/data`) para no perder datos al recrear contenedores. | Soportada en ambos modos. |

---

## 3. Mi Recomendación

Depende de tu objetivo principal con el proyecto:

1. **Si lo vas a usar y demostrar desde tu propia PC:**
   **No hace falta instalar Docker.** Como la base es SQLite y ya tenés Python + Node configurados, la mejora más práctica es **unificar el arranque local**:
   - Hacer que FastAPI sirva automáticamente el build estático de `frontend/dist` si existe (para abrir todo en `http://127.0.0.1:8000` con un solo proceso), **y/o** crear un script `iniciar.ps1` que abra Backend + Frontend en modo desarrollo con un solo comando.
2. **Si tenés que entregarlo a un docente, subirlo a GitHub como portfolio o desplegarlo en un VPS Linux:**
   **Sí conviene agregar `Docker Compose`** (`backend/Dockerfile`, `frontend/Dockerfile` multi-stage con Nginx proxy `/api` → `backend:8000`, y `docker-compose.yml` con volumen persistente para SQLite).
3. **Sugerencia ideal (Enfoque Híbrido):**
   Implementar **el script local unificado (`iniciar.ps1` + soporte de estáticos en FastAPI)** para que lo levantes en 2 segundos en tu Windows sin instalar Docker, **y además dejar listos los archivos `Dockerfile` + `docker-compose.yml`** en el repositorio para que quede 100% portable y profesional en caso de entrega o despliegue.
