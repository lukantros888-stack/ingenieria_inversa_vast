# Documentación del Endpoint de Búsqueda de Ofertas (`bundles`) de Vast.ai

## 1. Resumen del Endpoint

- **Método HTTP:** `GET`
- **URL Base:** `https://cloud.vast.ai/api/v0/bundles/`
- **Autenticación:** No requerida para consultas públicas de ofertas (`200 OK` sin token).
- **Content-Type de respuesta:** `application/json`
- **Estructura raíz de la respuesta:**
  ```json
  {
    "offers": [ ... ],
    "truncated": false
  }
  ```

---

## 2. Estructura Exacta del Parámetro `q`

El endpoint recibe un único parámetro de consulta (`query param`) llamado `q`, cuyo valor es un **objeto JSON serializado y codificado para URL (URL-encoded)**.

### Ejemplo decodificado (capturado en `docs/endpoints_resumen.json`)

```json
{
  "cpu_arch": { "in": ["amd64", "arm64"] },
  "disk_space": { "gte": 16 },
  "allocated_storage": 16,
  "duration": { "gte": 604800 },
  "rentable": { "eq": true },
  "verified": { "eq": true },
  "reliability2": { "gte": 0.9 },
  "type": "ask",
  "order": [["score", "desc"]],
  "sort_option": { "0": ["score", "desc"] },
  "limit": 64,
  "resource_type": "gpu"
}
```

### Operadores de filtrado soportados dentro de `q`

Los filtros de campo utilizan objetos con operadores relacionales tipo DSL:
- `{"eq": <valor>}`: Igualdad exacta (ej. `"rentable": {"eq": true}`, `"gpu_name": {"eq": "RTX 3090"}`).
- `{"gte": <numero>}`: Mayor o igual que (`>=`, ej. `"disk_space": {"gte": 16}`).
- `{"lte": <numero>}`: Menor o igual que (`<=`, ej. `"dph_total": {"lte": 0.5}`).
- `{"in": [<v1>, <v2>]}`: Pertenencia a una lista de valores (ej. `"cpu_arch": {"in": ["amd64", "arm64"]}`).

### Parámetros de control y configuración en `q`

| Clave | Tipo | Descripción |
| :--- | :--- | :--- |
| `cpu_arch` | `Object` (`in`/`eq`) | Arquitectura de CPU admitida (`"amd64"`, `"arm64"`). |
| `disk_space` | `Object` (`gte`) | Espacio libre mínimo en disco solicitado (en GB). |
| `allocated_storage` | `Number` | Almacenamiento en GB usado por el backend para calcular el costo de almacenamiento incluido en `dph_total` y `storage_total_cost`. |
| `duration` | `Object` (`gte`) | Duración mínima disponible del contrato expresada en segundos (`604800` = 7 días). |
| `rentable` | `Object` (`eq`) | Si es `true`, filtra únicamente máquinas disponibles para alquilar en este instante. |
| `verified` | `Object` (`eq`) | Si es `true`, filtra máquinas de hosts verificados por Vast.ai. |
| `reliability2` | `Object` (`gte`) | Índice de confiabilidad del host (rango `0.0` a `1.0`, ej. `0.9` = 90%). |
| `gpu_name` | `Object` (`eq`/`in`) | Nombre del modelo de GPU a filtrar (ej. `{"eq": "RTX 3090"}`). |
| `type` | `String` | Tipo de oferta: `"ask"` (precio fijo bajo demanda) o `"bid"` (subasta / interrumpible). |
| `order` | `Array<[campo, dir]>` | Lista de criterios de ordenamiento. Ejemplo por precio: `[["dph_total", "asc"]]` o por puntaje: `[["score", "desc"]]`. |
| `sort_option` | `Object` | Mapa indexado de ordenamiento usado por la UI web (ej. `{"0": ["dph_total", "asc"]}`). |
| `limit` | `Number` | Cantidad máxima de ofertas a devolver (ej. `64`). |
| `resource_type` | `String` | Categoría de recurso buscado (ej. `"gpu"`). |

---

## 3. Campos Devueltos por Cada Objeto en `offers`

Cada elemento de la lista `offers` es un objeto JSON con **100 atributos** que describen el hardware, precios, red, almacenamiento y estado de la instancia. A continuación se detallan agrupados por categoría funcional:

### 3.1. Identificadores y Estado del Contrato
| Campo | Descripción |
| :--- | :--- |
| `id` / `ask_contract_id` / `bundle_id` | Identificador único de la oferta / contrato (`ask`). |
| `machine_id` | ID de la máquina física en Vast.ai. |
| `host_id` | ID del proveedor/host propietario del equipo. |
| `cluster_id` | ID del clúster (si pertenece a uno). |
| `hostname` | Nombre de host reportado (suele venir nulo o enmascarado en vistas públicas). |
| `rentable` | Booleano que indica si la oferta está disponible para ser alquilada ahora. |
| `rented` | Booleano que indica si la instancia ya está alquilada actualmente. |
| `is_bid` | Booleano que indica si es modalidad subasta (`bid`). |
| `verification` / `vericode` | Estado de verificación de la máquina (`"verified"`, `"unverified"`). |
| `is_vm_deverified` | Indica si la máquina perdió verificación de soporte VM. |
| `vms_enabled` | Booleano que indica si soporta máquinas virtuales. |
| `resource_type` | Tipo de recurso (ej. `"gpu"`). |
| `bundled_results` | Cantidad de resultados agrupados en este bundle. |
| `rn` | Número de fila/ranking interno de la oferta. |

### 3.2. Precios y Costos
| Campo | Descripción |
| :--- | :--- |
| `dph_base` | Precio base por hora (USD/hora) solo por cómputo (sin sumar almacenamiento ni red). |
| `dph_total` | **Precio total estimado por hora (USD/hora)** incluyendo el almacenamiento (`allocated_storage`). Es el campo estándar para ordenar por precio. |
| `dph_total_adj` | Precio total por hora ajustado por métricas de plataforma. |
| `discounted_dph_total` / `discounted_hourly` | Precio por hora aplicando descuentos por contrato o créditos. |
| `discount_rate` / `credit_discount_max` | Tasa de descuento aplicable y descuento máximo por créditos. |
| `min_bid` | Puja mínima permitida (en USD/hora) para instancias interrumpibles. |
| `vram_costperhour` | Costo por hora por unidad de VRAM. |
| `storage_cost` | Costo mensual por GB de almacenamiento (`USD / GB / mes`). |
| `storage_total_cost` | Costo por hora atribuido al almacenamiento (`allocated_storage`) solicitado en `q`. |
| `inet_up_cost` / `inet_down_cost` | Costo por GB de tráfico de red saliente (subida) y entrante (bajada). |
| `internet_up_cost_per_tb` / `internet_down_cost_per_tb` | Costo por TB de transferencia de subida y bajada. |
| `instance` | Objeto anidado con el desglose detallado de costos calculados para la instancia (`dph`, `storage_cost`, etc.). |

### 3.3. Especificaciones de GPU
| Campo | Descripción |
| :--- | :--- |
| `gpu_name` | Modelo de la GPU (ej. `"RTX 3090"`). |
| `num_gpus` | Cantidad de GPUs incluidas en esta oferta. |
| `gpu_ram` | Memoria VRAM por cada GPU individual (en MB, ej. `24576` para 24 GB). |
| `gpu_total_ram` | Memoria VRAM total sumando todas las GPUs de la oferta (en MB). |
| `gpu_arch` | Arquitectura de la GPU (ej. `"nvidia"`). |
| `compute_cap` | Compute Capability de CUDA (ej. `860` para 8.6 en Ampere/RTX 3090). |
| `cuda_max_good` | Versión máxima de CUDA soportada por el driver instalado (ej. `12.4`). |
| `driver_version` / `driver_vers` | Versión del driver NVIDIA instalado en el host. |
| `gpu_mem_bw` | Ancho de banda de memoria de la GPU (en GB/s). |
| `bw_nvlink` | Ancho de banda de NVLink (si posee puente NVLink). |
| `gpu_frac` | Fracción de la máquina física que representa esta oferta (`0.0` a `1.0`). |
| `gpu_ids` | Lista de IDs de las GPUs incluidas en la oferta. |
| `gpu_lanes` / `pci_gen` / `pcie_bw` | Cantidad de líneas PCIe, generación PCIe (ej. `4`) y ancho de banda PCIe host-a-dispositivo (en GB/s). |
| `gpu_max_power` / `gpu_max_temp` | Límite de potencia máxima (Watts) y temperatura máxima registrada (°C). |
| `gpu_display_active` | Booleano que indica si la GPU tiene salida de video activa. |

### 3.4. Rendimiento y Puntuación
| Campo | Descripción |
| :--- | :--- |
| `total_flops` | Rendimiento teórico de cómputo en TFLOPS. |
| `flops_per_dphtotal` | Relación TFLOPS por dólar/hora (`total_flops / dph_total`). |
| `dlperf` | Puntaje de rendimiento en Deep Learning calculado por Vast.ai (benchmark sintético). |
| `dlperf_per_dphtotal` | Rendimiento `dlperf` dividido por el costo total por hora (`dph_total`). |
| `score` | Puntaje global asignado por Vast.ai para ordenar las mejores ofertas calidad/precio. |
| `search` | Objeto auxiliar con métricas normalizadas utilizadas por el motor de búsqueda. |

### 3.5. CPU, Memoria RAM y Placa Madre
| Campo | Descripción |
| :--- | :--- |
| `cpu_name` | Modelo del procesador del sistema host. |
| `cpu_arch` | Arquitectura del CPU (`"amd64"` o `"arm64"`). |
| `cpu_cores` | Total de núcleos lógicos del host. |
| `cpu_cores_effective` | Núcleos de CPU proporcionales asignados a esta oferta (`cpu_cores * gpu_frac`). |
| `cpu_ghz` | Frecuencia de reloj del CPU en GHz. |
| `cpu_ram` | Memoria RAM del sistema disponible (en MB). |
| `has_avx` | Soporte de instrucciones vectoriales AVX (`1` / `true`). |
| `mobo_name` | Modelo de la placa base (motherboard). |
| `os_version` | Versión del sistema operativo Linux del host. |

### 3.6. Almacenamiento y Red
| Campo | Descripción |
| :--- | :--- |
| `disk_name` | Modelo de la unidad de disco local. |
| `disk_space` | Espacio máximo de disco disponible para la oferta (en GB). |
| `disk_bw` | Velocidad de lectura/escritura del disco local (en MB/s). |
| `avail_vol_ask_id` / `avail_vol_dph` / `avail_vol_size` | ID, costo por hora y tamaño de volúmenes de almacenamiento persistente disponibles en el host. |
| `nw_disk_avg_bw` / `nw_disk_max_bw` / `nw_disk_min_bw` | Ancho de banda promedio, máximo y mínimo para discos de red. |
| `inet_up` / `inet_down` | Velocidad medida de subida y bajada a Internet (en Mbps). |
| `public_ipaddr` | Dirección IP pública del host. |
| `static_ip` | Booleano que indica si cuenta con IP estática dedicada. |
| `direct_port_count` | Cantidad de puertos TCP/UDP directos abiertos disponibles. |

### 3.7. Fiabilidad, Ubicación y Tiempos
| Campo | Descripción |
| :--- | :--- |
| `reliability` / `reliability2` / `expected_reliability` / `target_reliability` / `reliability_mult` | Métricas históricas y esperadas de uptime/estabilidad del host (`0.0` a `1.0`). |
| `sla_broker_rate` / `sla_r_claim` / `sla_sigma_x` | Parámetros internos de nivel de servicio (SLA). |
| `geolocation` / `geolocode` | Ubicación geográfica del servidor (ej. `"US"`, `"DE"`, `"FI"`) y código de país. |
| `hosting_type` | Tipo de centro de datos o alojamiento (datacenter vs residencial). |
| `start_date` / `end_date` | Timestamps Unix de inicio y fin de disponibilidad del contrato. |
| `duration` / `time_remaining` / `time_remaining_isbid` | Tiempo máximo en segundos durante el cual se puede mantener alquilada la instancia antes de que expire el contrato. |
| `external` / `logo` / `webpage` | Metadatos de proveedor externo (logo y URL si corresponde a un partner). |
