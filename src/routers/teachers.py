"""/api/teachers — багшийн жагсаалт, боломжит цаг (US-01), 7 хоногийн хуваарь (US-02)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import get_db
from src.models import TeacherAvailability, User
from src.schemas import AvailabilityCreate, AvailabilityOut, ScheduleOut, UserOut
from src.security import get_current_user
from src.services import schedule_service

router = APIRouter(prefix="/api/teachers", tags=["Teachers"])


def _teacher_or_404(db, teacher_id):
    t = db.get(User, teacher_id)
    if t is None or t.role != "teacher":
        raise HTTPException(status_code=404, detail="Багш олдсонгүй.")
    return t


@router.get("", response_model=list[UserOut], summary="Багш нарын жагсаалт")
def list_teachers(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return db.query(User).filter_by(role="teacher").order_by(User.id).all()


@router.post("/{teacher_id}/availability", response_model=AvailabilityOut, status_code=201,
             summary="US-01: Багшийн боломжит цаг оруулах (багш өөрөө эсвэл менежер)")
def add_availability(teacher_id: int, data: AvailabilityCreate, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    _teacher_or_404(db, teacher_id)
    if not (user.id == teacher_id or user.role in ("admin", "manager")):
        raise HTTPException(status_code=403, detail="Зөвхөн өөрийн боломжит цагийг оруулна.")
    av = TeacherAvailability(teacher_id=teacher_id, day_of_week=data.day_of_week.value, time_slot=data.time_slot)
    db.add(av)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Энэ цаг аль хэдийн бүртгэгдсэн байна.")
    db.refresh(av)
    return av


@router.get("/{teacher_id}/availability", response_model=list[AvailabilityOut], summary="Багшийн боломжит цагууд")
def list_availability(teacher_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
    _teacher_or_404(db, teacher_id)
    return db.query(TeacherAvailability).filter_by(teacher_id=teacher_id).all()


@router.get("/{teacher_id}/schedule", response_model=list[ScheduleOut],
            summary="US-02: Багшийн 7 хоногийн хуваарь")
def teacher_schedule(teacher_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _teacher_or_404(db, teacher_id)
    items = schedule_service.list_schedules(db, user, teacher_id=teacher_id)
    return [schedule_service.to_out(s) for s in items]
