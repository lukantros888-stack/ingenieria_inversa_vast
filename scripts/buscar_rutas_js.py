import glob
import os
import re


def infer_http_method(call_snippet: str) -> str:
    # 1. ce.get / ce.post / ce.put / ce.delete / ce.patch
    m = re.search(r'\bce\.(get|post|put|delete|patch)\s*\(', call_snippet, re.IGNORECASE)
    if m:
        return m.group(1).upper()

    # 2. method: "post" / method:"put" inside ce({...}) or fetch(..., {method:...})
    m = re.search(r'\bmethod\s*:\s*["\'](get|post|put|delete|patch|head)["\']', call_snippet, re.IGNORECASE)
    if m:
        return m.group(1).upper()

    # 3. fetch("/api/...") without method defaults to GET
    if re.search(r'\b(?:fetch|handle_user_fetch)\s*\(', call_snippet):
        return "GET"

    return "CONST/REF"


def buscar_rutas_en_js(js_dir: str, output_file: str):
    if not os.path.exists(js_dir):
        raise FileNotFoundError(f"No se encontró el directorio: {js_dir}")

    js_files = sorted(glob.glob(os.path.join(js_dir, "*.js")))

    # 1. Extraer constantes base (varName = "/api/...")
    base_constants = {
        "Kx": "?autoscaler_instance=prod",
        "Qx": "?autoscaler_instance=prod",
        "XF": "e04ab4f5fd",
        "Yx": "https://run.vast.ai",
        "JF": "https://run.vast.ai",
    }
    const_pattern = re.compile(r'([A-Za-z0-9_$]+)\s*=\s*["\'`](/api/[a-zA-Z0-9_/\-.]*)["\'`]')

    for js_path in js_files:
        with open(js_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        for m in const_pattern.finditer(content):
            var_name, api_prefix = m.group(1), m.group(2)
            base_constants[var_name] = api_prefix

    def resolve_interpolations(expr: str) -> str:
        res = expr.strip("`\"'")
        for c_var, c_val in base_constants.items():
            res = res.replace(f"${{{c_var}}}", c_val)
            if res == c_var:
                res = c_val
        res = re.sub(r'(?<!:)//+', '/', res)
        return res

    # Patrón 1: Definiciones de funciones que invocan ce(...), ce.verb(...), fetch(...) o handle_user_fetch(...)
    fn_call_regex = re.compile(
        r'(?:(?P<fn>[A-Za-z0-9_$]+)\s*=\s*(?:Tr\(\s*)?)?'
        r'(?:async\s*)?(?:\([^)]*\)|[A-Za-z0-9_$]+)\s*=>\s*(?:\{[^{};]{0,220}?)?'
        r'(?P<call>(?:ce(?:\.(?:get|post|put|delete|patch|request))?|fetch|this\.handle_user_fetch)\s*\('
        r'(?P<args>[^;]{1,360}?)\))'
    )

    # Patrón 2: Literales explícitos con /api/ en cualquier parte del código
    direct_api_regex = re.compile(
        r'(["\'`])((?:https?://[a-zA-Z0-9._-]*vast\.ai)?/api/[a-zA-Z0-9_/\-${}.?=&%:+-]*)\1'
    )

    # Patrón 3: Mapas de servicios en index-BuNixwUr
    service_map_regex = re.compile(
        r'([A-Za-z0-9_$]+)\s*=\s*\{((?:[A-Za-z0-9_$]+\s*:\s*[A-Za-z0-9_$]+\s*,?\s*){2,})\}'
    )

    extracted_entries = []
    service_maps = []
    unique_routes = set()

    for js_path in js_files:
        fname = os.path.basename(js_path)
        with open(js_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        # A. Evaluar llamadas de función estructuradas
        for m in fn_call_regex.finditer(content):
            fn_name = m.group("fn") or "anonymous/inline"
            call_str = m.group("call")
            args_str = m.group("args")

            # Buscar URL dentro de los argumentos
            url_match = re.search(
                r'(?:url\s*:\s*)?(`[^`]+`|"[^"]+"|\'[^\']+\'|\b(?:' + "|".join(re.escape(k) for k in base_constants.keys()) + r')\b)',
                args_str,
            )
            if not url_match:
                continue

            raw_url = url_match.group(1)
            resolved_url = resolve_interpolations(raw_url)
            if not ("/api/" in resolved_url or "run.vast.ai" in resolved_url or "s3.amazonaws.com" in resolved_url or "execute-api" in resolved_url):
                continue

            http_method = infer_http_method(call_str)
            pos = m.start()
            ctx_start = max(0, pos - 40)
            ctx_end = min(len(content), m.end() + 100)
            context_raw = content[ctx_start:ctx_end].replace("\n", " ")

            unique_routes.add(resolved_url)
            extracted_entries.append({
                "file": fname,
                "function": fn_name,
                "method": http_method,
                "raw_route": raw_url,
                "resolved_route": resolved_url,
                "context": context_raw,
            })

        # B. Evaluar literales directos /api/... que no hayan entrado o estén en componentes (ej. Next.js fetch, SWR, Tr annotations)
        for m in direct_api_regex.finditer(content):
            raw_route = m.group(2)
            resolved_url = resolve_interpolations(raw_route)
            pos = m.start()
            local_window = content[max(0, pos - 90):min(len(content), m.end() + 140)].replace("\n", " ")

            # Si es una anotación tipo endpoint:"GET /api/v0/..."
            ann_m = re.search(r'(GET|POST|PUT|DELETE|PATCH)\s+' + re.escape(raw_route), local_window)
            if ann_m:
                http_method = ann_m.group(1).upper()
            else:
                http_method = infer_http_method(local_window)

            pre_ctx = content[max(0, pos - 120):pos]
            fn_m = re.findall(r'([A-Za-z0-9_$]+)\s*=\s*(?:Tr\()?(?:async\s*)?', pre_ctx)
            fn_name = fn_m[-1] if fn_m else "inline_literal"

            unique_routes.add(resolved_url)
            extracted_entries.append({
                "file": fname,
                "function": fn_name,
                "method": http_method,
                "raw_route": raw_route,
                "resolved_route": resolved_url,
                "context": local_window,
            })

        # C. Mapas de servicios exportados
        if fname.startswith("index-BuNixwUr"):
            for m in service_map_regex.finditer(content):
                obj_name = m.group(1)
                body = m.group(2)
                if any(k in body for k in ("getInvoices", "getApiKeys", "getBundles", "resetApiKey", "getTags", "getSlaAskAllowed", "createContact", "createDirectoryListing", "getInstance", "getMachine", "createDiscordConnection", "searchPopularTemplates", "getSecrets", "fetchMetrics", "getPayoutOnboardingLink", "createTeam", "saveTemplate", "sendSmsTfa", "createLocalVolume", "stripeConnectRedirect", "acceptInvitation", "updateAsk", "tfaEmail")):
                    service_maps.append((fname, obj_name, body))

    dedup = {}
    for item in extracted_entries:
        key = (item["file"], item["method"], item["resolved_route"], item["function"])
        if key not in dedup:
            dedup[key] = item

    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as out:
        out.write("================================================================================\n")
        out.write(" EXTRACCIÓN AUTOMÁTICA DE RUTAS DE API Y SERVICIOS EN FRONTEND_JS (VAST.AI)\n")
        out.write("================================================================================\n\n")
        out.write(f"Total de archivos JS analizados : {len(js_files)}\n")
        out.write(f"Total de constantes base (/api/): {len(base_constants)}\n")
        out.write(f"Total de llamadas/rutas únicas  : {len(dedup)}\n")
        out.write(f"Total de patrones de URL únicos : {len(unique_routes)}\n\n")

        out.write("--- 1. CONSTANTES BASE DE API DETECTADAS ---\n")
        for k, v in sorted(base_constants.items(), key=lambda x: x[1]):
            out.write(f"  {k:<8} = {v}\n")

        out.write("\n--- 2. MAPAS DE SERVICIOS EXPORTADOS (Be.vast.*) ---\n")
        for fname, obj_name, body in service_maps:
            out.write(f"  [{fname}] {obj_name} = {{ {body} }}\n")

        out.write("\n--- 3. RESUMEN DE PATRONES DE RUTA ÚNICOS RESUELTOS ---\n")
        for r in sorted(unique_routes):
            out.write(f"  - {r}\n")

        out.write("\n--- 4. DETALLE DE RUTAS, MÉTODOS, FUNCIONES Y CONTEXTO ---\n\n")
        for idx, item in enumerate(
            sorted(dedup.values(), key=lambda x: (x["resolved_route"], x["method"], x["file"])),
            start=1,
        ):
            out.write(
                f"[{idx:03d}] ARCHIVO : {item['file']}\n"
                f"      MÉTODO  : {item['method']}\n"
                f"      FUNCIÓN : {item['function']}\n"
                f"      RUTA    : {item['resolved_route']}\n"
                f"      RAW     : {item['raw_route']}\n"
                f"      CONTEXTO: {item['context']}\n"
                f"{'-'*80}\n"
            )

    print(f"Extracción completada: {len(dedup)} llamadas/rutas ({len(unique_routes)} patrones únicos) en {output_file}")


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js_folder = os.path.join(base_dir, "frontend_js")
    out_txt = os.path.join(base_dir, "docs", "rutas_extraidas_js.txt")
    buscar_rutas_en_js(js_folder, out_txt)
