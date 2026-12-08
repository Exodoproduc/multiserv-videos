"""Escribe el guion del video con Gemini (o una plantilla si no hay clave).

Dos modos:
- normal: 5 escenas con fondo de marca/foto.
- clips:  3 escenas, cada una con un "prompt_video" para generar el clip en Gemini/Flow (Veo).
"""
import json
import os
import random
import re
import time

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

PROMPT_CAMPANA = """Eres el community manager de {negocio} (Huánuco, Perú). Este mes promocionamos un proyecto inmobiliario:
{proyecto}.

Escribe el guion de un video corto vertical (Reels / TikTok / Shorts) de {duracion} segundos.

DATOS VERDADEROS DEL PROYECTO (usa SOLO estos; no inventes nada más):
{datos}

PROHIBIDO (también en el título, la descripción y el texto en pantalla):
{prohibido}

Ángulo de hoy: {angulo}

Reglas:
- Ortografía perfecta: todas las tildes y signos ¿¡ en "narracion" y en "texto".
- Español peruano, cercano y confiable. Los precios, tal cual aparecen en los datos.
- {n} escenas. La primera es un gancho que detiene el scroll (una pregunta o un problema real).
- La última invita a escribir al WhatsApp {whatsapp} para separar tu lote o agendar una visita.
- "narracion": lo que se dice en esa escena (máximo {palabras} palabras).
- "texto": lo que aparece en pantalla (máximo 7 palabras, impactante, sin emojis).
{extra}
Responde SOLO con JSON válido con esta forma:
{{
  "titulo": "título para YouTube, máximo 70 caracteres",
  "descripcion": "2 o 3 frases para la descripción del post, con los datos clave y el WhatsApp",
  "hashtags": ["#ejemplo", "..."],
  "escenas": [{{{campos}}}]
}}"""

EXTRA_CAMPANA_CLIPS = """- Escenas 1 y 3: la "narracion" la dice EN VOZ ALTA una persona dentro de un clip de 8 segundos (máximo 16
  palabras, natural para decirla en 6 o 7 segundos). En la escena 3 la persona dice el WhatsApp {whatsapp}.
  · "hablante": EN INGLÉS, quién habla (ej. "a friendly Peruvian real estate advisor in his 30s, white shirt").
  · "prompt_video": EN INGLÉS, la toma de 8 segundos para Veo, vertical 9:16, realista, con el hablante en cuadro
    hablando. Lugar: la ciudad de Huánuco, una casa alquilada, una oficina o un mirador con cerros verdes andinos.
    NO muestres casas nuevas, edificios, maquetas, planos ni un terreno concreto como si fuera el proyecto.
    Sin texto ni logos.
    NO escribas el diálogo aquí: lo agrego yo.
  · "idea": en español, una frase corta de lo que se verá.
- Escena 2: voz en off mientras se ven fotos reales del terreno, con las cajas de agua y desagüe de los lotes
  (máximo 24 palabras). No menciones ningún plano.
  Para la escena 2 deja "hablante", "prompt_video" e "idea" como "".
"""
CAMPOS_CAMPANA_CLIPS = '"narracion": "...", "texto": "...", "hablante": "...", "prompt_video": "...", "idea": "..."'
CAMPOS_CAMPANA = '"narracion": "...", "texto": "..."'


def _plantilla_campana(c):
    w = c["whatsapp"]
    return {
        "titulo": f"{c['nombre']} | Lotes desde S/ 55,656"[:70],
        "descripcion": f"{c['nombre']}: solo 12 lotes de 90 a 144 m². Terreno inscrito en SUNARP. "
                       f"Escríbenos al WhatsApp {w}.",
        "hashtags": [],
        "escenas": [
            {"narracion": "¿Sigues pagando alquiler? Es momento de tener tu propio terreno en Huánuco.",
             "texto": "¿Sigues pagando alquiler?"},
            {"narracion": "En La Joya, en Colpa Alta, son solo 12 lotes de 90 a 144 metros cuadrados, desde 55 mil 656 soles.",
             "texto": "Solo 12 lotes desde S/ 55,656"},
            {"narracion": f"Terreno inscrito en Registros Públicos. Escríbenos al WhatsApp {w} y separa tu lote.",
             "texto": f"WhatsApp {w}"},
        ],
    }


def escribir_guion_campana(negocio, c, historial, modo="normal"):
    """Guion del proyecto de la campaña. modo clips: escenas 1 y 3 con clip (persona hablando), 2 sobre fotos reales del terreno."""
    clave = os.environ.get("GEMINI_API_KEY")
    clips = modo == "clips"
    if not clave:
        print("Sin GEMINI_API_KEY: uso el guion de plantilla de la campaña.")
        guion = _plantilla_campana(c)
    else:
        prompt = PROMPT_CAMPANA.format(
            negocio=negocio["nombre"], proyecto=c["nombre"], angulo=angulo_campana(c, historial),
            datos="\n".join(f"- {d}" for d in c["datos"]),
            prohibido="\n".join(f"- {p}" for p in c["prohibido"]),
            duracion="25 a 30", n=3, palabras=24 if not clips else 16, whatsapp=c["whatsapp"],
            extra=EXTRA_CAMPANA_CLIPS.replace("{whatsapp}", c["whatsapp"]) if clips else "",
            campos=CAMPOS_CAMPANA_CLIPS if clips else CAMPOS_CAMPANA,
        )
        guion = _gemini(clave, prompt)
    guion["servicio"] = c["nombre"]
    guion["modo"] = modo
    guion["campana"] = True
    for i, e in enumerate(guion["escenas"]):
        e.setdefault("busqueda_imagen", "")
        if clips and i != 1 and e.get("prompt_video"):
            e["fondo"] = "clip"
            _con_dialogo(e)
        else:
            e["fondo"] = "real"
            for k in ("hablante", "prompt_video", "idea"):
                e.pop(k, None)
    tags = guion.get("hashtags", []) + c.get("hashtags", []) + negocio["hashtags_base"]
    guion["hashtags"] = list(dict.fromkeys(t if t.startswith("#") else "#" + t for t in tags))[:10]
    return guion


def angulo_campana(c, historial):
    hechos = sum(1 for h in historial if h.get("servicio") == c["nombre"])
    return c["angulos"][hechos % len(c["angulos"])]


def _gemini(clave, prompt):
    principal = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    # Gemini a veces responde 503 (saturado) o 429: reintento con espera y, al final, con un modelo más liviano
    intentos = [principal] * 4 + ["gemini-2.5-flash-lite"] * 2
    for n, modelo in enumerate(intentos, 1):
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
            headers={"x-goog-api-key": clave},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 1.0, "responseMimeType": "application/json"},
            },
            timeout=120,
        )
        if r.status_code in (429, 500, 502, 503, 504) and n < len(intentos):
            espera = min(15 * n, 60)
            print(f"   Gemini respondió {r.status_code} ({modelo}); reintento en {espera} s…")
            time.sleep(espera)
            continue
        r.raise_for_status()
        return _json_de_texto(r.json()["candidates"][0]["content"]["parts"][0]["text"])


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
        guion = _gemini(clave, prompt)
    guion["servicio"] = serv["servicio"]
    guion["modo"] = modo
    for e in guion["escenas"]:
        e.setdefault("busqueda_imagen", serv["busqueda_imagen"])
        if modo == "clips":
            _con_dialogo(e)
    tags = guion.get("hashtags", []) + negocio["hashtags_base"]
    guion["hashtags"] = list(dict.fromkeys(t if t.startswith("#") else "#" + t for t in tags))[:10]
    return guion
