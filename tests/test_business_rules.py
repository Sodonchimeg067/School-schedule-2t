"""Бизнесийн дүрмүүд: US-03, US-05, US-01, US-09, US-11, US-16, US-07, US-10, US-14, US-15."""
import pytest

VALID = {"teacher_id": 3, "subject_id": 1, "room_id": 1, "day_of_week": "Даваа", "time_slot": 1}


def create(client, headers, **over):
    return client.post("/api/schedules", json={**VALID, **over}, headers=headers)


# ---------- US-14: бүртгэл, нэвтрэлт ----------
def test_register_student_and_login(client, auth):
    r = client.post("/api/auth/register", json={"username": "bold", "password": "pass123"}, headers=auth("admin"))
    assert r.status_code == 201 and r.json()["role"] == "student"
    assert "password" not in r.text and "hashed" not in r.text
    r = client.post("/api/auth/login", json={"username": "bold", "password": "pass123"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_register_duplicate_username_409(client, auth):
    body = {"username": "bold", "password": "pass123"}
    client.post("/api/auth/register", json=body, headers=auth("admin"))
    assert client.post("/api/auth/register", json=body, headers=auth("admin")).status_code == 409


def test_register_short_password_400(client, auth):
    assert client.post("/api/auth/register", json={"username": "bold", "password": "12"}, headers=auth("admin")).status_code == 400


def test_password_is_hashed_with_salt(client, auth, db_session):
    from src.models import User
    for name in ("anu", "tulga"):
        client.post("/api/auth/register", json={"username": name, "password": "samepass"}, headers=auth("admin"))
    db = db_session()
    h1, h2 = [u.hashed_password for u in db.query(User).filter(User.username.in_(["anu", "tulga"]))]
    assert h1.startswith("pbkdf2$") and h1 != h2 and "samepass" not in h1


def test_wrong_password_401(client, seed):
    r = client.post("/api/auth/login", json={"username": "manager", "password": "wrong"})
    assert r.status_code == 401


@pytest.mark.parametrize("role", ["student", "teacher"])
def test_only_admin_can_register(client, auth, role):
    body = {"username": "newuser", "password": "pass1234", "role": role}
    assert client.post("/api/auth/register", json=body).status_code == 401  # өөрөө бүртгүүлэх боломжгүй
    for who in ("manager", "t1", "s1"):
        assert client.post("/api/auth/register", json=body, headers=auth(who)).status_code == 403
    assert client.post("/api/auth/register", json=body, headers=auth("admin")).status_code == 201


# ---------- US-15: танхим, хичээлийн CRUD ----------
def test_room_crud(client, auth):
    h = auth("manager")
    r = client.post("/api/rooms", json={"name": "Хими-лаб", "capacity": 24, "special_requirement": "Лаборатори"}, headers=h)
    assert r.status_code == 201
    rid = r.json()["id"]
    assert client.post("/api/rooms", json={"name": "Хими-лаб", "capacity": 20}, headers=h).status_code == 409
    assert client.patch(f"/api/rooms/{rid}", json={"capacity": 26}, headers=h).json()["capacity"] == 26
    assert client.delete(f"/api/rooms/{rid}", headers=h).status_code == 204
    assert client.get(f"/api/rooms/{rid}", headers=h).status_code == 404


def test_cannot_delete_room_in_use(client, auth):
    create(client, auth("manager"))
    assert client.delete("/api/rooms/1", headers=auth("manager")).status_code == 409


def test_subject_validation(client, auth):
    h = auth("manager")
    assert client.post("/api/subjects", json={"name": "Биологи", "max_students": 0}, headers=h).status_code == 400
    assert client.post("/api/subjects", json={"name": "Физик", "max_students": 20}, headers=h).status_code == 409


# ---------- US-05: давхцал ----------
def test_teacher_conflict_409(client, auth):
    create(client, auth("manager"))
    r = create(client, auth("manager"), room_id=2)
    assert r.status_code == 409 and "багшийн" in r.json()["detail"]


def test_room_conflict_409(client, auth):
    create(client, auth("manager"))
    r = create(client, auth("manager"), teacher_id=4)
    assert r.status_code == 409 and "танхим" in r.json()["detail"]


def test_patch_into_conflict_409(client, auth):
    h = auth("manager")
    create(client, h)
    create(client, h, teacher_id=4, room_id=2, time_slot=2)
    assert client.patch("/api/schedules/2", json={"teacher_id": 3, "time_slot": 1}, headers=h).status_code == 409


def test_cancelled_slot_can_be_reused(client, auth):
    h = auth("manager")
    create(client, h)
    client.delete("/api/schedules/1", headers=h)
    assert create(client, h).status_code == 201


# ---------- US-01: багшийн боломжит цаг ----------
def test_teacher_availability_enforced(client, auth):
    r = client.post("/api/teachers/3/availability", json={"day_of_week": "Мягмар", "time_slot": 2}, headers=auth("t1"))
    assert r.status_code == 201
    assert create(client, auth("manager")).status_code == 409  # Даваа 1 — боломжгүй
    assert create(client, auth("manager"), day_of_week="Мягмар", time_slot=2).status_code == 201


def test_teacher_cannot_set_other_teacher_availability(client, auth):
    r = client.post("/api/teachers/4/availability", json={"day_of_week": "Даваа", "time_slot": 1}, headers=auth("t1"))
    assert r.status_code == 403


# ---------- US-09: ачааллын хязгаар ----------
def test_teacher_workload_limit_422(client, auth):
    h = auth("manager")
    days = ["Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан"]
    for i in range(20):
        r = create(client, h, room_id=1 + i % 2, day_of_week=days[i // 4], time_slot=i % 4 + 1)
        assert r.status_code == 201, r.text
    r = create(client, h, day_of_week="Баасан", time_slot=8)
    assert r.status_code == 422 and "US-09" in r.json()["detail"]


# ---------- US-03: өөрчлөлтийн мэдэгдэл ----------
def test_patch_notifies_teacher(client, auth):
    create(client, auth("manager"))
    client.patch("/api/schedules/1", json={"time_slot": 5}, headers=auth("manager"))
    notes = client.get("/api/notifications/me", headers=auth("t1")).json()
    assert len(notes) == 1 and "5-р цаг" in notes[0]["message"]
    r = client.patch(f"/api/notifications/{notes[0]['id']}/read", headers=auth("t1"))
    assert r.json()["is_read"] is True


# ---------- US-11 / US-16 / US-02: батлах, харагдах байдал ----------
def test_student_sees_only_published(client, auth):
    h = auth("manager")
    create(client, h)
    create(client, h, teacher_id=4, room_id=2, time_slot=2)
    assert client.get("/api/schedules", headers=auth("s1")).json() == []
    assert client.get("/api/schedules/1", headers=auth("s1")).status_code == 404
    r = client.post("/api/schedules/1/publish", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "published"
    items = client.get("/api/schedules", headers=auth("s1")).json()
    assert [s["id"] for s in items] == [1]


def test_publish_twice_409_and_teacher_cannot_publish(client, auth):
    create(client, auth("manager"))
    assert client.post("/api/schedules/1/publish", headers=auth("t1")).status_code == 403
    client.post("/api/schedules/1/publish", headers=auth("manager"))
    assert client.post("/api/schedules/1/publish", headers=auth("manager")).status_code == 409
    assert client.post("/api/schedules/999/publish", headers=auth("manager")).status_code == 404


def test_teacher_sees_own_schedule(client, auth):
    h = auth("manager")
    create(client, h)
    create(client, h, teacher_id=4, room_id=2)
    mine = client.get("/api/schedules", headers=auth("t1")).json()
    assert [s["teacher_id"] for s in mine] == [3]
    assert len(client.get("/api/teachers/4/schedule", headers=h).json()) == 1


# ---------- US-07 / US-10: сурагчийн сонголт ----------
def offer(client, auth, **over):
    """Нийтлэгдсэн хуваарь үүсгэнэ — сурагч зөвхөн үүнээс багшаа сонгоно."""
    r = create(client, auth("manager"), **over)
    assert r.status_code == 201, r.text
    client.post(f"/api/schedules/{r.json()['id']}/publish", headers=auth("manager"))


def test_select_subject_and_seat_limit(client, auth):
    offer(client, auth, subject_id=2)
    assert client.post("/api/selections", json={"subject_id": 2, "teacher_id": 3}, headers=auth("s1")).status_code == 201
    assert client.post("/api/selections", json={"subject_id": 2, "teacher_id": 3}, headers=auth("s1")).status_code == 409  # давхар
    assert client.post("/api/selections", json={"subject_id": 2, "teacher_id": 3}, headers=auth("s2")).status_code == 201
    client.post("/api/auth/register", json={"username": "student3", "password": "pass1234"}, headers=auth("admin"))
    h3 = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"username": "student3", "password": "pass1234"}).json()["access_token"]}
    r = client.post("/api/selections", json={"subject_id": 2, "teacher_id": 3}, headers=h3)
    assert r.status_code == 409 and "US-10" in r.json()["detail"]


def test_select_unknown_subject_404_and_cancel(client, auth):
    offer(client, auth)
    h = auth("s1")
    assert client.post("/api/selections", json={"subject_id": 999, "teacher_id": 3}, headers=h).status_code == 404
    client.post("/api/selections", json={"subject_id": 1, "teacher_id": 3}, headers=h)
    assert client.delete("/api/selections/1", headers=h).status_code == 204
    assert client.delete("/api/selections/1", headers=h).status_code == 404


def test_only_students_select(client, auth):
    assert client.post("/api/selections", json={"subject_id": 1, "teacher_id": 3}, headers=auth("t1")).status_code == 403


def test_cors_allows_frontend_origin(client):
    r = client.options("/api/auth/login", headers={"Origin": "http://localhost:5500",
                                                   "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5500"
    r = client.options("/api/auth/login", headers={"Origin": "http://evil.example",
                                                   "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers
