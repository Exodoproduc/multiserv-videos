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

import campana  # noqa: E402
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


def nuevo_guion(negocio, historial, camp, modo, formato=None):
    if camp:
        return mod_guion.escribir_guion_campana(negocio, camp, historial, modo=modo, formato=formato)
    return mod_guion.escribir_guion(negocio, historial, modo=modo)


def hacer_plan(negocio, historial, camp, fecha):
    """Mañana: guion de 3 escenas + prompts para Veo, enviados por Telegram.

    fecha: día del plan (por defecto hoy; de noche se puede preparar el de mañana).
    """
    previo = cargar_json(PLAN, None)
    if previo and previo.get("fecha", "") > fecha:
        print(f"Ya está preparado el plan del {previo['fecha']}; no lo piso con uno del {fecha}.")
        return
    if previo and previo.get("fecha") == fecha:
        print(f"Ya hay plan para el {fecha} ({previo['guion']['servicio']}); no lo reemplazo.")
        return
    if previo and previo.get("fecha") == hoy() and not previo.get("usado"):
        print(f"El plan de hoy ({hoy()}) aún no se publicó; no lo piso con el del {fecha}.")
        return
    # cada día de la semana tiene su formato (config/campana.json "formatos"); la semana siguiente se repite
    formato = campana.formato_del_dia(camp, fecha) if camp else None
    g = nuevo_guion(negocio, historial, camp, "clips", formato)
    plan = {"fecha": fecha, "enviado_en": int(time.time()), "usado": False, "guion": g}
    guardar_json(PLAN, plan)
    print(f"Plan del {plan['fecha']}: {g['servicio']}" + (f" · formato «{g['formato']}»" if g.get("formato") else ""))
    for i, e in enumerate([e for e in g["escenas"] if e.get("prompt_video")], 1):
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
    ap.add_argument("--fecha", default=None, type=lambda v: dt.date.fromisoformat(v).isoformat(),
                    help="plan: día del plan (AAAA-MM-DD); por defecto hoy")
    args = ap.parse_args()
    if args.fecha and args.accion != "plan":
        ap.error("--fecha solo sirve con 'plan'")
    dia = args.fecha or hoy()

    negocio = cargar_json(os.path.join(RAIZ, "config/negocio.json"), None)
    historial = cargar_json(HISTORIAL, [])
    camp = campana.activa(dia)
    if camp:
        print(f"Campaña activa: {camp['nombre']} (hasta {camp['hasta']})")
        negocio = {**negocio, "whatsapp": camp.get("whatsapp", negocio["whatsapp"])}

    if args.accion == "plan":
        hacer_plan(negocio, historial, camp, dia)
        return

    sello = dt.datetime.now(PERU).strftime("%Y-%m-%d_%H%M")
    carpeta = os.path.join(RAIZ, "salida", sello)
    os.makedirs(carpeta, exist_ok=True)

    plan = cargar_json(PLAN, None)
    ahora = dt.datetime.now(PERU)
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and not args.no_subir and ahora.hour < 11:
        # el cron de las 12:03 nunca corre antes de mediodía: si son las 0–10 h, es el de AYER que GitHub retrasó
        print(f"GitHub retrasó el video de ayer hasta las {ahora:%H:%M}. No publico de madrugada.")
        telegram.enviar(f"⏰ GitHub retrasó la publicación de ayer hasta las {ahora:%H:%M}; no publiqué nada de madrugada.")
        return
    # ¿ya salió hoy un video? (por el plan, o por el historial si de noche ya se preparó el plan de mañana)
    salio_hoy = any(h.get("fecha", "").startswith(hoy())
                    and any(not str(r).startswith(("ERROR", "omitido")) for r in (h.get("publicado") or {}).values())
                    for h in historial)
    if (os.environ.get("GITHUB_EVENT_NAME") == "schedule" and not args.no_subir
            and (salio_hoy or (plan and plan.get("fecha") == hoy() and plan.get("usado")))):
        print("Hoy ya se publicó el video del día (a mano). No publico otro.")
        return

    print("1) Guion y clips…")
    clips, ultimo_update = [], None
    if plan and plan.get("fecha") == hoy() and not plan.get("usado"):
        g = plan["guion"]
        print("   Uso el plan de la mañana.")
        n_clips = sum(1 for e in g["escenas"] if e.get("prompt_video"))
        if args.clips is not None:
            clips = args.clips
        elif n_clips:  # el formato "solo fotos" no lleva clips: no busco videos en Telegram
            try:
                clips, ultimo_update = telegram.descargar_clips(plan["enviado_en"], carpeta, maximo=n_clips,
                                                                seleccion=plan.get("seleccion"))
            except Exception as e:  # noqa: BLE001
                print(f"   No pude leer Telegram: {e}")
    else:
        g = nuevo_guion(negocio, historial, camp, "clips" if args.clips else "normal")
        clips = args.clips or []
    print(f"   Servicio: {g['servicio']}\n   Título: {g['titulo']}\n   Clips recibidos: {len(clips)}")
    guardar_json(os.path.join(carpeta, "guion.json"), g)

    print("2) Voz y escenas…")
    escenas, fotos_usadas = [], set()
    total = len(g["escenas"])
    # Campaña: imágenes reales del proyecto (nunca planos) + logo del proyecto y pie con la inmobiliaria
    reales = campana.imagenes(camp) if (camp and g.get("campana")) else []
    tarjeta = campana.tarjeta(camp) if reales else None
    marca = dict(logo_extra=campana.ruta(camp.get("logo")), pie=camp.get("pie")) if reales else {}
    # cada video empieza por otra foto del terreno, para que no salgan siempre en el mismo orden
    k_foto = sum(1 for h in historial if h.get("servicio") == g["servicio"]) % len(reales) if reales else 0
    k_clip = 0
    for i, e in enumerate(g["escenas"]):
        salida = os.path.join(carpeta, f"escena_{i}.mp4")
        clip, clip_propio = None, False
        if clips and e.get("fondo") != "real":
            if k_clip < len(clips):
                clip, clip_propio = clips[k_clip], True
            elif not any(medios.tiene_audio(c) for c in clips):
                clip = clips[k_clip % len(clips)]  # tomas de apoyo sin voz: se pueden repetir
            # si faltan clips con persona hablando, no repito (se verían los labios desfasados): va imagen
            k_clip += 1
        # Si el clip de esta escena trae voz propia (el personaje habla), uso ese audio y no la voz automática.
        # plan["voz_clip"] permite forzarlo por escena: "si" (voz del clip), "no" (voz automática) o "auto".
        forzar = ((plan or {}).get("voz_clip") or [])
        modo_voz = forzar[i] if i < len(forzar) and g is (plan or {}).get("guion") else "auto"
        voz_del_clip = clip_propio and modo_voz != "no" and medios.tiene_audio(clip)
        audio, seg = None, 0.0
        if not voz_del_clip:
            audio = os.path.join(carpeta, f"voz_{i}.mp3")
            seg = medios.generar_voz(e["narracion"], negocio["voz"], negocio["velocidad_voz"], audio) + 0.35
        capa_ruta = os.path.join(carpeta, f"capa_{i}.png")
        if clip:
            capa = render.capa_texto(e["texto"], negocio, i, total, capa_ruta, alto_texto=0.70, **marca)
            escenas.append(render.clip_escena_video(clip, capa, audio, seg, negocio["colores"], salida))
            if voz_del_clip:
                seg = medios.duracion(salida)
        else:
            if reales and i == total - 1 and tarjeta:
                fotos = [tarjeta]  # cierre con WhatsApp sin clip: tarjeta del proyecto
            elif reales:
                # fotos del terreno seguidas: ~1 cada 4.5 s (máx. 3), sin repetir dentro del video si alcanzan
                n_fotos = max(1, min(3, int(seg // 4.5), len(reales)))
                fotos = [reales[(k_foto + j) % len(reales)] for j in range(n_fotos)]
                k_foto += n_fotos
            else:
                fotos = [medios.buscar_foto(e["busqueda_imagen"], os.path.join(carpeta, f"foto_{i}.jpg"), fotos_usadas)]
            fondos = [render.fondo(f, negocio["colores"], i + j, os.path.join(carpeta, f"fondo_{i}_{j}.jpg"))
                      for j, f in enumerate(fotos)]
            capa = render.capa_texto(e["texto"], negocio, i, total, capa_ruta,
                                     alto_texto=0.72 if reales else 0.46, **marca)
            escenas.append(render.clip_escena_fotos(fondos, capa, audio, seg, i, salida))
        origen = " · clip con su voz" if voz_del_clip else (" · clip + voz automática" if clip else (
            (" · tarjeta" if fotos == [tarjeta] else f" · {len(fotos)} foto(s) del terreno") if reales else ""))
        print(f"   escena {i + 1}/{total} ({seg:.1f}s){origen}")

    print("3) Uniendo video…")
    musica = os.path.join(RAIZ, "assets/musica.mp3")
    video = render.unir(escenas, musica, os.path.join(carpeta, "video.mp4"), carpeta)
    print(f"   Listo: {video} ({medios.duracion(video):.1f}s)")

    resultados = {}
    if not args.no_subir:
        print("4) Publicando…")
        resultados = subir.publicar_todo(video, g)
        # solo si salió en alguna red: si todo falló, el plan y los clips quedan para reintentar
        if any(not str(r).startswith(("ERROR", "omitido")) for r in resultados.values()):
            telegram.confirmar(ultimo_update)
            if plan and plan.get("fecha") == hoy():
                plan["usado"] = True
                guardar_json(PLAN, plan)
        lineas = [f"✅ <b>Video del día publicado</b> ({len(clips)} clip(s) tuyos)",
                  f"<i>{telegram.esc(g['titulo'])}</i>", ""]
        lineas += [f"• {red}: {telegram.esc(r)}" for red, r in resultados.items() if not str(r).startswith("omitido")]
        telegram.enviar("\n".join(lineas))
        # El video final, listo para subirlo a mano a TikTok (o WhatsApp) con el texto para copiar
        texto_post = subir._texto_post(g, 800)
        telegram.enviar_video(video, "📲 <b>Para TikTok / WhatsApp</b>: guarda este video y súbelo desde la app.\n"
                                     f"Texto para copiar:\n<code>{telegram.esc(texto_post)}</code>")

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
