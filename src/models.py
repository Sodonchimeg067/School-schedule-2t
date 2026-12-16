"""ORM загварууд (Model давхарга). ER диаграм: docs/erd.png"""
from datetime import datetime, timezone

from sqlalchemy import (Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer,
                        String, UniqueConstraint, text)
from sqlalchemy.orm import relationship

from src.database import Base


def _now():
    return datetime.now(timezone.utc)


_DAYS_SQL = "'Даваа','Мягмар','Лхагва','Пүрэв','Баасан'"


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    full_name = Column(String(100), nullable=True)
    hashed_password = Column(String(200), nullable=False)  # US-14: pbkdf2-sha256 + salt
    role = Column(String(20), nullable=False)
    class_name = Column(String(10), nullable=True)  # зөвхөн сурагчид: 11А г.м.
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    __table_args__ = (
        CheckConstraint("role IN ('admin','manager','teacher','student')", name="ck_users_role"),
    )


class Room(Base):
    __tablename__ = "rooms"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)
    capacity = Column(Integer, nullable=False)
    special_requirement = Column(String(100), nullable=True)  # US-01: жишээ нь химийн лаборатори
    __table_args__ = (CheckConstraint("capacity > 0", name="ck_rooms_capacity"),)


class Subject(Base):
    __tablename__ = "subjects"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    max_students = Column(Integer, nullable=False)  # US-10: суудлын дээд хязгаар
    __table_args__ = (CheckConstraint("max_students > 0", name="ck_subjects_max"),)


class TeacherAvailability(Base):
    __tablename__ = "teacher_availabilities"
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    day_of_week = Column(String(10), nullable=False)
    time_slot = Column(Integer, nullable=False)  # US-01: багшийн боломжит цаг
    __table_args__ = (
        UniqueConstraint("teacher_id", "day_of_week", "time_slot", name="uq_availability"),
        CheckConstraint(f"day_of_week IN ({_DAYS_SQL})", name="ck_av_day"),
        CheckConstraint("time_slot BETWEEN 1 AND 8", name="ck_av_slot"),
    )


class Schedule(Base):
    __tablename__ = "schedules"
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False)
    day_of_week = Column(String(10), nullable=False)
    time_slot = Column(Integer, nullable=False)
    class_name = Column(String(10), nullable=True)  # аль ангид зориулсан; NULL = бүх анги
    # US-11, US-16: draft → published (менежер батална); DELETE → cancelled (зөөлөн устгал)
    status = Column(String(20), nullable=False, default="draft", server_default="draft")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    teacher = relationship("User", foreign_keys=[teacher_id])
    subject = relationship("Subject")
    room = relationship("Room")

    __table_args__ = (
        CheckConstraint("status IN ('draft','published','cancelled')", name="ck_schedule_status"),
        CheckConstraint(f"day_of_week IN ({_DAYS_SQL})", name="ck_schedule_day"),
        CheckConstraint("time_slot BETWEEN 1 AND 8", name="ck_schedule_slot"),
        # US-05: идэвхтэй (цуцлагдаагүй) хуваарьт багш, танхим нэг цагт давхцахгүй — DB түвшний хамгаалалт
        Index("uq_teacher_slot_active", "teacher_id", "day_of_week", "time_slot", unique=True,
              sqlite_where=text("status <> 'cancelled'"), postgresql_where=text("status <> 'cancelled'")),
        Index("uq_room_slot_active", "room_id", "day_of_week", "time_slot", unique=True,
              sqlite_where=text("status <> 'cancelled'"), postgresql_where=text("status <> 'cancelled'")),
    )

    @property
    def is_published(self) -> bool:
        return self.status == "published"


class StudentSelection(Base):
    __tablename__ = "student_selections"
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)  # сонгосон багш
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
    __table_args__ = (UniqueConstraint("student_id", "subject_id", name="uq_selection"),)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message = Column(String(300), nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)  # US-03, US-08
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
