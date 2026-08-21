from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def now():
    return datetime.now(timezone.utc)


content_tags = db.Table(
    "content_tags",
    db.Column("content_id", db.Integer, db.ForeignKey("content.id", ondelete="CASCADE"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tag.id", ondelete="CASCADE"), primary_key=True),
)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(60), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=now)

    contents = db.relationship("Content", backref="author", lazy=True)


class Page(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    is_default = db.Column(db.Boolean, default=False, nullable=False, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=now)
    updated_at = db.Column(db.DateTime(timezone=True), default=now, onupdate=now)

    contents = db.relationship(
        "Content", backref="page", lazy=True, cascade="all, delete-orphan"
    )


class Content(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(db.Integer, db.ForeignKey("page.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    title = db.Column(db.String(300), nullable=False)
    body_html = db.Column(db.Text, nullable=False)  # HTML ya sanitizado
    image_filename = db.Column(db.String(300), nullable=True)
    latitude = db.Column(db.Float, nullable=True)   # ubicación geográfica opcional
    longitude = db.Column(db.Float, nullable=True)  # (para la vista mapa)
    created_at = db.Column(db.DateTime(timezone=True), default=now)
    updated_at = db.Column(db.DateTime(timezone=True), default=now, onupdate=now)

    tags = db.relationship("Tag", secondary=content_tags, backref="contents", lazy="joined")

    def excerpt(self, length=160):
        import re
        text = re.sub("<[^<]+?>", " ", self.body_html or "")
        text = " ".join(text.split())
        if len(text) <= length:
            return text
        cut = text[:length].rsplit(" ", 1)[0]  # no cortar a mitad de palabra
        return cut + "…"


class Tag(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)  # capitalización tal cual se creó
    slug = db.Column(db.String(80), unique=True, nullable=False, index=True)  # normalizado, único


class Presence(db.Model):
    """Registro de 'quién sigue activa ahora mismo' — no son cuentas de
    usuaria, solo un contador de sesiones (con o sin login) que han hecho
    ping en el último minuto. Ver /api/ping y /api/online en app.py."""
    id = db.Column(db.Integer, primary_key=True)
    session_key = db.Column(db.String(32), unique=True, nullable=False, index=True)
    last_seen = db.Column(db.DateTime(timezone=True), default=now, onupdate=now, index=True)


class Invitation(db.Model):
    """Invitación de registro: cada participante recibe un enlace único con
    su token. Solo quien tenga el token y el email correspondiente puede
    crear una cuenta. Una vez usada, la invitación queda bloqueada."""
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), nullable=False)
    used = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=now)