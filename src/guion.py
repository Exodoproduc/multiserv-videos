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

EXTRA_CLIPS = """- IMPORTANTE: la "narracion" la dirá EN VOZ ALTA una persona dentro del clip de 8 segundos, así que debe ser
  natural para decirla en 6 o 7 segundos (máximo 16 palabras). En la escena final, la persona dice el WhatsApp {whatsapp}.
- "hablante": EN INGLÉS, quién dice la frase (ej. "a Peruvian man in his 40s wearing a blue shirt").
- "prompt_video": EN INGLÉS, la toma de 8 segundos para Veo: UNA escena cinematográfica realista en formato vertical 9:16
  donde el hablante aparece en cuadro y habla (a cámara o a otra persona). Describe lugar, acción, luz y movimiento de cámara.
  Ambientado en Huánuco, Perú (ciudad andina, gente peruana, cerros verdes). Sin texto, letreros ni logos.
  NO escribas el diálogo aquí: lo agrego yo.
- "idea": en español, una frase corta que explique qué se verá en el clip.
"""
CAMPOS_CLIPS = '"narracion": "...", "texto": "...", "hablante": "...", "prompt_video": "...", "idea": "..."'

DIALOGO = (' {hablante_cap} says in Spanish with a Peruvian accent, clearly and naturally: "{narracion}" '
           "Audio: only this voice and soft ambient sound, no music. "
           "Vertical 9:16, photorealistic, no text, no subtitles.")


def _con_dialogo(e):
    """Agrega al prompt de Veo la frase exacta que debe decir la persona."""
    base = e["prompt_video"].strip().rstrip(".")
    # quita solo el cierre "Vertical 9:16, photorealistic, no text" si Gemini lo puso al final
    base = re.sub(r"[\s,.]*Vertical 9:16,\s*photorealistic,\s*no text\s*$", "", base, flags=re.I).rstrip(" .")
    hablante = (e.get("hablante") or "the person").strip().rstrip(".")
    e["prompt_video"] = base + "." + DIALOGO.format(hablante_cap=hablante[:1].upper() + hablante[1:],
                                                     narracion=e["narracion"].strip())
    e["voz_en_clip"] = True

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
        escenas = [
            {"narracion": f"¿Necesitas {corto.lower()} en Huánuco? Te tenemos una solución.", "texto": "¿Buscas una empresa seria?"},
            {"narracion": "En MultiServ lo hacemos rápido, seguro y con garantía.", "texto": corto[:40]},
            {"narracion": f"Escríbenos al WhatsApp {w} y pide tu cotización.", "texto": f"WhatsApp {w}"},
        ]
        for e in escenas:
            e["hablante"] = "a friendly Peruvian professional in his 30s"
            e["prompt_video"] = (f"Cinematic medium shot in Huánuco, Peru: the professional talks to the camera at a workplace "
                                 f"related to {serv['busqueda_imagen']}. Slow dolly-in, natural daylight, Andean green hills behind.")
            e["idea"] = f"Profesional hablando a cámara sobre {corto.lower()}"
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
            palabras=16 if clips else 28,
            extra=EXTRA_CLIPS.replace("{whatsapp}", negocio["whatsapp"]) if clips else EXTRA_NORMAL,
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
        if modo == "clips":
            _con_dialogo(e)
    tags = guion.get("hashtags", []) + negocio["hashtags_base"]
    guion["hashtags"] = list(dict.fromkeys(t if t.startswith("#") else "#" + t for t in tags))[:10]
    return guion
