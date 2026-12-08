"""Voz (edge-tts, gratis) y fotos de fondo (Pexels, opcional)."""
import asyncio
import os
import random
import re
import subprocess

import edge_tts
import imageio_ffmpeg
import requests

FFMPEG = os.environ.get("FFMPEG") or imageio_ffmpeg.get_ffmpeg_exe()


def duracion(ruta):
    """Duración en segundos de un archivo de audio/video, usando ffmpeg."""
    salida = subprocess.run([FFMPEG, "-i", ruta], capture_output=True, text=True).stderr
    for linea in salida.splitlines():
        if "Duration:" in linea:
            h, m, s = linea.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    raise RuntimeError(f"No pude leer la duración de {ruta}")


def tiene_audio(ruta, umbral_db=-45.0):
    """True si el clip trae audio con sonido real (no silencio)."""
    salida = subprocess.run([FFMPEG, "-i", ruta, "-map", "0:a:0?", "-af", "volumedetect", "-f", "null", "-"],
                            capture_output=True, text=True).stderr
    if "Audio:" not in salida:
        return False
    for linea in salida.splitlines():
        if "mean_volume:" in linea:
            return float(linea.split("mean_volume:")[1].split("dB")[0]) > umbral_db
    return False


def fin_de_voz(ruta, ventana=0.1):
    """Segundo en que termina la voz del clip (último tramo fuerte), o None si no se puede medir.

    Sirve para cortar el silencio del final: Veo/Flow a veces dan 8–12 s y la persona habla solo 6.
    """
    n = int(48000 * ventana)
    salida = subprocess.run(
        [FFMPEG, "-i", ruta, "-map", "0:a:0?", "-af",
         f"aresample=48000,asetnsamples={n},astats=metadata=1:reset=1,"
         "ametadata=print:key=lavfi.astats.Overall.RMS_level", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    niveles = [float(x) for x in re.findall(r"RMS_level=(-inf|-?\d+(?:\.\d+)?)", salida)]
    if not niveles or max(niveles) == float("-inf"):
        return None
    umbral = max(max(niveles) - 20, -40)  # voz = hasta 20 dB por debajo del pico; el ambiente queda abajo
    fuertes = [i for i, v in enumerate(niveles) if v > umbral]
    return (fuertes[-1] + 1) * ventana if fuertes else None


async def _tts(texto, voz, velocidad, ruta):
    await edge_tts.Communicate(texto, voz, rate=velocidad).save(ruta)


def para_voz(texto):
    """Ajusta el texto para que la voz lo lea bien: «S/ 55,656» -> «55656 soles», «m²» -> «metros cuadrados»."""
    texto = re.sub(r"S/\.?\s*(\d[\d,]*(?:\.\d+)?)", r"\1 soles", texto)
    texto = re.sub(r"(?<=\d),(?=\d{3}\b)", "", texto)  # separador de miles
    texto = re.sub(r"\s*m²|\s*m2\b", " metros cuadrados", texto)
    return re.sub(r"soles\s+soles", "soles", texto)


def generar_voz(texto, voz, velocidad, ruta):
    asyncio.run(_tts(para_voz(texto), voz, velocidad, ruta))
    return duracion(ruta)


def buscar_foto(busqueda, ruta, usadas):
    """Descarga una foto vertical de Pexels. Devuelve la ruta o None si no hay clave/resultado."""
    clave = os.environ.get("PEXELS_API_KEY")
    if not clave:
        return None
    try:
        r = requests.get(
            "https://api.pexels.com/v1/search",
            headers={"Authorization": clave},
            params={"query": busqueda, "orientation": "portrait", "per_page": 15},
            timeout=30,
        )
        r.raise_for_status()
        fotos = [f for f in r.json().get("photos", []) if f["id"] not in usadas]
        if not fotos:
            return None
        foto = random.choice(fotos[:8])
        usadas.add(foto["id"])
        img = requests.get(foto["src"]["large2x"], timeout=60)
        img.raise_for_status()
        with open(ruta, "wb") as f:
            f.write(img.content)
        return ruta
    except requests.RequestException as e:
        print(f"Pexels falló para '{busqueda}': {e}")
        return None
