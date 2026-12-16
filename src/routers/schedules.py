"""/api/schedules — хуваарийн REST CRUD (US-04, US-05, US-09, US-11, US-16). Controller давхарга."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from src.database import get_db
from src.models import User
from src.schemas import Day, ScheduleCheckOut, ScheduleCreate, ScheduleOut, ScheduleStatus, ScheduleUpdate
from src.security import get_current_user, require_roles
from src.services import schedule_service as svc

router = APIRouter(prefix="/api/schedules", tags=["Schedules"])
editor = require_roles("admin", "manager")


@router.get("", response_model=list[ScheduleOut], summary="Хуваарийн жагсаалт (шүүлтүүртэй)")
def list_schedules(day: Optional[Day] = None, teacher_id: Optional[int] = None, room_id: Optional[int] = None,
                   status: Optional[ScheduleStatus] = None, include_cancelled: bool = False,
                   db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    items = svc.list_schedules(db, user, day=day.value if day else None, teacher_id=teacher_id,
                               room_id=room_id, status_filter=status.value if status else None,
                               include_cancelled=include_cancelled)
    return [svc.to_out(s) for s in items]


@router.get("/{schedule_id}", response_model=ScheduleOut, summary="Нэг хуваарийн дэлгэрэнгүй")
def get_schedule(schedule_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    s = svc.get_or_404(db, schedule_id)
    if not svc.can_view(user, s):
        raise HTTPException(status_code=404, detail="Хуваарь олдсонгүй.")
    return svc.to_out(s)


@router.post("", response_model=ScheduleOut, status_code=201,
             summary="US-04/05/09: Хуваарьт хичээл нэмэх (давхцал, ачаалал шалгана)")
def create_schedule(data: ScheduleCreate, db: Session = Depends(get_db), user: User = Depends(editor)):
    return svc.to_out(svc.create_schedule(db, data, user))


@router.post("/check", response_model=ScheduleCheckOut,
             summary="US-05: Хадгалахгүйгээр давхцал, ачаалал урьдчилан шалгах")
def check_schedule(data: ScheduleCreate, exclude_id: Optional[int] = None, db: Session = Depends(get_db),
                   _=Depends(editor)):
    try:
        svc.validate(db, data.model_dump(mode="json"), current=svc.get_or_404(db, exclude_id) if exclude_id else None)
    except HTTPException as e:
        return {"ok": False, "status": e.status_code, "detail": e.detail}
    return {"ok": True}


@router.patch("/{schedule_id}", response_model=ScheduleOut,
              summary="US-03: Хуваарь засах (давхцал дахин шалгаж, багшид мэдэгдэнэ)")
def update_schedule(schedule_id: int, data: ScheduleUpdate, db: Session = Depends(get_db),
                    user: User = Depends(editor)):
    return svc.to_out(svc.update_schedule(db, schedule_id, data, user))


@router.post("/{schedule_id}/publish", response_model=ScheduleOut, summary="US-11: Хуваарь батлах, нийтлэх")
def publish_schedule(schedule_id: int, db: Session = Depends(get_db), _=Depends(require_roles("manager", "admin"))):
    return svc.to_out(svc.publish_schedule(db, schedule_id))


@router.delete("/{schedule_id}", status_code=204, summary="Хуваарь цуцлах (status → cancelled)")
def delete_schedule(schedule_id: int, db: Session = Depends(get_db), _=Depends(editor)):
    svc.cancel_schedule(db, schedule_id)
    return Response(status_code=204)
