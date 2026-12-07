"""Revisa si el token de Facebook/Instagram del bot sigue sirviendo (no muestra el token).

Uso (en GitHub Actions): python scripts/revisar_meta.py
"""
import os

import requests

V = os.environ.get("META_GRAPH_VERSION", "v24.0")
T = os.environ.get("FB_PAGE_TOKEN", "")
G = f"https://graph.facebook.com/{V}"


def ver(nombre, r):
    d = r.json()
    if "error" in d:
        e = d["error"]
        print(f"{nombre}: ERROR code={e.get('code')} subcode={e.get('error_subcode')} {e.get('message')}")
    else:
        print(f"{nombre}: OK {d}")
    return d


if not T:
    raise SystemExit("Falta FB_PAGE_TOKEN.")
d = ver("debug_token", requests.get(f"{G}/debug_token", params={"input_token": T, "access_token": T}, timeout=30))
info = d.get("data", {})
for k in ("type", "application", "is_valid", "expires_at", "data_access_expires_at", "scopes", "error"):
    if k in info:
        print(f"  {k}: {info[k]}")
ver("pagina", requests.get(f"{G}/{os.environ.get('FB_PAGE_ID', 'me')}", params={"fields": "id,name", "access_token": T}, timeout=30))
ver("instagram", requests.get(f"{G}/{os.environ.get('IG_USER_ID', '')}", params={"fields": "id,username", "access_token": T}, timeout=30))
