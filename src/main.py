"""Crea un video de MultiServ y lo publica en las redes configuradas.

Uso:
  python src/main.py            # crea y publica
  python src/main.py --no-subir # solo crea el video (para probar)
"""
import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import guion as mod_guion  # noqa: E402
import medios  # noqa: E402
import render  # noqa: E402
import subir  # noqa: E402

RAIZ = render.RAIZ
HISTORIAL = os.path.join(RAIZ, "data/historial.json")


def cargar_json(ruta, defecto):
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    return defecto


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-subir", action="store_true", help="solo crear el video")
    args = ap.parse_args()

    negocio = cargar_json(os.path.join(RAIZ, "config/negocio.json"), None)
    historial = cargar_json(HISTORIAL, [])

    sello = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    carpeta = os.path.join(RAIZ, "salida", sello)
    os.makedirs(carpeta, exist_ok=True)

    print("1) Escribiendo guion…")
    g = mod_guion.escribir_guion(negocio, historial)
    with open(os.path.join(carpeta, "guion.json"), "w", encoding="utf-8") as f:
        json.dump(g, f, ensure_ascii=False, indent=2)
    print(f"   Servicio: {g['servicio']}\n   Título: {g['titulo']}")

    print("2) Voz, imágenes y escenas…")
    clips, fotos_usadas = [], set()
    total = len(g["escenas"])
    for i, e in enumerate(g["escenas"]):
        audio = os.path.join(carpeta, f"voz_{i}.mp3")
        seg = medios.generar_voz(e["narracion"], negocio["voz"], negocio["velocidad_voz"], audio) + 0.35
        foto = medios.buscar_foto(e["busqueda_imagen"], os.path.join(carpeta, f"foto_{i}.jpg"), fotos_usadas)
        bg = render.fondo(foto, negocio["colores"], i, os.path.join(carpeta, f"fondo_{i}.jpg"))
        capa = render.capa_texto(e["texto"], negocio, i, total, os.path.join(carpeta, f"capa_{i}.png"))
        clips.append(render.clip_escena(bg, capa, audio, seg, i, os.path.join(carpeta, f"escena_{i}.mp4")))
        print(f"   escena {i + 1}/{total} ({seg:.1f}s)")

    print("3) Uniendo video…")
    musica = os.path.join(RAIZ, "assets/musica.mp3")
    video = render.unir(clips, musica, os.path.join(carpeta, "video.mp4"), carpeta)
    print(f"   Listo: {video} ({medios.duracion(video):.1f}s)")

    resultados = {}
    if not args.no_subir:
        print("4) Publicando…")
        resultados = subir.publicar_todo(video, g)

    historial.append({"fecha": sello, "servicio": g["servicio"], "titulo": g["titulo"], "publicado": resultados})
    os.makedirs(os.path.dirname(HISTORIAL), exist_ok=True)
    with open(HISTORIAL, "w", encoding="utf-8") as f:
        json.dump(historial[-100:], f, ensure_ascii=False, indent=2)

    errores = [r for r, v in resultados.items() if str(v).startswith("ERROR")]
    if errores:
        print(f"Fallaron: {', '.join(errores)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
