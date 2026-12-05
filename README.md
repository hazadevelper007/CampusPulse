# CampusPulse

CampusPulse is a campus laboratory resource booking and lost-and-found application. Its HTML/CSS/JavaScript frontend is backed by a Flask REST API and MySQL database.

## Run locally

1. Follow [DEPLOYMENT.md](DEPLOYMENT.md) to run with Docker Compose, or [the backend README](Code/BACKEND/README.md) for a local MySQL setup.
2. With Docker Compose, open <http://localhost:8000>. With Flask's development server, open <http://127.0.0.1:5000>.

The backend serves the frontend and enforces authentication, roles, booking conflicts, claims, and resource maintenance. Do not serve the frontend alone with a static server: API calls need to reach Flask.
