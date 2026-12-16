"""Өгөгдлийн сангийн холболт (SQLAlchemy). DATABASE_URL-ийг сольход PostgreSQL дээр ажиллана."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from src.config import DATABASE_URL

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args)


@event.listens_for(engine, "connect")
def _enable_sqlite_fk(dbapi_conn, _record):
    # SQLite анхнаасаа гадаад түлхүүрийг шалгадаггүй тул асаана
    if DATABASE_URL.startswith("sqlite"):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Хүсэлт бүрд нэг session нээж, дуусахад хаана (FastAPI dependency)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
