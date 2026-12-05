"""Escribe el guion del video con Gemini (o una plantilla si no hay clave).

Dos modos:
- normal: 5 escenas con fondo de marca/foto.
- clips:  3 escenas, cada una con un "prompt_video" para generar el clip en Gemini/Flow (Veo).
"""
import json
import os
import random
import re

import requests

PROMPT = """Eres el community manager de {nombre}, una empresa de {ciudad}.
Escribe el guion de un video corto vertical (YouTube Shorts / TikTok / Reels) de {duracion} segundos
que promocione este servicio: "{servicio}" (división: {division}).

Ángulo de hoy: {angulo}

Reglas:
- Ortografía perfecta: todas las tildes y signos ¿¡ en "narracion" y en "texto".
- Español peruano, cercano y profesional. Nada de promesas falsas ni precios inventados.
- {n} escenas. La primera es un gancho que detiene el scroll (una pregunta o un problema real).
- La última escena es la llamada a la acción: escribir al WhatsApp {whatsapp}.
- "narracion": lo que dice la voz en esa escena (máximo {palabras} palabras).
- "texto": lo que aparece en pantalla (máximo 7 palabras, impactante, sin emojis).
{extra}
Responde SOLO con JSON válido con esta forma:
{{
  "titulo": "título para YouTube, máximo 70 caracteres",
  "descripcion": "2 o 3 frases para la descripción del post",
  "hashtags": ["#ejemplo", "..."],
  "escenas": [{{{campos}}}]
}}"""

EXTRA_NORMAL = ('- "busqueda_imagen": 2 o 3 palabras EN INGLÉS para buscar una foto de stock que acompañe la escena.\n')
CAMPOS_NORMAL = '"narracion": "...", "texto": "...", "busqueda_imagen": "..."'

EXTRA_CLIPS = """- "prompt_video": prompt EN INGLÉS para generar un clip de 8 segundos con Veo que sirva de fondo a la escena.
  Debe describir UNA toma cinematográfica realista en formato vertical 9:16: sujeto, acción, lugar, luz y movimiento de cámara.
  Ambientado en Huánuco, Perú (ciudad andina, gente peruana, cerros verdes). Sin texto, sin letreros, sin logos,
  sin subtítulos y sin personas hablando a cámara. Termina el prompt con: "Vertical 9:16, photorealistic, no text."
- "idea": en español, una frase corta que explique qué se verá en el clip.
"""
CAMPOS_CLIPS = '"narracion": "...", "texto": "...", "prompt_video": "...", "idea": "..."'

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


def _plantilla(negocio, serv, modo):
    w = negocio["whatsapp"]
    corto = serv["servicio"].split(",")[0]
    escenas = [
        {"narracion": f"¿Buscas una empresa seria para {corto.lower()} en Huánuco?", "texto": "¿Buscas una empresa seria?"},
        {"narracion": "En MultiServ tenemos un equipo listo para atenderte, con experiencia y responsabilidad.", "texto": "Equipo con experiencia"},
        {"narracion": f"Nos encargamos de {serv['servicio'].lower()}.", "texto": corto[:40]},
        {"narracion": "Atendemos a empresas, municipalidades y personas, con rapidez y garantía.", "texto": "Rápido, seguro y garantizado"},
        {"narracion": f"Escríbenos hoy al WhatsApp {w} y pide tu cotización sin compromiso.", "texto": f"WhatsApp {w}"},
    ]
    if modo == "clips":
        escenas = [escenas[0], escenas[2], escenas[4]]
        for e in escenas:
            e["prompt_video"] = (f"Cinematic shot of a professional team in Huánuco, Peru, working on: {serv['busqueda_imagen']}. "
                                 "Slow dolly-in, natural daylight, Andean green hills in the background. "
                                 "Vertical 9:16, photorealistic, no text.")
            e["idea"] = f"Equipo trabajando en {corto.lower()}"
    return {
        "titulo": f"{corto} en Huánuco | MultiServ"[:70],
        "descripcion": f"En MultiServ te ayudamos con {serv['servicio'].lower()}. Escríbenos al WhatsApp {w}.",
        "hashtags": ["#Servicios", "#Empresas"],
        "escenas": escenas,
    }


def _json_de_texto(texto):
    texto = texto.strip()
    texto = re.sub(r"^```(?:json)?|```$", "", texto, flags=re.M).strip()
    return json.loads(texto)


def escribir_guion(negocio, historial, modo="normal"):
    serv = elegir_servicio(negocio, historial)
    clave = os.environ.get("GEMINI_API_KEY")
    if not clave:
        print("Sin GEMINI_API_KEY: uso el guion de plantilla.")
        guion = _plantilla(negocio, serv, modo)
    else:
        modelo = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        clips = modo == "clips"
        prompt = PROMPT.format(
            angulo=random.choice(ANGULOS),
            duracion="25 a 30" if clips else "30 a 45",
            n=3 if clips else 5,
            palabras=22 if clips else 28,
            extra=EXTRA_CLIPS if clips else EXTRA_NORMAL,
            campos=CAMPOS_CLIPS if clips else CAMPOS_NORMAL,
            **negocio, **serv,
        )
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
    guion["modo"] = modo
    for e in guion["escenas"]:
        e.setdefault("busqueda_imagen", serv["busqueda_imagen"])
    tags = guion.get("hashtags", []) + negocio["hashtags_base"]
    guion["hashtags"] = list(dict.fromkeys(t if t.startswith("#") else "#" + t for t in tags))[:10]
    return guion
