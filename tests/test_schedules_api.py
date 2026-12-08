"""Лаб 11, Даалгавар 6: TC-01 … TC-06 ба хуваарийн CRUD-ийн нэмэлт тестүүд."""
import pytest

VALID = {"teacher_id": 3, "subject_id": 1, "room_id": 1, "day_of_week": "Даваа", "time_slot": 1}


def create(client, headers, **over):
    return client.post("/api/schedules", json={**VALID, **over}, headers=headers)


# ---------------- TC-01 … TC-06 ----------------
def test_tc01_valid_post_returns_201(client, auth):
    r = create(client, auth("manager"))
    assert r.status_code == 201
    body = r.json()
    assert body["id"] == 1 and body["status"] == "draft"
    assert body["subject_name"] == "Физик" and body["room_name"] == "201"


@pytest.mark.parametrize("missing", ["teacher_id", "subject_id", "room_id", "day_of_week", "time_slot"])
def test_tc02_missing_required_field_returns_400(client, auth, missing):
    body = {k: v for k, v in VALID.items() if k != missing}
    r = client.post("/api/schedules", json=body, headers=auth("manager"))
    assert r.status_code == 400
    assert r.json()["errors"][0]["field"] == missing


def test_tc03_get_existing_id_returns_200(client, auth):
    create(client, auth("manager"))
    r = client.get("/api/schedules/1", headers=auth("manager"))
    assert r.status_code == 200 and r.json()["id"] == 1


def test_tc04_get_missing_id_returns_404(client, auth):
    r = client.get("/api/schedules/999", headers=auth("manager"))
    assert r.status_code == 404


def test_tc05_valid_patch_returns_200(client, auth):
    create(client, auth("manager"))
    r = client.patch("/api/schedules/1", json={"time_slot": 3}, headers=auth("manager"))
    assert r.status_code == 200 and r.json()["time_slot"] == 3


def test_tc06_delete_returns_204_and_cancels(client, auth):
    create(client, auth("manager"))
    r = client.delete("/api/schedules/1", headers=auth("manager"))
    assert r.status_code == 204
    # Физик устгал биш — cancelled төлөвт шилжинэ
    assert client.get("/api/schedules/1", headers=auth("manager")).json()["status"] == "cancelled"
    assert client.get("/api/schedules", headers=auth("manager")).json() == []


# ---------------- Нэмэлт validation ----------------
@pytest.mark.parametrize("field,value", [("time_slot", 0), ("time_slot", 9), ("day_of_week", "Ням"),
                                         ("teacher_id", -1)])
def test_invalid_values_return_400(client, auth, field, value):
    assert create(client, auth("manager"), **{field: value}).status_code == 400


def test_unknown_teacher_or_non_teacher_user(client, auth):
    assert create(client, auth("manager"), teacher_id=999).status_code == 400
    assert create(client, auth("manager"), teacher_id=6).status_code == 400  # 6 = сурагч


def test_room_too_small_for_subject(client, auth):
    r = create(client, auth("manager"), room_id=3)  # 10 суудалтай танхим, 30 сурагчтай хичээл
    assert r.status_code == 400 and "багтаахгүй" in r.json()["detail"]


def test_patch_empty_body_and_missing_id(client, auth):
    create(client, auth("manager"))
    assert client.patch("/api/schedules/1", json={}, headers=auth("manager")).status_code == 400
    assert client.patch("/api/schedules/999", json={"time_slot": 2}, headers=auth("manager")).status_code == 404


def test_delete_twice_returns_409_and_missing_404(client, auth):
    create(client, auth("manager"))
    client.delete("/api/schedules/1", headers=auth("manager"))
    assert client.delete("/api/schedules/1", headers=auth("manager")).status_code == 409
    assert client.delete("/api/schedules/999", headers=auth("manager")).status_code == 404


# ---------------- Authentication / Authorization ----------------
def test_no_token_returns_401(client, seed):
    assert client.get("/api/schedules").status_code == 401
    assert client.post("/api/schedules", json=VALID).status_code == 401


def test_bad_token_returns_401(client, seed):
    r = client.get("/api/schedules", headers={"Authorization": "Bearer abc.def.ghi"})
    assert r.status_code == 401


@pytest.mark.parametrize("who", ["t1", "s1"])
def test_teacher_and_student_cannot_create_returns_403(client, auth, who):
    assert create(client, auth(who)).status_code == 403
