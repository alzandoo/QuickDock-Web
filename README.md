# QuickDock Web

QuickDock Web is a React + TypeScript frontend with a FastAPI + SQLAlchemy backend and SQLite storage.

## Run locally

### Backend (Windows PowerShell)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
# Optional: copy .env.example to .env and set QUICKDOCK_SECRET_KEY
python -m uvicorn app.main:app --reload --port 8000
```

### Frontend (second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. API docs are at http://127.0.0.1:8000/docs.

## Sign-in behaviour

There is no separate registration page. Enter a username and password and select **Continue**:

- A username that does not exist is created automatically and signed in.
- An existing username signs in only when its password matches.
- An existing username with a wrong password displays an error; no duplicate account is created.
- Usernames are case-insensitive and must be 3–40 characters using letters, numbers, `_` or `-`.
- Passwords must be 8–128 characters.

Passwords are stored as PBKDF2-HMAC-SHA256 hashes, never as plain text. API access uses signed, expiring bearer tokens. User-owned tasks, notes, snippets, quick links, focus sessions and settings are isolated by account. The first account created adopts any pre-existing unassigned single-user QuickDock data; later accounts do not see it.

## Important before deployment

Set `QUICKDOCK_SECRET_KEY` to a unique, randomly generated secret (at least 32 random bytes) in the deployment environment. Do not use the development fallback secret in a public deployment. Keep the database on persistent storage and configure HTTPS. Backups are per-user; a restore replaces only the signed-in user's workspace data.

Generate a secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Tests

From the backend directory:

```powershell
python -m pytest -q
```
