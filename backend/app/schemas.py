from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

def validate_color(value: str) -> str:
    allowed = {"yellow", "blue", "pink", "green", "purple", "orange"}
    if value in allowed or (len(value) == 7 and value.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in value[1:])):
        return value
    raise ValueError("Color must be a supported preset or a six-digit hex value")

class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = ""
    completed: bool = False
    priority: Literal["High", "Medium", "Low"] = "Medium"
    category: str = "Work"
    status: Literal["Todo", "In Progress", "Done"] = "Todo"
    due_at: datetime | None = None
    popup_enabled: bool = False
    subtasks: str = "[]"
    recurrence: Literal["None", "Daily", "Weekly", "Monthly"] = "None"
    color: str = "#3B82F6"
    environment: Literal["Work", "Personal"] = "Work"
    group_name: str = Field(default="", max_length=80)
    @field_validator("color")
    @classmethod
    def clean_color(cls, v): return validate_color(v)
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
    color: str = "#EAB308"
    severity: Literal["Critical", "High", "Medium", "Low"] = "Medium"
    environment: Literal["Work", "Personal"] = "Work"
    @field_validator("color")
    @classmethod
    def clean_color(cls, v): return validate_color(v)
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
    color: str = "#3B82F6"
    environment: Literal["Work", "Personal"] = "Work"
    @field_validator("color")
    @classmethod
    def clean_color(cls, v): return validate_color(v)
class LinkOut(LinkIn, ORMModel):
    id: int

class SettingIn(BaseModel):
    value: str

class FocusIn(BaseModel):
    duration_minutes: int = Field(ge=1, le=180)
    completed: bool = True
    environment: Literal["Work", "Personal"] = "Work"
