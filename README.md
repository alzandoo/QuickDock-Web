# QuickDock Web

QuickDock Web is a React + TypeScript frontend with a FastAPI + SQLAlchemy backend and SQLite storage.

## Workspace features

- Work, Personal and All environment filtering across tasks, sticky notes, quick links and dashboard metrics.
- Colour labels for tasks, sticky notes and quick links.
- Sticky Notes uses a two-pane layout: note navigation on the left and the selected note's full content on the right.
- Code Snippets has been removed from the frontend navigation. Existing snippet records and API endpoints remain in the backend and database.

Existing databases are upgraded additively at startup. Existing tasks, notes and quick links are retained and assigned to the Work environment by default; existing task and quick-link colours default to blue. No snippet records are deleted.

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

## Task and sticky-note colour controls

- Tasks and sticky notes support an expanded 18-colour palette plus a custom colour picker.
- The chosen colour is saved with the item and is used as the full-panel accent/background treatment.
- Tasks retain their High/Medium/Low priority; sticky notes have a separate Critical/High/Medium/Low severity field.
- The Tasks page uses a two-pane layout: select a task on the left and review its description, priority, status, category, environment, due date, recurrence and selected colour in the details panel.
- Sticky Notes retain the two-pane list/detail layout and display note severity, environment, update time and full content in the details panel.
- Existing named colours (blue, yellow, pink, green, purple and orange) are mapped to matching palette colours when displayed. Existing task and note records are preserved; the backend adds the note severity column automatically.


### Custom task groups
Create your own task groups (such as School Tasks, Children's Tasks, EPFO, TCS, or Personal), assign tasks to them, filter the task list by group, and rename or delete groups. Group names and colours are stored in per-user settings and included in backups. Deleting a group leaves its tasks intact as Ungrouped.
