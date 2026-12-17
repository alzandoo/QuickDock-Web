from datetime import datetime, date
from sqlalchemy import Boolean, Date, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

class Task(Base):
    __tablename__ = "tasks"
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[str] = mapped_column(String(12), default="Medium")
    category: Mapped[str] = mapped_column(String(40), default="Work")
    status: Mapped[str] = mapped_column(String(20), default="Todo")
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    popup_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    subtasks: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    recurrence: Mapped[str] = mapped_column(String(12), default="None")
    color: Mapped[str] = mapped_column(String(20), default="blue")
    environment: Mapped[str] = mapped_column(String(20), default="Work")
    group_name: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Note(Base):
    __tablename__ = "notes"
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(240), default="Untitled note")
    content: Mapped[str] = mapped_column(Text, default="")
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    color: Mapped[str] = mapped_column(String(20), default="yellow")
    severity: Mapped[str] = mapped_column(String(12), default="Medium")
    environment: Mapped[str] = mapped_column(String(20), default="Work")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Snippet(Base):
    __tablename__ = "snippets"
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    language: Mapped[str] = mapped_column(String(40), default="python")
    category: Mapped[str] = mapped_column(String(80), default="General")
    code: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class QuickLink(Base):
    __tablename__ = "quick_links"
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="General")
    color: Mapped[str] = mapped_column(String(20), default="blue")
    environment: Mapped[str] = mapped_column(String(20), default="Work")

class AppSetting(Base):
    __tablename__ = "settings"
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")

class FocusSession(Base):
    __tablename__ = "focus_sessions"
    user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=25)
    completed: Mapped[bool] = mapped_column(Boolean, default=True)
    environment: Mapped[str] = mapped_column(String(20), default="Work")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
