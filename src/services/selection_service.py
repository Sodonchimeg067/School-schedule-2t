"""Сурагчийн хичээл сонголт (US-07) ба суудлын хязгаар (US-10)."""
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models import StudentSelection, Subject


def select_subject(db: Session, student_id: int, subject_id: int) -> StudentSelection:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(status_code=404, detail="Хичээл олдсонгүй.")
    if db.query(StudentSelection).filter_by(student_id=student_id, subject_id=subject_id).first():
        raise HTTPException(status_code=409, detail="Та энэ хичээлийг аль хэдийн сонгосон байна.")
    taken = db.query(StudentSelection).filter_by(subject_id=subject_id).count()
    if taken >= subject.max_students:
        raise HTTPException(status_code=409, detail="US-10: Энэ хичээлийн суудлын дээд хязгаар дүүрсэн байна.")
    sel = StudentSelection(student_id=student_id, subject_id=subject_id)
    db.add(sel)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Та энэ хичээлийг аль хэдийн сонгосон байна.")
    db.refresh(sel)
    return sel


def cancel_selection(db: Session, student_id: int, subject_id: int) -> None:
    sel = db.query(StudentSelection).filter_by(student_id=student_id, subject_id=subject_id).first()
    if sel is None:
        raise HTTPException(status_code=404, detail="Та энэ хичээлийг сонгоогүй байна.")
    db.delete(sel)
    db.commit()
