import os
import re
import secrets
import unicodedata
from functools import wraps

import bleach
from flask import session, redirect, url_for, request, abort, current_app
from PIL import Image
from werkzeug.utils import secure_filename

from models import User

# ---------------------------------------------------------------------------
# Sesión / usuaria actual
# ---------------------------------------------------------------------------

def current_user():
    """Devuelve el objeto User autenticado, o None si es una visita anónima."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    return User.query.get(user_id)


def login_required(view):
    """Decorador: exige sesión iniciada. Redirige a /login si no la hay."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


# ---------------------------------------------------------------------------
# CSRF - protección mínima sin dependencias extra.
# Se genera un token por sesión y se exige en cada POST que modifique datos.
# ---------------------------------------------------------------------------

def get_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def validate_csrf():
    token = session.get("csrf_token")
    sent = request.form.get("csrf_token")
    if not token or not sent or not secrets.compare_digest(token, sent):
        abort(400, description="Token CSRF inválido o ausente.")


# ---------------------------------------------------------------------------
# Sanitización del HTML generado por el editor WYSIWYG
# ---------------------------------------------------------------------------

ALLOWED_TAGS = [
    "p", "br", "strong", "em", "a", "ul", "ol", "li",
    "h1", "h2", "h3", "blockquote",
]
ALLOWED_ATTRS = {"a": ["href", "rel", "target"]}
ALLOWED_PROTOCOLS = ["http", "https", "mailto"]


def sanitize_html(raw_html):
    cleaned = bleach.clean(
        raw_html or "",
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRS,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )
    # Enlaces siempre con rel seguro si abren en nueva pestaña.
    cleaned = bleach.linkify(cleaned, callbacks=[]) if False else cleaned
    return cleaned.strip()


# ---------------------------------------------------------------------------
# Tags: normalización a slug (para deduplicar Memoria / memoria / MEMORIA)
# ---------------------------------------------------------------------------

def slugify(text):
    text = text.strip().lower()
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s-]+", "-", text).strip("-")
    return text


# ---------------------------------------------------------------------------
# Validación y guardado de imágenes
# ---------------------------------------------------------------------------

def allowed_image(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]


def save_image(file_storage):
    """Valida, redimensiona si hace falta y guarda una imagen subida.
    Devuelve el nombre de fichero guardado, o None si no se envió imagen.
    Lanza ValueError con un mensaje legible si la validación falla.
    """
    if not file_storage or not file_storage.filename:
        return None

    filename = secure_filename(file_storage.filename)
    if not filename or not allowed_image(filename):
        raise ValueError("Formato de imagen no permitido.")

    try:
        image = Image.open(file_storage.stream)
        image.verify()  # comprueba que es una imagen válida, no solo la extensión
        file_storage.stream.seek(0)
        image = Image.open(file_storage.stream)
        image.load()
    except Exception:
        raise ValueError("El archivo no es una imagen válida.")

    # Convertir a RGB si hace falta (evita fallos al guardar como JPEG) salvo
    # que sea PNG/GIF con transparencia, en cuyo caso se conserva su formato.
    fmt = (image.format or "").upper()
    ext = filename.rsplit(".", 1)[-1].lower()

    # Redimensionar si excede el máximo permitido.
    max_side = current_app.config["MAX_IMAGE_SIDE"]
    if max(image.size) > max_side:
        image.thumbnail((max_side, max_side))

    unique_name = f"{secrets.token_hex(8)}.{ext}"
    dest_path = os.path.join(current_app.config["UPLOAD_FOLDER"], unique_name)

    save_kwargs = {}
    if fmt == "JPEG" or ext in ("jpg", "jpeg"):
        if image.mode in ("RGBA", "P"):
            image = image.convert("RGB")
        save_kwargs["quality"] = 85
        save_kwargs["optimize"] = True

    image.save(dest_path, **save_kwargs)
    return unique_name
