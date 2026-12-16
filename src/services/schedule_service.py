"""Хуваарийн бизнес логик (Service давхарга): давхцал, ачаалал, батлах, цуцлах, мэдэгдэл."""
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from src import config
from src.models import Notification, Room, Schedule, Subject, TeacherAvailability, User
from src.schemas import ScheduleCreate, ScheduleUpdate


def _active(db: Session):
    return db.query(Schedule).filter(Schedule.status != "cancelled")


def to_out(s: Schedule) -> dict:
    return {
        "id": s.id, "teacher_id": s.teacher_id, "subject_id": s.subject_id, "room_id": s.room_id,
        "day_of_week": s.day_of_week, "time_slot": s.time_slot, "class_name": s.class_name, "status": s.status,
        "teacher_name": (s.teacher.full_name or s.teacher.username) if s.teacher else None,
        "subject_name": s.subject.name if s.subject else None,
        "room_name": s.room.name if s.room else None,
        "created_at": s.created_at, "updated_at": s.updated_at,
    }


def get_or_404(db: Session, schedule_id: int) -> Schedule:
    s = db.get(Schedule, schedule_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Хуваарь олдсонгүй.")
    return s


def can_view(viewer: User, s: Schedule) -> bool:
    if viewer.role == "student":
        return s.status == "published" and s.class_name in (None, viewer.class_name)
    return viewer.role != "teacher" or s.teacher_id == viewer.id


def list_schedules(db: Session, viewer: User | None, *, day=None, teacher_id=None,
                   room_id=None, status_filter=None, include_cancelled=False):
    q = db.query(Schedule).options(joinedload(Schedule.teacher), joinedload(Schedule.subject),
                                   joinedload(Schedule.room))
    # US-16: сурагч болон нэвтрээгүй хэрэглэгч зөвхөн нийтлэгдсэн хуваарийг харна
    if viewer is None or viewer.role == "student":
        q = q.filter(Schedule.status == "published")
        # Сурагч өөрийн анги болон бүх ангид зориулсан хуваарийг харна
        own = Schedule.class_name.is_(None)
        if viewer is not None and viewer.class_name:
            own = own | (Schedule.class_name == viewer.class_name)
        q = q.filter(own)
    elif viewer.role == "teacher":
        q = q.filter(Schedule.teacher_id == viewer.id)  # US-02: багш өөрийн хуваарь
    if status_filter:
        q = q.filter(Schedule.status == status_filter)
    elif not include_cancelled:
        q = q.filter(Schedule.status != "cancelled")
    if day:
        q = q.filter(Schedule.day_of_week == day)
    if teacher_id:
        q = q.filter(Schedule.teacher_id == teacher_id)
    if room_id:
        q = q.filter(Schedule.room_id == room_id)
    return q.order_by(Schedule.day_of_week, Schedule.time_slot, Schedule.id).all()


def _validate_refs(db: Session, teacher_id: int, subject_id: int, room_id: int):
    teacher = db.get(User, teacher_id)
    if teacher is None or teacher.role != "teacher":
        raise HTTPException(status_code=400, detail=f"teacher_id={teacher_id}: ийм багш бүртгэлгүй байна.")
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(status_code=400, detail=f"subject_id={subject_id}: ийм хичээл бүртгэлгүй байна.")
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status_code=400, detail=f"room_id={room_id}: ийм танхим бүртгэлгүй байна.")
    # US-01/US-10: танхимын багтаамж хичээлийн суудлын тооноос бага байж болохгүй
    if room.capacity < subject.max_students:
        raise HTTPException(
            status_code=400,
            detail=f"'{room.name}' танхим ({room.capacity} суудал) '{subject.name}' хичээлийн "
                   f"{subject.max_students} сурагчийг багтаахгүй.")
    return teacher, subject, room


def check_conflicts(db: Session, teacher_id: int, room_id: int, day: str, slot: int, exclude_id=None):
    """US-05: багш болон танхимын цагийн давхцал. Давхцвал 409 Conflict."""
    base = _active(db).filter(Schedule.day_of_week == day, Schedule.time_slot == slot)
    if exclude_id:
        base = base.filter(Schedule.id != exclude_id)
    if base.filter(Schedule.teacher_id == teacher_id).first():
        raise HTTPException(status_code=409,
                            detail=f"US-05: {day} гарагийн {slot}-р цагт багшийн хуваарь давхцаж байна!")
    if base.filter(Schedule.room_id == room_id).first():
        raise HTTPException(status_code=409,
                            detail=f"US-05: {day} гарагийн {slot}-р цагт танхим аль хэдийн захиалагдсан байна!")


def check_availability(db: Session, teacher_id: int, day: str, slot: int):
    """US-01: багш боломжит цагаа оруулсан бол зөвхөн тэр цагт хуваарь тавина."""
    q = db.query(TeacherAvailability).filter_by(teacher_id=teacher_id)
    if q.count() and not q.filter_by(day_of_week=day, time_slot=slot).first():
        raise HTTPException(status_code=409,
                            detail=f"US-01: Багш {day} гарагийн {slot}-р цагт боломжгүй гэж бүртгүүлсэн.")


def check_workload(db: Session, teacher_id: int, exclude_id=None):
    """US-09: багшийн 7 хоногийн ачааллын хязгаар."""
    q = _active(db).filter(Schedule.teacher_id == teacher_id)
    if exclude_id:
        q = q.filter(Schedule.id != exclude_id)
    if q.count() >= config.MAX_TEACHER_WEEKLY_LESSONS:
        raise HTTPException(
            status_code=422,
            detail=f"US-09: Багшийн 7 хоногийн ачааллын хязгаар ({config.MAX_TEACHER_WEEKLY_LESSONS} цаг) хэтэрсэн байна!")


def _notify(db: Session, user_id: int, message: str):
    db.add(Notification(user_id=user_id, message=message))


def validate(db: Session, v: dict, current: Schedule | None = None):
    """Бүх бизнес дүрэм. current — засаж буй хуваарь (шинээр нэмэхэд None)."""
    exclude_id = current.id if current else None
    _validate_refs(db, v["teacher_id"], v["subject_id"], v["room_id"])
    check_conflicts(db, v["teacher_id"], v["room_id"], v["day_of_week"], v["time_slot"], exclude_id=exclude_id)
    check_availability(db, v["teacher_id"], v["day_of_week"], v["time_slot"])
    if current is None or v["teacher_id"] != current.teacher_id:
        check_workload(db, v["teacher_id"], exclude_id=exclude_id)


def create_schedule(db: Session, data: ScheduleCreate, actor: User) -> Schedule:
    day = data.day_of_week.value
    validate(db, data.model_dump(mode="json"))
    s = Schedule(teacher_id=data.teacher_id, subject_id=data.subject_id, room_id=data.room_id,
                 day_of_week=day, time_slot=data.time_slot, class_name=data.class_name, status="draft", created_by=actor.id)
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


def update_schedule(db: Session, schedule_id: int, data: ScheduleUpdate, actor: User) -> Schedule:
    s = get_or_404(db, schedule_id)
    if s.status == "cancelled":
        raise HTTPException(status_code=409, detail="Цуцлагдсан хуваарийг засах боломжгүй.")
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "class_name" in data.model_fields_set:
        changes["class_name"] = data.class_name  # None = бүх анги
    if not changes:
        raise HTTPException(status_code=400, detail="Шинэчлэх талбар өгөөгүй байна.")
    if "day_of_week" in changes:
        changes["day_of_week"] = changes["day_of_week"].value
    new = {k: changes.get(k, getattr(s, k))
           for k in ("teacher_id", "subject_id", "room_id", "day_of_week", "time_slot", "class_name")}
    validate(db, new, current=s)

    old_teacher, old_when = s.teacher_id, f"{s.day_of_week} гарагийн {s.time_slot}-р цаг"
    for k, v in new.items():
        setattr(s, k, v)
    # US-03: өөрчлөлтийн талаар багшид мэдэгдэл
    new_when = f"{s.day_of_week} гарагийн {s.time_slot}-р цаг"
    _notify(db, s.teacher_id, f"Таны хуваарь өөрчлөгдлөө: {old_when} → {new_when} (хуваарь #{s.id}).")
    if old_teacher != s.teacher_id:
        _notify(db, old_teacher, f"{old_when}-ийн хичээл (хуваарь #{s.id}) өөр багшид шилжлээ.")
    db.commit()
    db.refresh(s)
    return s


def publish_schedule(db: Session, schedule_id: int) -> Schedule:
    """US-11: менежер батлаж нийтэлнэ (draft → published)."""
    s = get_or_404(db, schedule_id)
    if s.status != "draft":
        raise HTTPException(status_code=409, detail=f"Зөвхөн draft төлөвтэй хуваарийг нийтэлнэ (одоо: {s.status}).")
    s.status = "published"
    _notify(db, s.teacher_id, f"{s.day_of_week} гарагийн {s.time_slot}-р цагийн хуваарь (#{s.id}) батлагдлаа.")
    db.commit()
    db.refresh(s)
    return s


def cancel_schedule(db: Session, schedule_id: int) -> None:
    """DELETE = зөөлөн устгал: бичлэгийг устгахгүй, status='cancelled' болгоно (түүх хадгалагдана)."""
    s = get_or_404(db, schedule_id)
    if s.status == "cancelled":
        raise HTTPException(status_code=409, detail="Хуваарь аль хэдийн цуцлагдсан байна.")
    s.status = "cancelled"
    _notify(db, s.teacher_id, f"{s.day_of_week} гарагийн {s.time_slot}-р цагийн хичээл (#{s.id}) цуцлагдлаа.")
    db.commit()
