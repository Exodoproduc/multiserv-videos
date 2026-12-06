"""Prueba SOLO TikTok: sube el último video de salida/ como borrador a tu bandeja de TikTok."""
import glob
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

import subir  # noqa: E402

videos = sorted(glob.glob(os.path.join(RAIZ, "salida", "*", "video.mp4")))
if not videos:
    sys.exit("No hay ningún video en salida/")
video = videos[-1]
with open(os.path.join(os.path.dirname(video), "guion.json"), encoding="utf-8") as f:
    g = json.load(f)
print(f"Subo {video} a TikTok…")
print("tiktok:", subir.tiktok(video, g))
