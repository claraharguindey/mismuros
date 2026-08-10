import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # SECRET_KEY firma las cookies de sesión (login) y los tokens CSRF.
    # En producción, definir la variable de entorno SECRET_KEY con un valor
    # aleatorio largo (ver README) en vez de usar el valor por defecto.
    SECRET_KEY = os.environ.get("SECRET_KEY", "cambia-esta-clave-en-produccion")

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'instance', 'archivo.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 MB por request (límite duro de Flask)
    MAX_IMAGE_SIDE = 1600  # px — las imágenes más grandes se redimensionan al subir

    # Cookies de sesión: solo accesibles por HTTP (no JS) y, en producción con
    # HTTPS, marcadas como "secure" (ver SESSION_COOKIE_SECURE más abajo).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
