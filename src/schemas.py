"""Pydantic схемүүд: оролтын шалгалт (validation) болон гаралтын формат."""
from datetime import datetime
from enum import Enum
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

from src import config


class Role(str, Enum):
    admin = "admin"
    manager = "manager"
    teacher = "teacher"
    student = "student"


class Day(str, Enum):
    mon = "Даваа"
    tue = "Мягмар"
    wed = "Лхагва"
    thu = "Пүрэв"
    fri = "Баасан"


class ScheduleStatus(str, Enum):
    draft = "draft"
    published = "published"
    cancelled = "cancelled"


def _known_class(v: Optional[str]) -> Optional[str]:
    if not v:
        return None
    if v not in config.CLASSES:
        raise ValueError(f"Анги буруу байна. Боломжит утга: {', '.join(config.CLASSES)}")
    return v


ClassName = Annotated[Optional[str], AfterValidator(_known_class)]
Slot = Field(ge=1, le=8, description="Цагийн дугаар (1–8-р цаг)")


class _Strict(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


# ---------- Auth ----------
class UserCreate(_Strict):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=128)
    full_name: Optional[str] = Field(default=None, max_length=100)
    role: Role = Role.student
    class_name: ClassName = None


class UserUpdate(_Strict):
    full_name: Optional[str] = Field(default=None, max_length=100)
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    role: Optional[Role] = None
    class_name: ClassName = None


class LoginRequest(_Strict):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: Optional[str]
    role: Role
    class_name: Optional[str]


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Room / Subject ----------
class RoomCreate(_Strict):
    name: str = Field(min_length=1, max_length=50)
    capacity: int = Field(gt=0, le=500)
    special_requirement: Optional[str] = Field(default=None, max_length=100)


class RoomUpdate(_Strict):
    name: Optional[str] = Field(default=None, min_length=1, max_length=50)
    capacity: Optional[int] = Field(default=None, gt=0, le=500)
    special_requirement: Optional[str] = Field(default=None, max_length=100)


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    capacity: int
    special_requirement: Optional[str]


class SubjectCreate(_Strict):
    name: str = Field(min_length=1, max_length=100)
    max_students: int = Field(gt=0, le=500)


class SubjectUpdate(_Strict):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    max_students: Optional[int] = Field(default=None, gt=0, le=500)


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    max_students: int


# ---------- Teacher availability ----------
class AvailabilityCreate(_Strict):
    day_of_week: Day
    time_slot: int = Slot


class AvailabilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    teacher_id: int
    day_of_week: str
    time_slot: int


class WorkloadOut(BaseModel):
    teacher_id: int
    teacher_name: str
    lessons: int
    max_lessons: int
    availability: list[AvailabilityOut]


# ---------- Schedule ----------
class ScheduleCreate(_Strict):
    teacher_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)
    room_id: int = Field(gt=0)
    day_of_week: Day
    time_slot: int = Slot
    class_name: ClassName = None  # хоосон = бүх анги


class ScheduleUpdate(_Strict):
    teacher_id: Optional[int] = Field(default=None, gt=0)
    subject_id: Optional[int] = Field(default=None, gt=0)
    room_id: Optional[int] = Field(default=None, gt=0)
    day_of_week: Optional[Day] = None
    time_slot: Optional[int] = Field(default=None, ge=1, le=8)
    class_name: ClassName = None


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    teacher_id: int
    subject_id: int
    room_id: int
    day_of_week: str
    time_slot: int
    class_name: Optional[str]
    status: ScheduleStatus
    teacher_name: Optional[str] = None
    subject_name: Optional[str] = None
    room_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ScheduleCheckOut(BaseModel):
    ok: bool
    status: Optional[int] = None
    detail: Optional[str] = None


# ---------- Student selection / Notification ----------
class SelectionCreate(_Strict):
    subject_id: int = Field(gt=0)
    teacher_id: int = Field(gt=0)


class SelectionUpdate(_Strict):
    teacher_id: int = Field(gt=0)


class SelectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    student_id: int
    subject_id: int
    teacher_id: Optional[int]


class ElectiveTeacherOut(BaseModel):
    teacher_id: int
    teacher_name: str
    times: list[str]
    taken: int


class ElectiveOut(BaseModel):
    subject_id: int
    name: str
    max_students: int  # нэг багшийн бүлгийн суудал
    selected: bool
    teacher_id: Optional[int]  # миний сонгосон багш
    teacher_name: Optional[str]
    teachers: list[ElectiveTeacherOut]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    message: str
    is_read: bool
    created_at: datetime


# ---------- System ----------
class SystemOut(BaseModel):
    database: str
    users: int
    rooms: int
    subjects: int
    schedules: dict[str, int]
    max_teacher_weekly_lessons: int
    jwt_expire_minutes: int
