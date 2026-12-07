"""Publica un video YA ARMADO (descargado de un run anterior) en las redes de REDES, sin volver a armarlo.

Sirve para reintentar una red que falló, por ejemplo solo Instagram.
Uso (en GitHub Actions): REDES=instagram python scripts/publicar_video.py carpeta_del_artifact
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import subir  # noqa: E402

videos = sorted(glob.glob(os.path.join(sys.argv[1], "**", "video.mp4"), recursive=True))
if len(videos) != 1:
    sys.exit(f"Esperaba un solo video.mp4 y encontré {len(videos)}.")
video = videos[0]
with open(os.path.join(os.path.dirname(video), "guion.json"), encoding="utf-8") as f:
    g = json.load(f)
print(f"Publico {video} ({g.get('titulo')}) en: {os.environ.get('REDES')}")
resultados = subir.publicar_todo(video, g)
sys.exit(1 if not resultados or any(str(v).startswith(("ERROR", "omitido")) for v in resultados.values()) else 0)
