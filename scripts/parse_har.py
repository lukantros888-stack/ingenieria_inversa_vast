import json
import os
from urllib.parse import urlparse


def is_static_resource(url: str, mime_type: str, resource_type: str) -> bool:
    static_extensions = (
        ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".bmp", ".avif",
        ".css", ".scss", ".less",
        ".woff", ".woff2", ".ttf", ".eot", ".otf",
        ".mp4", ".webm", ".mp3", ".wav"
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


def extract_response_keys(text: str, max_keys: int = 15):
    if not text:
        return []
    try:
        data = json.loads(text)
    except Exception:
        return []

    if isinstance(data, dict):
        return list(data.keys())[:max_keys]
    elif isinstance(data, list) and len(data) > 0:
        first_item = data[0]
        if isinstance(first_item, dict):
            return [f"[].{k}" for k in list(first_item.keys())[:max_keys]]
        return [f"list[{type(first_item).__name__}]"]
    return []


def parse_har(har_path: str, output_path: str):
    if not os.path.exists(har_path):
        raise FileNotFoundError(f"No se encontró el archivo HAR en: {har_path}")

    with open(har_path, "r", encoding="utf-8", errors="replace") as f:
        har_data = json.load(f)

    entries = har_data.get("log", {}).get("entries", [])
    resumen = []

    for entry in entries:
        request = entry.get("request", {})
        response = entry.get("response", {})
        content = response.get("content", {})

        url = request.get("url", "")
        method = request.get("method", "")
        resource_type = (entry.get("_resourceType") or "").lower()
        mime_type = (content.get("mimeType") or "").lower()

        # Excluir recursos estáticos (imágenes, CSS, fuentes, etc.)
        if is_static_resource(url, mime_type, resource_type):
            continue

        # Filtrar únicamente fetch, xhr o respuestas JSON
        is_fetch_or_xhr = resource_type in ("fetch", "xhr", "xmlhttprequest")
        is_json_mime = "json" in mime_type

        if not (is_fetch_or_xhr or is_json_mime):
            continue

        # Extraer query params
        query_string = request.get("queryString", [])
        query_params = {
            q.get("name", ""): q.get("value", "")
            for q in query_string
            if q.get("name")
        }

        # Nombres de los headers enviados (únicos, preservando orden)
        headers = request.get("headers", [])
        header_names = list(
            dict.fromkeys(h.get("name", "") for h in headers if h.get("name"))
        )

        # Primeras claves del JSON de respuesta
        response_text = content.get("text", "")
        response_keys = extract_response_keys(response_text)

        resumen.append({
            "method": method,
            "url": url,
            "resource_type": resource_type or None,
            "status": response.get("status"),
            "mime_type": content.get("mimeType"),
            "query_params": query_params,
            "request_header_names": header_names,
            "response_json_keys": response_keys,
        })

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "total_entries_in_har": len(entries),
                "filtered_endpoints_count": len(resumen),
                "endpoints": resumen,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    print(
        f"Procesadas {len(entries)} entradas del HAR -> "
        f"{len(resumen)} peticiones filtradas guardadas en {output_path}"
    )


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    har_file = os.path.join(base_dir, "raw", "trafico.har")
    out_file = os.path.join(base_dir, "docs", "endpoints_resumen.json")
    parse_har(har_file, out_file)
