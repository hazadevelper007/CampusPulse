# CampusPulse deployment

This repository is packaged as one web service: Flask/Gunicorn serves both the frontend and `/api` on the same origin. MySQL runs as a separate persistent service. This avoids the registration `405 Method Not Allowed` seen when the frontend is opened through a static server such as VS Code Live Server: that server receives `POST /api/register`, but it is not the Flask API.

## Run locally with Docker Compose

Prerequisites: Docker Desktop with Docker Compose enabled.

```powershell
cd Code\BACKEND
Copy-Item .env.example .env
```

Edit `.env`. Generate a fresh value for each blank secret; do not reuse passwords between MySQL, the app secret key, or either staff account:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

For local HTTP testing, keep `APP_ENV=development` and `SESSION_COOKIE_SECURE=false` as shown in the example. Then build and start both services:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```

Open <http://localhost:8000>. Confirm the database connection at <http://localhost:8000/api/health>; expect `{"status":"ok","database":"connected"}`. Registration should now reach Flask and return a validation response or a successful account creation—not a 405.

The backend initializes the schema and sample resources when it starts. The initial staff accounts are created on the first initialization using `BOOTSTRAP_ADMIN_PASSWORD` and `BOOTSTRAP_ASSISTANT_PASSWORD`. They are not reset on later restarts. Keep these values private.

## Production settings

Before deploying, edit the same `.env` file:

```text
APP_ENV=production
SESSION_COOKIE_SECURE=true
APP_PORT=8000
TZ=Asia/Karachi
```

Fill `MYSQL_ROOT_PASSWORD`, `MYSQL_PASSWORD`, `SECRET_KEY`, and both bootstrap account passwords with unique random values. Use at least 12 characters for passwords and a 32-character-or-longer `SECRET_KEY`. Do not reuse passwords or commit `.env`. Production startup rejects a missing/weak app secret or missing/identical staff passwords.

Put the service behind an HTTPS reverse proxy or the hosting provider's TLS termination. Configure the public domain to forward traffic to the backend port. The app expects the frontend and API to share a public origin, for example `https://campuspulse.example.edu/` and `https://campuspulse.example.edu/api/...`. Do not expose the MySQL port publicly. Restrict access to the application port at the host/firewall or proxy layer.

The `campuspulse_mysql` Docker volume persists database records across container restarts and image rebuilds. Back up this volume/database before upgrades and before running `docker compose down -v`; the `-v` option deletes database data. The app currently creates missing tables, but it does not migrate changed schemas; take backups and plan a database migration before future model/schema changes.

Useful operations:

```powershell
docker compose logs -f backend
docker compose restart backend
docker compose down
```

## Hosting-provider deployment

Build from the repository root using `Code/BACKEND/Dockerfile` and ensure the build context includes both `Code/BACKEND` and `Code/FRONTEND`. Provide the database and application environment variables from `.env.example` through the provider's secret/environment-variable manager. Run `python init_db.py` once as a release/pre-deploy command after the database is reachable, then run `gunicorn --bind 0.0.0.0:8000 --workers 2 --access-logfile - --error-logfile - wsgi:app` as the web process. Attach a persistent MySQL 8.4 service and configure an HTTPS custom domain/reverse proxy.

Actual publication still requires choosing a hosting provider/domain and entering production secrets there; none are included in this repository.
