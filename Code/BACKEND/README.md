# CampusPulse Flask API

The Flask application serves the frontend and API on the same origin. MySQL stores accounts, bookings, resources, reports, claims, and maintenance settings. The frontend does not use browser storage for application data.

## Local setup (PowerShell)

Install MySQL 8.4 and create the database/user. Copy `.env.example` to `.env`, then set the MySQL connection values, a strong `SECRET_KEY`, and separate initial passwords for the Administrator and Lab Assistant.

For a locally installed MySQL server, configure the database settings in `.env` by setting:

```text
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=campuspulse
DB_USER=campuspulse
DB_PASSWORD=your-mysql-user-password
```

Then initialize the schema/data and run Flask:

```powershell
cd Code\BACKEND
python -m pip install -r requirements.txt
python init_db.py
python app.py
```

Open <http://127.0.0.1:5000>. To use a development server such as VS Code Live Server, configure it to proxy `/api` to Flask; otherwise it will return `405 Method Not Allowed` for registration. The simplest option is to open the Flask URL above.

## Docker deployment

See the repository's [deployment guide](../../DEPLOYMENT.md). Docker Compose runs Flask/Gunicorn and MySQL, initializes the schema, and persists database files in a named volume.

## First-run staff accounts

The initial staff accounts are only created when their passwords are configured before the first database initialization:

- Lab Assistant: `ihtisham@uet.pk`
- Administrator: `umer@uet.pk`

Students and Lab Assistants can register from the UI; Administrators cannot self-register. Existing accounts are not reset if bootstrap environment values later change.

## API

- `POST /api/register`, `POST /api/login`, `GET/PUT /api/me`, `POST /api/logout`
- `GET /api/state` returns role-scoped bookings and claims with resources and reported items
- `POST /api/bookings`, `POST /api/bookings/<id>/cancel`, `POST /api/bookings/<id>/verify`
- `PUT /api/resources/<id>/maintenance`
- `POST /api/items`, `POST /api/items/<id>/claims`, `POST /api/claims/<id>/decision`
- `GET /api/users` (Administrator), `GET /api/directory` (staff), `GET /api/health`

Role checks, booking overlap checks, profile validation, and claim transitions are enforced by the API. Passwords are stored as Werkzeug password hashes; sessions use HTTP-only, SameSite=Lax cookies. Production mode also requires a configured secret key and enables Secure cookies.
