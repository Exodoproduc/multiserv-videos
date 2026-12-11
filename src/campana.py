"""Campaña del mes (config/campana.json): mientras esté vigente, todos los videos hablan de ese proyecto."""
import datetime as dt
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


def formato_del_dia(c, fecha):
    """Formato de video que toca en `fecha`: "formatos" trae uno por día, de lunes a domingo, y cada semana se repite."""
    formatos = (c or {}).get("formatos") or []
    if not formatos:
        return None
    return formatos[dt.date.fromisoformat(fecha).weekday() % len(formatos)]


def ruta(rel):
    return os.path.join(RAIZ, rel) if rel else None


def imagenes(c):
    """Fotos reales del terreno (nunca planos) que existen en disco."""
    return [ruta(r) for r in (c or {}).get("imagenes", []) if os.path.exists(ruta(r))]


def tarjeta(c):
    """Tarjeta del proyecto (logo y ubicación), para la escena final si no hay clip."""
    r = ruta((c or {}).get("tarjeta"))
    return r if r and os.path.exists(r) else None
