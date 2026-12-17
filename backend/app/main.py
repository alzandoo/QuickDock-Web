
from datetime import datetime, date, timedelta
from fastapi import FastAPI, Depends, HTTPException, Response, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import select, func, inspect, text
from contextlib import asynccontextmanager
from io import BytesIO
import json, zipfile, os

from .database import Base, engine, get_db, SessionLocal
from .auth import hash_password, verify_password, create_token, get_user_id
from . import models as m, schemas as s


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)

    # Add ownership columns to existing QuickDock databases without deleting user data.
    owned_tables = (
        "tasks",
        "notes",
        "snippets",
        "quick_links",
        "settings",
        "focus_sessions",
    )

    with engine.begin() as conn:
        existing = set(inspect(engine).get_table_names())

        for table in owned_tables:
            if table in existing:
                cols = {
                    c["name"]
                    for c in inspect(engine).get_columns(table)
                }

                if "user_id" not in cols:
                    conn.execute(
                        text(
                            f"ALTER TABLE {table} ADD COLUMN user_id INTEGER"
                        )
                    )

                additions = {
                    "tasks": {"color": "VARCHAR(20) NOT NULL DEFAULT 'blue'", "environment": "VARCHAR(20) NOT NULL DEFAULT 'Work'", "group_name": "VARCHAR(80) NOT NULL DEFAULT ''", "popup_enabled": "BOOLEAN NOT NULL DEFAULT FALSE", "subtasks": "TEXT NOT NULL DEFAULT '[]'"},
                    "notes": {"environment": "VARCHAR(20) NOT NULL DEFAULT 'Work'", "severity": "VARCHAR(12) NOT NULL DEFAULT 'Medium'"},
                    "quick_links": {"color": "VARCHAR(20) NOT NULL DEFAULT 'blue'", "environment": "VARCHAR(20) NOT NULL DEFAULT 'Work'"},
                    "focus_sessions": {"environment": "VARCHAR(20) NOT NULL DEFAULT 'Work'"},
                }.get(table, {})
                for column, declaration in additions.items():
                    if column not in cols:
                        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}"))

    yield


app = FastAPI(
    title="QuickDock Web API",
    version="1.0.0",
    lifespan=lifespan,
)


# Allow local development and the deployed frontend.
frontend_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    *frontend_origins,
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_user_db(request: Request):
    user_id = get_user_id(request)
    db = SessionLocal()
    db.info["user_id"] = user_id

    try:
        if not db.get(m.User, user_id):
            raise HTTPException(
                status_code=401,
                detail="User account not found. Please log in again.",
            )

        yield db
    finally:
        db.close()


@app.post("/api/auth/login")
def login_or_create_account(data: dict):
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", ""))

    if (
        not username
        or len(username) < 3
        or len(username) > 40
        or not username.replace("_", "").replace("-", "").isalnum()
    ):
        raise HTTPException(
            422,
            "Username must be 3–40 characters and use letters, numbers, _ or -.",
        )

    if len(password) < 8 or len(password) > 128:
        raise HTTPException(
            422,
            "Password must contain at least 8 characters.",
        )

    db = SessionLocal()

    try:
        user = db.scalar(
            select(m.User).where(
                func.lower(m.User.username) == username
            )
        )

        if user:
            if not verify_password(password, user.password_hash):
                raise HTTPException(
                    401,
                    "Incorrect password for this username.",
                )

            created = False

        else:
            user = m.User(
                username=username,
                password_hash=hash_password(password),
            )

            db.add(user)

            try:
                db.commit()
            except Exception:
                db.rollback()
                raise HTTPException(
                    409,
                    "This username was just created. Please try logging in.",
                )

            db.refresh(user)
            created = True

            # Preserve existing single-user QuickDock data for the first account only.
            if db.scalar(select(func.count(m.User.id))) == 1:
                for table in (
                    m.Task,
                    m.Note,
                    m.Snippet,
                    m.QuickLink,
                    m.AppSetting,
                    m.FocusSession,
                ):
                    db.query(table).filter(
                        table.user_id.is_(None)
                    ).update(
                        {"user_id": user.id},
                        synchronize_session=False,
                    )

                for setting in db.query(m.AppSetting).filter(
                    m.AppSetting.user_id == user.id
                ).all():
                    if not setting.key.startswith(f"{user.id}:"):
                        setting.key = f"{user.id}:{setting.key}"

                db.commit()

        return {
            "access_token": create_token(user.id, user.username),
            "token_type": "bearer",
            "username": user.username,
            "created": created,
        }

    finally:
        db.close()


@app.get("/api/auth/me")
def current_user(db: Session = Depends(get_user_db)):
    user = db.get(m.User, db.info["user_id"])
    return {"id": user.id, "username": user.username}


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "QuickDock Web"}


@app.get("/api/tasks", response_model=list[s.TaskOut])
def tasks(
    db: Session = Depends(get_user_db),
    include_completed: bool = True,
    environment: str = "All",
):
    q = select(m.Task).order_by(
        m.Task.completed,
        m.Task.due_at.is_(None),
        m.Task.due_at,
        m.Task.created_at.desc(),
    )

    if not include_completed:
        q = q.where(m.Task.completed.is_(False))
    if environment in ("Work", "Personal"):
        q = q.where(m.Task.environment == environment)

    return db.scalars(q).all()


@app.post("/api/tasks", response_model=s.TaskOut, status_code=201)
def create_task(data: s.TaskIn, db: Session = Depends(get_user_db)):
    item = m.Task(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.patch("/api/tasks/{item_id}", response_model=s.TaskOut)
def update_task(
    item_id: int,
    data: s.TaskIn,
    db: Session = Depends(get_user_db),
):
    item = db.get(m.Task, item_id)

    if not item:
        raise HTTPException(404, "Task not found")

    for k, v in data.model_dump().items():
        setattr(item, k, v)

    db.commit()
    db.refresh(item)
    return item


@app.post("/api/tasks/{item_id}/toggle", response_model=s.TaskOut)
def toggle_task(item_id: int, db: Session = Depends(get_user_db)):
    item = db.get(m.Task, item_id)

    if not item:
        raise HTTPException(404, "Task not found")

    item.completed = not item.completed
    item.status = "Done" if item.completed else "Todo"

    db.commit()
    db.refresh(item)

    if item.completed and item.recurrence != "None" and item.due_at:
        due = item.due_at

        next_due = due + (
            timedelta(days=1)
            if item.recurrence == "Daily"
            else timedelta(days=7)
            if item.recurrence == "Weekly"
            else timedelta(days=30)
        )

        # Avoid duplicate next occurrences.
        exists = db.scalar(
            select(m.Task.id).where(
                m.Task.title == item.title,
                m.Task.due_at == next_due,
                m.Task.recurrence == item.recurrence,
            )
        )

        if not exists:
            db.add(
                m.Task(
                    title=item.title,
                    description=item.description,
                    priority=item.priority,
                    category=item.category,
                    due_at=next_due,
                    recurrence=item.recurrence,
                    color=item.color,
                    environment=item.environment,
                    group_name=item.group_name,
                    popup_enabled=item.popup_enabled,
                    subtasks=item.subtasks,
                )
            )
            db.commit()

    return item


@app.delete("/api/tasks/{item_id}")
def delete_task(item_id: int, db: Session = Depends(get_user_db)):
    item = db.get(m.Task, item_id)

    if not item:
        raise HTTPException(404, "Task not found")

    db.delete(item)
    db.commit()
    return {"deleted": True}


@app.get("/api/notes", response_model=list[s.NoteOut])
def notes(
    db: Session = Depends(get_user_db),
    archived: bool = False,
    environment: str = "All",
):
    q = select(m.Note).where(m.Note.archived == archived)
    if environment in ("Work", "Personal"):
        q = q.where(m.Note.environment == environment)
    return db.scalars(
        q.order_by(m.Note.pinned.desc(), m.Note.updated_at.desc())
    ).all()


@app.post("/api/notes", response_model=s.NoteOut, status_code=201)
def create_note(data: s.NoteIn, db: Session = Depends(get_user_db)):
    item = m.Note(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.patch("/api/notes/{item_id}", response_model=s.NoteOut)
def update_note(
    item_id: int,
    data: s.NoteIn,
    db: Session = Depends(get_user_db),
):
    item = db.get(m.Note, item_id)

    if not item:
        raise HTTPException(404, "Note not found")

    for k, v in data.model_dump().items():
        setattr(item, k, v)

    item.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(item)
    return item


@app.delete("/api/notes/{item_id}")
def delete_note(item_id: int, db: Session = Depends(get_user_db)):
    item = db.get(m.Note, item_id)

    if not item:
        raise HTTPException(404, "Note not found")

    db.delete(item)
    db.commit()
    return {"deleted": True}


@app.get("/api/snippets", response_model=list[s.SnippetOut])
def snippets(db: Session = Depends(get_user_db)):
    return db.scalars(
        select(m.Snippet).order_by(m.Snippet.created_at.desc())
    ).all()


@app.post("/api/snippets", response_model=s.SnippetOut, status_code=201)
def create_snippet(
    data: s.SnippetIn,
    db: Session = Depends(get_user_db),
):
    item = m.Snippet(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.patch("/api/snippets/{item_id}", response_model=s.SnippetOut)
def update_snippet(
    item_id: int,
    data: s.SnippetIn,
    db: Session = Depends(get_user_db),
):
    item = db.get(m.Snippet, item_id)

    if not item:
        raise HTTPException(404, "Snippet not found")

    for k, v in data.model_dump().items():
        setattr(item, k, v)

    db.commit()
    db.refresh(item)
    return item


@app.delete("/api/snippets/{item_id}")
def delete_snippet(item_id: int, db: Session = Depends(get_user_db)):
    item = db.get(m.Snippet, item_id)

    if not item:
        raise HTTPException(404, "Snippet not found")

    db.delete(item)
    db.commit()
    return {"deleted": True}


@app.get("/api/links", response_model=list[s.LinkOut])
def links(db: Session = Depends(get_user_db), environment: str = "All"):
    q = select(m.QuickLink)
    if environment in ("Work", "Personal"):
        q = q.where(m.QuickLink.environment == environment)
    return db.scalars(q.order_by(m.QuickLink.category, m.QuickLink.title)).all()


@app.post("/api/links", response_model=s.LinkOut, status_code=201)
def create_link(data: s.LinkIn, db: Session = Depends(get_user_db)):
    if not data.url.startswith(("https://", "http://")):
        raise HTTPException(
            422,
            "URL must start with http:// or https://",
        )

    item = m.QuickLink(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.patch("/api/links/{item_id}", response_model=s.LinkOut)
def update_link(item_id: int, data: s.LinkIn, db: Session = Depends(get_user_db)):
    if not data.url.startswith(("https://", "http://")):
        raise HTTPException(422, "URL must start with http:// or https://")
    item = db.get(m.QuickLink, item_id)
    if not item:
        raise HTTPException(404, "Link not found")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@app.delete("/api/links/{item_id}")
def delete_link(item_id: int, db: Session = Depends(get_user_db)):
    item = db.get(m.QuickLink, item_id)

    if not item:
        raise HTTPException(404, "Link not found")

    db.delete(item)
    db.commit()
    return {"deleted": True}


@app.get("/api/settings")
def get_settings(db: Session = Depends(get_user_db)):
    defaults = {
        "theme": "dark",
        "focus_minutes": "25",
        "short_break_minutes": "5",
        "long_break_minutes": "15",
        "long_break_interval": "4",
        "wellness_enabled": "true",
        "wellness_interval_minutes": "45",
    }

    for row in db.scalars(select(m.AppSetting)).all():
        defaults[row.key.split(":", 1)[-1]] = row.value

    return defaults


@app.put("/api/settings/{key}")
def put_setting(
    key: str,
    data: s.SettingIn,
    db: Session = Depends(get_user_db),
):
    row = db.get(
        m.AppSetting,
        f"{db.info['user_id']}:{key}",
    )

    if row:
        row.value = data.value
    else:
        db.add(m.AppSetting(key=key, value=data.value))

    db.commit()
    return {"key": key, "value": data.value}


@app.post("/api/focus-sessions", status_code=201)
def add_focus_session(
    data: s.FocusIn,
    db: Session = Depends(get_user_db),
):
    item = m.FocusSession(
        duration_minutes=data.duration_minutes,
        completed=data.completed,
        environment=data.environment,
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return {
        "id": item.id,
        "duration_minutes": item.duration_minutes,
        "completed": item.completed,
        "started_at": item.started_at,
    }


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_user_db), environment: str = "All"):
    today = date.today()
    task_query = select(m.Task)
    note_query = select(m.Note).where(m.Note.archived.is_(False))
    focus_query = select(m.FocusSession).where(m.FocusSession.completed.is_(True))
    if environment in ("Work", "Personal"):
        task_query = task_query.where(m.Task.environment == environment)
        note_query = note_query.where(m.Note.environment == environment)
        focus_query = focus_query.where(m.FocusSession.environment == environment)
    all_tasks = db.scalars(task_query).all()

    total = len(all_tasks)
    completed = sum(t.completed for t in all_tasks)
    pending = total - completed

    overdue = sum(
        (
            not t.completed
            and t.due_at is not None
            and t.due_at.date() < today
        )
        for t in all_tasks
    )

    due_today = sum(
        (
            not t.completed
            and t.due_at is not None
            and t.due_at.date() == today
        )
        for t in all_tasks
    )

    focus_items = db.scalars(focus_query).all()
    focus = len(focus_items)
    focus_minutes = sum(item.duration_minutes for item in focus_items)
    note_count = len(db.scalars(note_query).all())

    return {
        "total_tasks": total,
        "completed_tasks": completed,
        "pending_tasks": pending,
        "overdue_tasks": overdue,
        "due_today": due_today,
        "completion_rate": round(completed / total * 100) if total else 0,
        "focus_sessions": focus,
        "focus_minutes": focus_minutes,
        "active_notes": note_count,
    }


@app.get("/api/backup")
def backup(db: Session = Depends(get_user_db)):
    payload = {
        "format": "quickdock-web-backup-v1",
        "created_at": datetime.utcnow().isoformat(),
        "tasks": [
            s.TaskOut.model_validate(x).model_dump(mode="json")
            for x in db.scalars(select(m.Task)).all()
        ],
        "notes": [
            s.NoteOut.model_validate(x).model_dump(mode="json")
            for x in db.scalars(select(m.Note)).all()
        ],
        "snippets": [
            s.SnippetOut.model_validate(x).model_dump(mode="json")
            for x in db.scalars(select(m.Snippet)).all()
        ],
        "links": [
            s.LinkOut.model_validate(x).model_dump(mode="json")
            for x in db.scalars(select(m.QuickLink)).all()
        ],
        "focus_sessions": [
            {
                "started_at": x.started_at.isoformat(),
                "duration_minutes": x.duration_minutes,
                "completed": x.completed,
                "environment": x.environment,
            }
            for x in db.scalars(select(m.FocusSession)).all()
        ],
        "settings": {
            x.key.split(":", 1)[-1]: x.value
            for x in db.scalars(select(m.AppSetting)).all()
        },
    }

    buf = BytesIO()

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "quickdock-backup.json",
            json.dumps(payload, indent=2),
        )

    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={
            "Content-Disposition": "attachment; filename=quickdock-backup.zip"
        },
    )


@app.post("/api/restore")
async def restore_backup(
    file: UploadFile = File(...),
    db: Session = Depends(get_user_db),
):
    try:
        raw = await file.read()

        with zipfile.ZipFile(BytesIO(raw)) as z:
            payload = json.loads(z.read("quickdock-backup.json"))

        if payload.get("format") != "quickdock-web-backup-v1":
            raise ValueError("Unsupported backup format")

        # Validate required collection shapes before changing the database.
        for key in ("tasks", "notes", "snippets", "links"):
            if not isinstance(payload.get(key, []), list):
                raise ValueError(f"Invalid {key} section")

        for model in (
            m.Task,
            m.Note,
            m.Snippet,
            m.QuickLink,
            m.AppSetting,
            m.FocusSession,
        ):
            for old_row in db.scalars(select(model)).all():
                db.delete(old_row)

        for row in payload.get("tasks", []):
            row.pop("id", None)
            row.pop("created_at", None)

            if row.get("due_at"):
                row["due_at"] = datetime.fromisoformat(row["due_at"])

            db.add(m.Task(**row))

        for row in payload.get("notes", []):
            row.pop("id", None)
            row.pop("updated_at", None)
            db.add(m.Note(**row))

        for row in payload.get("snippets", []):
            row.pop("id", None)
            row.pop("created_at", None)
            db.add(m.Snippet(**row))

        for row in payload.get("links", []):
            row.pop("id", None)
            db.add(m.QuickLink(**row))

        for row in payload.get("focus_sessions", []):
            row["started_at"] = datetime.fromisoformat(row["started_at"])
            db.add(m.FocusSession(**row))

        for key, value in payload.get("settings", {}).items():
            db.add(m.AppSetting(key=key, value=str(value)))

        db.commit()
        return {"restored": True}

    except Exception as exc:
        db.rollback()
        raise HTTPException(400, f"Invalid backup: {exc}")
