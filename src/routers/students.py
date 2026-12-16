"""/api/selections, /api/notifications — сурагчийн сонголт (US-07, US-10), мэдэгдэл (US-03, US-08)."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from src.database import get_db
from src.models import Notification, StudentSelection, User
from src.schemas import ElectiveOut, NotificationOut, SelectionCreate, SelectionOut, SelectionUpdate
from src.security import get_current_user, require_roles
from src.services import selection_service

selections_router = APIRouter(prefix="/api/selections", tags=["Student selections"])
notifications_router = APIRouter(prefix="/api/notifications", tags=["Notifications"])
student_only = require_roles("student")


@selections_router.get("/me", response_model=list[SelectionOut], summary="Миний сонгосон хичээлүүд")
def my_selections(db: Session = Depends(get_db), user: User = Depends(student_only)):
    return db.query(StudentSelection).filter_by(student_id=user.id).all()


@selections_router.get("/subjects", response_model=list[ElectiveOut],
                       summary="US-07/US-10: Сонгож болох хичээл, багш нар, суудлын дүүргэлт")
def electives(db: Session = Depends(get_db), user: User = Depends(student_only)):
    return selection_service.list_electives(db, user)


@selections_router.post("", response_model=SelectionOut, status_code=201,
                        summary="US-07/US-10: Сонгон хичээл, багшаа сонгох (суудлын хязгаар шалгана)")
def select(data: SelectionCreate, db: Session = Depends(get_db), user: User = Depends(student_only)):
    return selection_service.select_subject(db, user, data.subject_id, data.teacher_id)


@selections_router.patch("/{subject_id}", response_model=SelectionOut, summary="Сонгосон хичээлийн багшаа солих")
def change_teacher(subject_id: int, data: SelectionUpdate, db: Session = Depends(get_db),
                   user: User = Depends(student_only)):
    return selection_service.change_teacher(db, user, subject_id, data.teacher_id)


@selections_router.delete("/{subject_id}", status_code=204, summary="US-07: Сонголтоо цуцлах")
def cancel(subject_id: int, db: Session = Depends(get_db), user: User = Depends(student_only)):
    selection_service.cancel_selection(db, user.id, subject_id)
    return Response(status_code=204)


@notifications_router.get("/me", response_model=list[NotificationOut], summary="US-03/US-08: Миний мэдэгдлүүд")
def my_notifications(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (db.query(Notification).filter_by(user_id=user.id)
            .order_by(Notification.created_at.desc(), Notification.id.desc()).all())


@notifications_router.patch("/{notification_id}/read", response_model=NotificationOut, summary="Мэдэгдэл уншсан болгох")
def mark_read(notification_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="Мэдэгдэл олдсонгүй.")
    n.is_read = True
    db.commit()
    db.refresh(n)
    return n
