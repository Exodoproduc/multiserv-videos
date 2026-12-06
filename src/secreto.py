"""Guarda un dato sensible cifrado dentro de data/ (el repo es público: solo GitHub Secrets tiene la clave).

Lo usa TikTok: su refresh token cambia cada vez que se usa, así que el bot guarda el nuevo
cifrado en data/tiktok_token.enc y lo sube al repo junto con el historial.
"""
import os

from cryptography.fernet import Fernet

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ruta(nombre):
    return os.path.join(RAIZ, "data", f"{nombre}.enc")


def nueva_clave():
    return Fernet.generate_key().decode()


def guardar(nombre, valor, clave):
    os.makedirs(os.path.dirname(_ruta(nombre)), exist_ok=True)
    with open(_ruta(nombre), "wb") as f:
        f.write(Fernet(clave.encode()).encrypt(valor.encode()))


def leer(nombre, clave):
    if not os.path.exists(_ruta(nombre)):
        return None
    with open(_ruta(nombre), "rb") as f:
        return Fernet(clave.encode()).decrypt(f.read()).decode()
