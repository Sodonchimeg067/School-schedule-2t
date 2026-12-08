"""Pydantic схемүүд: оролтын шалгалт (validation) болон гаралтын формат."""
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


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


class LoginRequest(_Strict):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: Optional[str]
    role: Role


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


# ---------- Schedule ----------
class ScheduleCreate(_Strict):
    teacher_id: int = Field(gt=0)
    subject_id: int = Field(gt=0)
    room_id: int = Field(gt=0)
    day_of_week: Day
    time_slot: int = Slot


class ScheduleUpdate(_Strict):
    teacher_id: Optional[int] = Field(default=None, gt=0)
    subject_id: Optional[int] = Field(default=None, gt=0)
    room_id: Optional[int] = Field(default=None, gt=0)
    day_of_week: Optional[Day] = None
    time_slot: Optional[int] = Field(default=None, ge=1, le=8)


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    teacher_id: int
    subject_id: int
    room_id: int
    day_of_week: str
    time_slot: int
    status: ScheduleStatus
    teacher_name: Optional[str] = None
    subject_name: Optional[str] = None
    room_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---------- Student selection / Notification ----------
class SelectionCreate(_Strict):
    subject_id: int = Field(gt=0)


class SelectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    student_id: int
    subject_id: int


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    message: str
    is_read: bool
    created_at: datetime
