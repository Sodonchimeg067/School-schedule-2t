"""Сурагчийн хичээл, багш сонголт (US-07) ба суудлын хязгаар (US-10)."""
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src import config
from src.models import StudentSelection, Subject, User
from src.services.schedule_service import list_schedules


def _offers(db: Session, student: User) -> dict[int, dict[int, list]]:
    """Сурагчид харагдах нийтлэгдсэн хуваариас: {subject_id: {teacher_id: [хуваарь, ...]}}"""
    offers: dict[int, dict[int, list]] = {}
    for s in sorted(list_schedules(db, student), key=lambda s: (config.DAYS.index(s.day_of_week), s.time_slot)):
        offers.setdefault(s.subject_id, {}).setdefault(s.teacher_id, []).append(s)
    return offers


def _taken(db: Session, subject_id: int, teacher_id: int) -> int:
    return db.query(StudentSelection).filter_by(subject_id=subject_id, teacher_id=teacher_id).count()


def list_electives(db: Session, student: User) -> list[dict]:
    offers = _offers(db, student)
    mine = {x.subject_id: x for x in db.query(StudentSelection).filter_by(student_id=student.id)}
    result = []
    for subject in db.query(Subject).order_by(Subject.id):
        sel = mine.get(subject.id)
        teacher = db.get(User, sel.teacher_id) if sel and sel.teacher_id else None
        result.append({
            "subject_id": subject.id, "name": subject.name, "max_students": subject.max_students,
            "selected": sel is not None,
            "teacher_id": teacher.id if teacher else None,
            "teacher_name": (teacher.full_name or teacher.username) if teacher else None,
            "teachers": [{
                "teacher_id": tid, "teacher_name": items[0].teacher.full_name or items[0].teacher.username,
                "times": [f"{s.day_of_week} {s.time_slot}-р цаг" for s in items],
                "taken": _taken(db, subject.id, tid),
            } for tid, items in offers.get(subject.id, {}).items()],
        })
    return result


def _check_teacher(db: Session, student: User, subject_id: int, teacher_id: int) -> None:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail="Хичээл олдсонгүй.")
    if teacher_id not in _offers(db, student).get(subject_id, {}):
        raise HTTPException(status_code=400, detail="Энэ багшийн тухайн хичээлийн нийтлэгдсэн хуваарь танд алга.")
    # US-10: хязгаар нь багш тус бүрийн бүлэгт үйлчилнэ (танхимын багтаамжийг мөн ингэж шалгадаг)
    if _taken(db, subject_id, teacher_id) >= subject.max_students:
        raise HTTPException(status_code=409, detail="US-10: Энэ багшийн бүлгийн суудал дүүрсэн байна.")


def select_subject(db: Session, student: User, subject_id: int, teacher_id: int) -> StudentSelection:
    if db.query(StudentSelection).filter_by(student_id=student.id, subject_id=subject_id).first():
        raise HTTPException(status_code=409, detail="Та энэ хичээлийг аль хэдийн сонгосон байна.")
    _check_teacher(db, student, subject_id, teacher_id)
    sel = StudentSelection(student_id=student.id, subject_id=subject_id, teacher_id=teacher_id)
    db.add(sel)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Та энэ хичээлийг аль хэдийн сонгосон байна.")
    db.refresh(sel)
    return sel


def change_teacher(db: Session, student: User, subject_id: int, teacher_id: int) -> StudentSelection:
    sel = db.query(StudentSelection).filter_by(student_id=student.id, subject_id=subject_id).first()
    if sel is None:
        raise HTTPException(status_code=404, detail="Та энэ хичээлийг сонгоогүй байна.")
    if sel.teacher_id == teacher_id:
        raise HTTPException(status_code=409, detail="Та энэ багшийг аль хэдийн сонгосон байна.")
    _check_teacher(db, student, subject_id, teacher_id)
    sel.teacher_id = teacher_id
    db.commit()
    db.refresh(sel)
    return sel


def cancel_selection(db: Session, student_id: int, subject_id: int) -> None:
    sel = db.query(StudentSelection).filter_by(student_id=student_id, subject_id=subject_id).first()
    if sel is None:
        raise HTTPException(status_code=404, detail="Та энэ хичээлийг сонгоогүй байна.")
    db.delete(sel)
    db.commit()
