"""Тохиргоо: орчны хувьсагчаас (.env) уншина. Утга өгөөгүй бол хөгжүүлэлтийн анхны утгыг ашиглана."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./school_schedule.db")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me-in-production-32b")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "120"))
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5500,http://127.0.0.1:5500").split(",")
    if o.strip()
]

# Бизнесийн дүрмийн тогтмол утгууд
MAX_TEACHER_WEEKLY_LESSONS = int(os.getenv("MAX_TEACHER_WEEKLY_LESSONS", "20"))  # US-09
DAYS = ["Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан"]
SLOTS_PER_DAY = 8
CLASSES = [c.strip() for c in os.getenv("CLASSES", "10А,10Б,11А,11Б,12А,12Б").split(",") if c.strip()]
ROLES = ["admin", "manager", "teacher", "student"]
SCHEDULE_STATUSES = ["draft", "published", "cancelled"]
