# E.M.P.A.P.E

Stack: **Flask + SQLite + Jinja2 + HTML/CSS/JS vanilla**.

---

## 1. Levantar el entorno en local

Requisitos: tener **Python 3.10 o superior** instalado (`python3 --version`).

```bash
# 1. Entrar en la carpeta del proyecto
cd archivo_app

# 2. Crear un entorno virtual (aísla las dependencias del proyecto)
python3 -m venv venv

# 3. Activar el entorno virtual
source venv/bin/activate          # en Linux/Mac
# venv\Scripts\activate           # en Windows

# 4. Instalar las dependencias
pip install -r requirements.txt

# 5. Arrancar la app en modo desarrollo
python app.py
```

La primera vez que arranca, crea automáticamente el fichero de base de datos
`instance/archivo.db` con todas las tablas.

Abre **http://127.0.0.1:5000** en el navegador. Regístrate, crea tu primera
página desde "crear página" (la primera página que se crea queda marcada
automáticamente como página de inicio) y empieza a publicar.

Para parar el servidor: `Ctrl+C`. Para volver a entrar más adelante, solo
hace falta repetir el paso 3 (activar el entorno) y el paso 5 (arrancar).

### Reiniciar la base de datos desde cero (borra todo el contenido)

```bash
rm instance/archivo.db
python app.py
```

---

## 2. Crear la primera cuenta de administración

El registro está cerrado por invitación, así que la primera cuenta hay que
crearla a mano con el comando CLI incluido en la app.

En local:

```bash
source venv/bin/activate
flask crear-admin tunombre tuemail@ejemplo.com tucontraseña
```

En producción, vía SSH:

```bash
cd /home/usuario/archivo_app
source venv/bin/activate
set -a; source .env; set +a
flask crear-admin tunombre tuemail@ejemplo.com tucontraseña
```

Una vez dentro, ve a **/invitaciones** para generar los enlaces de registro
para el resto de participantes. Cada enlace es de un solo uso y va ligado
a un email concreto.

---

## 3. Desplegar en un servidor propio (Linux, ej. Ubuntu/Debian)

Se asume un VPS con acceso `ssh` y un dominio ya apuntando a su IP.

### 3.1. Instalar lo necesario a nivel de sistema

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx
```

### 3.2. Subir el proyecto al servidor

Desde tu ordenador:

```bash
scp -r archivo_app usuario@tu-servidor:/home/usuario/
```

O clonando desde un repositorio git si lo has subido a GitHub/GitLab.

### 3.3. Preparar el entorno en el servidor

```bash
ssh usuario@tu-servidor
cd /home/usuario/archivo_app
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3.4. Configurar variables de entorno de producción

Crea un fichero `/home/usuario/archivo_app/.env` (no se sube al repositorio):

```bash
SECRET_KEY=<genera-una-clave-aleatoria-larga>
SESSION_COOKIE_SECURE=1
```

Para generar una clave aleatoria segura:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

`SESSION_COOKIE_SECURE=1` hace que la cookie de sesión solo viaje por HTTPS
- actívalo únicamente cuando el certificado HTTPS (paso 3.7) ya esté
funcionando, si no el login dejará de funcionar.

### 3.5. Probar que arranca con Gunicorn (servidor de producción)

```bash
source venv/bin/activate
set -a; source .env; set +a
gunicorn --bind 127.0.0.1:8000 app:app
```

Si ves el log de Gunicorn arrancando sin errores, para el proceso
(`Ctrl+C`) y sigue al siguiente paso para dejarlo corriendo permanentemente.

### 3.6. Crear un servicio systemd (para que arranque solo y se reinicie si cae)

Crea `/etc/systemd/system/archivo.service`:

```ini
[Unit]
Description=Archivo - app Flask
After=network.target

[Service]
User=usuario
WorkingDirectory=/home/usuario/archivo_app
EnvironmentFile=/home/usuario/archivo_app/.env
ExecStart=/home/usuario/archivo_app/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```

Actívalo:

```bash
sudo systemctl daemon-reload
sudo systemctl enable archivo
sudo systemctl start archivo
sudo systemctl status archivo    # comprobar que está "active (running)"
```

Para ver los logs si algo falla: `sudo journalctl -u archivo -f`

### 3.7. Configurar Nginx como proxy inverso

Crea `/etc/nginx/sites-available/archivo`:

```nginx
server {
    listen 80;
    server_name tu-dominio.com;

    client_max_body_size 10M;   # permite subir imágenes de hasta ~10MB

    location /static/ {
        alias /home/usuario/archivo_app/static/;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Actívalo:

```bash
sudo ln -s /etc/nginx/sites-available/archivo /etc/nginx/sites-enabled/
sudo nginx -t        # comprueba que la configuración es válida
sudo systemctl reload nginx
```

En este punto la web ya debería responder en `http://tu-dominio.com`.

### 3.8. Activar HTTPS con Let's Encrypt (gratuito)

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d tu-dominio.com
```

Certbot modifica automáticamente la configuración de Nginx para servir por
HTTPS y renovar el certificado solo. Una vez confirmado que funciona,
añade `SESSION_COOKIE_SECURE=1` en `.env` (si no lo hiciste ya) y reinicia
el servicio:

```bash
sudo systemctl restart archivo
```

### 3.9. Actualizar la app cuando hagas cambios

```bash
cd /home/usuario/archivo_app
git pull                      # o volver a subir los ficheros por scp
source venv/bin/activate
pip install -r requirements.txt   # solo si cambiaron las dependencias
sudo systemctl restart archivo
```

### 3.10. Copias de seguridad

Toda la información de la app vive en dos sitios:

- `instance/archivo.db` - base de datos (usuarias, páginas, contenidos, tags).
- `static/uploads/` - imágenes subidas.

Basta con copiar periódicamente esas dos rutas a otro sitio, por ejemplo:

```bash
tar -czf backup-$(date +%F).tar.gz instance/archivo.db static/uploads/
```

---

## 4. Estructura del proyecto

```
archivo_app/
├── app.py              # rutas y lógica de la aplicación
├── models.py           # modelo de datos (User, Page, Content, Tag, Invitation)
├── utils.py            # sesión/login, CSRF, sanitización, imágenes
├── config.py           # configuración (lee variables de entorno)
├── requirements.txt
├── templates/          # HTML (Jinja2)
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── uploads/        # imágenes subidas por las usuarias
└── instance/
    └── archivo.db      # base de datos SQLite (se crea sola)
```