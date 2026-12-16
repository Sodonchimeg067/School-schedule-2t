"""ЕБС-ийн ахлах ангийн сонгон суралцах хичээлийн хуваарь боловсруулах систем — FastAPI backend.

Давхаргууд:  routers/ (controller) → services/ (бизнес логик) → models.py (ORM) → database.py (DB)
Ажиллуулах:  uvicorn src.main:app --reload   →  http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src import config
from src.database import Base, SessionLocal, engine, get_db  # noqa: F401  (tests-д ашиглана)
from src.routers import admin, auth, catalog, schedules, students, teachers

@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)  # хүснэгт байхгүй бол үүсгэнэ
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Ахлах ангийн сонгон суралцах хичээлийн хуваарь боловсруулах систем",
    version="2.0 (Лаб 11)",
)

# Frontend өөр порт дээр ажилладаг тул зөвшөөрөгдсөн origin-ийг тодорхой заана
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    """Оролтын алдааг нэгдсэн форматаар 400 Bad Request болгон буцаана."""
    errors = [{"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]}
              for e in exc.errors()]
    return JSONResponse(status_code=400, content={"detail": "Оролтын өгөгдөл буруу байна.", "errors": errors})


@app.get("/api/health", tags=["System"], summary="Серверийн төлөв")
def health():
    return {"status": "ok"}


for r in (auth.router, admin.users_router, admin.system_router, catalog.rooms_router, catalog.subjects_router, teachers.router,
          schedules.router, students.selections_router, students.notifications_router):
    app.include_router(r)
