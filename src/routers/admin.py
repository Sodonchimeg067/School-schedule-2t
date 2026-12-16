"""/api/users, /api/system — хэрэглэгч, эрх, системийн төлөв. Зөвхөн admin."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from src import config
from src.database import get_db
from src.models import Room, Schedule, StudentSelection, Subject, User
from src.schemas import SystemOut, UserOut, UserUpdate
from src.security import hash_password, require_roles

users_router = APIRouter(prefix="/api/users", tags=["Users (admin)"])
system_router = APIRouter(prefix="/api/system", tags=["System"])
admin_only = require_roles("admin")


def _get(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Хэрэглэгч олдсонгүй.")
    return user


@users_router.get("", response_model=list[UserOut], summary="Бүх хэрэглэгч")
def list_users(db: Session = Depends(get_db), _=Depends(admin_only)):
    return db.query(User).order_by(User.id).all()


@users_router.patch("/{user_id}", response_model=UserOut, summary="Нэр, эрх, нууц үг өөрчлөх")
def update_user(user_id: int, data: UserUpdate, db: Session = Depends(get_db), actor: User = Depends(admin_only)):
    user = _get(db, user_id)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "class_name" in data.model_fields_set:
        changes["class_name"] = data.class_name  # None = ангигүй болгох
    if not changes:
        raise HTTPException(status_code=400, detail="Шинэчлэх талбар өгөөгүй байна.")
    if "role" in changes and changes["role"].value != user.role:
        if user.id == actor.id:  # систем админгүй үлдэхээс хамгаална
            raise HTTPException(status_code=409, detail="Өөрийн эрхийг өөрчлөх боломжгүй.")
        if user.role == "teacher" and db.query(Schedule).filter(
                Schedule.teacher_id == user.id, Schedule.status != "cancelled").count():
            raise HTTPException(status_code=409, detail="Идэвхтэй хуваарьтай багшийн эрхийг өөрчлөх боломжгүй.")
        if user.role == "student":  # сурагч биш болсон хүн суудал эзлэхгүй
            db.query(StudentSelection).filter_by(student_id=user.id).delete()
        user.role = changes["role"].value
    if "full_name" in changes:
        user.full_name = changes["full_name"]
    if "class_name" in changes:
        user.class_name = changes["class_name"]
    if user.role != "student":
        user.class_name = None
    if "password" in changes:
        user.hashed_password = hash_password(changes["password"])
    db.commit()
    db.refresh(user)
    return user


@users_router.delete("/{user_id}", status_code=204, summary="Хэрэглэгч устгах")
def delete_user(user_id: int, db: Session = Depends(get_db), actor: User = Depends(admin_only)):
    user = _get(db, user_id)
    if user.id == actor.id:
        raise HTTPException(status_code=409, detail="Өөрийгөө устгах боломжгүй.")
    if db.query(Schedule).filter_by(teacher_id=user.id).count():
        raise HTTPException(status_code=409, detail="Хуваарийн бүртгэлтэй (цуцлагдсаныг оруулаад) багшийг устгах боломжгүй.")
    db.query(Schedule).filter_by(created_by=user.id).update({"created_by": None})
    db.delete(user)
    db.commit()
    return Response(status_code=204)


@system_router.get("", response_model=SystemOut, summary="Системийн төлөв, тохиргоо")
def system_status(db: Session = Depends(get_db), _=Depends(admin_only)):
    db.execute(text("SELECT 1"))
    return {
        "database": db.get_bind().dialect.name,
        "users": db.query(User).count(), "rooms": db.query(Room).count(), "subjects": db.query(Subject).count(),
        "schedules": {s: db.query(Schedule).filter_by(status=s).count() for s in config.SCHEDULE_STATUSES},
        "max_teacher_weekly_lessons": config.MAX_TEACHER_WEEKLY_LESSONS,
        "jwt_expire_minutes": config.JWT_EXPIRE_MINUTES,
    }
