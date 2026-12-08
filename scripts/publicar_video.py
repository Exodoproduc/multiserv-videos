"""Publica un video YA ARMADO (de un run anterior o de un release) en las redes de REDES, sin volver a armarlo.

Sirve para reintentar una red que falló (solo Instagram, por ejemplo) o para publicar a una hora fija
un video armado en la compu. Con REGISTRAR=si además lo anota en el historial, marca el plan del día como
usado (así el bot de las 12:03 no publica otro) y avisa por Telegram con el video para TikTok.

Uso (en GitHub Actions): REDES=instagram python scripts/publicar_video.py carpeta_con_el_video
"""
import datetime as dt
import glob
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import subir  # noqa: E402
import telegram  # noqa: E402

PERU = dt.timezone(dt.timedelta(hours=-5))


def leer(ruta, defecto):
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    return defecto


def escribir(ruta, datos):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


videos = sorted(glob.glob(os.path.join(sys.argv[1], "**", "video.mp4"), recursive=True))
if len(videos) != 1:
    sys.exit(f"Esperaba un solo video.mp4 y encontré {len(videos)}.")
video = videos[0]
g = leer(os.path.join(os.path.dirname(video), "guion.json"), None)
if not g:
    sys.exit("Falta guion.json junto al video.")
print(f"Publico {video} ({g.get('titulo')}) en: {os.environ.get('REDES')}")
resultados = subir.publicar_todo(video, g)
salio = [r for r, v in resultados.items() if not str(v).startswith(("ERROR", "omitido"))]

if os.environ.get("REGISTRAR") == "si" and salio:
    ahora = dt.datetime.now(PERU)
    historial = leer(os.path.join(RAIZ, "data/historial.json"), [])
    historial.append({"fecha": ahora.strftime("%Y-%m-%d_%H%M"), "servicio": g.get("servicio"),
                      "titulo": g.get("titulo"), "clips": sum(1 for e in g.get("escenas", []) if e.get("prompt_video")),
                      "publicado": resultados})
    escribir(os.path.join(RAIZ, "data/historial.json"), historial[-100:])
    plan = leer(os.path.join(RAIZ, "data/plan.json"), None)
    if plan and plan.get("fecha") == ahora.strftime("%Y-%m-%d"):
        plan["usado"] = True
        escribir(os.path.join(RAIZ, "data/plan.json"), plan)
    lineas = ["✅ <b>Video del día publicado</b>", f"<i>{telegram.esc(g['titulo'])}</i>", ""]
    lineas += [f"• {red}: {telegram.esc(r)}" for red, r in resultados.items()]
    telegram.enviar("\n".join(lineas))
    telegram.enviar_video(video, "📲 <b>Para TikTok / WhatsApp</b>: guarda este video y súbelo desde la app.\n"
                                 f"Texto para copiar:\n<code>{telegram.esc(subir._texto_post(g, 800))}</code>")

sys.exit(1 if not resultados or len(salio) < len(resultados) else 0)
