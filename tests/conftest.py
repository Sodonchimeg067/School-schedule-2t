import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.main import Base, app, get_db
from src.models import Room, Subject, User
from src.security import hash_password


@pytest.fixture()
def db_session():
    """Тест бүрд цэвэр in-memory өгөгдлийн сан (бодит DB-д нөлөөлөхгүй)."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    yield TestingSession
    engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        db = db_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def seed(db_session):
    """admin, manager, 3 багш (id 3,4,5), 2 сурагч (id 6,7), танхим 1–3, хичээл 1–2."""
    db = db_session()
    for username, role in [("admin", "admin"), ("manager", "manager"), ("t1", "teacher"), ("t2", "teacher"),
                           ("t3", "teacher"), ("s1", "student"), ("s2", "student")]:
        db.add(User(username=username, full_name=username.upper(), role=role, hashed_password=hash_password("pass1234")))
    db.add_all([Room(name="201", capacity=30), Room(name="305", capacity=30), Room(name="Жижиг", capacity=10)])
    db.add_all([Subject(name="Физик", max_students=30), Subject(name="Хими", max_students=2)])
    db.commit()
    db.close()


def _login(client, username):
    r = client.post("/api/auth/login", json={"username": username, "password": "pass1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def auth(client, seed):
    """auth('manager') → Authorization header."""
    cache = {}

    def get(username):
        if username not in cache:
            cache[username] = _login(client, username)
        return cache[username]
    return get
