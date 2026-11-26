# Arquitectura del Frontend, Gestión de Estado y Secuencia de Arranque (`flujo_frontend.md`)

Este documento describe en detalle cómo está construido el frontend de **Vast.ai** a partir de la inspección de los **129 módulos JavaScript** extraídos en `frontend_js/` y la correlación con las trazas temporales de [endpoints_completos.json](file:///c:/Users/sfern.DESKTOP-KQTCCVI/Desktop/Ingenieria_inversa_vast/docs/endpoints_completos.json).

---

## 1. Stack Tecnológico y Librerías Principales Detectadas

El ecosistema web de Vast.ai se compone de dos aplicaciones principales con tecnologías de empaquetado distintas:

### 1.1. Consola Cloud (`https://cloud.vast.ai`) — SPA React + Vite
Analizando el bundle principal `index-BuNixwUr_d11e6e082c.js` (3.21 MB) y sus 80+ chunks asíncronos (`HostSetupPage-*.js`, `ServerlessPage-*.js`, `PricingBadges-*.js`, `TemplateSelector-*.js`, etc.):

- **Framework UI y Bundler**: **React 18** empaquetado con **Vite** (se observa el helper de precarga de módulos ES `kCt = "modulepreload"` y nombres de chunks con hashes Rollup/Vite `Nombre-Hash8Chars.js`).
- **Sistema de Diseño y Componentes**: **MUI v5 (Material UI)** junto con **Emotion / Styled-Components** (`MuiSelect`, `Nae` ThemeProvider, `rOe` LocalizationProvider con adaptador de fechas para `DatePicker`, temas claro/oscuro `Cs.vastColors` y `Cs.vastDarkColors`).
- **Gestión de Estado Remoto (Server State)**: **TanStack React Query v5** (`W3e = new LUe; window.__TANSTACK_QUERY_CLIENT__ = W3e`), utilizado mediante los hooks `bn` (`useQuery`) y `Wt` (`useMutation`) para caché, deduplicación, invalidación por claves (`queryKey`) y reintentos controlados.
- **Gestión de Estado Global Reactivo (Client State)**: **Pullstate** (`new T1(initialState)`), conectado además a **Redux DevTools** en desarrollo mediante la función `g0(store, "StoreName", logger)`. Se identificaron **7 stores globales**:
  1. `UserStore` (`Te`): Estado de sesión, usuario actual, API keys, permisos RBAC y banderas de experimentos.
  2. `TemplateStore` (`Vt`): Plantilla seleccionada actualmente (`selected_template`, `selected_serverless_template`).
  3. `TemplateEditorStore` (`Ua`): Estado del formulario de creación/edición de plantillas Docker.
  4. `SearchPageStore` (`ao`): Estado reactivo de todos los filtros del buscador de GPUs (`filters.offerId`, `instanceDurationMin`, disco, etc.).
  5. `InstanceActionsStore` (`LD`): Acciones en curso sobre instancias activas.
  6. `ModalStore` (`Vd`): Control de apertura/cierre de diálogos modales.
  7. `SnackBarStore` (`Wx`): Cola de notificaciones toast (`Ie(message, severity, duration, persist)`).
- **Cliente HTTP**: **Axios** (`ce`) con un interceptor global de respuestas (`ce.interceptors.response.use(u => u, mLt)`), complementado con `window.fetch` nativo para operaciones puntuales de autenticación (`handle_user_fetch`) y lectura del archivo `/version.json`.
- **Visualización de Datos**: **Recharts** (`ComposedChart`, `LineGraph`, `generateCategoricalChart`) para graficar métricas de Serverless, utilización de GPUs y finanzas.
- **Feature Flags y Telemetría**:
  - **LaunchDarkly React Client SDK** (`673281ac1c39840883088197`) con utilidades expuestas en `window.devUtils` (`setFeatureOption`, `getAllFeatureOptions`, `resetFeatureOption`).
  - **Sentry Browser SDK** (`sentry.javascript.react/10.75.3`), **PostHog** (con grabación de sesión `rrweb`), **Microsoft Clarity**, **Google Tag Manager Server-Side** (`metrics.vast.ai/g/collect`), **Stripe.js** (`pk_live_CwjUfn0zVGrdKmcpahujDXFD`), **Google reCAPTCHA** (`6LfjEokUAAAAAEtA93AOFkZGKl-QzM9c5iqa320v`) y **Crisp Chat** (`734d7b1a-86fc-470d-b60a-f6d4840573ae`).

### 1.2. Portal Público y Marketing (`https://vast.ai`) — Next.js
Analizando `webpack-da3db84ca71a31a9.js`, `framework-aa7ef7bd97d39ab2.js`, `_app-1e0e136f2c0246fe.js` y `_buildManifest.js`:
- **Framework**: **Next.js (Pages Router)** con Static Site Generation (`__N_SSG: true`) y pre-fetching de datos JSON en `/_next/data/xMtKXOL97fJVxmTXU21S7/<ruta>.json`.
- **Estilos y Data Fetching**: **Tailwind CSS** para el layout y **SWR** (`dedupingInterval: 60000`, `refreshInterval: 300000`, `revalidateOnFocus: true`) para hidratar precios en vivo desde `/api/gpu-price-ticker` y `storage.googleapis.com/vast-public-gpu-pricing/gpu-pricing-public.json`.

---

## 2. Gestión del Estado de la Sesión del Usuario

Vast.ai implementa una arquitectura de sesión dual que combina un componente controlador de autenticación en React (`Lbt`, expuesto vía React Context `_F`) con el almacén global `UserStore` (`Te`).

```mermaid
stateDiagram-v2
    [*] --> Bootstrapping: Montaje de App (ntr & Lbt)
    Bootstrapping --> FetchCurrentUser: GET /api/v0/users/current/\n(credentials: include)

    FetchCurrentUser --> Anonymous: HTTP 401 / 403 / 404
    FetchCurrentUser --> Authenticated: HTTP 200 (Objeto User)

    state Anonymous {
        [*] --> AnonState
        AnonState: UserStore.currentUser = null\nUserStore.currentApiKey = undefined\nUserStore.authResolved = true
        AnonState: Crisp Chat en modo anónimo (V6t)\nGA4 user_properties: authenticated=false
    }

    state Authenticated {
        [*] --> ExtractKey
        ExtractKey: Extrae API Key de 64 chars hex\nde cookie auth_tkt (mX) o user.api_key
        ExtractKey --> SyncUserStore: Actualiza UserStore (Te)\ncurrentUser, currentApiKey, rights, isTeamContext
        SyncUserStore --> FetchRootUser: GET /api/v0/users/root/\n(Guarda loggedInUser)
        FetchRootUser --> SyncIntegrations: Identifica usuario en LaunchDarkly,\nCrisp Chat (/crisp-identity/) y GA4
    }

    Anonymous --> LoginFlow: PUT /api/v0/users/current/\no POST /api/v0/oauth/
    LoginFlow --> TFAChallenge: msg == "2fa_required"
    TFAChallenge --> Authenticated: POST /api/v0/tfa/ (code + secret)
    LoginFlow --> Authenticated: Login directo exitoso

    Authenticated --> ContextSwitch: PUT /api/v0/users/save-context/\n(Cambia entre Personal y Team)
    ContextSwitch --> Authenticated: Actualiza currentApiKey y rights

    Authenticated --> SessionExpired: Interceptor mLt detecta\n401 "Invalid user key" o 404 "Session expired"
    SessionExpired --> Anonymous: Borra cookie auth_tkt,\nlimpia UserStore y redirige a /create/
```

### 2.1. Estructura Interna del `UserStore` (`W8t` / `Te`)
El store reactivo `Te` mantiene la siguiente estructura en memoria:
```javascript
{
  currentUser: null,                  // Perfil activo (puede ser el usuario o el Team seleccionado)
  rights: null,                       // Matriz RBAC de permisos del contexto activo
  rights_id: null,                    // ID del rol activo
  loggedInUser: null,                 // Usuario físico real (/api/v0/users/root/)
  currentApiKey: undefined,           // Bearer Token de 64 chars hex usado por todos los servicios Be.vast.*
  machineApiKey: undefined,           // API Key para daemons de máquinas host
  apiKeys: null,                      // Lista de llaves disponibles para cambio de contexto
  mode: "light",                      // Tema visual ("light" | "dark") persistido en localStorage
  instanceCount: 0,                   // Contador global de instancias (/api/v1/counts/)
  volumeCount: 0,                     // Contador global de volúmenes (/api/v1/counts/)
  isTeamContext: false,               // true cuando el usuario opera bajo una cuenta de Equipo
  isLoading: false,                   // Semáforo global de carga
  authResolved: false,                // Pasa a true cuando finaliza el primer chequeo de /users/current/
  ldIdentifiedUserId: null,           // ID identificado en LaunchDarkly
  searchV2ResolvedArm: null,          // Variante A/B asignada para el buscador
  landingResolvedArm: null            // Variante A/B asignada para la landing
}
```

### 2.2. Extracción Criptográfica de la Cookie `auth_tkt` (`mX()`)
Cuando el usuario inicia sesión, el backend establece una cookie llamada `auth_tkt`. En lugar de depender únicamente del cuerpo de respuesta, el frontend incluye la función `mX()` que:
1. Busca `auth_tkt=` en `document.cookie` y decodifica su valor URL-encoded.
2. Extrae el segmento Base64 delimitado por `(I[^!]+)!`.
3. Decodifica el Base64 con `atob()` y busca mediante regex `/\"([a-fA-F0-9]{64})\"/` la **API Key hexadecimal de 64 caracteres**.
4. Asigna esa llave a `UserStore.currentApiKey`, que a partir de ese instante se envía en la cabecera `Authorization: Bearer <currentApiKey>` en todas las llamadas de `Be.vast.*`.

### 2.3. Control de Acceso en Cliente (`redirect_unauth_user` e `Ibt`)
- **Guardia de Rutas Autenticadas (`Ibt`)**: Si `authResolved === true` y `user.id === undefined` en una ruta privada, redirige automáticamente a `/create/` y muestra el toast `"You must be logged in to view that page"`.
- **Guardia de Permisos RBAC (`redirect_unauth_user`)**: Evalúa `user.rights` frente a `location.pathname`:
  - Rutas `/billing/` o `/earnings/` sin permiso `rights.api.billing_read` → redirige a `/`.
  - Ruta `/host/` sin permiso `machine_read` sobre `api.machines` → redirige a `/`.
  - Ruta `/manage-members/` en contexto de equipo (`is_team`) sin permiso `team_read` sobre `api.team.members` → redirige a `/`.
- **Re-sondeo Periódico (`very_debounced_update`)**: El componente `Lbt` registra una función con debounce de **30 segundos** (`3e4` ms) que re-ejecuta `get_user({silent: true})` para mantener sincronizado el saldo (`credit`, `balance`) y estado de la sesión.

---

## 3. Secuencia Exacta de Llamadas a la API al Iniciar la Aplicación

Al abrir la consola en `https://cloud.vast.ai/create/` (como se observa en los primeros milisegundos de la captura HAR y en la función de arranque `ntr()` del bundle `index-BuNixwUr_d11e6e082c.js`), la aplicación dispara la siguiente secuencia exacta de inicialización:

```mermaid
sequenceDiagram
    autonumber
    participant Browser as Navegador (React SPA)
    participant Local as localStorage / Cookies
    participant API as cloud.vast.ai/api/*
    participant Third as Terceros (LD, Stripe, Crisp, GTM)

    Browser->>Local: Lee tema (mode), flags experimentales, UTM/gclid y cookie auth_tkt
    Browser->>Browser: Registra interceptor Axios (mLt) e inicia observer CSP (vastCspReporter)

    par Paso 1: Verificación de Versión y Sesión (Mount de ntr y Lbt)
        Browser->>API: GET /version.json (cache: "no-store") + inicia setInterval cada 60s
        Browser->>API: GET /api/v0/users/current/ (credentials: "include", no-cache)
    and Paso 2: Inicialización de SDKs Externos
        Browser->>Third: GET app.launchdarkly.com/sdk/evalx/... (Evalúa Feature Flags)
        Browser->>Third: Carga Stripe.js (pk_live_CwjUfn0zVGrdKmcpahujDXFD) y Crisp Chat
    end

    alt Usuario No Autenticado (Respuesta observada en HAR: 403 Forbidden)
        API-->>Browser: 403 {"success": false, "error": "auth_error", "msg": "..."}
        Browser->>Browser: UserStore.authResolved = true (modo anónimo, userId = undefined)
        Browser->>Third: Configura GA4 (authenticated: false, search_variant: "v1")
    else Usuario Autenticado (Respuesta 200 OK)
        API-->>Browser: 200 {id, api_key, credit, rights, email_verified, ...}
        Browser->>Browser: UserStore guarda currentUser y currentApiKey (authResolved = true)
        Browser->>API: GET /api/v0/users/root/ (Obtiene loggedInUser)
        Browser->>API: GET /api/v1/counts/ (Obtiene total_instances y total_volumes)
        Browser->>API: GET /api/v0/users/crisp-identity/ (Firma identidad en Crisp Chat)
    end

    par Paso 3: Hidratación de Catálogo GPU y Plantilla Activa (Search / Create Page)
        Browser->>API: GET /api/v0/gpu_types/?status=active (React Query key: ["gpuTypes"])
        Browser->>API: GET /api/v0/users/{userId|undefined}/templates/referral/?hash_id=<hash>
        Browser->>API: GET /api/v1/template/?order_by=[...]&limit=60&select_filters={"recommended":...}
    end

    API-->>Browser: Devuelve plantilla base (ej. vastai/base-image:@vastai-automatic-tag)
    Browser->>API: GET /api/v0/docker/tags/?repo=vastai/base-image (Resuelve tags de la imagen)

    Note over Browser,API: Paso 4: Consulta de Ofertas de Hardware en el Marketplace
    Browser->>Browser: Compila filtros de SearchPageStore + requisitos del template en JSON 'q'
    Browser->>API: GET /api/v0/bundles/?q={"cpu_arch":...,"disk_space":...,"rentable":{"eq":true},...}
    API-->>Browser: 200 {"offers": [...100 campos por oferta...], "truncated": false}

    opt Paso 5: Reportes Asíncronos de Telemetría y CSP
        Browser->>API: POST /api/csp-reports (Si scripts externos violan directivas CSP)
        Browser->>Third: GET metrics.vast.ai/g/collect (Eventos GA4 / Server-Side GTM)
    end
```

### Detalle Paso a Paso de la Secuencia de Inicio

1. **Fase 0 — Configuración Síncrona en `ntr()` (Pre-red)**:
   - Se registra el interceptor de errores de Axios: `ce.interceptors.response.use(u => u, mLt)`.
   - Se limpian llaves obsoletas de onboarding en `localStorage` (`uSt()`).
   - Se fuerzan las banderas `forcedTemplateUI = true` y `experimental-ui = true` en `localStorage` si no existen.
   - Se capturan de `window.location.search` los parámetros de atribución (`utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`, `gclid`, `rdt_cid`, `twclid`, `li_fat_id`, `fbclid`) y el `document.referrer`, guardándolos en almacenamiento local para adjuntarlos si el usuario decide registrarse en `POST /api/v0/users/`.
   - Se aplica la clase CSS `dark` o `light` al `document.body` y se inicializan **Stripe.js** y **Crisp Chat** (`H6t("734d7b1a-86fc-470d-b60a-f6d4840573ae")`).

2. **Fase 1 — Chequeo de Versión del Frontend (`ver()`)**:
   - Dispara inmediatamente `GET https://cloud.vast.ai/version.json` con `cache: "no-store"`.
   - Guarda el hash de versión en estado local y programa un `setInterval(r, 60000)` (cada 60 segundos). Si en un chequeo futuro el hash cambia, muestra un banner persistente: *"You are using an outdated version of our frontend. Please refresh the page for the latest version."* (Por eso aparece 120 veces en el HAR).

3. **Fase 2 — Resolución de Identidad y Sesión (`Lbt.componentDidMount` → `get_user()`)**:
   - Dispara `GET https://cloud.vast.ai/api/v0/users/current/` con cabeceras `Cache-Control: no-cache, no-store, must-revalidate`.
   - **Caso Anónimo (observado en el HAR)**: El servidor devuelve `403 Forbidden`. El frontend marca `authResolved = true`, mantiene `currentUser = null` y `currentApiKey = undefined`, y notifica a Google Analytics (`ept()`, `J8t()`) las propiedades `{authenticated: false, search_variant: "v1", landing_variant: "search"}`.
   - **Caso Autenticado**: El servidor devuelve `200 OK` con el usuario. El frontend sincroniza `UserStore`, dispara `GET /api/v0/users/root/` para poblar `loggedInUser`, consulta `GET /api/v1/counts/` (`Gb()`) para obtener el total de instancias y volúmenes activos, e invoca `GET /api/v0/users/crisp-identity/` para vincular el chat de soporte.

4. **Fase 3 — Carga de Catálogo de GPUs y Plantillas (`Zde()` y `Oft()`)**:
   - El hook `Zde()` ejecuta `GET https://cloud.vast.ai/api/v0/gpu_types/?status=active` (con `staleTime: 86400000` ms = 24 h) para obtener la lista oficial de modelos de GPU y sus capacidades.
   - En paralelo, carga la plantilla activa o referida mediante `GET https://cloud.vast.ai/api/v0/users/{userId}/templates/referral/?hash_id=...` (cuando el usuario no ha iniciado sesión, `{userId}` se interpola literalmente como `undefined`, generando la ruta `/api/v0/users/undefined/templates/referral/` vista en el HAR).
   - También consulta el catálogo de plantillas recomendadas en `GET https://cloud.vast.ai/api/v1/template/?order_by=[{"col":"sort_order","dir":"asc"}]&limit=60&select_filters={"recommended":{"eq":true},"private":{"eq":false}}`.
   - Una vez obtenida la imagen Docker de la plantilla por defecto (por ejemplo `vastai/base-image`), consulta sus tags disponibles en `GET https://cloud.vast.ai/api/v0/docker/tags/?repo=vastai/base-image`.

5. **Fase 4 — Consulta Principal al Marketplace de Ofertas (`Be.vast.bundles.getBundles`)**:
   - Con los filtros del `SearchPageStore` y los requisitos de la plantilla (como `cuda_max_good`, `image_tag`, `direct_port_count`, `disk_space`, `allocated_storage`), serializa el objeto JSON `q` y dispara:
     `GET https://cloud.vast.ai/api/v0/bundles/?q=%7B...%7D`
   - Renderiza las tarjetas de ofertas con sus insignias de precio (`PriceBadge`), confiabilidad (`ReliabilityLabel`), ubicación (`CountryFlag`) y estado de verificación (`VerificationStatusIcon`).
