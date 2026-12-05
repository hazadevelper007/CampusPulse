# CampusPulse

CampusPulse is a vanilla HTML/CSS/JavaScript frontend served by the Flask backend. Sign-in, bookings, resources, reports, claims, and profile data are stored in MySQL; the frontend requires the backend and is not intended to be opened as a local file.

## Run

Follow the [deployment guide](../../DEPLOYMENT.md), or [the backend README](../BACKEND/README.md), then open the URL served by Flask. Do not open the files directly or use a static frontend-only server unless it proxies `/api` to Flask.

## Accounts

- Students and Lab Assistants can register from the Register page.
- Students provide a university email, roll number, and department. Roll number and department cannot be changed in the profile.
- Administrators cannot self-register. Set `BOOTSTRAP_ADMIN_PASSWORD` and `BOOTSTRAP_ASSISTANT_PASSWORD` in `Code\BACKEND\.env` before first startup:
  - Lab Assistant: `ihtisham@uet.pk`
  - Administrator: `umer@uet.pk`
- Student email domain: `@student.uet.pk`; Lab Assistant and Administrator domain: `@uet.pk`. These rules are configured in `js/app-config.js` and enforced by the API.
- The role selected at sign-in must match the account.

## Resources and workflows

The initial resources are PC1-PC3 in Computer Science Lab 2.02 and PC1-PC3 plus a projector in Lab 2.03. Resources can be changed in the backend seed data.

1. Students request a booking; it is **Reserved** until a Lab Assistant verifies arrival.
2. The 15-minute grace period begins at the booking's start time. Unverified bookings are released; verified bookings become **Completed** after their end time.
3. Students report lost or found items and submit ownership claims.
4. Administrators approve or reject claims and manage resource maintenance. Lab Assistants verify bookings.

The backend enforces account roles and booking conflicts. All application records are shared through MySQL rather than browser storage.
