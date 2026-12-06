"""Borra una publicación del bot en Facebook y/o Instagram (por su id, el que sale en historial.json).

Uso (en GitHub Actions, con FB_PAGE_TOKEN): FB_ID=123 IG_ID=456 python scripts/borrar_publicacion.py
"""
import os
import sys

import requests

GRAPH = os.environ.get("META_GRAPH_VERSION", "v24.0")
token = os.environ.get("FB_PAGE_TOKEN")
if not token:
    sys.exit("Falta FB_PAGE_TOKEN.")

fallos = 0
for red, pid in (("facebook", os.environ.get("FB_ID", "").strip()),
                 ("instagram", os.environ.get("IG_ID", "").strip())):
    if not pid:
        continue
    if not pid.isdigit():
        print(f"{red}: id no válido ({pid!r}), lo salto")
        fallos += 1
        continue
    r = requests.delete(f"https://graph.facebook.com/{GRAPH}/{pid}", params={"access_token": token}, timeout=60)
    ok = r.ok and (r.json() or {}).get("success", True)
    print(f"{red} {pid}: {'BORRADO' if ok else 'NO SE PUDO BORRAR'} ({r.status_code}) {r.text[:300]}")
    fallos += 0 if ok else 1

sys.exit(1 if fallos else 0)
