"""/api/rooms, /api/subjects — танхим, хичээлийн CRUD (US-15, US-01, US-10)."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import get_db
from src.models import Room, Schedule, Subject
from src.schemas import RoomCreate, RoomOut, RoomUpdate, SubjectCreate, SubjectOut, SubjectUpdate
from src.security import get_current_user, require_roles

editor = require_roles("admin", "manager")


def _crud_router(prefix, tag, model, create_schema, update_schema, out_schema, label, fk_field):
    r = APIRouter(prefix=prefix, tags=[tag])

    def _get(db, item_id):
        obj = db.get(model, item_id)
        if obj is None:
            raise HTTPException(status_code=404, detail=f"{label} олдсонгүй.")
        return obj

    def _commit(db, conflict=f"Ийм нэртэй {label.lower()} аль хэдийн байна."):
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail=conflict)

    @r.get("", response_model=list[out_schema], summary=f"{label} жагсаалт")
    def list_items(db: Session = Depends(get_db), _=Depends(get_current_user)):
        return db.query(model).order_by(model.id).all()

    @r.get("/{item_id}", response_model=out_schema, summary=f"Нэг {label.lower()}")
    def get_item(item_id: int, db: Session = Depends(get_db), _=Depends(get_current_user)):
        return _get(db, item_id)

    @r.post("", response_model=out_schema, status_code=201, summary=f"{label} бүртгэх")
    def create_item(data: create_schema, db: Session = Depends(get_db), _=Depends(editor)):
        obj = model(**data.model_dump())
        db.add(obj)
        _commit(db)
        db.refresh(obj)
        return obj

    @r.patch("/{item_id}", response_model=out_schema, summary=f"{label} засах")
    def update_item(item_id: int, data: update_schema, db: Session = Depends(get_db), _=Depends(editor)):
        obj = _get(db, item_id)
        changes = data.model_dump(exclude_unset=True)
        if not changes:
            raise HTTPException(status_code=400, detail="Шинэчлэх талбар өгөөгүй байна.")
        for k, v in changes.items():
            setattr(obj, k, v)
        _commit(db)
        db.refresh(obj)
        return obj

    @r.delete("/{item_id}", status_code=204, summary=f"{label} устгах")
    def delete_item(item_id: int, db: Session = Depends(get_db), _=Depends(editor)):
        obj = _get(db, item_id)
        used = db.query(Schedule).filter(getattr(Schedule, fk_field) == item_id,
                                         Schedule.status != "cancelled").count()
        if used:
            raise HTTPException(status_code=409, detail=f"{label} {used} идэвхтэй хуваарьт ашиглагдаж байгаа тул устгах боломжгүй.")
        db.delete(obj)
        _commit(db, f"{label} цуцлагдсан хуваарийн түүхэнд бүртгэлтэй тул устгах боломжгүй.")
        return Response(status_code=204)

    return r


rooms_router = _crud_router("/api/rooms", "Rooms", Room, RoomCreate, RoomUpdate, RoomOut, "Танхим", "room_id")
subjects_router = _crud_router("/api/subjects", "Subjects", Subject, SubjectCreate, SubjectUpdate, SubjectOut,
                               "Хичээл", "subject_id")
