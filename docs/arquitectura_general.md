# Arquitectura General y Mapa de Módulos de Vast.ai

Este documento detalla la arquitectura completa de la aplicación **Vast.ai**, reconstruida a partir del cruce entre:
1. El tráfico real capturado y sanitizado en [endpoints_completos.json](file:///c:/Users/sfern.DESKTOP-KQTCCVI/Desktop/Ingenieria_inversa_vast/docs/endpoints_completos.json) (746 peticiones filtradas, 85 endpoints únicos totales, 45 propios de `*.vast.ai`).
2. La extracción estática con expresiones regulares sobre los **129 archivos JavaScript** en `frontend_js/`, procesada por [buscar_rutas_js.py](file:///c:/Users/sfern.DESKTOP-KQTCCVI/Desktop/Ingenieria_inversa_vast/scripts/buscar_rutas_js.py) y volcada en [rutas_extraidas_js.txt](file:///c:/Users/sfern.DESKTOP-KQTCCVI/Desktop/Ingenieria_inversa_vast/docs/rutas_extraidas_js.txt) (donde se detectaron **28 constantes base**, **26 módulos de servicio en `Be.vast`** y **más de 130 rutas de API**, incluyendo aquellas que no fueron invocadas durante la navegación de la captura HAR).

---

## 1. Visión Global de la Arquitectura y Subdominios

Vast.ai divide su plataforma en tres aplicaciones frontend desacopladas y cuatro planos de backend/almacenamiento:

```mermaid
flowchart TD
    subgraph Frontends["Capa de Presentación (Frontends)"]
        MKT["vast.ai\nPortal Público, Blog, Pricing & Model Library\n(Next.js SSG/SSR + SWR)"]
        CLD["cloud.vast.ai\nConsola Cloud SPA\n(React 18 + Vite + TanStack Query + Pullstate)"]
        DOC["docs.vast.ai\nDocumentación & OpenAPI\n(Mintlify)"]
    end

    subgraph Backends["Capa de Servicios y APIs (Vast.ai)"]
        API["cloud.vast.ai/api/v0 & /api/v1\n(Alias legacy: console.vast.ai/api/v0)\nCore REST API Monolítica"]
        RUN["run.vast.ai\nPlano de Control Serverless & Autoscaler\n(Métricas, Workers y Logs en vivo)"]
        JUP["jupyter.vast.ai\nProxy WebSockets/HTTP a Instancias Jupyter\n(/jm/{ssh_idx}/{port}/tree)"]
        S3["s3.amazonaws.com/public.vast.ai\nBucket S3 Público\n(Readmes Markdown y Logs volcados por instancias)"]
        LMB["49xbmauqj3.execute-api.us-east-1.amazonaws.com\nAWS API Gateway + Lambda\n(/prod/juptester_lambda1)"]
        GCS["storage.googleapis.com/vast-public-gpu-pricing\nFeed Público de Precios GPU"]
        MET["metrics.vast.ai\nColector First-Party (Server-Side GTM)"]
    end

    MKT -->|"/_next/data/*.json\n/api/models, /api/gpu-price-ticker\n/api/hubspot/*"| API
    MKT -->|"GET gpu-pricing-public.json"| GCS
    CLD -->|"Axios (ce) + Fetch\nCookie auth_tkt & Bearer Token"| API
    CLD -->|"POST /get_autogroup_*\nPOST /get_endpoint_*"| RUN
    CLD -->|"Token Jupyter"| JUP
    CLD -->|"GET readme/{hash}.md & S3 logs"| S3
    CLD -->|"POST jup_host"| LMB
    CLD -->|"GET /g/collect"| MET
```

### Relación entre la Captura HAR y el Análisis Estático de `frontend_js/`
- **Invocados en la captura (`docs/endpoints_completos.json`)**: Endpoints públicos y de inicialización sin sesión activa (`GET /api/v0/users/current/` → `403`, `GET /api/v0/bundles/`, `GET /api/v0/gpu_types/`, `GET /api/v0/docker/tags/`, `GET /api/v0/users/undefined/templates/referral/`, `GET /api/v1/template/`, `POST /api/csp-reports`, `GET /version.json`, `GET /api/models`, `GET /api/hubspot/form`).
- **Descubiertos exclusivamente en `frontend_js/` (`docs/rutas_extraidas_js.txt`)**: Todos los flujos autenticados de alquiler (`PUT /api/v0/asks/{id}/`), gestión de instancias (`/api/v0/instances/*`, `/api/v1/instances/`), administración de máquinas host (`/api/v0/machines/*`, `/api/v0/host/*`), facturación y Stripe (`/api/v0/stripe/*`, `/api/v0/invoices/`), seguridad 2FA (`/api/v0/tfa/*`), equipos RBAC (`/api/v0/team/*`), secretos (`/api/v0/secrets/`), conectores multi-nube (`/api/v0/users/cloud/*`) y Serverless (`/api/v0/autojobs/`, `/api/v0/endptjobs/`, `https://run.vast.ai/*`).

---

## 2. Módulos Funcionales de la Aplicación

La consola principal (`cloud.vast.ai`) centraliza todas sus llamadas en el objeto `Be = { vast: ECt, s3: lht, mailchimp: aht }`. A continuación se documentan los **6 módulos funcionales**, sus endpoints, métodos HTTP, parámetros esperados y cómo interactúan entre sí.

---

### Módulo 1: Autenticación, Sesión, 2FA, OAuth y Llaves (`auth`, `tfa`, `oauth`, `verify`, `users`)

#### Flujo y Relación entre Endpoints
1. **Bootstrap de Sesión**: Al cargar la SPA, `get_user()` llama a `GET /api/v0/users/current/` enviando la cookie `auth_tkt` (`credentials: "include"`).
   - El frontend extrae además la API key de 64 caracteres hexadecimales embebida en Base64 dentro de la cookie `auth_tkt` (función `mX()`) y la guarda en `UserStore.currentApiKey`.
   - En paralelo o tras autenticar, `get_logged_in_user()` consulta `GET /api/v0/users/root/` para conocer la identidad raíz del usuario (necesario cuando el usuario cambia al contexto de un equipo o un administrador suplanta a un usuario).
2. **Inicio de Sesión y Desafío 2FA**:
   - `PUT /api/v0/users/current/` recibe `{username, password, captcha}` (token de Google reCAPTCHA v3/Enterprise con sitekey `6LfjEokUAAAAAEtA93AOFkZGKl-QzM9c5iqa320v`).
   - Si la cuenta tiene 2FA activo, devuelve `{"msg": "2fa_required", "methods": [...]}`. El frontend abre el modal 2FA, solicita el envío de código si es SMS/Email (`/api/v0/tfa/sms/` o `/api/v0/tfa/email/`) y finaliza la sesión con `POST /api/v0/tfa/` enviando `{code, secret}`.
3. **Gestión de Credenciales Programáticas**:
   - Una vez obtenida la `currentApiKey`, todas las demás llamadas envían `Authorization: Bearer <currentApiKey>`.
   - El usuario puede crear API keys adicionales con permisos restringidos en `/api/v0/auth/apikeys/` y registrar llaves públicas SSH globales en `/api/v0/ssh/`.

#### Catálogo de Endpoints del Módulo 1

| Método | Ruta de API | Invocado en HAR | Parámetros / Payload Esperado | Respuesta / Función en el Flujo |
| :--- | :--- | :---: | :--- | :--- |
| `GET` | `/api/v0/users/current/` | Sí (`403`) | Cookie `auth_tkt` o Header `Authorization: Bearer` | Devuelve el objeto `user` completo (`id`, `api_key`, `credit`, `balance`, `rights`, `email_verified`, `is_team`) o `403` `{success: false, error, msg}`. |
| `PUT` | `/api/v0/users/current/` | No | Body JSON: `{username, password, captcha}` | Inicia sesión y setea cookie `auth_tkt`. Puede responder `msg: "2fa_required"` o `"email_verification_required"`. |
| `DELETE` | `/api/v0/users/current/` | No | Body JSON: `{}` + Header `Authorization` | Cierra la sesión en el servidor (`Be.vast.users.logOut`), tras lo cual el cliente borra la cookie `auth_tkt`. |
| `GET` | `/api/v0/users/root/` | No | Cookie `auth_tkt` (`credentials: "include"`) | Devuelve el usuario físico autenticado (`loggedInUser`), invariante ante cambios de contexto a un Team. |
| `POST` | `/api/v0/users/` | No | Body JSON: `{email, username, password, ssh_key, captcha, promo, host_only, gclid, rdt_cid, twclid, li_fat_id, fbclid, referrer, utm_*, landing_page, external}` | Crea una nueva cuenta de usuario o de host (`host_only: true`) registrando la atribución de marketing. |
| `POST` | `/api/v0/tfa/` | No | Body JSON: `{code, secret, ...}` | Verifica el código de segundo factor durante el login y devuelve el objeto `user` autenticado. |
| `GET` | `/api/v0/tfa/status/` | No | Header `Authorization: Bearer` | Lista los factores 2FA configurados (SMS, Email, TOTP) y su estado. |
| `POST` | `/api/v0/tfa/sms/` | No | Body JSON: `{phone_number?, tfa_method_id?, secret?}` | Envía un código OTP por SMS al teléfono registrado o en proceso de alta. |
| `POST` | `/api/v0/tfa/sms/resend/` | No | Body JSON: `{secret?, phone_number?, tfa_method_id?}` | Reenvía el código OTP por SMS. |
| `POST` | `/api/v0/tfa/email/` | No | Body JSON: `{secret?}` o `{code}` | Envía o valida un código 2FA por correo electrónico (`sendEmailTfa` / `tfaEmail`). |
| `POST` | `/api/v0/tfa/totp-setup/` | No | Body JSON: `{}` | Genera el secreto TOTP y QR para configurar Google Authenticator / Authy. |
| `POST` | `/api/v0/tfa/confirm-new/` | No | Body JSON: `{code, secret, phone_number?, tfa_method?, label?}` | Confirma y persiste un nuevo método 2FA en la cuenta. |
| `POST` / `PUT` | `/api/v0/tfa/authorize-new-method/` | No | Body JSON: `{code, tfa_method_id, ...}` | Autoriza la adición de un nuevo método 2FA verificando un método existente. |
| `PUT` | `/api/v0/tfa/update/` | No | Body JSON: `{tfa_method_id, label?, ...}` | Actualiza la etiqueta o configuración de un método 2FA existente. |
| `PUT` | `/api/v0/tfa/regen-backup-codes/` | No | Body JSON: `{tfa_method_id?, tfa_method?, code?, secret?, backup_code?}` | Regenera los códigos de recuperación de emergencia 2FA. |
| `DELETE` | `/api/v0/tfa/` | No | Body JSON (opcional): `{target_id, tfa_method_id?, code?, backup_code?}` | Elimina un método 2FA específico o desactiva 2FA por completo. |
| `GET` | `/api/v0/oauth/state` | No | Cookie de sesión (`withCredentials: true`) | Devuelve `{state}` para protección CSRF antes de redirigir al proveedor OAuth. |
| `POST` | `/api/v0/oauth/` | No | Body JSON: `{code, provider, state, captcha, host_only, utm_*}` o `{link_token, password, captcha}` | Autentica o vincula una cuenta mediante OAuth (Google/GitHub/etc.). |
| `GET` | `/api/v0/oauth/{id}/` | No | Path param: `id` | Consulta el email/identidad de GitHub u otro proveedor OAuth (`getGithubEmail`). |
| `GET` | `/api/v0/oauth/start-discord-oauth/` | No | Header `Authorization: Bearer` | Inicia el flujo de vinculación con Discord (Client ID `1402806539424632902`). |
| `GET` | `/api/v0/oauth/connect-discord/` | No | Query params: `{code, state}` | Callback que vincula la cuenta de Discord del usuario y verifica membresía en el servidor de Vast. |
| `GET` | `/api/v0/oauth/disconnect-discord/` | No | Query params opcionales | Elimina el vínculo entre la cuenta de Vast.ai y Discord. |
| `GET` | `/api/v0/auth/apikeys/` | No | Header `Authorization: Bearer` | Lista todas las API Keys del usuario (`primary`, `team`, `api`, `session`). |
| `POST` | `/api/v0/auth/apikeys/` | No | Body JSON: `{name, permissions?}` | Crea una API Key general o con permisos acotados (ej. `{"api": {"models_write": {}}}`). |
| `DELETE` | `/api/v0/auth/apikeys/{id}/` | No | Path param: `id` | Revoca y elimina una API Key. |
| `GET` | `/api/v0/auth/machine_key/` | No | Header `Authorization: Bearer` | Obtiene la API Key específica utilizada por el daemon de las máquinas host. |
| `PUT` | `/api/v0/commands/reset_apikey/` | No | Body JSON: `{admin_session, reset_key}` | Resetea una API key comprometida. |
| `GET` | `/api/v0/auth/sessions/` | No | Header `Authorization: Bearer` | Lista las sesiones de usuario activas. |
| `DELETE` | `/api/v0/auth/sessions` | No | Body JSON: `{key_id, key, all}` | Revoca una sesión puntual o cierra todas las sesiones abiertas (`all: true`). |
| `GET` / `POST` | `/api/v0/ssh/` | No | `POST` Body: `{ssh_key}` | Lista o agrega llaves públicas SSH a nivel de cuenta (throttled a 1 req/s con `Tr`). |
| `PUT` / `DELETE` | `/api/v0/ssh/{id}/` | No | Path param: `id`; `PUT` Body: `{id, ssh_key}` | Actualiza o elimina una llave SSH global de la cuenta. |

---

### Módulo 2: Descubrimiento de Ofertas, Plantillas y Alquiler de Instancias (`bundles`, `asks`, `instances`, `volumes`, `template`, `docker`, `commands`)

#### Flujo y Relación entre Endpoints
1. **Inicialización del Buscador**:
   - El frontend obtiene el catálogo de GPUs activas desde `GET /api/v0/gpu_types/?status=active` (cacheado 24 horas en React Query) y la plantilla seleccionada o recomendada desde `GET /api/v0/users/{userId}/templates/referral/?hash_id=...` o `GET /api/v1/template/`.
   - Para validar la imagen Docker de la plantilla, consulta sus tags en `GET /api/v0/docker/tags/?repo=...` o `POST /api/v1/templates/fetch-tags/`.
2. **Búsqueda de Ofertas (Marketplace)**:
   - Construye el objeto de filtros `q` (incluyendo los requisitos de CUDA, puertos y espacio en disco exigidos por la plantilla activa) y consulta `GET /api/v0/bundles/?q={...}`.
3. **Contratación (Alquiler)**:
   - Cuando el usuario hace clic en **"Rent"** sobre una oferta con identificador `id` (`ask_contract_id`), el frontend ejecuta `PUT /api/v0/asks/{id}/` pasando la configuración de la plantilla (imagen Docker, variables de entorno, tamaño de disco `disk`, comando `onstart`, modo VM/Jupyter/SSH).
4. **Operación y Monitoreo de la Instancia**:
   - Las instancias contratadas se listan y monitorean mediante `GET /api/v0/instances/` o la versión paginada por lotes `GET /api/v1/instances/` (que agrupa hasta 200 IDs por petición).
   - Sobre cada instancia activa (`instance_id`), el usuario puede encenderla/detenerla (`PUT /api/v0/instances/{id}/`), reiniciarla (`reboot/{id}/`), reciclarla (`recycle/{id}/`), cambiar su plantilla (`update_template/{id}/`), inyectar llaves SSH (`/api/v0/instances/{id}/ssh/`), explorar sus archivos (`directory-listings`), pedir sus logs (`request_logs/{id}/` → descargados luego desde `s3.amazonaws.com/public.vast.ai`), probar la conexión a Jupyter (`juptester_lambda1` → `jupyter.vast.ai`) o sincronizar datos con nubes externas (`commands/rclone/` y `commands/copy_direct/`).

#### Catálogo de Endpoints del Módulo 2

| Método | Ruta de API | Invocado en HAR | Parámetros / Payload Esperado | Respuesta / Función en el Flujo |
| :--- | :--- | :---: | :--- | :--- |
| `GET` | `/api/v0/gpu_types/` | Sí (`200`) | Query: `?status=active` | Devuelve `{success, count, gpu_types: [...]}` con nombres y especificaciones de GPUs para poblar filtros. |
| `GET` | `/api/v0/bundles/` | Sí (`200`) | Query: `?q=<URL-encoded JSON DSL>` | Devuelve `{offers: [...], truncated: bool}` con hasta 100 campos por oferta de hardware. |
| `PUT` | `/api/v0/asks/{id}/` | No | Path: `id` (ID de la oferta); Body JSON con configuración del contenedor/VM (`image`, `disk`, `env`, `onstart`, `runtype`, etc.) | **Crea/alquila una instancia** a partir de una oferta del marketplace. |
| `GET` | `/api/v0/instances/` | No | Header `Authorization: Bearer` | Lista todas las instancias del usuario (`{instances: [...]}`). |
| `GET` | `/api/v1/instances/` | No | Query: `select_filters` (JSON con `{id: {in: [...]}}`), `limit` (hasta 200) | Endpoint v1 paginado (`{instances: [...], next_token}`) usado para refrescar instancias por lotes. |
| `GET` | `/api/v0/instances/{id}/` | No | Path: `id` | Devuelve el detalle de una instancia específica (`{instances: {...}}`). |
| `PUT` | `/api/v0/instances/{id}/` | No | Path: `id`; Body JSON: `{state: "running" \| "stopped"}` o `{label: "nuevo_nombre"}` | Detiene/arranca una instancia (`updateInstanceState`) o modifica su etiqueta visible (`changeLabel`). |
| `DELETE` | `/api/v0/instances/{id}/` | No | Path: `id` | Destruye definitivamente la instancia y termina la facturación del contrato. |
| `GET` | `/api/v0/instances/count/` | No | Header `Authorization: Bearer` | Devuelve `{count: <int>}` con el total de instancias activas. |
| `GET` | `/api/v0/instances/filters/` | No | Header `Authorization: Bearer` | Devuelve las opciones de filtrado aplicables a las instancias del usuario. |
| `GET` | `/api/v0/instances/balance/{id}/` | No | Path: `id` | Consulta el balance financiero y cargos acumulados de una instancia. |
| `PUT` | `/api/v0/instances/prepay/{id}/` | No | Path: `id`; Body JSON: `{amount}` | Prepaga crédito sobre una instancia para obtener descuento de instancia reservada. |
| `PUT` | `/api/v0/instances/reboot/{id}/` | No | Path: `id`; Body: `null` | Reinicia el contenedor o máquina virtual de la instancia. |
| `PUT` | `/api/v0/instances/recycle/{id}/` | No | Path: `id`; Body JSON: `{instance_id}` | Destruye y recrea el contenedor limpio manteniendo la reserva de la máquina (`recycleInstance`). |
| `PUT` | `/api/v0/instances/update_template/{id}/` | No | Path: `id`; Body JSON: `{instance_id, template_hash_id, template_id, recycle}` | Reconfigura una instancia existente con una nueva plantilla Docker. |
| `PUT` | `/api/v0/instances/request_logs/{id}/` | No | Path: `id`; Query: `?daemon_logs=bool`; Body JSON: `{tail: 1000, daemon_logs: "true"\|"false", filter: ""}` | Solicita al host subir los logs del contenedor o del daemon a S3 (también usado con `filter: "VM created"` para verificar arranque de VMs). |
| `GET` / `POST` | `/api/v0/instances/{id}/ssh/` | No | Path: `id`; `POST` Body: `{instance_id, ssh_key}` | Lista o asocia una clave SSH pública a una instancia en ejecución (throttled a 2 s). |
| `PUT` | `/api/v0/instances/ssh/{id}/` | No | Path: `id`; Body JSON: `{instance_id}` | Sincroniza/conecta las llaves SSH de la cuenta con la instancia. |
| `DELETE` | `/api/v0/instances/{id}/ssh/{keyId}/` | No | Path: `id`, `keyId` | Revoca una llave SSH específica dentro de la instancia. |
| `POST` | `/api/v0/instances/{id}/directory-listings/` | No | Path: `id`; Body JSON: `{path, dirs_only}` | Crea una solicitud asíncrona para listar archivos de un directorio dentro de la instancia. |
| `GET` | `/api/v0/instances/{id}/directory-listings/{requestId}/` | No | Path: `id`, `requestId` | Hace polling del resultado del listado de directorios solicitado. |
| `POST` / `DELETE` | `/api/v0/commands/rclone/` | No | `POST` Body: `{src, dst, instance_id, selected (cloudConnectionId), transfer}` | Ejecuta o cancela una transferencia `rclone` entre una instancia y un proveedor Cloud externo. |
| `PUT` / `DELETE` | `/api/v0/commands/copy_direct/` | No | `PUT` Body: `{client_id: "me", src_id, dst_id, src_path?, dst_path?, client_context?}`; `DELETE` Body: `{client_id: "me", dst_id}` | Inicia o cancela una copia directa (`rsync`) entre dos instancias o volúmenes de Vast.ai. |
| `POST` | `/api/v0/commands/get_copy_size/` | No | Body JSON: `{client_id: "me", src_id, src_path}` | Calcula el peso en bytes de la ruta origen antes de copiar. |
| `GET` / `PUT` / `POST` / `DELETE` | `/api/v0/volumes/` | No | `GET` Query: params; `PUT`/`POST`/`DELETE` Body JSON: payload del volumen | Lista volúmenes contratados (`GET`), alquila un volumen local (`PUT`), crea una oferta de volumen (`POST`) o elimina un volumen (`DELETE`). |
| `PUT` | `/api/v0/network_volumes/` | No | Body JSON: configuración del volumen | Crea o asocia un volumen de almacenamiento en red (`createNetworkVolume`). |
| `POST` | `/api/v0/network_volumes/search/` | No | Body JSON: filtros de búsqueda | Busca ofertas disponibles de volúmenes de red (`getNetworkVolumeOffers`). |
| `GET` | `/api/v1/template/` | Sí (`200`) | Query: `order_by`, `limit`, `select_filters`, `category`, `after_token` | Busca plantillas paginadas por categoría (`recommended`, `created`, `autoscaler`, `popular`, `recent`, `all`). Devuelve `{success, templates_found, templates, next_token}`. |
| `PUT` | `/api/v1/template/` | No | Body JSON: objeto completo del template | Guarda o actualiza una plantilla en el motor v1 (`saveTemplate`). |
| `GET` / `POST` / `DELETE` | `/api/v0/template/` | No | `GET` Query: `{query, select_filters}`; `POST` Body: template; `DELETE` Body: `{template_id}` | Consulta plantilla por hash v2 (`GET`), crea una nueva plantilla (`POST`) o la elimina (`DELETE`). |
| `GET` | `/api/v0/template/params` | No | Header `Authorization: Bearer` | Obtiene los parámetros válidos para el editor de plantillas. |
| `GET` | `/api/v0/users/{userId}/templates/referral/` | Sí (`200`, `429`) | Path: `userId` (`undefined` si es anónimo); Query: `?hash_id=...` | Obtiene la plantilla referida junto con listas `templates`, `referral_templates`, `popular`, `recommended` y `autoscaler`. |
| `GET` | `/api/v0/users/{userId}/templates/popular/` | No | Path: `userId`; Query: `?query=...` | Busca plantillas populares por texto libre. |
| `GET` | `/api/v0/users/{userId}/templates/autoscaler/` | No | Path: `userId`; Query opcional | Obtiene plantillas preparadas para grupos de autocalado. |
| `GET` | `/api/v0/users/{userId}/templates/null/` | No | Path: `userId` | Lista plantillas públicas generales (`getPublicTemplates`). |
| `GET` | `/api/v0/users/{userId}/created-templates/` | No | Path: `userId` | Lista las plantillas creadas por el usuario (`getUserTemplates`). |
| `GET` | `/api/v0/users/{userId}/templates/{hash}/` | No | Path: `userId`, `hash` | Recupera una plantilla específica por su `hash_id`. |
| `POST` / `DELETE` | `/api/v0/users/{userId}/templates/` | No | `POST` Body: `{templates: [...], is_an_edit?, readme?, referral_template_id?}`; `DELETE` Body: `{template_id}` | Crea, edita o elimina plantillas personalizadas del usuario. |
| `POST` | `/api/v0/users/{userId}/template/` | No | Path: `userId`; Body JSON: `{template_id}` | Guarda una plantilla existente en la colección personal del usuario. |
| `GET` | `/api/v0/docker/tags/` | Sí (`200`) | Query: `?repo=<namespace/image>` (ej. `vastai/base-image`) | Devuelve un array JSON con los tags de Docker Hub (`name`, `full_size`, `last_updated`, `images`, `tag_status`). |
| `POST` | `/api/v1/templates/fetch-tags/` | No | Body JSON: `{image, server, username?, token?, template_id?}` | Obtiene tags de un registro contenedor público o privado. |
| `POST` | `/api/v1/templates/validate-auth/` | No | Body JSON: `{server, username, token}` | Valida credenciales de Docker Registry privado antes de guardar una plantilla. |
| `GET` | `/api/v0/model_library/` | No | Sin parámetros | Lista los modelos de IA del catálogo de la consola (`models` con `slug`, `metadata`, `deployable`, `serverless_ready`, `endpoint.pricing`). |
| `GET` | `/api/v0/model_library/{slug}/` | No | Path: `slug` | Obtiene la ficha técnica y configuración de playground de un modelo (`model`). |

---

### Módulo 3: Serverless y Grupos de Autocalado (`autojobs`, `endptjobs`, `serverless`, `run.vast.ai`)

#### Flujo y Relación entre Endpoints
1. **Configuración de Recursos en Core API (`cloud.vast.ai`)**:
   - El usuario estima costos con `GET /api/v0/serverless/price_estimate/`, crea un endpoint Serverless en `POST /api/v0/endptjobs/?autoscaler_instance=prod` y asocia uno o más grupos de workers autocalables en `POST /api/v0/autojobs/?autoscaler_instance=prod`.
2. **Telemetría Operativa en el Plano de Control (`run.vast.ai`)**:
   - Mientras el CRUD administrativo vive en `cloud.vast.ai/api/v0/`, el estado en tiempo real (workers activos, logs de contenedores y estadísticas de latencia/peticiones) se consulta mediante peticiones `POST` autenticadas con `{id, api_key}` directamente contra `https://run.vast.ai`.
3. **Métricas Históricas y Tasa de Gasto**:
   - Los gráficos históricos de consumo Serverless se alimentan de `POST /api/v0/serverless/metrics/`, a partir de cuyos resultados (`results.cost`) el frontend calcula la derivada temporal para graficar el `spendRate`.

#### Catálogo de Endpoints del Módulo 3

| Método | Ruta de API | Invocado en HAR | Parámetros / Payload Esperado | Respuesta / Función en el Flujo |
| :--- | :--- | :---: | :--- | :--- |
| `GET` / `POST` | `/api/v0/autojobs/?autoscaler_instance=prod` | No | `POST` Body: configuración del Autogroup | Lista o crea grupos de autocalado de GPUs (`Be.vast.autojobs`). |
| `PUT` / `DELETE` | `/api/v0/autojobs/{id}/?autoscaler_instance=prod` | No | Path: `id`; `PUT` Body: cambios del Autogroup | Modifica parámetros de escalado o destruye un Autogroup. |
| `GET` / `POST` | `/api/v0/endptjobs/?autoscaler_instance=prod` | No | `POST` Body: configuración del Endpoint | Lista o crea endpoints de inferencia Serverless (`Be.vast.endptjobs`). |
| `PUT` / `DELETE` | `/api/v0/endptjobs/{id}/?autoscaler_instance=prod` | No | Path: `id`; `PUT` Body: cambios del Endpoint | Actualiza o elimina un endpoint Serverless. |
| `POST` | `/api/v0/serverless/metrics/` | No | Body JSON: `{start_date, end_date, step, type, metrics, resource_id}` | Devuelve series temporales de métricas y costos (`{results: {cost: [...]}}`). |
| `GET` | `/api/v0/serverless/price_estimate/` | No | Query params con requisitos del modelo/GPU | Calcula el costo estimado por hora/petición para Serverless. |
| `POST` | `https://run.vast.ai/get_autogroup_stats/` | No | Body JSON: `{api_key, id, t1, t2, max_elements: 1000, metric_name}` | Obtiene estadísticas de rendimiento del grupo de autocalado en el intervalo `[t1, t2]`. |
| `POST` | `https://run.vast.ai/get_autogroup_logs/` | No | Body JSON: `{id, api_key, tail: 10000}` | Descarga las últimas líneas de log de un Autogroup. |
| `POST` | `https://run.vast.ai/get_autogroup_workers/` | No | Body JSON: `{id, api_key}` | Lista el estado de cada worker individual dentro de un Autogroup. |
| `POST` | `https://run.vast.ai/update_workers/` | No | Body JSON: `{workergroup_id, api_key, cancel_update: bool}` | Inicia o cancela el redespliegue de workers de un grupo. |
| `POST` | `https://run.vast.ai/get_endpoint_stats/` | No | Body JSON: `{api_key, id, endpoint, t1, t2, max_elements: 1000, metric_name}` | Devuelve métricas en vivo de un endpoint Serverless. |
| `POST` | `https://run.vast.ai/get_endpoint_workers/` | No | Body JSON: `{id, api_key}` | Lista los workers asociados a un endpoint Serverless. |
| `POST` | `https://run.vast.ai/get_endpoint_logs/` | No | Body JSON: `{id, api_key, tail: 10000}` | Descarga los logs del router/endpoint Serverless. |

---

### Módulo 4: Gestión de Máquinas y Hosting (`machines`, `host`, `users`)

#### Flujo y Relación entre Endpoints
1. **Inventario y Salud de la Flota**:
   - El proveedor de hardware (Host) consulta sus servidores en `GET /api/v0/machines/?include_offline=1` y el conteo global de errores en `GET /api/v0/machines/errors/count/`.
   - Para cada máquina puede ver los contratos activos de clientes (`GET /api/v0/machines/{id}/contracts/`), reportes de fallas (`GET /api/v0/machines/{id}/reports/` y `GET /api/v0/users/{userId}/machine-reports/`) y confirmarlos (`POST /api/v0/users/{userId}/machine-reports/acknowledge/`).
2. **Publicación de Precios y Ofertas (`Asks` y `Bids`)**:
   - El host publica o modifica sus precios por hora bajo demanda mediante `PUT /api/v0/machines/create_asks/` (individual) o `PUT /api/v0/machines/bulk_create_asks/` (masivo), y fija el piso de subasta interrumpible con `PUT /api/v0/machines/{id}/minbid/` o `PUT /api/v0/machines/minbid/`.
   - Si desea retirar máquinas del mercado, invoca `DELETE /api/v0/machines/{id}/asks/` o `DELETE /api/v0/machines/bulk_asks/`.
3. **Mantenimiento, Autodiagnóstico y SLA**:
   - Programa ventanas de mantenimiento con `POST /api/v0/machines/maintenances/batch/` y notifica a los clientes con `PUT /api/v0/machines/dnotify/`.
   - Ejecuta pruebas de verificación consultando logs en `PUT /api/v0/machines/self-test/request-logs/` y evalúa elegibilidad para contratos SLA mediante `/api/v0/host/sla_ask_allowed/` y `/api/v0/host/sla_backtest/`.

#### Catálogo de Endpoints del Módulo 4

| Método | Ruta de API | Invocado en HAR | Parámetros / Payload Esperado | Respuesta / Función en el Flujo |
| :--- | :--- | :---: | :--- | :--- |
| `GET` | `/api/v0/machines/` | No | Query opcional: `?include_offline=1` | Devuelve la lista de máquinas registradas por el host y sus métricas de ocupación. |
| `GET` | `/api/v0/machines/{id}/` | No | Path: `id` | Devuelve el estado detallado de una máquina física individual. |
| `PUT` | `/api/v0/machines/create_asks/` | No | Body JSON: `{machine, price, disk_cost, inet_up_cost, inet_down_cost, min_chunk, end_date, ...}` | Crea o actualiza la oferta pública (`ask`) de una máquina host. |
| `PUT` | `/api/v0/machines/bulk_create_asks/` | No | Body JSON: `{machine_ids: [...], ...askParams}` | Publica o actualiza precios `ask` en lote para múltiples máquinas. |
| `DELETE` | `/api/v0/machines/{id}/asks/` | No | Path: `id` | Elimina las ofertas públicas de una máquina para dejar de recibir nuevos inquilinos. |
| `DELETE` | `/api/v0/machines/bulk_asks/` | No | Body JSON: `{machine_ids: [...]}` | Retira del marketplace las ofertas de múltiples máquinas simultáneamente. |
| `PUT` | `/api/v0/machines/create_bids/` | No | Body JSON: parámetros de puja | Configura parámetros de subasta sobre máquinas. |
| `PUT` | `/api/v0/machines/{id}/minbid/` | No | Path: `id`; Body JSON: `{price, ...}` | Fija el precio mínimo de subasta (`min_bid`) para una máquina. |
| `PUT` | `/api/v0/machines/minbid/` | No | Body JSON: `{machine_ids: [...], price, ...}` | Fija el `min_bid` en lote para varias máquinas. |
| `GET` | `/api/v0/machines/{id}/contracts/` | No | Path: `id` | Devuelve `{contracts: [...]}` con los alquileres activos o históricos de la máquina. |
| `POST` | `/api/v0/machines/maintenances/` | No | Body JSON: `{machine_ids: [...]}` | Obtiene las ventanas de mantenimiento programadas para una lista de máquinas. |
| `DELETE` | `/api/v0/machines/maintenances/` | No | Query: `?maintenance_id=<id>` | Cancela una ventana de mantenimiento programada (variante por query param). |
| `DELETE` | `/api/v0/machines/maintenances/{id}/` | No | Path: `id` | Cancela una ventana de mantenimiento programada por ID en ruta. |
| `POST` | `/api/v0/machines/maintenances/batch/` | No | Body JSON: `{machine_ids: [...], sdate: <unix_ts>, duration: <sec>, maintenance_category: <str>}` | Agenda ventanas de mantenimiento en lote para múltiples máquinas. |
| `DELETE` | `/api/v0/machines/maintenances/batch/` | No | Body JSON: `{maintenance_ids: [...]}` | Elimina múltiples ventanas de mantenimiento en una sola llamada. |
| `PUT` | `/api/v0/machines/{id}/dnotify/` | No | Path: `id`; Body JSON: `{sdate: <unix_ts>, duration: <sec>, client_id: "me"}` | Notifica un mantenimiento próximo a los clientes alojados en la máquina `id`. |
| `PUT` | `/api/v0/machines/dnotify/` | No | Body JSON: `{sdate: <unix_ts>, duration: <sec>, machine_ids: [...], client_id: "me"}` | Notifica mantenimiento próximo en lote para varias máquinas. |
| `PUT` | `/api/v0/machines/self-test/request-logs/` | No | Query: `?instance_id=<id>&tail=5000`; Body: `null` | Solicita los logs de la instancia de autodiagnóstico (self-test) de una máquina. |
| `GET` | `/api/v0/machines/{id}/reports/` | No | Path: `id` | Lista los reportes de incidentes técnicos de una máquina específica. |
| `PUT` | `/api/v0/machines/{id}/report/` | No | Path: `id`; Body JSON: `{instance_id, problem, message}` | Envía un reporte de mal funcionamiento sobre una máquina alquilada. |
| `GET` | `/api/v0/machines/errors/count/` | No | Header `Authorization: Bearer` | Devuelve la cantidad de errores pendientes en las máquinas del host. |
| `POST` | `/api/v0/machines/notice/dismiss/` | No | Body JSON: `{notice_id}` | Descarta un aviso o alerta en el panel de hosting. |
| `GET` | `/api/v0/users/{userId}/machine-reports/` | No | Path: `userId` | Lista todos los reportes de fallos sobre las máquinas pertenecientes al usuario host. |
| `POST` | `/api/v0/users/{userId}/machine-reports/acknowledge/` | No | Path: `userId`; Body JSON: `{report_ids: [...]}` | Marca una lista de reportes de fallos de máquinas como leídos/atendidos. |
| `GET` | `/api/v0/host/sla_ask_allowed/` | No | Header `Authorization: Bearer` | Indica si el host está habilitado para publicar ofertas con garantía SLA. |
| `GET` | `/api/v0/host/sla_backtest/` | No | Query params de simulación SLA | Calcula resultados históricos de cumplimiento SLA para las máquinas del host. |

---

### Módulo 5: Facturación, Pagos, Créditos y Payouts (`stripe`, `standard`, `users`, `commands`)

#### Flujo y Relación entre Endpoints
1. **Monitoreo de Consumo y Facturas**:
   - El panel de facturación consulta la tasa de gasto activa en `GET /api/v0/users/spend-rate/` y el historial de facturas/cargos mediante `GET /api/v0/invoices/` o `GET /api/v0/users/{userId}/invoices/`.
2. **Gestión de Tarjetas y Recarga de Créditos (Stripe / Cripto)**:
   - El frontend inicializa **Stripe.js** con la clave pública de producción `pk_live_CwjUfn0zVGrdKmcpahujDXFD`.
   - Para vincular una tarjeta usa `POST /api/v0/stripe/attach-payment-method/` o `POST /api/v0/users/current/payment-checkout/`, y administra las tarjetas guardadas en `/api/v0/users/{userId}/payment-methods/`.
   - Para comprar créditos con tarjeta: crea la intención de pago en `POST /api/v0/stripe/payment-intent/` (`{paymentMethodId, amount, saveCard}`), confirma con Stripe en el navegador si requiere 3D Secure (`stripe.confirmCardPayment`), y notifica al backend en `POST /api/v0/stripe/confirm-payment-status/`.
   - Alternativamente, permite recargar saldo con criptomonedas generando órdenes en `POST /api/v0/users/current/payment-crypto-com/` o `POST /api/v0/users/current/payment-bitpay/`.
3. **Cobros de Hosts (Payouts vía Stripe Connect)**:
   - Los hosts vinculan su cuenta bancaria para recibir ganancias solicitando un link de onboarding en `GET /api/v0/stripe-connect-start/`, acceden a su panel mediante `GET /api/v0/stripe-connect-redirect/`, procesan el callback en `GET /api/v0/stripe-connect-return/{id}/` y pueden desvincularla con `GET /api/v0/stripe-connect-disconnect/`.

#### Catálogo de Endpoints del Módulo 5

| Método | Ruta de API | Invocado en HAR | Parámetros / Payload Esperado | Respuesta / Función en el Flujo |
| :--- | :--- | :---: | :--- | :--- |
| `GET` | `/api/v0/users/spend-rate/` | No | Header `Authorization: Bearer` | Devuelve la tasa de gasto actual del usuario por hora/día. |
| `GET` | `/api/v0/invoices/` | No | Query: `select_cols`, `select_filters`, `user_id`, `limit` (JSON serializado) | Consulta avanzada de facturas y cargos históricos (`Be.vast.standard.getInvoices`). |
| `GET` | `/api/v0/users/{userId}/invoices/` | No | Path: `userId`; Query: filtros serializados | Lista las facturas emitidas para el usuario (`Be.vast.users.getInvoices`). |
| `GET` | `/api/v0/users/{userId}/payment-methods/` | No | Path: `userId` | Lista los métodos de pago (tarjetas) registrados por el usuario. |
| `PUT` | `/api/v0/users/{userId}/payment-methods/{pmId}/` | No | Path: `userId`, `pmId`; Body JSON: `{primary: true}` | Define una tarjeta guardada como método de pago predeterminado. |
| `DELETE` | `/api/v0/users/{userId}/payment-methods/{pmId}/` | No | Path: `userId`, `pmId` | Elimina un método de pago guardado. |
| `POST` | `/api/v0/users/current/payment-checkout/` | No | Header `Authorization: Bearer` | Inicia flujo de checkout para agregar tarjeta (`addCard`). |
| `POST` | `/api/v0/stripe/attach-payment-method/` | No | Body JSON: `{paymentMethodId}` | Asocia un `PaymentMethod` de Stripe al cliente en Vast.ai. |
| `POST` | `/api/v0/stripe/payment-intent/` | No | Body JSON: `{paymentMethodId, amount, saveCard}` | Crea un `PaymentIntent` en Stripe para recargar saldo. |
| `POST` | `/api/v0/stripe/confirm-payment-status/` | No | Body JSON: `{payment_intent}` | Verifica y acredita en el backend un `PaymentIntent` completado. |
| `POST` | `/api/v0/users/current/credit/` | No | Body JSON: `{credit_amount, ...}` | Acredita saldo en la cuenta actual (`add_credit`). |
| `POST` | `/api/v0/users/current/credit-pay/` | No | Body JSON: datos de pago | Procesa un pago manual con créditos (`payCredits`). |
| `PUT` | `/api/v0/commands/transfer_credit/` | No | Body JSON: `{recipient, amount}` | Transfiere créditos desde la cuenta actual hacia otro usuario. |
| `POST` | `/api/v0/users/current/payment-crypto-com/` | No | Body JSON: `{amount_cents: <amount*100>, currency: "USD"}` | Genera una sesión de pago con criptomonedas vía Crypto.com Pay. |
| `POST` | `/api/v0/users/current/payment-bitpay/` | No | Body JSON: `{amount, currency: "USD", description: "Vast.ai Credits"}` | Genera un invoice de pago cripto vía BitPay. |
| `GET` | `/api/v0/stripe-connect-start/` | No | Query params opcionales | Obtiene la URL de onboarding de Stripe Connect para pagos a hosts. |
| `GET` | `/api/v0/stripe-connect-redirect/` | No | Header `Authorization: Bearer` | Obtiene el enlace de redirección al dashboard de Stripe Connect. |
| `GET` | `/api/v0/stripe-connect-return/{id}/` | No | Path: `id` | Verifica el retorno tras completar el flujo de Stripe Connect. |
| `GET` | `/api/v0/stripe-connect-disconnect/` | No | Header `Authorization: Bearer` | Desconecta la cuenta de Stripe Connect asociada al host. |

---

### Módulo 6: Configuración de Cuenta, Equipos (RBAC), Secretos, Conectores Cloud y Telemetría (`teams`, `secrets`, `users/cloud`, `newsletter`, `telemetry`)

#### Flujo y Relación entre Endpoints
1. **Organizaciones y Equipos (RBAC)**:
   - Un usuario puede crear un equipo (`POST /api/v0/team/`), definir roles con matrices de permisos (`POST /api/v0/team/roles/`), invitar miembros (`POST /api/v0/team/invite/` → aceptado con `GET /api/v0/team/invite/{code}/`) y asignarles roles (`/api/v0/team/members/{id}/roles/`).
   - Al cambiar entre su cuenta personal y la del equipo en la UI, el frontend llama a `PUT /api/v0/users/save-context/` con `{context_key_id}` y reemplaza `UserStore.currentApiKey` por la API key del equipo.
2. **Bóveda de Secretos y Conectores Cloud**:
   - Los secretos y variables de entorno reutilizables en plantillas se gestionan en `/api/v0/secrets/` (el frontend enmascara automáticamente los valores recibidos con `"********"`).
   - Las credenciales para sincronizar datos con **Google Drive**, **Amazon S3**, **Dropbox**, **Backblaze B2** y **Hugging Face** se administran en `/api/v0/users/cloud/` y luego se referencian por `id` (`cloudConnectionId`) al invocar `POST /api/v0/commands/rclone/`.
3. **Telemetría, Soporte y Marketing**:
   - El widget de soporte **Crisp Chat** (Website ID `734d7b1a-86fc-470d-b60a-f6d4840573ae`) verifica la identidad del usuario mediante `GET /api/v0/users/crisp-identity/`.
   - El navegador reporta violaciones de Content Security Policy a `POST /api/csp-reports` y verifica actualizaciones de versión de la SPA cada 60 segundos en `GET /version.json`.

#### Catálogo de Endpoints del Módulo 6

| Método | Ruta de API | Invocado en HAR | Parámetros / Payload Esperado | Respuesta / Función en el Flujo |
| :--- | :--- | :---: | :--- | :--- |
| `PUT` | `/api/v0/users/` | No | Body JSON: campos de configuración del perfil | Actualiza ajustes generales del usuario (`editUser` / `updateUser`). |
| `PUT` | `/api/v0/users/{userId}/` | No | Path: `userId`; Body JSON: `{email}` u otros atributos | Modifica el email o datos del usuario (`editEmail` / `edit_user`). |
| `POST` | `/api/v0/users/{userId}/verify-email/` | No | Path: `userId`; Body JSON: `{email, username}` | Reenvía el correo de verificación de dirección de email. |
| `POST` | `/api/v0/users/current/change-email/` | No | Body JSON: `{username}` | Inicia solicitud de cambio de correo electrónico. |
| `POST` | `/api/v0/users/current/password-resets/` | No | Body JSON: `{username}` | Envía correo de restablecimiento de contraseña (`resetPassword`). |
| `PUT` | `/api/v0/users/save-context/` | No | Body JSON: `{context_key_id}` | Persiste el contexto de sesión activo (personal vs. equipo). |
| `GET` | `/api/v0/audit_logs/` | No | Query: `select_filters` (JSON serializado) | Devuelve los registros de auditoría de seguridad de la cuenta. |
| `GET` | `/api/v0/users/{userId}/referral-count/` | No | Path: `userId` | Consulta cantidad de usuarios referidos y ganancias por referidos. |
| `PUT` | `/api/v0/referral/{code}/` | No | Path: `code`; Body: `{}` | Registra un clic o conversión de código de referido. |
| `GET` | `/api/v1/counts/` | No | Header `Authorization: Bearer` | Devuelve `{data: {total_instances, total_volumes}}` para actualizar badges de la UI. |
| `POST` | `/api/v0/team/` | No | Body JSON: `{team_name, transfer_credit}` | Crea un nuevo equipo y opcionalmente transfiere crédito inicial. |
| `PUT` | `/api/v0/team/` | No | Body JSON: `{team_name}` | Actualiza el nombre del equipo. |
| `DELETE` | `/api/v0/team/` | No | Header `Authorization: Bearer` | Elimina el equipo actual. |
| `PUT` | `/api/v0/team/transfer/` | No | Body JSON: `{new_team_owner_id, delete_billing}` | Transfiere la propiedad del equipo a otro miembro. |
| `POST` | `/api/v0/team/invite/` | No | Body JSON: `{email, role}` | Invita a un usuario por correo electrónico con un rol asignado. |
| `GET` | `/api/v0/team/invite/{code}/` | No | Path: `code` | Acepta una invitación de ingreso a un equipo. |
| `GET` | `/api/v0/team/members/` | No | Header `Authorization: Bearer` | Lista los miembros actuales del equipo. |
| `DELETE` | `/api/v0/team/members/{memberId}/` | No | Path: `memberId` | Elimina a un miembro del equipo. |
| `POST` / `PUT` / `DELETE` | `/api/v0/team/members/{memberId}/roles/` | No | `POST` Body: `{role}`; `PUT` Body: `{member_id, role_id}`; `DELETE` Query: `?role=...` | Agrega, reemplaza o quita un rol a un miembro del equipo. |
| `GET` | `/api/v0/team/roles-full/` | No | Header `Authorization: Bearer` | Lista todos los roles del equipo con su definición completa de permisos. |
| `POST` | `/api/v0/team/roles/` | No | Body JSON: `{name, permissions}` | Crea un nuevo rol RBAC en el equipo. |
| `PUT` / `DELETE` | `/api/v0/team/roles/{roleId}/` | No | Path: `roleId`; `PUT` Body: `{name, permissions}` | Edita o elimina un rol del equipo. |
| `GET` | `/api/v0/team/sessions/` | No | Header `Authorization: Bearer` | Lista las sesiones activas de los miembros del equipo. |
| `GET` | `/api/v0/team/apikeys/` | No | Header `Authorization: Bearer` | Lista las API Keys creadas dentro del equipo. |
| `GET` | `/api/v0/team/balances/` | No | Header `Authorization: Bearer` | Obtiene el estado de saldo y gastos del equipo. |
| `GET` | `/api/v0/secrets/` | No | Header `Authorization: Bearer` | Lista las claves de secretos del usuario (`{secrets: {...}}`). |
| `POST` | `/api/v0/secrets/` | No | Body JSON: `{key, value}` o `{env_vars: {...}}` | Crea uno o varios secretos cifrados para plantillas. |
| `PUT` | `/api/v0/secrets/` | No | Body JSON: `{key, value}` | Actualiza el valor de un secreto existente. |
| `DELETE` | `/api/v0/secrets/` | No | Body JSON: `{key}` | Elimina un secreto almacenado. |
| `GET` | `/api/v0/users/cloud/` | No | Header `Authorization: Bearer` | Lista conexiones Cloud (`[{id, cloud_service_id, cloud_type, user_given_name}]`). |
| `POST` | `/api/v0/users/cloud/` | No | Body JSON según `provider`: `b2` (`key_id`, `application_key`), `dropbox` (`code`, `state`), `drive` (`code`), `s3` (`access_key`, `secret_access_key`), `hf` (`namespace`, `access_key`, `secret_access_key`) | Registra una nueva integración de almacenamiento Cloud o Hugging Face. |
| `DELETE` | `/api/v0/users/cloud/` | No | Body JSON: `{id}` | Elimina una integración de almacenamiento Cloud. |
| `GET` | `/api/v0/users/cloud/dropbox/start/` | No | Query: `?name=<user_given_name>` | Inicia el flujo OAuth para conectar Dropbox. |
| `GET` | `/api/v0/users/crisp-identity/` | No | Header `Authorization: Bearer` (opcional) | Devuelve `{user_id, email, signature, ...}` o `204 No Content` para identificar al usuario en Crisp Chat. |
| `GET` | `/api/v0/telemetry/token/` | No | Header `Authorization: Bearer` | Emite un token temporal (`{token, telemetry_url, expires_in_sec}`) para envío de telemetría. |
| `POST` | `/api/csp-reports` | Sí (`204`) | Body JSON: `[{"document-uri", "violated-directive", "effective-directive", "blocked-uri", "source-file", "line-number", "column-number", "disposition"}]` | Recibe reportes de violaciones de políticas CSP generados por el navegador (`vastCspReporter`). |
| `GET` | `/version.json` | Sí (`200`) | Sin parámetros (`cache: "no-store"`) | Devuelve `{"version": "<git_sha_or_build>"}` consultado cada 60 s para avisar si el frontend quedó desactualizado. |
| `GET` / `POST` / `DELETE` | `/api/v1/hubspot/contacts/`, `/subscriptions/marketing/`, `/newsletters/` | No | Header `Authorization: Bearer` | Crea contactos y gestiona altas/bajas de newsletters de HubSpot desde la consola autenticada. |
| `GET` / `POST` / `PUT` | `/api/v0/mailchimp/audience/e04ab4f5fd/` | No | `GET` Query: `?email=...`; `POST`/`PUT` Body: `{email, status}` | Consulta o actualiza el estado de suscripción en Mailchimp. |
| `GET` | `https://vast.ai/api/models` | Sí (`200`) | Query: `?includeTemplates=1` | Endpoint Next.js del portal público que devuelve la lista de modelos de IA con sus `templates` recomendados. |
| `GET` | `https://vast.ai/api/gpu-price-ticker` | No | Query: `?gpus=RTX 5090,RTX 4090,H200,...` | Endpoint Next.js que devuelve precios en tiempo real para el ticker de artículos y landing pages. |
| `GET` | `https://vast.ai/api/quick-help-search` | No | Query: `?q=<texto>&context=<ctx>` | Buscador rápido de ayuda asistida en el portal `vast.ai`. |
| `GET` | `https://vast.ai/api/hubspot/form` | Sí (`200`) | Query: `?formID=<uuid>` | Obtiene la definición de campos y validaciones de un formulario HubSpot. |
| `POST` | `https://vast.ai/api/hubspot/submit` | No | Body JSON: `{portalID, formID, formValues, formData, honeypot, context}` | Envía un formulario comercial de contacto/ventas a HubSpot. |
| `POST` | `https://vast.ai/api/hubspot-subscribe` | No | Body JSON: `{email}` | Suscribe un correo al boletín desde el footer del portal público. |
