"""Escribe el guion del video con Gemini (o una plantilla si no hay clave)."""
import json
import os
import random
import re

import requests

PROMPT = """Eres el community manager de {nombre}, una empresa de {ciudad}.
Escribe el guion de un video corto vertical (YouTube Shorts / TikTok / Reels) de 30 a 45 segundos
que promocione este servicio: "{servicio}" (división: {division}).

Ángulo de hoy: {angulo}

Reglas:
- Ortografía perfecta: todas las tildes y signos ¿¡ en "narracion" y en "texto".
- Español peruano, cercano y profesional. Nada de promesas falsas ni precios inventados.
- 5 escenas. La primera es un gancho que detiene el scroll (una pregunta o un problema real).
- La última escena es la llamada a la acción: escribir al WhatsApp {whatsapp}.
- "narracion": lo que dice la voz en esa escena (1 o 2 frases, máximo 28 palabras).
- "texto": lo que aparece en pantalla (máximo 7 palabras, impactante, sin emojis).
- "busqueda_imagen": 2 o 3 palabras EN INGLÉS para buscar una foto de stock que acompañe la escena.

Responde SOLO con JSON válido con esta forma:
{{
  "titulo": "título para YouTube, máximo 70 caracteres",
  "descripcion": "2 o 3 frases para la descripción del post",
  "hashtags": ["#ejemplo", "..."],
  "escenas": [{{"narracion": "...", "texto": "...", "busqueda_imagen": "..."}}]
}}"""

ANGULOS = [
    "un problema común que tienen las empresas o municipalidades y cómo lo resolvemos",
    "3 señales de que necesitas este servicio",
    "un error frecuente que cuesta dinero y cómo evitarlo",
    "por qué conviene contratar a un equipo local de Huánuco",
    "un consejo práctico gratuito y luego la oferta del servicio",
    "antes y después: cómo cambia la situación al contratarnos",
]


def elegir_servicio(negocio, historial):
    usados = [h.get("servicio") for h in historial[-len(negocio["servicios"]) + 1:]]
    libres = [s for s in negocio["servicios"] if s["servicio"] not in usados]
    return random.choice(libres or negocio["servicios"])


def _plantilla(negocio, serv):
    w = negocio["whatsapp"]
    nombre_corto = serv["servicio"].split(",")[0]
    return {
        "titulo": f"{nombre_corto} en Huánuco | MultiServ"[:70],
        "descripcion": f"En MultiServ te ayudamos con {serv['servicio'].lower()}. Escríbenos al WhatsApp {w}.",
        "hashtags": ["#Servicios", "#Empresas"],
        "escenas": [
            {"narracion": f"¿Buscas una empresa seria para {nombre_corto.lower()} en Huánuco?", "texto": "¿Buscas una empresa seria?", "busqueda_imagen": serv["busqueda_imagen"]},
            {"narracion": "En MultiServ tenemos un equipo listo para atenderte, con experiencia y responsabilidad.", "texto": "Equipo con experiencia", "busqueda_imagen": serv["busqueda_imagen"]},
            {"narracion": f"Nos encargamos de {serv['servicio'].lower()}.", "texto": nombre_corto[:40], "busqueda_imagen": serv["busqueda_imagen"]},
            {"narracion": "Atendemos a empresas, municipalidades y personas, con rapidez y garantía.", "texto": "Rápido, seguro y garantizado", "busqueda_imagen": "team work professional"},
            {"narracion": f"Escríbenos hoy al WhatsApp {w} y pide tu cotización sin compromiso.", "texto": f"WhatsApp {w}", "busqueda_imagen": "smartphone message"},
        ],
    }


def _json_de_texto(texto):
    texto = texto.strip()
    texto = re.sub(r"^```(?:json)?|```$", "", texto, flags=re.M).strip()
    return json.loads(texto)


def escribir_guion(negocio, historial):
    serv = elegir_servicio(negocio, historial)
    clave = os.environ.get("GEMINI_API_KEY")
    if not clave:
        print("Sin GEMINI_API_KEY: uso el guion de plantilla.")
        guion = _plantilla(negocio, serv)
    else:
        modelo = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        prompt = PROMPT.format(angulo=random.choice(ANGULOS), **negocio, **serv)
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
            headers={"x-goog-api-key": clave},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 1.0, "responseMimeType": "application/json"},
            },
            timeout=120,
        )
        r.raise_for_status()
        texto = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        guion = _json_de_texto(texto)
    guion["servicio"] = serv["servicio"]
    for e in guion["escenas"]:
        e.setdefault("busqueda_imagen", serv["busqueda_imagen"])
    tags = guion.get("hashtags", []) + negocio["hashtags_base"]
    guion["hashtags"] = list(dict.fromkeys(t if t.startswith("#") else "#" + t for t in tags))[:10]
    return guion
