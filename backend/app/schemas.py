from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = ""
    completed: bool = False
    priority: Literal["High", "Medium", "Low"] = "Medium"
    category: str = "Work"
    status: Literal["Todo", "In Progress", "Done"] = "Todo"
    due_at: datetime | None = None
    recurrence: Literal["None", "Daily", "Weekly", "Monthly"] = "None"
    color: Literal["yellow", "blue", "pink", "green", "purple", "orange"] = "blue"
    environment: Literal["Work", "Personal"] = "Work"
    @field_validator("title")
    @classmethod
    def clean_title(cls, v): return v.strip()
class TaskOut(TaskIn, ORMModel):
    id: int
    created_at: datetime

class NoteIn(BaseModel):
    title: str = "Untitled note"
    content: str = ""
    pinned: bool = False
    archived: bool = False
    color: Literal["yellow", "blue", "pink", "green", "purple", "orange"] = "yellow"
    environment: Literal["Work", "Personal"] = "Work"
class NoteOut(NoteIn, ORMModel):
    id: int
    updated_at: datetime

class SnippetIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    language: str = "python"
    category: str = "General"
    code: str = ""
class SnippetOut(SnippetIn, ORMModel):
    id: int
    created_at: datetime

class LinkIn(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=4, max_length=1000)
    category: str = "General"
    color: Literal["yellow", "blue", "pink", "green", "purple", "orange"] = "blue"
    environment: Literal["Work", "Personal"] = "Work"
class LinkOut(LinkIn, ORMModel):
    id: int

class SettingIn(BaseModel):
    value: str

class FocusIn(BaseModel):
    duration_minutes: int = Field(ge=1, le=180)
    completed: bool = True
    environment: Literal["Work", "Personal"] = "Work"
