"""Request bodies (validated by pydantic)."""
import re
from datetime import datetime
from typing import Dict, Optional

from pydantic import BaseModel, Field, field_validator

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _check_email(v: str) -> str:
    v = v.strip().lower()
    if not _EMAIL.match(v):
        raise ValueError("Enter a valid email address")
    return v


class LoginIn(BaseModel):
    email: str
    password: str = Field(min_length=1)
    role: str

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _check_email(v)


class SignupIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str
    password: str = Field(min_length=6, max_length=100)
    semester: int = Field(ge=1, le=8)
    roll_no: str = Field(default="", max_length=30)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _check_email(v)


class UserCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str
    password: str = Field(min_length=6, max_length=100)
    role: str
    semester: Optional[int] = Field(default=None, ge=1, le=8)
    roll_no: str = Field(default="", max_length=30)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _check_email(v)


class UserUpdateIn(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    semester: Optional[int] = Field(default=None, ge=1, le=8)
    roll_no: Optional[str] = None
    active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6, max_length=100)


class SubjectIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    code: str = Field(default="", max_length=20)
    semester: int = Field(ge=1, le=8)
    teacher_id: Optional[str] = None


class SubjectUpdateIn(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    code: Optional[str] = None
    semester: Optional[int] = Field(default=None, ge=1, le=8)
    teacher_id: Optional[str] = None
    unassign: bool = False


class AssignmentIn(BaseModel):
    subject_id: str
    title: str = Field(min_length=3, max_length=140)
    description: str = Field(default="", max_length=4000)
    due_at: datetime
    max_marks: float = Field(default=10, gt=0, le=1000)


class AssignmentUpdateIn(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=140)
    description: Optional[str] = Field(default=None, max_length=4000)
    due_at: Optional[datetime] = None
    max_marks: Optional[float] = Field(default=None, gt=0, le=1000)
    status: Optional[str] = None


class GradeIn(BaseModel):
    marks: float = Field(ge=0)
    feedback: str = Field(default="", max_length=2000)


class AttendanceIn(BaseModel):
    subject_id: str
    date: str
    records: Dict[str, bool]


class ExamIn(BaseModel):
    subject_id: str
    title: str = Field(min_length=2, max_length=80)
    date: str
    start_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    room: str = Field(default="", max_length=40)
    max_marks: float = Field(default=100, gt=0, le=1000)


class MarksIn(BaseModel):
    records: Dict[str, Optional[float]]


class DeclareIn(BaseModel):
    declared: bool = True


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=3, max_length=3000)
    audience: str = "subject"
    semester: Optional[int] = Field(default=None, ge=1, le=8)
    subject_id: Optional[str] = None
