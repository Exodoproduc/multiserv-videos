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


def meta():
    v = os.environ.get("META_GRAPH_VERSION", "v24.0")
    app_id = input("ID de tu app de Meta (Identificador de la app): ").strip()
    app_secret = getpass.getpass("Clave secreta de la app (no se verá al pegar): ").strip()
    corto = getpass.getpass("Token de usuario del Graph API Explorer (no se verá al pegar): ").strip()
    largo = requests.get(f"https://graph.facebook.com/{v}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app_id, "client_secret": app_secret,
        "fb_exchange_token": corto}, timeout=30).json()
    if "access_token" not in largo:
        sys.exit(f"Meta respondió: {largo}")
    paginas = requests.get(f"https://graph.facebook.com/{v}/me/accounts", params={
        "access_token": largo["access_token"], "fields": "id,name,access_token,instagram_business_account"},
        timeout=30).json().get("data", [])
    if not paginas:
        sys.exit("No encontré páginas. Revisa que el token tenga pages_show_list y pages_manage_posts.")
    for i, p in enumerate(paginas):
        print(f"  [{i}] {p['name']}")
    p = paginas[int(input("Número de la página de MultiServ: ") or 0)]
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
    print("\nListo. Ya puedes cerrar esta pestaña.")


if __name__ == "__main__":
    {"youtube": youtube, "tiktok": tiktok, "meta": meta}[sys.argv[1] if len(sys.argv) > 1 else "youtube"]()
