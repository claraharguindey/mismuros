"""
Carga masiva de contenidos desde un fichero CSV.

Uso:
    python scripts/seed_content.py ruta/al/fichero.csv
    python scripts/seed_content.py ruta/al/fichero.csv --dry-run

El CSV debe tener estas columnas (con cabecera):

    page,title,body,tags,author,image

- page    : título de la página donde va el contenido. Si no existe, se crea.
- title   : título del contenido.
- body    : texto del contenido. Puede ser HTML simple (<p>, <strong>, etc.)
            o texto plano — si no contiene ninguna etiqueta HTML, el script
            lo envuelve automáticamente en párrafos.
- tags    : palabras clave separadas por " | " (no por comas, para poder
            usar comas dentro del propio CSV sin líos). Ej: "memoria | archivo"
- author  : nombre de usuaria que firma el contenido. Si no existe, se crea
            automáticamente con una contraseña aleatoria (se imprime al
            final del proceso para poder dársela a esa persona).
- image   : (opcional) ruta local a un archivo de imagen, absoluta o relativa
            a donde ejecutes el script. Se copia, valida y redimensiona
            igual que si se hubiera subido desde el formulario. Déjalo
            vacío si el contenido no lleva imagen.
- latitude, longitude : (opcionales) coordenadas para la vista mapa. Deja
            ambas vacías si el contenido no tiene ubicación.

Ejemplo de fila:
    Archivo,Memoria y archivo,"<p>Texto de prueba.</p>",memoria | archivo,ana,fotos/img1.jpg

Ver scripts/ejemplo_contenidos.csv como plantilla de partida.
"""
import argparse
import csv
import os
import re
import secrets
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from werkzeug.security import generate_password_hash
from PIL import Image

from app import app, resolve_tags, parse_coord
from models import db, User, Page, Content
from utils import sanitize_html


def get_or_create_page(title, created_by_id):
    page = Page.query.filter_by(title=title).first()
    if page:
        return page, False
    page = Page(title=title, created_by=created_by_id)
    if Page.query.count() == 0:
        page.is_default = True
    db.session.add(page)
    db.session.flush()
    return page, True


def get_or_create_author(username, created_passwords):
    user = User.query.filter_by(username=username).first()
    if user:
        return user
    password = secrets.token_urlsafe(9)
    user = User(
        username=username,
        email=f"{username}@ejemplo.local",
        password_hash=generate_password_hash(password),
    )
    db.session.add(user)
    db.session.flush()
    created_passwords[username] = password
    return user


def wrap_plain_text(body):
    if re.search(r"<[a-zA-Z][^>]*>", body):
        return body  # ya parece HTML
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    return "".join(f"<p>{p}</p>" for p in paragraphs) or f"<p>{body}</p>"


def save_local_image(path):
    if not path:
        return None
    if not os.path.isfile(path):
        raise ValueError(f"No se encuentra la imagen: {path}")

    allowed = app.config["ALLOWED_IMAGE_EXTENSIONS"]
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    if ext not in allowed:
        raise ValueError(f"Formato de imagen no permitido: {path}")

    image = Image.open(path)
    image.verify()
    image = Image.open(path)
    image.load()

    max_side = app.config["MAX_IMAGE_SIDE"]
    if max(image.size) > max_side:
        image.thumbnail((max_side, max_side))

    unique_name = f"{secrets.token_hex(8)}.{ext}"
    dest = os.path.join(app.config["UPLOAD_FOLDER"], unique_name)

    save_kwargs = {}
    if (image.format or "").upper() == "JPEG" or ext in ("jpg", "jpeg"):
        if image.mode in ("RGBA", "P"):
            image = image.convert("RGB")
        save_kwargs = {"quality": 85, "optimize": True}

    image.save(dest, **save_kwargs)
    return unique_name


def main():
    parser = argparse.ArgumentParser(description="Carga masiva de contenidos desde CSV.")
    parser.add_argument("csv_path", help="Ruta al fichero CSV")
    parser.add_argument("--dry-run", action="store_true", help="Valida el CSV sin guardar nada en la base de datos")
    args = parser.parse_args()

    created_passwords = {}
    ok, failed = 0, []

    with app.app_context():
        with open(args.csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            required = {"page", "title", "body", "tags", "author", "image"}
            missing = required - set(reader.fieldnames or [])
            if missing:
                sys.exit(f"Faltan columnas en el CSV: {', '.join(sorted(missing))}")
            has_coords = {"latitude", "longitude"} <= set(reader.fieldnames or [])

            for i, row in enumerate(reader, start=2):  # línea 2 = primera fila de datos
                try:
                    title = row["title"].strip()
                    if not title:
                        raise ValueError("título vacío")
                    if not row["page"].strip():
                        raise ValueError("página vacía")
                    if not row["author"].strip():
                        raise ValueError("autora vacía")

                    author = get_or_create_author(row["author"].strip(), created_passwords)
                    page, _ = get_or_create_page(row["page"].strip(), author.id)

                    body_html = sanitize_html(wrap_plain_text(row["body"]))
                    tag_names = [t.strip() for t in row["tags"].split("|") if t.strip()]

                    image_filename = save_local_image(row.get("image", "").strip())

                    latitude = longitude = None
                    if has_coords:
                        latitude = parse_coord(row.get("latitude"), -90, 90, "La latitud")
                        longitude = parse_coord(row.get("longitude"), -180, 180, "La longitud")

                    content = Content(
                        page_id=page.id,
                        author_id=author.id,
                        title=title,
                        body_html=body_html,
                        image_filename=image_filename,
                        latitude=latitude,
                        longitude=longitude,
                    )
                    content.tags = resolve_tags(", ".join(tag_names))
                    db.session.add(content)
                    ok += 1

                except Exception as e:
                    failed.append((i, str(e)))

            if args.dry_run:
                db.session.rollback()
                print(f"[dry-run] {ok} contenidos válidos, {len(failed)} con errores. No se ha guardado nada.")
            else:
                db.session.commit()
                print(f"Guardados {ok} contenidos. {len(failed)} con errores.")

    if failed:
        print("\nFilas con error:")
        for line, msg in failed:
            print(f"  línea {line}: {msg}")

    if created_passwords:
        print("\nUsuarias nuevas creadas (guarda estas contraseñas o pide que las cambien al entrar):")
        for username, password in created_passwords.items():
            print(f"  {username}: {password}")


if __name__ == "__main__":
    main()
