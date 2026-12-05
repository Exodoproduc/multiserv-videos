"""Crea un video de MultiServ y lo publica en las redes configuradas.

Uso:
  python src/main.py plan             # 7:00 – escribe el guion del día y te manda los 3 prompts por Telegram
  python src/main.py                  # 12:00 – arma el video (con tus clips si llegaron) y lo publica
  python src/main.py --no-subir       # solo crea el video (para probar)
  python src/main.py --clips a.mp4 b.mp4 c.mp4 --no-subir   # probar con clips locales
"""
import argparse
import datetime as dt
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import guion as mod_guion  # noqa: E402
import medios  # noqa: E402
import render  # noqa: E402
import subir  # noqa: E402
import telegram  # noqa: E402

RAIZ = render.RAIZ
HISTORIAL = os.path.join(RAIZ, "data/historial.json")
PLAN = os.path.join(RAIZ, "data/plan.json")
PERU = dt.timezone(dt.timedelta(hours=-5))


def cargar_json(ruta, defecto):
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    return defecto


def guardar_json(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


def hoy():
    return dt.datetime.now(PERU).strftime("%Y-%m-%d")


def hacer_plan(negocio, historial):
    """Mañana: guion de 3 escenas + prompts para Veo, enviados por Telegram."""
    previo = cargar_json(PLAN, None)
    if previo and previo.get("fecha") == hoy():
        print(f"Ya hay plan para hoy ({previo['guion']['servicio']}); no lo reemplazo.")
        return
    g = mod_guion.escribir_guion(negocio, historial, modo="clips")
    plan = {"fecha": hoy(), "enviado_en": int(time.time()), "usado": False, "guion": g}
    guardar_json(PLAN, plan)
    print(f"Plan del {plan['fecha']}: {g['servicio']}")
    for i, e in enumerate(g["escenas"], 1):
        print(f"  Clip {i}: {e['prompt_video']}")
    if telegram.enviar(telegram.mensaje_prompts(plan)):
        print("Prompts enviados por Telegram.")
    else:
        print("Telegram no configurado: los prompts quedan en data/plan.json.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", nargs="?", default="video", choices=["video", "plan"])
    ap.add_argument("--no-subir", action="store_true", help="solo crear el video")
    ap.add_argument("--clips", nargs="*", default=None, help="usar estos clips locales de fondo")
    args = ap.parse_args()

    negocio = cargar_json(os.path.join(RAIZ, "config/negocio.json"), None)
    historial = cargar_json(HISTORIAL, [])

    if args.accion == "plan":
        hacer_plan(negocio, historial)
        return

    sello = dt.datetime.now(PERU).strftime("%Y-%m-%d_%H%M")
    carpeta = os.path.join(RAIZ, "salida", sello)
    os.makedirs(carpeta, exist_ok=True)

    plan = cargar_json(PLAN, None)
    if (os.environ.get("GITHUB_EVENT_NAME") == "schedule" and not args.no_subir
            and plan and plan.get("fecha") == hoy() and plan.get("usado")):
        print("Hoy ya se publicó el video del día (a mano). No publico otro.")
        return

    print("1) Guion y clips…")
    clips, ultimo_update = [], None
    if plan and plan.get("fecha") == hoy() and not plan.get("usado"):
        g = plan["guion"]
        print("   Uso el plan de la mañana.")
        if args.clips is not None:
            clips = args.clips
        else:
            try:
                clips, ultimo_update = telegram.descargar_clips(plan["enviado_en"], carpeta,
                                                                seleccion=plan.get("seleccion"))
            except Exception as e:  # noqa: BLE001
                print(f"   No pude leer Telegram: {e}")
    else:
        g = mod_guion.escribir_guion(negocio, historial, modo="clips" if args.clips else "normal")
        clips = args.clips or []
    print(f"   Servicio: {g['servicio']}\n   Título: {g['titulo']}\n   Clips recibidos: {len(clips)}")
    guardar_json(os.path.join(carpeta, "guion.json"), g)

    print("2) Voz y escenas…")
    escenas, fotos_usadas = [], set()
    total = len(g["escenas"])
    for i, e in enumerate(g["escenas"]):
        salida = os.path.join(carpeta, f"escena_{i}.mp4")
        # Si el clip de esta escena trae voz propia (el personaje habla), uso ese audio y no la voz automática.
        # plan["voz_clip"] permite forzarlo por escena: "si" (voz del clip), "no" (voz automática) o "auto".
        forzar = ((plan or {}).get("voz_clip") or [])
        modo_voz = forzar[i] if i < len(forzar) and g is (plan or {}).get("guion") else "auto"
        voz_del_clip = bool(clips) and i < len(clips) and modo_voz != "no" and medios.tiene_audio(clips[i])
        audio, seg = None, 0.0
        if not voz_del_clip:
            audio = os.path.join(carpeta, f"voz_{i}.mp3")
            seg = medios.generar_voz(e["narracion"], negocio["voz"], negocio["velocidad_voz"], audio) + 0.35
        if clips:
            capa = render.capa_texto(e["texto"], negocio, i, total, os.path.join(carpeta, f"capa_{i}.png"), alto_texto=0.70)
            escenas.append(render.clip_escena_video(clips[i % len(clips)], capa, audio, seg, negocio["colores"], salida))
            if voz_del_clip:
                seg = medios.duracion(salida)
        else:
            foto = medios.buscar_foto(e["busqueda_imagen"], os.path.join(carpeta, f"foto_{i}.jpg"), fotos_usadas)
            bg = render.fondo(foto, negocio["colores"], i, os.path.join(carpeta, f"fondo_{i}.jpg"))
            capa = render.capa_texto(e["texto"], negocio, i, total, os.path.join(carpeta, f"capa_{i}.png"))
            escenas.append(render.clip_escena(bg, capa, audio, seg, i, salida))
        origen = " · clip con su voz" if voz_del_clip else (" · clip + voz automática" if clips else "")
        print(f"   escena {i + 1}/{total} ({seg:.1f}s){origen}")

    print("3) Uniendo video…")
    musica = os.path.join(RAIZ, "assets/musica.mp3")
    video = render.unir(escenas, musica, os.path.join(carpeta, "video.mp4"), carpeta)
    print(f"   Listo: {video} ({medios.duracion(video):.1f}s)")

    resultados = {}
    if not args.no_subir:
        print("4) Publicando…")
        resultados = subir.publicar_todo(video, g)
        telegram.confirmar(ultimo_update)
        if plan and plan.get("fecha") == hoy():
            plan["usado"] = True
            guardar_json(PLAN, plan)
        lineas = [f"✅ <b>Video del día publicado</b> ({len(clips)} clip(s) tuyos)",
                  f"<i>{telegram.esc(g['titulo'])}</i>", ""]
        lineas += [f"• {red}: {telegram.esc(r)}" for red, r in resultados.items() if not str(r).startswith("omitido")]
        telegram.enviar("\n".join(lineas))

    historial.append({"fecha": sello, "servicio": g["servicio"], "titulo": g["titulo"],
                      "clips": len(clips), "publicado": resultados})
    guardar_json(HISTORIAL, historial[-100:])

    errores = [r for r, v in resultados.items() if str(v).startswith("ERROR")]
    if errores:
        telegram.enviar(f"⚠️ Falló la publicación en: {', '.join(errores)}. Revisa GitHub Actions.")
        print(f"Fallaron: {', '.join(errores)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
