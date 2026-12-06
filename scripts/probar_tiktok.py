"""Prueba SOLO TikTok: sube el último video de salida/ como borrador a tu bandeja de TikTok."""
import glob
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

import subir  # noqa: E402

if os.environ.get("SOLO_TOKEN") == "si":
    import requests
    acceso = subir._tiktok_acceso()
    if not acceso:
        sys.exit("Faltan las claves de TikTok.")
    yo = requests.get(f"{subir.TIKTOK_API}/user/info/", params={"fields": "display_name"},
                      headers={"Authorization": f"Bearer {acceso}"}, timeout=30).json()
    print("TikTok OK, cuenta:", yo.get("data", {}).get("user", {}).get("display_name"))
    sys.exit(0)

videos = sorted(glob.glob(os.path.join(RAIZ, "salida", "*", "video.mp4")))
if not videos:
    sys.exit("No hay ningún video en salida/")
video = videos[-1]
with open(os.path.join(os.path.dirname(video), "guion.json"), encoding="utf-8") as f:
    g = json.load(f)
print(f"Subo {video} a TikTok…")
print("tiktok:", subir.tiktok(video, g))
