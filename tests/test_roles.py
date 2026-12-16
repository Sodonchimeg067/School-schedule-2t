"""Эрх тус бүрийн зөвшөөрөл: admin, manager, teacher, student."""
import pytest

VALID = {"teacher_id": 3, "subject_id": 1, "room_id": 1, "day_of_week": "Даваа", "time_slot": 1}


def create(client, headers, **over):
    return client.post("/api/schedules", json={**VALID, **over}, headers=headers)


# ---------- Admin: хэрэглэгч удирдах ----------
@pytest.mark.parametrize("who", ["manager", "t1", "s1"])
def test_only_admin_manages_users_and_system(client, auth, who):
    h = auth(who)
    assert client.get("/api/users", headers=h).status_code == 403
    assert client.patch("/api/users/7", json={"role": "admin"}, headers=h).status_code == 403
    assert client.delete("/api/users/7", headers=h).status_code == 403
    assert client.get("/api/system", headers=h).status_code == 403


def test_users_require_login(client, seed):
    assert client.get("/api/users").status_code == 401


def test_admin_changes_role_name_and_password(client, auth):
    h = auth("admin")
    assert len(client.get("/api/users", headers=h).json()) == 7
    r = client.patch("/api/users/7", json={"role": "manager", "full_name": "Шинэ", "password": "newpass1"}, headers=h)
    assert r.status_code == 200 and r.json()["role"] == "manager" and r.json()["full_name"] == "Шинэ"
    r = client.post("/api/auth/login", json={"username": "s2", "password": "newpass1"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "manager"
    assert client.patch("/api/users/7", json={}, headers=h).status_code == 400
    assert client.patch("/api/users/999", json={"role": "student"}, headers=h).status_code == 404


def test_admin_cannot_remove_self(client, auth):
    h = auth("admin")
    assert client.delete("/api/users/1", headers=h).status_code == 409
    assert client.patch("/api/users/1", json={"role": "student"}, headers=h).status_code == 409


def test_delete_user_rules(client, auth):
    h = auth("admin")
    create(client, auth("manager"))
    assert client.delete("/api/users/3", headers=h).status_code == 409  # хуваарьтай багш
    assert client.patch("/api/users/3", json={"role": "student"}, headers=h).status_code == 409
    assert client.delete("/api/users/2", headers=h).status_code == 204  # хуваарь үүсгэсэн менежер
    assert client.get("/api/schedules/1", headers=h).status_code == 200
    assert client.get("/api/schedules", headers=auth("manager")).status_code == 401  # хуучин token


def test_old_token_does_not_match_new_user_with_reused_id(client, auth):
    old = auth("s2")
    client.delete("/api/users/7", headers=auth("admin"))
    r = client.post("/api/auth/register", json={"username": "boss", "password": "pass1234", "role": "admin"},
                    headers=auth("admin"))
    assert r.json()["id"] == 7
    assert client.get("/api/auth/me", headers=old).status_code == 401


def offer(client, auth, **over):
    r = create(client, auth("manager"), **over)
    assert r.status_code == 201, r.text
    client.post(f"/api/schedules/{r.json()['id']}/publish", headers=auth("manager"))
    return r.json()["id"]


def test_role_change_frees_student_seat(client, auth):
    offer(client, auth)
    client.post("/api/selections", json={"subject_id": 1, "teacher_id": 3}, headers=auth("s1"))
    client.patch("/api/users/6", json={"role": "teacher"}, headers=auth("admin"))
    assert client.get("/api/selections/subjects", headers=auth("s2")).json()[0]["teachers"][0]["taken"] == 0


def test_system_status(client, auth):
    create(client, auth("admin"))
    body = client.get("/api/system", headers=auth("admin")).json()
    assert body["users"] == 7 and body["schedules"] == {"draft": 1, "published": 0, "cancelled": 0}


# ---------- Manager ----------
@pytest.mark.parametrize("who", ["admin", "manager"])
def test_editors_see_all_statuses(client, auth, who):
    h = auth(who)
    for slot in (1, 2, 3):
        create(client, h, time_slot=slot)
    client.post("/api/schedules/2/publish", headers=h)
    client.delete("/api/schedules/3", headers=h)
    items = client.get("/api/schedules?include_cancelled=true", headers=h).json()
    assert {s["status"] for s in items} == {"draft", "published", "cancelled"}


def test_check_warns_without_saving(client, auth):
    h = auth("manager")
    assert client.post("/api/schedules/check", json=VALID, headers=h).json()["ok"] is True
    assert client.get("/api/schedules", headers=h).json() == []
    create(client, h)
    r = client.post("/api/schedules/check", json={**VALID, "room_id": 2}, headers=h).json()
    assert r["ok"] is False and r["status"] == 409
    assert client.post("/api/schedules/check?exclude_id=1", json=VALID, headers=h).json()["ok"] is True
    assert client.post("/api/schedules/check", json=VALID, headers=auth("t1")).status_code == 403


def test_workload(client, auth):
    create(client, auth("manager"))
    rows = client.get("/api/teachers/workload", headers=auth("manager")).json()
    assert [r["lessons"] for r in rows] == [1, 0, 0] and rows[0]["max_lessons"] == 20
    for who in ("t1", "s1"):
        assert client.get("/api/teachers/workload", headers=auth(who)).status_code == 403


# ---------- Teacher ----------
def test_teacher_edits_own_availability(client, auth):
    h, body = auth("t1"), {"day_of_week": "Даваа", "time_slot": 1}
    av = client.post("/api/teachers/3/availability", json=body, headers=h).json()
    assert client.post("/api/teachers/3/availability", json=body, headers=h).status_code == 409
    assert client.delete(f"/api/teachers/3/availability/{av['id']}", headers=auth("t2")).status_code == 403
    assert client.delete(f"/api/teachers/4/availability/{av['id']}", headers=auth("t2")).status_code == 404
    assert client.delete(f"/api/teachers/3/availability/{av['id']}", headers=h).status_code == 204
    assert client.get("/api/teachers/3/availability", headers=h).json() == []


def test_teacher_cannot_see_other_teachers(client, auth):
    create(client, auth("manager"), teacher_id=4)
    h = auth("t1")
    assert client.get("/api/teachers/4/availability", headers=h).status_code == 403
    assert client.get("/api/teachers/4/schedule", headers=h).status_code == 403
    assert client.get("/api/schedules?teacher_id=4", headers=h).json() == []
    assert client.get("/api/schedules/1", headers=h).status_code == 404


# ---------- Student ----------
def test_student_cannot_see_availability(client, auth):
    assert client.get("/api/teachers/3/availability", headers=auth("s1")).status_code == 403


def test_student_cannot_change_schedules(client, auth):
    create(client, auth("manager"))
    h = auth("s1")
    assert client.patch("/api/schedules/1", json={"time_slot": 2}, headers=h).status_code == 403
    assert client.delete("/api/schedules/1", headers=h).status_code == 403
    assert client.post("/api/schedules/1/publish", headers=h).status_code == 403
    client.delete("/api/schedules/1", headers=auth("manager"))
    assert client.get("/api/schedules?status=cancelled", headers=h).json() == []


def test_student_electives(client, auth):
    offer(client, auth, subject_id=2)
    client.post("/api/selections", json={"subject_id": 2, "teacher_id": 3}, headers=auth("s1"))
    row = client.get("/api/selections/subjects", headers=auth("s1")).json()[1]
    assert (row["max_students"], row["selected"], row["teacher_id"], row["teacher_name"]) == (2, True, 3, "T1")
    assert row["teachers"] == [{"teacher_id": 3, "teacher_name": "T1", "times": ["Даваа 1-р цаг"], "taken": 1}]
    assert client.get("/api/selections/subjects", headers=auth("s2")).json()[1]["selected"] is False
    assert client.get("/api/selections/subjects", headers=auth("manager")).status_code == 403


# ---------- Анги ----------
def _student(client, auth, username, class_name):
    r = client.post("/api/auth/register", json={"username": username, "password": "pass1234", "class_name": class_name},
                    headers=auth("admin"))
    assert r.status_code == 201, r.text
    r = client.post("/api/auth/login", json={"username": username, "password": "pass1234"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_student_sees_only_own_class(client, auth):
    h = auth("manager")
    for slot, cls in ((1, "11А"), (2, "11Б"), (3, None)):
        assert create(client, h, time_slot=slot, class_name=cls).status_code == 201
        client.post(f"/api/schedules/{slot}/publish", headers=h)
    create(client, h, time_slot=4, class_name="11А")  # ноорог
    a = _student(client, auth, "stu_a", "11А")
    assert [s["id"] for s in client.get("/api/schedules", headers=a).json()] == [1, 3]
    assert client.get("/api/schedules/1", headers=a).status_code == 200
    assert client.get("/api/schedules/2", headers=a).status_code == 404
    assert [s["id"] for s in client.get("/api/teachers/3/schedule", headers=a).json()] == [1, 3]
    # ангигүй сурагч зөвхөн бүх ангид зориулсныг харна
    assert [s["id"] for s in client.get("/api/schedules", headers=auth("s1")).json()] == [3]


def test_schedule_class_can_be_changed_and_cleared(client, auth):
    h = auth("manager")
    create(client, h, class_name="11А")
    assert client.patch("/api/schedules/1", json={"time_slot": 2}, headers=h).json()["class_name"] == "11А"
    assert client.patch("/api/schedules/1", json={"class_name": "11Б"}, headers=h).json()["class_name"] == "11Б"
    assert client.patch("/api/schedules/1", json={"class_name": None}, headers=h).json()["class_name"] is None


def test_unknown_class_400(client, auth):
    assert create(client, auth("manager"), class_name="99Я").status_code == 400
    r = client.post("/api/auth/register", json={"username": "bold", "password": "pass1234", "class_name": "11A"},
                    headers=auth("admin"))
    assert r.status_code == 400  # латин A


def test_class_list_requires_login(client, auth):
    assert client.get("/api/auth/classes").status_code == 401
    assert "11А" in client.get("/api/auth/classes", headers=auth("s1")).json()


def test_admin_assigns_class(client, auth):
    h = auth("admin")
    assert client.patch("/api/users/6", json={"class_name": "12Б"}, headers=h).json()["class_name"] == "12Б"
    assert client.patch("/api/users/6", json={"full_name": "Ану"}, headers=h).json()["class_name"] == "12Б"
    assert client.patch("/api/users/6", json={"class_name": None}, headers=h).json()["class_name"] is None


def test_only_students_have_class(client, auth):
    h = auth("admin")
    client.patch("/api/users/6", json={"class_name": "12Б"}, headers=h)
    assert client.patch("/api/users/6", json={"role": "teacher"}, headers=h).json()["class_name"] is None
    assert client.patch("/api/users/3", json={"class_name": "12Б"}, headers=h).json()["class_name"] is None


# ---------- Сурагч багшаа сонгох ----------
def pick(client, h, teacher_id, subject_id=2):
    return client.post("/api/selections", json={"subject_id": subject_id, "teacher_id": teacher_id}, headers=h)


def test_student_must_pick_teacher_with_published_schedule(client, auth):
    h = auth("s1")
    assert client.post("/api/selections", json={"subject_id": 2}, headers=h).status_code == 400
    create(client, auth("manager"), subject_id=2)  # ноорог
    assert pick(client, h, 3).status_code == 400
    offer(client, auth, subject_id=2, teacher_id=4, room_id=2)
    assert pick(client, h, 5).status_code == 400
    r = pick(client, h, 4)
    assert r.status_code == 201 and r.json()["teacher_id"] == 4


def test_student_cannot_pick_teacher_of_other_class(client, auth):
    offer(client, auth, subject_id=2, class_name="11Б")
    a = _student(client, auth, "stu_a", "11А")
    assert client.get("/api/selections/subjects", headers=a).json()[1]["teachers"] == []
    assert pick(client, a, 3).status_code == 400
    assert pick(client, _student(client, auth, "stu_b", "11Б"), 3).status_code == 201


def test_seat_limit_is_per_teacher_and_switching(client, auth):
    offer(client, auth, subject_id=2)
    offer(client, auth, subject_id=2, teacher_id=4, room_id=2)
    third = _student(client, auth, "stu_c", "11А")
    assert pick(client, auth("s1"), 3).status_code == 201
    assert pick(client, auth("s2"), 3).status_code == 201
    assert pick(client, third, 3).status_code == 409  # Хими: 2 суудал
    assert pick(client, third, 4).status_code == 201

    def switch(h, tid):
        return client.patch("/api/selections/2", json={"teacher_id": tid}, headers=h)
    assert switch(third, 3).status_code == 409  # дүүрэн
    assert switch(third, 4).status_code == 409  # ижил багш
    assert switch(auth("s1"), 4).json()["teacher_id"] == 4
    assert switch(third, 3).status_code == 200  # суудал суларсан
    assert client.patch("/api/selections/1", json={"teacher_id": 3}, headers=third).status_code == 404


def test_selection_survives_cancelled_schedule(client, auth):
    sid = offer(client, auth, subject_id=2)
    pick(client, auth("s1"), 3)
    client.delete(f"/api/schedules/{sid}", headers=auth("manager"))
    row = client.get("/api/selections/subjects", headers=auth("s1")).json()[1]
    assert row["selected"] and row["teacher_name"] == "T1" and row["teachers"] == []
