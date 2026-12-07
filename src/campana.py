"""Campaña del mes (config/campana.json): mientras esté vigente, todos los videos hablan de ese proyecto."""
import json
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(RAIZ, "config/campana.json")


def activa(fecha):
    """Devuelve la campaña si está activa en `fecha` (AAAA-MM-DD), si no None."""
    if not os.path.exists(CONFIG):
        return None
    with open(CONFIG, encoding="utf-8") as f:
        c = json.load(f)
    if c.get("activa") and c.get("desde", "") <= fecha <= c.get("hasta", "9999"):
        return c
    return None


def ruta(rel):
    return os.path.join(RAIZ, rel) if rel else None


def imagenes(c):
    """Imágenes reales del proyecto (sin planos) que existen en disco."""
    return [ruta(r) for r in (c or {}).get("imagenes", []) if os.path.exists(ruta(r))]
