"""/api/teachers — багшийн жагсаалт, боломжит цаг (US-01), 7 хоногийн хуваарь (US-02)."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import get_db
from src import config
from src.models import Schedule, TeacherAvailability, User
from src.schemas import AvailabilityCreate, AvailabilityOut, ScheduleOut, UserOut, WorkloadOut
from src.security import get_current_user, require_roles
from src.services import schedule_service

router = APIRouter(prefix="/api/teachers", tags=["Teachers"])


def _teacher_or_404(db, teacher_id):
    t = db.get(User, teacher_id)
    if t is None or t.role != "teacher":
        raise HTTPException(status_code=404, detail="Багш олдсонгүй.")
    return t


def _self_or_editor(user: User, teacher_id: int):
    """Багш зөвхөн өөрийн мэдээлэлд, менежер/админ бүх багшийнхад хандана."""
    if not (user.role in ("admin", "manager") or (user.role == "teacher" and user.id == teacher_id)):
        raise HTTPException(status_code=403, detail="Зөвхөн өөрийн боломжит цаг, хуваарьт хандана.")


@router.get("", response_model=list[UserOut], summary="Багш нарын жагсаалт")
def list_teachers(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return db.query(User).filter_by(role="teacher").order_by(User.id).all()


@router.get("/workload", response_model=list[WorkloadOut],
            summary="US-09: Багш нарын ачаалал, боломжит цаг (менежер, админ)")
def workload(db: Session = Depends(get_db), _=Depends(require_roles("admin", "manager"))):
    result = []
    for t in db.query(User).filter_by(role="teacher").order_by(User.id):
        result.append({
            "teacher_id": t.id, "teacher_name": t.full_name or t.username,
            "lessons": db.query(Schedule).filter(Schedule.teacher_id == t.id, Schedule.status != "cancelled").count(),
            "max_lessons": config.MAX_TEACHER_WEEKLY_LESSONS,
            "availability": db.query(TeacherAvailability).filter_by(teacher_id=t.id).all(),
        })
    return result


@router.post("/{teacher_id}/availability", response_model=AvailabilityOut, status_code=201,
             summary="US-01: Багшийн боломжит цаг оруулах (багш өөрөө эсвэл менежер)")
def add_availability(teacher_id: int, data: AvailabilityCreate, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    _teacher_or_404(db, teacher_id)
    _self_or_editor(user, teacher_id)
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
def list_availability(teacher_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _self_or_editor(user, teacher_id)
    _teacher_or_404(db, teacher_id)
    return db.query(TeacherAvailability).filter_by(teacher_id=teacher_id).all()


@router.delete("/{teacher_id}/availability/{availability_id}", status_code=204, summary="Боломжит цаг хасах")
def delete_availability(teacher_id: int, availability_id: int, db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    _self_or_editor(user, teacher_id)
    av = db.get(TeacherAvailability, availability_id)
    if av is None or av.teacher_id != teacher_id:
        raise HTTPException(status_code=404, detail="Боломжит цаг олдсонгүй.")
    db.delete(av)
    db.commit()
    return Response(status_code=204)


@router.get("/{teacher_id}/schedule", response_model=list[ScheduleOut],
            summary="US-02: Багшийн 7 хоногийн хуваарь")
def teacher_schedule(teacher_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == "teacher":
        _self_or_editor(user, teacher_id)
    _teacher_or_404(db, teacher_id)
    items = schedule_service.list_schedules(db, user, teacher_id=teacher_id)
    return [schedule_service.to_out(s) for s in items]
