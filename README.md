# Creador automático de videos – MultiServ

Cada día, a las **12:00 del mediodía (hora de Perú)**, GitHub Actions hace esto sin que tu PC esté prendida:

1. **Guion**: Gemini (gratis) escribe un video de 30 a 45 s sobre uno de los 16 servicios de MultiServ. No repite servicio hasta haber usado todos.
2. **Voz**: la pone edge-tts (gratis), con voz peruana `es-PE-AlexNeural`.
3. **Imágenes**: salen de Pexels (gratis). Sin clave, usa fondos con los colores de la marca.
4. **Video**: ffmpeg lo arma en 1080x1920, con logo, texto, WhatsApp 945 780 475 y zoom suave. **Sin marca de agua.**
5. **Publicación**: lo sube a YouTube Shorts, TikTok, Facebook Reels e Instagram Reels.
6. **Respaldo**: el video queda 14 días para descargar en *Actions → la ejecución → Artifacts*.

Cada red se activa sola cuando agregas sus claves. Si falta alguna, esa red se omite y las demás siguen.

---

## Paso 1 – Subir el proyecto a GitHub

1. Crea un repositorio en https://github.com/new (por ejemplo `multiserv-videos`).
   - **Público**: minutos ilimitados gratis. Las claves van en *Secrets* y nadie las ve.
   - **Privado**: 2,000 minutos gratis al mes. Cada video toma unos 3 minutos, así que alcanza de sobra.
2. Sube esta carpeta (desde Claude Code puedes pedir: *"sube este proyecto a mi repo multiserv-videos"*).

## Paso 2 – Claves gratis para el contenido

En GitHub, entra a **Settings → Secrets and variables → Actions → New repository secret**:

| Secreto | Dónde se saca |
|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey → *Create API key* |
| `PEXELS_API_KEY` | https://www.pexels.com/api/ → crear cuenta → *Your API key* |

Con esas dos ya puedes probar: **Actions → Video diario MultiServ → Run workflow → subir: no**. Descarga el video desde *Artifacts*.

## Paso 3 – YouTube Shorts

1. En https://console.cloud.google.com crea un proyecto y activa **YouTube Data API v3**.
2. En *Google Auth Platform → Público*, pulsa **Publicar app** (pasarla a *En producción*). **Importante:** si se queda en *Prueba*, el token caduca cada 7 días.
3. En *Clientes*, crea un cliente OAuth de tipo **App de escritorio**.
4. En tu Mac, corre `python scripts/obtener_tokens.py youtube` y guarda los 3 secretos que imprime.

> ⚠️ Mientras Google no apruebe la auditoría de tu proyecto, **los videos que suba la API quedan en privado**. Para que salgan públicos debes pedir la auditoría en el formulario *YouTube API Services – Audit and Quota Extension*. Mientras tanto, descarga el video desde Artifacts y súbelo desde la app de YouTube.

## Paso 4 – TikTok

1. En https://developers.tiktok.com crea una app y agrega los productos **Login Kit** y **Content Posting API**.
2. Como *Redirect URI*, registra `https://multiserv-sitio-sigma.vercel.app/`.
3. Corre `python scripts/obtener_tokens.py tiktok` y guarda los 3 secretos. El token dura 1 año.

> Mientras TikTok no audite tu app, el video llega como **borrador a tu bandeja** de TikTok, con una notificación. Ábrelo en la app y toca *Publicar*: es un solo toque. Cuando TikTok apruebe la auditoría, crea la variable `TIKTOK_MODE` = `direct` para que publique directo.

## Paso 5 – Facebook e Instagram Reels

Requisitos: tener la **página de Facebook de MultiServ** y una cuenta de **Instagram profesional vinculada** a esa página.

1. En https://developers.facebook.com crea una app de tipo *Empresa*.
2. En *Graph API Explorer*, elige tu app y genera un token de usuario con estos permisos: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic`, `instagram_content_publish` y `business_management`.
3. Corre `.venv/bin/python scripts/obtener_tokens.py meta`: guarda solo `FB_PAGE_ID`, `FB_PAGE_TOKEN` e `IG_USER_ID` en GitHub (si tienes `gh`). El token de página no caduca.

> Si lo usas solo con tu propia página y tú eres administrador de la app, Meta no exige revisión de la app.

---

## Ajustes

- **Hora de publicación**: cambia el `cron` en `.github/workflows/video-diario.yml`. Usa hora UTC, que es la de Perú + 5.
- **Qué redes usar**: crea la variable (*Variables*, no Secrets) `REDES`, por ejemplo `youtube,facebook`.
- **Servicios, voz, WhatsApp y colores**: están en `config/negocio.json`.
- **Música de fondo**: pon un archivo libre de derechos en `assets/musica.mp3` (por ejemplo de la biblioteca de audio de YouTube). Se mezcla a volumen bajo.
- **Probar en tu Mac**:
  ```bash
  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
  GEMINI_API_KEY=... PEXELS_API_KEY=... .venv/bin/python src/main.py --no-subir
  ```
  El video queda en `salida/<fecha>/video.mp4`.
