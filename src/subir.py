"""Subida a YouTube, TikTok, Facebook e Instagram.

Cada red se activa sola si están sus claves (variables de entorno / GitHub Secrets).
Si falta alguna clave, esa red se omite sin romper el resto.
"""
import os
import time
import traceback

import requests

import secreto

GRAPH = os.environ.get("META_GRAPH_VERSION", "v24.0")


def _env(*nombres):
    valores = [os.environ.get(n) for n in nombres]
    return valores if all(valores) else None


def _texto_post(g, limite=2200):
    return (f"{g['descripcion']}\n\n{' '.join(g['hashtags'])}")[:limite]


# ---------------- YouTube ----------------
def youtube(video, g):
    cred = _env("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")
    if not cred:
        return "omitido (faltan claves)"
    cid, secreto, refresh = cred
    tok = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": cid, "client_secret": secreto, "refresh_token": refresh, "grant_type": "refresh_token",
    }, timeout=30)
    tok.raise_for_status()
    acceso = tok.json()["access_token"]
    meta = {
        "snippet": {
            "title": g["titulo"].replace("<", "").replace(">", "")[:90] + " #Shorts",
            "description": _texto_post(g, 4900),
            "tags": [h.lstrip("#") for h in g["hashtags"]],
            "categoryId": "22",
            "defaultLanguage": "es",
        },
        "status": {
            "privacyStatus": os.environ.get("YT_PRIVACY", "public"),
            "selfDeclaredMadeForKids": False,
        },
    }
    tam = os.path.getsize(video)
    ini = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {acceso}", "X-Upload-Content-Type": "video/mp4",
                 "X-Upload-Content-Length": str(tam)},
        json=meta, timeout=60)
    ini.raise_for_status()
    with open(video, "rb") as f:
        r = requests.put(ini.headers["Location"], data=f,
                         headers={"Authorization": f"Bearer {acceso}", "Content-Type": "video/mp4"}, timeout=600)
    r.raise_for_status()
    datos = r.json()
    return f"https://youtube.com/shorts/{datos['id']} ({datos['status']['privacyStatus']})"


# ---------------- TikTok ----------------
TIKTOK_API = "https://open.tiktokapis.com/v2"
MB = 1024 * 1024


def _tiktok_acceso():
    """Renueva el acceso. TikTok cambia el refresh token en cada uso: guardo el nuevo cifrado al instante."""
    cred = _env("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_CLAVE")
    if not cred:
        return None
    ck, cs, clave = cred
    refresh = secreto.leer("tiktok_token", clave)
    if not refresh:
        return None
    d = requests.post(f"{TIKTOK_API}/oauth/token/", data={
        "client_key": ck, "client_secret": cs, "grant_type": "refresh_token", "refresh_token": refresh,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30).json()
    if "access_token" not in d:
        raise RuntimeError(f"TikTok no renovó el acceso ({d.get('error')}: {d.get('error_description')}). "
                           "Vuelve a conectarlo con: python scripts/obtener_tokens.py tiktok --ventanas")
    if d.get("refresh_token"):
        secreto.guardar("tiktok_token", d["refresh_token"], clave)
    return d["access_token"]


def _trozos(tam):
    """TikTok pide trozos de 5 a 64 MB; un archivo de hasta 64 MB va en un solo trozo."""
    if tam <= 64 * MB:
        return tam, 1
    return 10 * MB, tam // (10 * MB)


def tiktok(video, g):
    acceso = _tiktok_acceso()
    if not acceso:
        return "omitido (faltan claves)"
    tam = os.path.getsize(video)
    trozo, n = _trozos(tam)
    cab = {"Authorization": f"Bearer {acceso}", "Content-Type": "application/json; charset=UTF-8"}
    modo = os.environ.get("TIKTOK_MODE", "inbox")  # inbox = borrador en tu bandeja; direct = publicar (app auditada)
    fuente = {"source": "FILE_UPLOAD", "video_size": tam, "chunk_size": trozo, "total_chunk_count": n}
    if modo == "direct":
        url = f"{TIKTOK_API}/post/publish/video/init/"
        cuerpo = {"post_info": {"title": _texto_post(g, 2200),
                                "privacy_level": os.environ.get("TIKTOK_PRIVACY", "PUBLIC_TO_EVERYONE")},
                  "source_info": fuente}
    else:
        url = f"{TIKTOK_API}/post/publish/inbox/video/init/"
        cuerpo = {"source_info": fuente}
    ini = requests.post(url, headers=cab, json=cuerpo, timeout=60)
    datos = ini.json()
    if ini.status_code != 200 or datos.get("error", {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok init: {datos.get('error', datos)}")
    pid, subida = datos["data"]["publish_id"], datos["data"]["upload_url"]
    with open(video, "rb") as f:
        for i in range(n):
            desde = i * trozo
            hasta = tam - 1 if i == n - 1 else desde + trozo - 1
            f.seek(desde)
            parte = f.read(hasta - desde + 1)
            r = requests.put(subida, data=parte, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(parte)),
                "Content-Range": f"bytes {desde}-{hasta}/{tam}"}, timeout=600)
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"TikTok subida trozo {i + 1}/{n}: HTTP {r.status_code} {r.text[:200]}")
    estado = "PROCESANDO"
    for _ in range(24):  # hasta ~4 min
        time.sleep(10)
        st = requests.post(f"{TIKTOK_API}/post/publish/status/fetch/", headers=cab,
                           json={"publish_id": pid}, timeout=30).json().get("data", {})
        estado = st.get("status", estado)
        if estado == "FAILED":
            raise RuntimeError(f"TikTok rechazó el video: {st.get('fail_reason')}")
        if estado in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            break
    if estado == "SEND_TO_USER_INBOX":
        return f"en tu bandeja de TikTok (Bandeja de entrada → notificaciones del sistema), publish_id={pid}"
    if estado == "PUBLISH_COMPLETE":
        return "publicado"
    return f"subido, TikTok aún lo procesa ({estado}), publish_id={pid}"


# ---------------- Facebook (Reels de página) ----------------
def facebook(video, g):
    cred = _env("FB_PAGE_ID", "FB_PAGE_TOKEN")
    if not cred:
        return "omitido (faltan claves)"
    page, token = cred
    base = f"https://graph.facebook.com/{GRAPH}/{page}/video_reels"
    ini = requests.post(base, data={"upload_phase": "start", "access_token": token}, timeout=60)
    ini.raise_for_status()
    vid = ini.json()["video_id"]
    with open(video, "rb") as f:
        r = requests.post(f"https://rupload.facebook.com/video-upload/{GRAPH}/{vid}", data=f, headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(os.path.getsize(video))}, timeout=600)
    r.raise_for_status()
    fin = requests.post(base, data={
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
        "description": _texto_post(g), "access_token": token}, timeout=60)
    fin.raise_for_status()
    return f"publicado, video_id={vid}"


# ---------------- Instagram (Reels) ----------------
def instagram(video, g):
    cred = _env("IG_USER_ID", "FB_PAGE_TOKEN")
    if not cred:
        return "omitido (faltan claves)"
    ig, token = cred
    # Meta a veces rechaza la subida del archivo ("ProcessingFailedError") y al reintentar sale bien
    for intento in range(1, 4):
        try:
            return _instagram_una_vez(video, g, ig, token)
        except requests.HTTPError as e:
            if "rupload" not in str(e) or intento == 3:
                raise
            print(f"   instagram: Meta rechazó la subida (intento {intento}), reintento en 30 s…")
            time.sleep(30)


def _instagram_una_vez(video, g, ig, token):
    base = f"https://graph.facebook.com/{GRAPH}/{ig}"
    ini = requests.post(f"{base}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": _texto_post(g),
        "share_to_feed": "true", "access_token": token}, timeout=60)
    ini.raise_for_status()
    datos = ini.json()
    cont = datos["id"]
    with open(video, "rb") as f:
        r = requests.post(datos.get("uri", f"https://rupload.facebook.com/ig-api-upload/{GRAPH}/{cont}"), data=f,
                          headers={"Authorization": f"OAuth {token}", "offset": "0",
                                   "file_size": str(os.path.getsize(video))}, timeout=600)
    r.raise_for_status()
    for _ in range(40):  # esperar a que Instagram procese (hasta ~10 min)
        st = requests.get(f"https://graph.facebook.com/{GRAPH}/{cont}",
                          params={"fields": "status_code,status", "access_token": token}, timeout=30).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram no pudo procesar el video: {st}")
        time.sleep(15)
    pub = requests.post(f"{base}/media_publish", data={"creation_id": cont, "access_token": token}, timeout=60)
    pub.raise_for_status()
    return f"publicado, media_id={pub.json()['id']}"


REDES = {"youtube": youtube, "tiktok": tiktok, "facebook": facebook, "instagram": instagram}


def publicar_todo(video, g):
    activas = [r.strip() for r in os.environ.get("REDES", ",".join(REDES)).split(",") if r.strip()]
    resultados = {}
    for nombre in activas:
        try:
            resultados[nombre] = REDES[nombre](video, g)
        except Exception as e:  # una red caída no debe frenar a las demás
            detalle = getattr(getattr(e, "response", None), "text", "") or ""
            traceback.print_exc()
            resultados[nombre] = f"ERROR: {e} {detalle[:300]}"
        print(f"   {nombre}: {resultados[nombre]}")
    return resultados
