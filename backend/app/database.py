
from pathlib import Path
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import (
    DeclarativeBase,
    Session as OrmSession,
    sessionmaker,
    with_loader_criteria,
)

DATA_DIR = Path(
    os.getenv("QUICKDOCK_DATA_DIR", Path.home() / ".quickdock-web")
)
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(DATA_DIR / 'quickdock.db').as_posix()}",
)

# Use the Psycopg 3 driver for PostgreSQL/Neon.
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1,
    )

connect_args = (
    {"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {}
)

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Per-request tenant isolation for all user-owned ORM entities.
from . import models as _models

_OWNED_MODELS = (
    _models.Task,
    _models.Note,
    _models.Snippet,
    _models.QuickLink,
    _models.AppSetting,
    _models.FocusSession,
)


@event.listens_for(OrmSession, "do_orm_execute")
def _scope_user_queries(execute_state):
    user_id = execute_state.session.info.get("user_id")

    if user_id is not None and execute_state.is_select:
        for model in _OWNED_MODELS:
            execute_state.statement = execute_state.statement.options(
                with_loader_criteria(
                    model,
                    lambda cls: cls.user_id == user_id,
                    include_aliases=True,
                )
            )


@event.listens_for(OrmSession, "before_flush")
def _assign_user_to_new_rows(session, flush_context, instances):
    user_id = session.info.get("user_id")

    if user_id is None:
        return

    for obj in session.new:
        if isinstance(obj, _OWNED_MODELS):
            obj.user_id = user_id

            if (
                isinstance(obj, _models.AppSetting)
                and not obj.key.startswith(f"{user_id}:")
            ):
                obj.key = f"{user_id}:{obj.key}"
