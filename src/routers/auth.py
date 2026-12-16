"""/api/auth — нэвтрэх, хэрэглэгч бүртгэх (зөвхөн admin) (US-06, US-14)."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src import config
from src.database import get_db
from src.models import User
from src.schemas import LoginRequest, TokenOut, UserCreate, UserOut
from src.security import create_access_token, get_current_user, hash_password, require_roles, verify_password

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.get("/classes", response_model=list[str], summary="Ангиудын жагсаалт")
def classes(_=Depends(get_current_user)):
    return config.CLASSES


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED,
             summary="Хэрэглэгч бүртгэх (зөвхөн admin)")
def register(data: UserCreate, db: Session = Depends(get_db), _=Depends(require_roles("admin"))):
    user = User(username=data.username, full_name=data.full_name,
                hashed_password=hash_password(data.password), role=data.role.value,
                class_name=data.class_name if data.role.value == "student" else None)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Энэ хэрэглэгчийн нэр аль хэдийн бүртгэгдсэн байна.")
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenOut, summary="Нэвтрэх → JWT access token")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(username=data.username).first()
    if user is None or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Нэвтрэх нэр эсвэл нууц үг буруу байна.")
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": user}


@router.get("/me", response_model=UserOut, summary="Нэвтэрсэн хэрэглэгчийн мэдээлэл")
def me(user: User = Depends(get_current_user)):
    return user
