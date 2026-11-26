import base64
import hashlib
import json
import os
import re
from urllib.parse import urlparse


SENSITIVE_HEADERS = {
    "authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "api-key",
    "x-auth-token",
    "x-csrf-token",
    "x-xsrf-token",
    "proxy-authorization",
}

SENSITIVE_QUERY_KEYS = {
    "api_key",
    "apikey",
    "token",
    "access_token",
    "auth",
    "key",
    "secret",
    "password",
    "session",
    "jwt",
}


def is_sensitive_header(name: str) -> bool:
    low = name.lower()
    if low in SENSITIVE_HEADERS:
        return True
    return any(k in low for k in ("auth", "cookie", "token", "secret", "api-key", "apikey"))


def is_sensitive_param(name: str) -> bool:
    low = name.lower()
    if low in SENSITIVE_QUERY_KEYS:
        return True
    return any(k in low for k in ("token", "secret", "password", "api_key", "apikey"))


def is_static_non_js_resource(url: str, mime_type: str, resource_type: str) -> bool:
    static_extensions = (
        ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".bmp", ".avif",
        ".css", ".scss", ".less",
        ".woff", ".woff2", ".ttf", ".eot", ".otf",
        ".mp4", ".webm", ".mp3", ".wav", ".map"
    )
    static_mimes = ("image/", "font/", "text/css", "audio/", "video/")
    static_resource_types = ("image", "stylesheet", "font", "media")

    parsed_path = urlparse(url).path.lower()
    if parsed_path.endswith(static_extensions):
        return True
    if any(mime_type.startswith(m) for m in static_mimes):
        return True
    if resource_type in static_resource_types:
        return True
    return False


def is_vast_js(url: str, mime_type: str, resource_type: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()

    if not (host == "vast.ai" or host.endswith(".vast.ai")):
        return False

    is_js_ext = path.endswith(".js") or path.endswith(".mjs")
    is_js_mime = "javascript" in mime_type or "ecmascript" in mime_type
    is_script_type = resource_type == "script"

    return is_js_ext or is_js_mime or is_script_type


def extract_json_structure(text: str, max_keys: int = 40):
    if not text:
        return {"type": "empty", "keys": [], "sample_nested_keys": {}}
    try:
        data = json.loads(text)
    except Exception:
        return {"type": "non_json", "keys": [], "sample_nested_keys": {}}

    if isinstance(data, dict):
        top_keys = list(data.keys())[:max_keys]
        nested = {}
        for k in top_keys[:15]:
            val = data.get(k)
            if isinstance(val, dict):
                nested[k] = list(val.keys())[:25]
            elif isinstance(val, list) and len(val) > 0 and isinstance(val[0], dict):
                nested[f"{k}[]"] = list(val[0].keys())[:25]
        return {"type": "object", "keys": top_keys, "sample_nested_keys": nested}
    elif isinstance(data, list):
        if len(data) > 0 and isinstance(data[0], dict):
            return {
                "type": "array_of_objects",
                "keys": [f"[].{k}" for k in list(data[0].keys())[:max_keys]],
                "sample_nested_keys": {},
            }
        return {
            "type": "array",
            "keys": [f"list[{type(data[0]).__name__}]"] if data else ["list[empty]"],
            "sample_nested_keys": {},
        }
    return {"type": type(data).__name__, "keys": [], "sample_nested_keys": {}}


def sanitize_filename(url_path: str) -> str:
    base = os.path.basename(url_path.rstrip("/")) or "index.js"
    base = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not (base.endswith(".js") or base.endswith(".mjs")):
        base += ".js"
    return base


def normalize_endpoint_key(method: str, url: str) -> str:
    parsed = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    return f"{method.upper()} {base_url}"


def procesar_captura(har_path: str, endpoints_out: str, js_dir: str):
    if not os.path.exists(har_path):
        raise FileNotFoundError(f"No existe el archivo HAR: {har_path}")

    os.makedirs(os.path.dirname(endpoints_out), exist_ok=True)
    os.makedirs(js_dir, exist_ok=True)

    with open(har_path, "r", encoding="utf-8", errors="replace") as f:
        har_data = json.load(f)

    entries = har_data.get("log", {}).get("entries", [])

    endpoints_list = []
    unique_endpoints = {}
    saved_js_files = {}

    for idx, entry in enumerate(entries):
        request = entry.get("request", {})
        response = entry.get("response", {})
        content = response.get("content", {})

        url = request.get("url", "")
        method = request.get("method", "GET")
        resource_type = (entry.get("_resourceType") or "").lower()
        mime_type = (content.get("mimeType") or "").lower()
        response_text = content.get("text", "")
        response_encoding = (content.get("encoding") or "").lower()

        # 2. Extraer archivos JS propios de vast.ai
        if is_vast_js(url, mime_type, resource_type) and response_text:
            parsed = urlparse(url)
            clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
            if response_encoding == "base64":
                try:
                    js_content = base64.b64decode(response_text).decode("utf-8", errors="replace")
                except Exception:
                    js_content = ""
            else:
                js_content = response_text

            if js_content.strip():
                content_hash = hashlib.sha256(js_content.encode("utf-8", errors="replace")).hexdigest()[:10]
                fname = sanitize_filename(parsed.path)
                name_root, ext = os.path.splitext(fname)
                final_fname = f"{name_root}_{content_hash}{ext}"
                out_js_path = os.path.join(js_dir, final_fname)

                if final_fname not in saved_js_files:
                    with open(out_js_path, "w", encoding="utf-8") as js_f:
                        js_f.write(js_content)
                    saved_js_files[final_fname] = {
                        "file": final_fname,
                        "source_url": clean_url,
                        "size_bytes": len(js_content.encode("utf-8", errors="replace")),
                    }

        # 1. Filtrar peticiones fetch/xhr o con respuesta JSON
        if is_static_non_js_resource(url, mime_type, resource_type):
            continue
        if is_vast_js(url, mime_type, resource_type):
            continue

        is_fetch_or_xhr = resource_type in ("fetch", "xhr", "xmlhttprequest")
        is_json_mime = "json" in mime_type

        if not (is_fetch_or_xhr or is_json_mime):
            continue

        parsed_url = urlparse(url)
        clean_base_url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"

        # Sanitizar query params
        query_params = {}
        for q in request.get("queryString", []):
            q_name = q.get("name", "")
            q_val = q.get("value", "")
            if not q_name:
                continue
            if is_sensitive_param(q_name):
                query_params[q_name] = "<REDACTED>"
            else:
                query_params[q_name] = q_val

        # Sanitizar headers de request
        req_headers = {}
        for h in request.get("headers", []):
            h_name = h.get("name", "")
            h_val = h.get("value", "")
            if not h_name:
                continue
            if is_sensitive_header(h_name):
                req_headers[h_name] = "<REDACTED>"
            else:
                req_headers[h_name] = h_val

        # Sanitizar headers de response (por ej. Set-Cookie)
        res_headers = {}
        for h in response.get("headers", []):
            h_name = h.get("name", "")
            h_val = h.get("value", "")
            if not h_name:
                continue
            if is_sensitive_header(h_name):
                res_headers[h_name] = "<REDACTED>"
            else:
                res_headers[h_name] = h_val

        # Sanitizar cookies declaradas
        req_cookies = [
            {"name": c.get("name", ""), "value": "<REDACTED>"}
            for c in request.get("cookies", [])
            if c.get("name")
        ]
        res_cookies = [
            {"name": c.get("name", ""), "value": "<REDACTED>"}
            for c in response.get("cookies", [])
            if c.get("name")
        ]

        # Analizar postData (sin exponer secretos)
        post_data_info = None
        post_data = request.get("postData")
        if post_data and post_data.get("text"):
            pd_text = post_data.get("text", "")
            pd_mime = post_data.get("mimeType", "")
            pd_struct = extract_json_structure(pd_text)
            post_data_info = {
                "mimeType": pd_mime,
                "structure": pd_struct,
            }

        # Analizar estructura JSON de respuesta
        if response_encoding == "base64" and response_text:
            try:
                decoded_resp = base64.b64decode(response_text).decode("utf-8", errors="replace")
            except Exception:
                decoded_resp = ""
        else:
            decoded_resp = response_text

        resp_struct = extract_json_structure(decoded_resp)

        entry_record = {
            "index": idx,
            "method": method,
            "url": clean_base_url,
            "host": parsed_url.netloc,
            "path": parsed_url.path,
            "resource_type": resource_type or None,
            "status": response.get("status"),
            "mime_type": content.get("mimeType"),
            "query_params": query_params,
            "request_headers": req_headers,
            "request_cookies": req_cookies,
            "post_data": post_data_info,
            "response_headers": res_headers,
            "response_cookies": res_cookies,
            "response_structure": resp_struct,
        }
        endpoints_list.append(entry_record)

        ep_key = normalize_endpoint_key(method, url)
        if ep_key not in unique_endpoints:
            unique_endpoints[ep_key] = {
                "method": method,
                "url": clean_base_url,
                "host": parsed_url.netloc,
                "path": parsed_url.path,
                "count": 0,
                "statuses": [],
                "query_param_keys": [],
                "request_body_keys": [],
                "response_keys": [],
                "sample_nested_response_keys": {},
                "has_auth_header": False,
                "has_cookies": False,
            }

        u = unique_endpoints[ep_key]
        u["count"] += 1
        st = response.get("status")
        if st not in u["statuses"]:
            u["statuses"].append(st)
        for qk in query_params.keys():
            if qk not in u["query_param_keys"]:
                u["query_param_keys"].append(qk)
        if post_data_info and post_data_info["structure"].get("keys"):
            for bk in post_data_info["structure"]["keys"]:
                if bk not in u["request_body_keys"]:
                    u["request_body_keys"].append(bk)
        for rk in resp_struct.get("keys", []):
            if rk not in u["response_keys"]:
                u["response_keys"].append(rk)
        if resp_struct.get("sample_nested_keys"):
            for nk, nvals in resp_struct["sample_nested_keys"].items():
                if nk not in u["sample_nested_response_keys"]:
                    u["sample_nested_response_keys"][nk] = nvals
        if any(h.lower() == "authorization" for h in req_headers.keys()):
            u["has_auth_header"] = True
        if req_cookies or any(h.lower() == "cookie" for h in req_headers.keys()):
            u["has_cookies"] = True

    output_payload = {
        "summary": {
            "total_har_entries": len(entries),
            "filtered_requests_count": len(endpoints_list),
            "unique_endpoints_count": len(unique_endpoints),
            "vast_unique_endpoints_count": sum(
                1 for v in unique_endpoints.values() if "vast.ai" in v["host"]
            ),
            "extracted_js_files_count": len(saved_js_files),
        },
        "extracted_js_files": list(saved_js_files.values()),
        "unique_endpoints": list(unique_endpoints.values()),
        "requests": endpoints_list,
    }

    with open(endpoints_out, "w", encoding="utf-8") as f:
        json.dump(output_payload, f, indent=2, ensure_ascii=False)

    print("=== PROCESAMIENTO DE CAPTURA COMPLETA FINALIZADO ===")
    print(f"Total de entradas en raw/vast.ai.har : {len(entries)}")
    print(f"Total de peticiones fetch/xhr/JSON   : {len(endpoints_list)}")
    print(f"Endpoints únicos totales             : {len(unique_endpoints)}")
    print(
        f"Endpoints únicos propios de vast.ai  : "
        f"{output_payload['summary']['vast_unique_endpoints_count']}"
    )
    print(f"Archivos .js de vast.ai extraídos    : {len(saved_js_files)}")
    for js_meta in saved_js_files.values():
        print(f"  - {js_meta['file']} ({js_meta['size_bytes']:,} bytes) <- {js_meta['source_url']}")


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    har_input = os.path.join(base_dir, "raw", "vast.ai.har")
    json_output = os.path.join(base_dir, "docs", "endpoints_completos.json")
    js_output_dir = os.path.join(base_dir, "frontend_js")
    procesar_captura(har_input, json_output, js_output_dir)
