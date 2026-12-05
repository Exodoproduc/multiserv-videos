"""Ayudante para conseguir los tokens de cada red (se corre UNA vez, en tu computadora).

  python scripts/obtener_tokens.py youtube
  python scripts/obtener_tokens.py tiktok
  python scripts/obtener_tokens.py meta

Si tienes `gh` con sesión iniciada, guarda las claves directo como Secrets del repo.
Si no, las imprime para que las pegues en GitHub > Settings > Secrets and variables > Actions.
"""
import getpass
import http.server
import os
import secrets
import shutil
import subprocess
import sys
import urllib.parse
import webbrowser

import requests

GH = shutil.which("gh") or os.path.expanduser("~/.local/bin/gh")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def guardar(nombre, valor):
    """Guarda el valor como GitHub Secret sin mostrarlo en pantalla."""
    if os.path.exists(GH):
        r = subprocess.run([GH, "secret", "set", nombre], input=valor, text=True,
                           cwd=RAIZ, capture_output=True)
        if r.returncode == 0:
            print(f"  ✓ {nombre} guardado en GitHub Secrets")
            return
        print(f"  (no pude guardarlo con gh: {r.stderr.strip()})")
    print(f"  {nombre} = {valor}")


def youtube():
    cid = input("YT_CLIENT_ID (cliente OAuth tipo 'App de escritorio'): ").strip()
    cs = input("YT_CLIENT_SECRET: ").strip()
    puerto = 8765
    redirect = f"http://127.0.0.1:{puerto}"
    estado = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": redirect, "response_type": "code",
        "scope": "https://www.googleapis.com/auth/youtube.upload",
        "access_type": "offline", "prompt": "consent", "state": estado})
    codigo = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == estado:
                codigo["c"] = q.get("code", [""])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write("Listo, ya puedes cerrar esta pestaña.".encode())

        def log_message(self, *a):
            pass

    print("Se abrirá el navegador. Inicia sesión con la cuenta del canal de YouTube y acepta.")
    webbrowser.open(url)
    srv = http.server.HTTPServer(("127.0.0.1", puerto), H)
    while "c" not in codigo:
        srv.handle_request()
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "code": codigo["c"], "client_id": cid, "client_secret": cs,
        "redirect_uri": redirect, "grant_type": "authorization_code"}, timeout=30)
    r.raise_for_status()
    print("\nSecretos de YouTube:")
    guardar("YT_CLIENT_ID", cid)
    guardar("YT_CLIENT_SECRET", cs)
    guardar("YT_REFRESH_TOKEN", r.json()["refresh_token"])


def tiktok():
    ck = input("TIKTOK_CLIENT_KEY: ").strip()
    cs = input("TIKTOK_CLIENT_SECRET: ").strip()
    redirect = input("Redirect URI que registraste en la app de TikTok (ej. https://multiserv-sitio-sigma.vercel.app/): ").strip()
    estado = secrets.token_urlsafe(12)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": ck, "response_type": "code", "scope": "user.info.basic,video.upload,video.publish",
        "redirect_uri": redirect, "state": estado})
    print("Se abrirá TikTok. Acepta y luego copia la URL COMPLETA a la que te manda (aunque la página diga error).")
    webbrowser.open(url)
    vuelta = input("Pega aquí esa URL: ").strip()
    code = urllib.parse.parse_qs(urllib.parse.urlparse(vuelta).query)["code"][0]
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": ck, "client_secret": cs, "code": code, "grant_type": "authorization_code",
        "redirect_uri": redirect}, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    datos = r.json()
    if "refresh_token" not in datos:
        sys.exit(f"TikTok respondió: {datos}")
    print("\nSecretos de TikTok (el refresh token dura 1 año):")
    guardar("TIKTOK_CLIENT_KEY", ck)
    guardar("TIKTOK_CLIENT_SECRET", cs)
    guardar("TIKTOK_REFRESH_TOKEN", datos["refresh_token"])


VENTANAS = "--ventanas" in sys.argv and sys.platform == "darwin"


def _osa(script):
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("Cancelado.")
    return r.stdout.strip()


def _q(texto):
    return '"' + texto.replace("\\", "\\\\").replace('"', '\\"') + '"'


def pedir(mensaje, oculto=False):
    """Pide un dato. Con --ventanas usa una ventana de macOS en vez de la terminal."""
    if VENTANAS:
        extra = " with hidden answer" if oculto else ""
        return "".join(_osa(
            f"with timeout of 1800 seconds\n"
            f"text returned of (display dialog {_q(mensaje)} default answer \"\"{extra} "
            f"with title \"MultiServ Videos\" buttons {{\"Cancelar\", \"Siguiente\"}} default button \"Siguiente\")\n"
            f"end timeout").split())
    return "".join((getpass.getpass if oculto else input)(mensaje + " ").split())


def avisar(mensaje):
    print(mensaje)
    if VENTANAS:
        subprocess.run(["osascript", "-e", f"display dialog {_q(mensaje)} with title \"MultiServ Videos\" "
                        "buttons {\"OK\"} default button \"OK\""], capture_output=True)


def elegir(opciones, mensaje):
    if VENTANAS:
        lista = "{" + ", ".join(_q(o) for o in opciones) + "}"
        r = _osa(f"with timeout of 1800 seconds\nchoose from list {lista} with prompt {_q(mensaje)} "
                 f"with title \"MultiServ Videos\" default items {{{_q(opciones[0])}}}\nend timeout")
        if r == "false":
            sys.exit("Cancelado.")
        return opciones.index(r)
    for i, o in enumerate(opciones):
        print(f"  [{i}] {o}")
    return int(input(mensaje + " ") or 0)


def meta():
    v = os.environ.get("META_GRAPH_VERSION", "v24.0")
    for intento in range(3):
        app_id = pedir("Paso 1 de 3 – Pega el IDENTIFICADOR DE LA APP\n(un número de ~15 dígitos, en "
                       "developers.facebook.com → tu app → Configuración de la app → Básica):")
        if app_id.isdigit():
            break
        print(f"  intento {intento + 1}: valor no numérico de {len(app_id)} caracteres")
        avisar("El cuadro quedó vacío o no es un número." if not app_id else
               f"Eso no es el identificador de la app (empieza con «{app_id[:3]}…»).\n"
               "El identificador es SOLO NÚMEROS. Cópialo con el botón de copiar que está al lado.")
    else:
        sys.exit(1)
    app_secret = pedir("Paso 2 de 3 – Pega la CLAVE SECRETA DE LA APP\n(misma página, botón «Mostrar»; "
                       "son 32 letras y números):", oculto=True)
    corto = pedir("Paso 3 de 3 – Pega el TOKEN DE USUARIO\n(el texto largo que empieza con EAA, "
                  "del Graph API Explorer):", oculto=True)
    largo = requests.get(f"https://graph.facebook.com/{v}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": app_secret,
        "fb_exchange_token": corto}, timeout=30).json()
    if "access_token" not in largo:
        avisar(f"Meta rechazó los datos: {largo.get('error', {}).get('message', largo)}")
        sys.exit(1)
    paginas = requests.get(f"https://graph.facebook.com/{v}/me/accounts", params={
        "access_token": largo["access_token"], "fields": "id,name,access_token,instagram_business_account"},
        timeout=30).json().get("data", [])
    if not paginas:
        avisar("No encontré páginas. Al generar el token, marca la página de MultiServ y agrega "
               "el permiso pages_show_list.")
        sys.exit(1)
    p = paginas[elegir([x["name"] for x in paginas], "¿Cuál es la página de MultiServ?")]
    print(f"\nSecretos de Facebook/Instagram para «{p['name']}» (el token de página no caduca):")
    guardar("FB_PAGE_ID", p["id"])
    guardar("FB_PAGE_TOKEN", p["access_token"])
    ig = p.get("instagram_business_account", {}).get("id")
    if ig:
        guardar("IG_USER_ID", ig)
    else:
        print("  ! Esta página no tiene una cuenta de Instagram profesional vinculada: Instagram se omitirá.")
    perm = requests.get(f"https://graph.facebook.com/{v}/me/permissions",
                        params={"access_token": largo["access_token"]}, timeout=30).json().get("data", [])
    faltan = {"pages_manage_posts", "pages_read_engagement", "instagram_basic", "instagram_content_publish"} - {
        x["permission"] for x in perm if x.get("status") == "granted"}
    if faltan:
        print(f"  ! Al token le faltan permisos: {', '.join(sorted(faltan))}")
    avisar(f"Listo: Facebook{' e Instagram' if ig else ''} conectado para «{p['name']}»."
           + ("" if ig else "\nInstagram no está vinculado a esta página, así que se omitirá."))


def telegram():
    import time
    token = pedir("Pega el TOKEN del bot que te dio @BotFather\n(se ve como 1234567890:ABCdef...):", oculto=True)
    api = f"https://api.telegram.org/bot{token}"
    yo = requests.get(f"{api}/getMe", timeout=30).json()
    if not yo.get("ok"):
        avisar("Ese token no funciona. Cópialo de nuevo desde @BotFather (mensaje «Use this token…»).")
        sys.exit(1)
    usuario = yo["result"]["username"]
    inicio = int(time.time())
    webbrowser.open(f"https://t.me/{usuario}")
    avisar(f"Bot @{usuario} verificado.\n\nAhora abre ese bot en Telegram (se abrió el enlace) y pulsa INICIAR "
           f"o escríbele «hola». Luego pulsa OK aquí.")
    chat = None
    for _ in range(36):  # hasta 3 minutos
        for u in requests.get(f"{api}/getUpdates", params={"timeout": 5}, timeout=30).json().get("result", []):
            m = u.get("message") or {}
            if m.get("chat", {}).get("type") == "private" and m.get("date", 0) >= inicio - 600:
                chat = m["chat"]["id"]
        if chat:
            break
        time.sleep(5)
    if not chat:
        avisar("No recibí tu mensaje. Escríbele «hola» al bot y vuelve a correr este paso.")
        sys.exit(1)
    print("\nSecretos de Telegram:")
    guardar("TELEGRAM_BOT_TOKEN", token)
    guardar("TELEGRAM_CHAT_ID", str(chat))
    requests.post(f"{api}/sendMessage", json={"chat_id": chat, "text": (
        "👋 ¡Hola! Soy el asistente de videos de MultiServ.\n\n"
        "Cada día a las 7:00 a.m. te mando 3 prompts. Genera los clips en Gemini o Flow y mándamelos aquí "
        "en orden antes de las 12:00. A mediodía armo el video y lo publico en Facebook e Instagram.")}, timeout=30)
    avisar(f"Listo: @{usuario} conectado. Te mandó un saludo en Telegram.")


if __name__ == "__main__":
    {"youtube": youtube, "tiktok": tiktok, "meta": meta, "telegram": telegram}[
        sys.argv[1] if len(sys.argv) > 1 else "youtube"]()
