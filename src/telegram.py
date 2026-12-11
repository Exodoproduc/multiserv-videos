"""Bot de Telegram: manda los prompts del día y recibe los clips que generas en Gemini/Flow.

Secretos: TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID (solo se aceptan clips de ese chat).
"""
import html
import os

import requests


def _cred():
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    return (token, chat) if token and chat else (None, None)


def activo():
    return _cred()[0] is not None


def _api(metodo, timeout=60, **kw):
    token, _ = _cred()
    r = requests.post(f"https://api.telegram.org/bot{token}/{metodo}", timeout=timeout, **kw)
    datos = r.json()
    if not datos.get("ok"):
        raise RuntimeError(f"Telegram {metodo}: {datos.get('description')}")
    return datos["result"]


def enviar(texto):
    """Manda un mensaje (HTML) a tu chat. No rompe nada si falla."""
    if not activo():
        return None
    try:
        return _api("sendMessage", json={"chat_id": _cred()[1], "text": texto[:4000], "parse_mode": "HTML",
                                         "disable_web_page_preview": True})
    except Exception as e:  # noqa: BLE001
        print(f"Aviso: no pude enviar a Telegram: {e}")
        return None


def enviar_video(ruta, texto):
    """Manda el video final a tu chat (para subirlo a mano a TikTok, WhatsApp, etc.). No rompe nada si falla."""
    if not activo():
        return None
    if os.path.getsize(ruta) > 49 * 1024 * 1024:
        return enviar("⚠️ El video pesa más de 50 MB y Telegram no me deja mandarlo. Descárgalo de GitHub Actions.")
    try:
        with open(ruta, "rb") as f:
            return _api("sendVideo", timeout=300,
                        data={"chat_id": _cred()[1], "caption": texto[:1024], "parse_mode": "HTML",
                              "supports_streaming": "true", "width": "1080", "height": "1920"},
                        files={"video": ("multiserv.mp4", f, "video/mp4")})
    except Exception as e:  # noqa: BLE001
        print(f"Aviso: no pude enviar el video a Telegram: {e}")
        return None


def esc(t):
    return html.escape(str(t))


def mensaje_prompts(plan):
    g = plan["guion"]
    con_clip = [e for e in g["escenas"] if e.get("prompt_video")]
    n = len(con_clip)
    orden = ", ".join(str(k) for k in range(1, n + 1))
    cabecera = [f"🎬 <b>Clips de hoy – {esc(plan['fecha'])}</b>",
                f"{'Proyecto' if g.get('campana') else 'Servicio'}: <b>{esc(g['servicio'])}</b>"]
    if g.get("formato"):
        cabecera.append(f"Formato del día: <b>{esc(g['formato'])}</b>")
    if not n:
        return "\n".join(cabecera + ["", "Hoy el video va solo con fotos reales del terreno: "
                                         "no tienes que generar nada en Veo."])
    partes = cabecera + ["",
              "1. Copia cada prompt (tócalo para copiar).",
              "2. Genera el video en Gemini o Flow, en <b>vertical 9:16</b> si te deja elegir.",
              f"3. Mándame aquí los {n} videos <b>en orden</b> ({orden}) antes de las 12:00.",
              f"Uso los <b>últimos {n}</b> que mandes. Si te equivocas, escribe /borrar y vuelve a mandarlos.", ""]
    if g.get("campana"):
        partes += ["(Las escenas del medio las armo yo con fotos reales del terreno.)", ""]
    for i, e in enumerate(con_clip, 1):
        partes += [f"<b>Clip {i}</b> – {esc(e.get('idea', ''))}", f"<code>{esc(e['prompt_video'])}</code>", ""]
    partes.append("Si hoy no mandas clips, a las 12:00 sale el video simple con fondo de marca.")
    return "\n".join(partes)


def descargar_clips(desde_ts, carpeta, maximo=3, seleccion=None):
    """Descarga los videos que mandaste al bot después de `desde_ts` (epoch). Devuelve (rutas, ultimo_update_id).

    seleccion: lista de números (1 = primer video recibido) para elegir clips y su orden a mano, ej. [1, 4, 3].
    Sin selección se usan los últimos `maximo`.
    """
    if not activo():
        return [], None
    _, chat = _cred()
    updates = _api("getUpdates", json={"timeout": 0, "allowed_updates": ["message"]})
    videos, ultimo = [], None
    for u in sorted(updates, key=lambda x: x["update_id"]):
        ultimo = u["update_id"]
        m = u.get("message") or {}
        if str(m.get("chat", {}).get("id")) != str(chat) or m.get("date", 0) < desde_ts:
            continue
        if (m.get("text") or "").strip().lower().lstrip("/") in ("borrar", "reiniciar", "reset"):
            videos = []  # olvida los clips mandados antes de /borrar
            continue
        archivo = m.get("video") or m.get("animation")
        doc = m.get("document")
        if not archivo and doc and str(doc.get("mime_type", "")).startswith("video/"):
            archivo = doc
        if archivo:
            videos.append((m["date"], m["message_id"], archivo))
    videos.sort(key=lambda v: (v[0], v[1]))
    if seleccion:
        elegidos = [videos[k - 1] for k in seleccion if 1 <= k <= len(videos)]
        print(f"   Telegram: {len(videos)} video(s) desde los prompts; uso los elegidos {seleccion}.")
    else:
        elegidos = videos[-maximo:]
        print(f"   Telegram: {len(videos)} video(s) desde los prompts; uso los últimos {len(elegidos)}.")
    rutas = []
    for i, (_, _, a) in enumerate(elegidos):
        if a.get("file_size", 0) > 20 * 1024 * 1024:
            enviar(f"⚠️ El clip {i + 1} pesa más de 20 MB y Telegram no me deja bajarlo. Mándalo como video (no como archivo).")
            continue
        info = _api("getFile", json={"file_id": a["file_id"]})
        token, _ = _cred()
        r = requests.get(f"https://api.telegram.org/file/bot{token}/{info['file_path']}", timeout=120)
        r.raise_for_status()
        ruta = os.path.join(carpeta, f"clip_{i}.mp4")
        with open(ruta, "wb") as f:
            f.write(r.content)
        rutas.append(ruta)
    return rutas, ultimo


def confirmar(ultimo_update_id):
    """Marca los mensajes como leídos para no volver a procesarlos."""
    if activo() and ultimo_update_id is not None:
        _api("getUpdates", json={"offset": ultimo_update_id + 1, "timeout": 0})
