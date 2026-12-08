"""Arma el video vertical 1080x1920 con Pillow + ffmpeg (sin marca de agua, gratis)."""
import os
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from medios import FFMPEG

W, H = 1080, 1920
FPS = 30
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUENTE_BOLD = os.path.join(RAIZ, "assets/fonts/Outfit-Bold.ttf")
FUENTE_REG = os.path.join(RAIZ, "assets/fonts/Outfit-Regular.ttf")
LOGO = os.path.join(RAIZ, "assets/logo-multiserv.png")


def _hex(c, a=255):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def fondo(foto, colores, indice, ruta):
    """Fondo de 2x tamaño (para el zoom suave). Foto recortada o degradado de marca."""
    bw, bh = W * 2, H * 2
    if foto:
        original = Image.open(foto).convert("RGB")
        escala = max(bw / original.width, bh / original.height)
        img = original.resize((int(original.width * escala) + 1, int(original.height * escala) + 1), Image.LANCZOS)
        x, y = (img.width - bw) // 2, (img.height - bh) // 2
        img = img.crop((x, y, x + bw, y + bh))
        # oscurecer para que el texto se lea
        capa = Image.new("RGB", (bw, bh), _hex(colores["azul_oscuro"])[:3])
        if original.width > original.height:
            # imagen horizontal (foto apaisada): se ve COMPLETA arriba, sobre un fondo desenfocado
            img = Image.blend(img.filter(ImageFilter.GaussianBlur(40)), capa, 0.75)
            ancho = int(bw * 0.90)
            frente = original.resize((ancho, int(original.height * ancho / original.width)), Image.LANCZOS)
            borde = 16
            marco = Image.new("RGB", (frente.width + 2 * borde, frente.height + 2 * borde), (255, 255, 255))
            marco.paste(frente, (borde, borde))
            img.paste(marco, ((bw - marco.width) // 2, int(bh * 0.40) - marco.height // 2))
        else:
            img = Image.blend(img, capa, 0.35)
    else:
        a, b = _hex(colores["azul_oscuro"]), _hex(colores["azul_medio"] if indice % 2 else colores["azul_claro"])
        img = Image.new("RGB", (bw, bh))
        d = ImageDraw.Draw(img)
        for yy in range(bh):
            t = yy / bh
            d.line([(0, yy), (bw, yy)], fill=tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3)))
        d = ImageDraw.Draw(img, "RGBA")
        for k in range(6):  # círculos decorativos
            r = 300 + k * 160
            cx, cy = (bw * (0.15 + 0.7 * ((k + indice) % 3) / 2), bh * (0.2 + 0.12 * k))
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 18), width=10)
    img.save(ruta, quality=92)
    return ruta


def _ajustar(texto, fuente_ruta, ancho_max, tam_max, tam_min=60, lineas_max=4):
    d = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for tam in range(tam_max, tam_min - 1, -4):
        f = ImageFont.truetype(fuente_ruta, tam)
        palabras, lineas, actual = [], [], ""
        for p in texto.split():  # no partir números como "945 780 475"
            if palabras and p.isdigit() and palabras[-1].replace(" ", "").isdigit():
                palabras[-1] += " " + p
            else:
                palabras.append(p)
        for p in palabras:
            prueba = (actual + " " + p).strip()
            if d.textlength(prueba, font=f) <= ancho_max:
                actual = prueba
            else:
                if actual:
                    lineas.append(actual)
                actual = p
        lineas.append(actual)
        if len(lineas) <= lineas_max and all(d.textlength(l, font=f) <= ancho_max for l in lineas):
            return f, lineas
    return f, lineas


def capa_texto(texto, negocio, indice, total, ruta, alto_texto=0.46, logo_extra=None, pie=None):
    """PNG transparente con logo, texto principal y franja de WhatsApp.

    alto_texto: posición vertical del bloque de texto (0.46 = centro; más abajo deja ver el clip de fondo).
    logo_extra: logo del proyecto (campaña), arriba a la derecha. pie: línea chica bajo el WhatsApp.
    """
    c = negocio["colores"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Encabezado: tarjeta blanca con logo + marca
    d.rounded_rectangle([40, 70, 640, 230], radius=36, fill=(255, 255, 255, 240))
    logo = Image.open(LOGO).convert("RGBA")
    logo.thumbnail((150, 120))
    img.alpha_composite(logo, (65, 150 - logo.height // 2))
    fb = ImageFont.truetype(FUENTE_BOLD, 68)
    x = 65 + logo.width + 20
    d.text((x, 100), "Multi", font=fb, fill=_hex(c["azul_oscuro"]))
    d.text((x + d.textlength("Multi", font=fb), 100), "Serv", font=fb, fill=_hex(c["verde"]))
    d.text((x + 2, 178), "SOLUCIONES GENERALES", font=ImageFont.truetype(FUENTE_REG, 26), fill=_hex(c["azul_medio"]))

    if logo_extra and os.path.exists(logo_extra):
        # logo del proyecto sobre una placa oscura, a la derecha del encabezado
        d.rounded_rectangle([660, 70, W - 40, 230], radius=36, fill=_hex(c["azul_oscuro"], 215))
        le = Image.open(logo_extra).convert("RGBA")
        le.thumbnail((W - 40 - 660 - 40, 120), Image.LANCZOS)
        img.alpha_composite(le, (660 + (W - 40 - 660 - le.width) // 2, 150 - le.height // 2))

    # Texto principal centrado, sobre bloque semitransparente
    f, lineas = _ajustar(texto.upper(), FUENTE_BOLD, W - 200, 120 if alto_texto < 0.6 else 96, lineas_max=3)
    alto_linea = int(f.size * 1.12)
    alto = alto_linea * len(lineas)
    y0 = int(H * alto_texto) - alto // 2
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([60, y0 - 60, W - 60, y0 + alto + 50], radius=40, fill=_hex(c["azul_oscuro"], 200))
    img.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(2)))
    d.rectangle([60, y0 - 60, 76, y0 + alto + 50], fill=_hex(c["naranja"]))
    for i, linea in enumerate(lineas):
        ancho = d.textlength(linea, font=f)
        color = _hex(c["dorado"]) if (indice == 0 and i == 0) else (255, 255, 255, 255)
        d.text(((W - ancho) / 2 + 8, y0 + i * alto_linea), linea, font=f, fill=color)

    # Pie: franja de WhatsApp
    fw = ImageFont.truetype(FUENTE_BOLD, 58)
    etiqueta = f"WhatsApp {negocio['whatsapp']}"
    ancho = d.textlength(etiqueta, font=fw)
    px = (W - ancho - 110) / 2
    d.rounded_rectangle([px, 1610, px + ancho + 110, 1730], radius=60, fill=_hex(c["verde"]))
    d.ellipse([px + 25, 1640, px + 85, 1700], outline=(255, 255, 255, 255), width=7)
    d.text((px + 95, 1632), etiqueta, font=fw, fill=(255, 255, 255, 255))
    if pie:
        fp = ImageFont.truetype(FUENTE_REG, 32)
        ancho = d.textlength(pie, font=fp)
        d.rounded_rectangle([(W - ancho) / 2 - 22, 1744, (W + ancho) / 2 + 22, 1790], radius=22,
                            fill=(0, 0, 0, 110))
        d.text(((W - ancho) / 2, 1748), pie, font=fp, fill=(255, 255, 255, 235))

    # Barra de progreso de escenas
    seg = (W - 160) / total
    for k in range(total):
        col = _hex(c["naranja"]) if k <= indice else (255, 255, 255, 90)
        d.rounded_rectangle([80 + k * seg + 6, 1800, 80 + (k + 1) * seg - 6, 1812], radius=6, fill=col)
    img.save(ruta)
    return ruta


def clip_escena_video(video_ruta, capa_ruta, audio_ruta, seg, colores, ruta):
    """Escena con un clip (Veo/Gemini) de fondo: recorta a 9:16, oscurece un poco y pone la capa.

    audio_ruta=None -> usa la voz del propio clip (el personaje habla) y la escena dura lo que dura el clip.
    Con audio_ruta -> quita el audio del clip y usa la narración automática.
    """
    from medios import duracion, fin_de_voz
    dur = max(duracion(video_ruta), 0.5)
    azul = colores["azul_oscuro"].lstrip("#")
    if audio_ruta is None:
        fin = fin_de_voz(video_ruta)
        if fin and fin + 0.6 < dur:
            dur = fin + 0.6  # corto el silencio del final (la persona ya terminó de hablar)
        seg = dur
        filtro = (
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"fps={FPS},drawbox=x=0:y=0:w=iw:h=ih:color=0x{azul}@0.20:t=fill[bg];"
            f"[bg][1:v]overlay=0:0,format=yuv420p[v];"
            f"[0:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100,apad=whole_dur={seg:.3f}[a]"
        )
        subprocess.run(
            [FFMPEG, "-y", "-loglevel", "error", "-i", video_ruta,
             "-loop", "1", "-framerate", str(FPS), "-t", f"{seg:.3f}", "-i", capa_ruta,
             "-filter_complex", filtro, "-map", "[v]", "-map", "[a]",
             "-t", f"{seg:.3f}", "-r", str(FPS),
             "-c:v", "libx264", "-preset", "medium", "-crf", "20",
             "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", ruta],
            check=True,
        )
        return ruta
    # Si la voz dura más que el clip, primero lo ralentizo un poco (hasta 1.3x) y luego repito.
    lento = min(max(seg / dur, 1.0), 1.3)
    filtro = (
        f"[0:v]setpts={lento:.3f}*PTS,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"fps={FPS},drawbox=x=0:y=0:w=iw:h=ih:color=0x{azul}@0.30:t=fill[bg];"
        f"[bg][1:v]overlay=0:0,format=yuv420p[v];"
        f"[2:a]apad=whole_dur={seg:.3f}[a]"
    )
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error",
         "-stream_loop", "-1", "-i", video_ruta,
         "-loop", "1", "-framerate", str(FPS), "-t", f"{seg:.3f}", "-i", capa_ruta,
         "-i", audio_ruta,
         "-filter_complex", filtro, "-map", "[v]", "-map", "[a]",
         "-t", f"{seg:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", ruta],
        check=True,
    )
    return ruta


def clip_escena(fondo_ruta, capa_ruta, audio_ruta, seg, indice, ruta):
    frames = int(seg * FPS) + 1
    if indice % 2 == 0:
        z = f"1+0.10*on/{frames}"  # acercar
    else:
        z = f"1.10-0.10*on/{frames}"  # alejar
    filtro = (
        f"[0:v]zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}[bg];"
        f"[bg][1:v]overlay=0:0,format=yuv420p[v];"
        f"[2:a]apad=whole_dur={seg:.3f}[a]"
    )
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error",
         "-loop", "1", "-framerate", str(FPS), "-t", f"{seg:.3f}", "-i", fondo_ruta,
         "-loop", "1", "-framerate", str(FPS), "-t", f"{seg:.3f}", "-i", capa_ruta,
         "-i", audio_ruta,
         "-filter_complex", filtro, "-map", "[v]", "-map", "[a]",
         "-t", f"{seg:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", ruta],
        check=True,
    )
    return ruta


def clip_escena_fotos(fondos, capa_ruta, audio_ruta, seg, indice, ruta, fundido=0.5):
    """Como clip_escena, pero pasando varias fotos seguidas (cada una con zoom suave y un fundido corto)."""
    if len(fondos) == 1:
        return clip_escena(fondos[0], capa_ruta, audio_ruta, seg, indice, ruta)
    n = len(fondos)
    largo = (seg + (n - 1) * fundido) / n  # cada foto dura esto; se solapan `fundido` segundos
    frames = int(largo * FPS) + 1
    entradas, partes = [], []
    for k, f in enumerate(fondos):
        entradas += ["-i", f]  # una sola imagen: zoompan genera los `frames` cuadros
        z = f"1+0.10*on/{frames}" if (indice + k) % 2 == 0 else f"1.10-0.10*on/{frames}"
        partes.append(f"[{k}:v]zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},"
                      f"trim=duration={largo:.3f},setpts=PTS-STARTPTS,fps={FPS},setsar=1,format=yuv420p[f{k}]")
    previo = "f0"
    for k in range(1, n):
        partes.append(f"[{previo}][f{k}]xfade=transition=fade:duration={fundido}:offset={k * (largo - fundido):.3f}[x{k}]")
        previo = f"x{k}"
    partes.append(f"[{previo}][{n}:v]overlay=0:0,format=yuv420p[v]")
    partes.append(f"[{n + 1}:a]apad=whole_dur={seg:.3f}[a]")
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", *entradas,
         "-loop", "1", "-framerate", str(FPS), "-t", f"{seg:.3f}", "-i", capa_ruta,
         "-i", audio_ruta,
         "-filter_complex", ";".join(partes), "-map", "[v]", "-map", "[a]",
         "-t", f"{seg:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", ruta],
        check=True,
    )
    return ruta


def unir(clips, musica, salida, carpeta):
    lista = os.path.join(carpeta, "lista.txt")
    with open(lista, "w") as f:
        for c in clips:
            f.write(f"file '{os.path.abspath(c)}'\n")
    sin_musica = os.path.join(carpeta, "unido.mp4")
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lista,
                    "-c", "copy", sin_musica], check=True)
    if musica and os.path.exists(musica):
        subprocess.run(
            [FFMPEG, "-y", "-loglevel", "error", "-i", sin_musica, "-stream_loop", "-1", "-i", musica,
             "-filter_complex", "[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
             "-movflags", "+faststart", salida], check=True)
    else:
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", sin_musica, "-c", "copy",
                        "-movflags", "+faststart", salida], check=True)
    return salida
