import json
import os
import secrets
import click
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, abort, flash
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import text

from config import Config
from models import db, User, Page, Content, Tag, Presence, Invitation, Comment
from utils import (
    current_user, login_required, get_csrf_token, validate_csrf,
    sanitize_html, slugify, save_image,
)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(os.path.join(app.root_path, "instance"), exist_ok=True)

    db.init_app(app)

    with app.app_context():
        db.create_all()
        ensure_schema()

        # Usuaria inicial opcional, a partir de variables de entorno.
        # Solo se crea si no existe ya.
        admin_user = os.environ.get("ADMIN_USER")
        admin_email = os.environ.get("ADMIN_EMAIL")
        admin_pass = os.environ.get("ADMIN_PASSWORD")
        if admin_user and admin_email and admin_pass:
            if User.query.filter_by(username=admin_user).first():
                print(f"[admin] {admin_user} ya existe, no se crea", flush=True)
            else:
                db.session.add(User(
                    username=admin_user,
                    email=admin_email.strip().lower(),
                    password_hash=generate_password_hash(admin_pass),
                ))
                db.session.commit()
                print(f"[admin] {admin_user} creada", flush=True)
        else:
            print("[admin] faltan variables ADMIN_*", flush=True)

    app.jinja_env.globals["csrf_token"] = get_csrf_token

    @app.context_processor
    def inject_user():
        return {"user": current_user()}

    # -----------------------------------------------------------------
    # Home / vista de una página
    # -----------------------------------------------------------------

    @app.route("/")
    def index():
        page = Page.query.filter_by(is_default=True).first()
        if not page:
            page = Page.query.order_by(Page.created_at.asc()).first()
        if not page:
            return render_template("no_pages.html")
        return redirect(url_for("view_page", page_id=page.id))

    @app.route("/p/<int:page_id>")
    def view_page(page_id):
        page = Page.query.get_or_404(page_id)
        pages = Page.query.order_by(Page.title.asc()).all()
        page_counts = dict(
            db.session.query(Content.page_id, db.func.count(
                Content.id)).group_by(Content.page_id).all()
        )
        for p in pages:
            p.item_count = page_counts.get(p.id, 0)
        view = request.args.get("view", "cajas")
        if view not in ("cajas", "diagrama", "mapa", "glosario"):
            view = "cajas"

        contents = (
            Content.query.filter_by(page_id=page.id)
            .order_by(Content.created_at.desc())
            .all()
        )

        featured = [t.strip().lower() for t in page.featured_tags.split(
            ',')] if page.featured_tags else []
        context = {"page": page, "pages": pages, "view": view, "contents": contents, "featured": featured}

        if view == "diagrama":
            graph = build_diagram(contents)
            context["graph"] = graph
            context["graph_json"] = json.dumps(graph)
        elif view == "mapa":
            located = [
                c for c in contents if c.latitude is not None and c.longitude is not None]
            context["located"] = located
            context["unlocated"] = [
                c for c in contents if c.latitude is None or c.longitude is None]
            context["located_json"] = json.dumps([
                {
                    "lat": c.latitude, "lng": c.longitude, "title": c.title,
                    "url": url_for("view_content", content_id=c.id),
                }
                for c in located
            ])
        elif view == "glosario":
            context["glossary"] = build_glossary(contents)

        return render_template("index.html", **context)

    @app.route("/contenido/<int:content_id>")
    def view_content(content_id):
        content = Content.query.get_or_404(content_id)
        if not content.is_public and not current_user():
            abort(404)
        return render_template("content_detail.html", content=content, page=content.page)

    @app.route("/p/<int:page_id>/latest")
    def page_latest(page_id):
        latest = (
            Content.query.filter_by(page_id=page_id)
            .order_by(Content.updated_at.desc())
            .first()
        )
        latest_comment = (
            db.session.query(Comment)
            .join(Content)
            .filter(Content.page_id == page_id)
            .order_by(Comment.created_at.desc())
            .first()
        )
        latest_at = None
        if latest and latest_comment:
            latest_at = max(latest.updated_at,
                            latest_comment.created_at).isoformat()
        elif latest:
            latest_at = latest.updated_at.isoformat()
        elif latest_comment:
            latest_at = latest_comment.created_at.isoformat()

        return jsonify({
            "latest_id": latest.id if latest else 0,
            "title": latest.title if latest else None,
            "latest_at": latest_at,
        })

    @app.route("/api/ping", methods=["POST"])
    def api_ping():
        """Registra 'sigo aquí' para el contador de personas conectadas.
        No cambia datos sensibles (solo una marca de tiempo anónima), así
        que se deja fuera de la protección CSRF general."""
        if "visit_id" not in session:
            session["visit_id"] = secrets.token_hex(8)
        vid = session["visit_id"]

        p = Presence.query.filter_by(session_key=vid).first()
        if p:
            p.last_seen = datetime.now(timezone.utc)
        else:
            db.session.add(
                Presence(session_key=vid, last_seen=datetime.now(timezone.utc)))

        # Limpieza ligera de sesiones muy antiguas, para que la tabla no crezca sin límite.
        stale = datetime.now(timezone.utc) - timedelta(days=1)
        Presence.query.filter(Presence.last_seen < stale).delete()

        db.session.commit()
        return jsonify({"ok": True})

    @app.route("/api/online")
    def api_online():
        threshold = datetime.now(timezone.utc) - timedelta(seconds=60)
        count = Presence.query.filter(Presence.last_seen >= threshold).count()
        return jsonify({"count": count})

    @app.route("/api/unping", methods=["POST"])
    def api_unping():
        """Borra el registro de presencia de esta sesión - se llama al cerrar
        la pestaña/navegar fuera (vía sendBeacon) y al cerrar sesión, para que
        el contador baje al momento en vez de esperar el minuto de margen."""
        vid = session.get("visit_id")
        if vid:
            Presence.query.filter_by(session_key=vid).delete()
            db.session.commit()
        return jsonify({"ok": True})

    @app.route("/paginas/<int:page_id>/eliminar", methods=["POST"])
    @login_required
    def delete_page(page_id):
        validate_csrf()
        page = Page.query.get_or_404(page_id)
        if page.created_by != current_user().id:
            abort(403)
        db.session.delete(page)
        db.session.commit()
        return redirect(url_for("index"))

    @app.route("/reset/<token>", methods=["GET", "POST"])
    def reset_password(token):
        user = User.query.filter_by(reset_token=token).first_or_404()
        if request.method == "POST":
            validate_csrf()
            password = request.form.get("password", "")
            if len(password) < 8:
                flash("La contraseña debe tener al menos 8 caracteres.")
                return render_template("reset_password.html", token=token)
            user.password_hash = generate_password_hash(password)
            user.reset_token = None
            db.session.commit()
            flash("Contraseña actualizada. Ya puedes entrar.")
            return redirect(url_for("login"))
        return render_template("reset_password.html", token=token)

    @app.route("/reset/generar/<email>")
    @login_required
    def generate_reset(email):
        user = User.query.filter_by(email=email).first_or_404()
        token = secrets.token_urlsafe(32)
        user.reset_token = token
        db.session.commit()
        link = url_for("reset_password", token=token, _external=True)
        return f"<p style='font-family:monospace;padding:2em'><a href='{link}'>{link}</a></p>"

    # -----------------------------------------------------------------
    # Autenticación
    # -----------------------------------------------------------------

    @app.route("/registro", methods=["GET", "POST"])
    def register():
        if session.get("user_id"):
            return redirect(url_for("index"))

        token = request.args.get("token") or request.form.get("token")
        invitation = Invitation.query.filter_by(
            token=token, used=False).first() if token else None

        if not invitation:
            return render_template("register.html", invalid_token=True)

        if request.method == "POST":
            validate_csrf()
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            error = None
            if email != invitation.email:
                error = "El email no coincide con el de la invitación."
            elif not (3 <= len(username) <= 60):
                error = "El nombre de usuaria debe tener entre 3 y 60 caracteres."
            elif len(password) < 8:
                error = "La contraseña debe tener al menos 8 caracteres."
            elif User.query.filter_by(username=username).first():
                error = "Ese nombre de usuaria ya existe."
            elif User.query.filter_by(email=email).first():
                error = "Ese email ya está registrado."

            if error:
                flash(error)
                return render_template("register.html", invitation=invitation, token=token)

            u = User(username=username, email=email,
                     password_hash=generate_password_hash(password))
            db.session.add(u)
            invitation.used = True
            db.session.commit()
            session["user_id"] = u.id
            return redirect(url_for("index"))

        return render_template("register.html", invitation=invitation, token=token)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if session.get("user_id"):
            return redirect(url_for("index"))
        if request.method == "POST":
            validate_csrf()
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            u = User.query.filter_by(username=username).first()
            if not u or not check_password_hash(u.password_hash, password):
                flash("Usuaria o contraseña incorrectas.")
                return render_template("login.html")
            session.clear()
            session["user_id"] = u.id
            nxt = request.args.get("next")
            return redirect(nxt or url_for("index"))
        return render_template("login.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        validate_csrf()
        vid = session.get("visit_id")
        if vid:
            Presence.query.filter_by(session_key=vid).delete()
            db.session.commit()
        session.clear()
        return redirect(url_for("index"))

    # -----------------------------------------------------------------
    # Invitaciones
    # -----------------------------------------------------------------

    @app.route("/invitaciones/nueva", methods=["POST"])
    @login_required
    def create_invitation():
        validate_csrf()
        email = request.form.get("email", "").strip().lower()
        if "@" not in email or len(email) > 255:
            flash("Email no válido.")
            return redirect(url_for("index"))
        if Invitation.query.filter_by(email=email, used=False).first():
            flash(f"Ya existe una invitación pendiente para {email}.")
            return redirect(url_for("index"))
        token = secrets.token_urlsafe(32)
        inv = Invitation(token=token, email=email)
        db.session.add(inv)
        db.session.commit()
        link = url_for("register", token=token, _external=True)
        flash(f"Enlace para {email}: {link}")
        return redirect(url_for("index"))

    @app.route("/invitaciones")
    @login_required
    def list_invitations():
        invitations = Invitation.query.order_by(
            Invitation.created_at.desc()).all()
        for inv in invitations:
            inv.link = url_for("register", token=inv.token, _external=True)
        users = User.query.order_by(User.username.asc()).all()
        return render_template("invitations.html", invitations=invitations, users=users)

    # -----------------------------------------------------------------
    # Páginas
    # -----------------------------------------------------------------

    @app.route("/paginas/nueva", methods=["GET", "POST"])
    @login_required
    def new_page():
        if request.method == "POST":
            validate_csrf()
            title = request.form.get("title", "").strip()
            description = request.form.get("description", "").strip()
            if not title or len(title) > 200:
                flash("El título de la página es obligatorio (máx. 200 caracteres).")
                return render_template("create_page.html")

            page = Page(title=title, description=description or None,
                        created_by=current_user().id)
            # Si es la primera página que se crea en toda la web, se marca como inicial.
            if Page.query.count() == 0:
                page.is_default = True
            db.session.add(page)
            db.session.commit()
            return redirect(url_for("view_page", page_id=page.id))
        return render_template("create_page.html")

    @app.route("/paginas/<int:page_id>/marcar-inicial", methods=["POST"])
    @login_required
    def set_default_page(page_id):
        validate_csrf()
        page = Page.query.get_or_404(page_id)
        Page.query.update({Page.is_default: False})
        page.is_default = True
        db.session.commit()
        return redirect(url_for("view_page", page_id=page.id))

    @app.route("/paginas/<int:page_id>/editar", methods=["GET", "POST"])
    @login_required
    def edit_page(page_id):
        page = Page.query.get_or_404(page_id)
        if page.created_by != current_user().id:
            abort(403)
        if request.method == "POST":
            validate_csrf()
            title = request.form.get("title", "").strip()
            if not title or len(title) > 200:
                flash("El título es obligatorio (máx. 200 caracteres).")
                return render_template("edit_page.html", page=page)
            page.title = title
            page.description = request.form.get(
                "description", "").strip() or None
            page.featured_tags = request.form.get(
                "featured_tags", "").strip() or None
            db.session.commit()
            return redirect(url_for("view_page", page_id=page.id))
        return render_template("edit_page.html", page=page)

    # -----------------------------------------------------------------
    # Contenidos
    # -----------------------------------------------------------------

    @app.route("/contenido/nuevo", methods=["GET", "POST"])
    @login_required
    def new_content():
        pages = Page.query.order_by(Page.title.asc()).all()
        preselected_page = request.args.get("page_id", type=int)

        if request.method == "POST":
            validate_csrf()
            title = request.form.get("title", "").strip()
            body_raw = request.form.get("body", "")
            page_id = request.form.get("page_id", type=int)
            tags_raw = request.form.get("tags", "")

            page = Page.query.get(page_id) if page_id else None
            error = None
            if not title or len(title) > 300:
                error = "El título es obligatorio (máx. 300 caracteres)."
            elif not page:
                error = "Selecciona una página válida."

            image_file = request.files.get("image")
            image_filename = None
            latitude = longitude = None
            if not error:
                try:
                    image_filename = save_image(image_file)
                    latitude = parse_coord(request.form.get(
                        "latitude"), -90, 90, "La latitud")
                    longitude = parse_coord(request.form.get(
                        "longitude"), -180, 180, "La longitud")
                except ValueError as e:
                    error = str(e)

            if error:
                flash(error)
                return render_template("content_form.html", pages=pages, preselected_page=preselected_page)

            content = Content(
                page_id=page.id,
                author_id=current_user().id,
                title=title,
                body_html=sanitize_html(body_raw),
                image_filename=image_filename,
                latitude=latitude,
                longitude=longitude,
                is_public=request.form.get("is_public") == "1",
            )
            content.tags = resolve_tags(tags_raw)
            db.session.add(content)
            db.session.commit()
            return redirect(url_for("view_page", page_id=page.id))

        return render_template("content_form.html", pages=pages, preselected_page=preselected_page)

    @app.route("/contenido/<int:content_id>/editar", methods=["GET", "POST"])
    @login_required
    def edit_content(content_id):
        content = Content.query.get_or_404(content_id)
        if content.author_id != current_user().id:
            abort(403)
        pages = Page.query.order_by(Page.title.asc()).all()

        if request.method == "POST":
            validate_csrf()
            title = request.form.get("title", "").strip()
            body_raw = request.form.get("body", "")
            page_id = request.form.get("page_id", type=int)
            tags_raw = request.form.get("tags", "")
            remove_image = request.form.get("remove_image") == "1"

            page = Page.query.get(page_id) if page_id else None
            error = None
            if not title or len(title) > 300:
                error = "El título es obligatorio (máx. 300 caracteres)."
            elif not page:
                error = "Selecciona una página válida."

            new_image_filename = content.image_filename
            image_file = request.files.get("image")
            latitude = longitude = None
            if not error:
                try:
                    uploaded = save_image(image_file)
                    if uploaded:
                        new_image_filename = uploaded
                    elif remove_image:
                        new_image_filename = None
                    latitude = parse_coord(request.form.get(
                        "latitude"), -90, 90, "La latitud")
                    longitude = parse_coord(request.form.get(
                        "longitude"), -180, 180, "La longitud")
                except ValueError as e:
                    error = str(e)

            if error:
                flash(error)
                return render_template("content_form.html", pages=pages, content=content)

            content.title = title
            content.body_html = sanitize_html(body_raw)
            content.page_id = page.id
            content.image_filename = new_image_filename
            content.latitude = latitude
            content.longitude = longitude
            content.tags = resolve_tags(tags_raw)
            content.is_public = request.form.get(
                "is_public") == "1"  # añade aquí

            db.session.commit()
            return redirect(url_for("view_page", page_id=page.id))

        return render_template("content_form.html", pages=pages, content=content)

    @app.route("/contenido/<int:content_id>/eliminar", methods=["POST"])
    @login_required
    def delete_content(content_id):
        validate_csrf()
        content = Content.query.get_or_404(content_id)
        if content.author_id != current_user().id:
            abort(403)
        page_id = content.page_id
        db.session.delete(content)
        db.session.commit()
        return redirect(url_for("view_page", page_id=page_id))

    # -----------------------------------------------------------------
    # Comentarios
    # -----------------------------------------------------------------
    @app.route("/contenido/<int:content_id>/comentar", methods=["POST"])
    @login_required
    def add_comment(content_id):
        validate_csrf()
        content = Content.query.get_or_404(content_id)
        body = request.form.get("body", "").strip()

        image_file = request.files.get("image")
        image_filename = None
        try:
            image_filename = save_image(image_file)
        except ValueError as e:
            flash(str(e))
            return redirect(url_for("view_content", content_id=content_id))

        if not body and not image_filename:
            flash("El comentario debe tener texto o imagen.")
            return redirect(url_for("view_content", content_id=content_id))

        comment = Comment(
            content_id=content.id,
            author_id=current_user().id,
            body=body,
            image_filename=image_filename,
        )
        content.updated_at = datetime.now(timezone.utc)

        db.session.add(comment)
        db.session.commit()
        return redirect(url_for("view_content", content_id=content_id))

    @app.route("/comentario/<int:comment_id>/eliminar", methods=["POST"])
    @login_required
    def delete_comment(comment_id):
        validate_csrf()
        comment = Comment.query.get_or_404(comment_id)
        if comment.author_id != current_user().id:
            abort(403)
        content_id = comment.content_id
        db.session.delete(comment)
        db.session.commit()
        return redirect(url_for("view_content", content_id=content_id))

    # -----------------------------------------------------------------
    # Autocompletado de tags
    # -----------------------------------------------------------------

    @app.route("/api/tags")
    def api_tags():
        q = request.args.get("q", "").strip()
        if not q:
            return jsonify([])
        query_slug = slugify(q)
        matches = Tag.query.filter(Tag.slug.like(f"{query_slug}%")).order_by(
            Tag.name.asc()).limit(10).all()
        return jsonify([t.name for t in matches])

    return app


# ---------------------------------------------------------------------------
# Helpers de dominio (fuera de las rutas para mantenerlas legibles)
# ---------------------------------------------------------------------------

def ensure_schema():
    """Mini-migración para SQLite: añade columnas nuevas a bases de datos
    creadas con una versión anterior del modelo, sin perder los datos.
    Solo se usa para añadidos sencillos de columnas nullable."""
    existing_user = {row[1] for row in db.session.execute(
        text("PRAGMA table_info(user)"))}
    if "reset_token" not in existing_user:
        db.session.execute(
            text("ALTER TABLE user ADD COLUMN reset_token VARCHAR(64)"))
    existing = {row[1] for row in db.session.execute(
        text("PRAGMA table_info(content)"))}
    if "latitude" not in existing:
        db.session.execute(
            text("ALTER TABLE content ADD COLUMN latitude FLOAT"))
    if "longitude" not in existing:
        db.session.execute(
            text("ALTER TABLE content ADD COLUMN longitude FLOAT"))
    if "is_public" not in existing:
        db.session.execute(
            text("ALTER TABLE content ADD COLUMN is_public BOOLEAN DEFAULT 1"))
    existing_page = {row[1] for row in db.session.execute(
        text("PRAGMA table_info(page)"))}
    if "featured_tags" not in existing_page:
        db.session.execute(
            text("ALTER TABLE page ADD COLUMN featured_tags TEXT"))
    db.session.commit()


def parse_coord(value, min_v, max_v, label):
    value = (value or "").strip()
    if not value:
        return None
    try:
        v = float(value.replace(",", "."))
    except ValueError:
        raise ValueError(f"{label} no es un número válido.")
    if not (min_v <= v <= max_v):
        raise ValueError(f"{label} debe estar entre {min_v} y {max_v}.")
    return v


def resolve_tags(tags_raw):
    """A partir de un string 'memoria, archivo, fotografía' devuelve la lista
    de objetos Tag, reutilizando los existentes (por slug) y creando los que
    falten."""
    names = [t.strip() for t in tags_raw.split(",") if t.strip()]
    seen_slugs = set()
    tags = []
    for name in names[:20]:  # límite razonable de tags por contenido
        slug = slugify(name)
        if not slug or slug in seen_slugs:
            continue
        seen_slugs.add(slug)
        tag = Tag.query.filter_by(slug=slug).first()
        if not tag:
            tag = Tag(name=name[:80], slug=slug)
            db.session.add(tag)
        tags.append(tag)
    return tags


def build_diagram(contents):
    """Datos del diagrama para D3 (fuerza dirigida): solo la estructura de
    nodos y relaciones. El posicionamiento y la animación de entrada las
    calcula el navegador con d3-force — aquí no se calculan coordenadas."""
    tag_to_contents = defaultdict(list)
    for c in contents:
        for t in c.tags:
            tag_to_contents[t].append(c)

    tags = sorted(tag_to_contents.keys(), key=lambda t: t.name.lower())

    nodes, edges, seen_content_ids = [], [], set()

    for tag in tags:
        nodes.append({"id": f"tag-{tag.id}", "label": tag.name, "kind": "tag"})
        for c in tag_to_contents[tag]:
            node_id = f"content-{c.id}"
            if c.id not in seen_content_ids:
                seen_content_ids.add(c.id)
                nodes.append({
                    "id": node_id, "label": c.title, "kind": "content",
                    "url": url_for("view_content", content_id=c.id),
                })
            edges.append({"source": f"tag-{tag.id}", "target": node_id})

    # Contenidos sin ninguna tag: nodos sueltos, sin relaciones.
    for c in contents:
        if not c.tags and c.id not in seen_content_ids:
            seen_content_ids.add(c.id)
            nodes.append({
                "id": f"content-{c.id}", "label": c.title, "kind": "content",
                "url": url_for("view_content", content_id=c.id),
            })

    return {"nodes": nodes, "edges": edges}


def build_glossary(contents):
    tag_map = defaultdict(list)
    for c in contents:
        for t in c.tags:
            tag_map[t].append(c)
    ordered = sorted(tag_map.items(), key=lambda kv: kv[0].name.lower())
    return [{"tag": tag, "contents": sorted(items, key=lambda c: c.title.lower())} for tag, items in ordered]


app = create_app()


@app.cli.command("crear-admin")
@click.argument("username")
@click.argument("email")
@click.argument("password")
def crear_admin(username, email, password):
    with app.app_context():
        u = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(u)
        db.session.commit()
        print(f"Usuaria {username} creada.")


if __name__ == "__main__":
    app.run(debug=True)