"""Жишээ өгөгдөл оруулах: python -m src.seed  (бүх хэрэглэгчийн нууц үг: pass1234)"""
from src.database import Base, SessionLocal, engine
from src.models import Room, Subject, TeacherAvailability, User
from src.security import hash_password

USERS = [
    ("admin", "Систем админ", "admin"),
    ("manager", "Сургалтын менежер Д. Оюун", "manager"),
    ("t_bat", "Б. Бат (Физик)", "teacher"),
    ("t_saraa", "Г. Сараа (Хими)", "teacher"),
    ("t_temuujin", "Э. Тэмүүжин (Мэдээлэл зүй)", "teacher"),
    ("s_anu", "Ану", "student"),
    ("s_tulga", "Тулга", "student"),
]
STUDENT_CLASSES = {"s_anu": "11А", "s_tulga": "11Б"}
ROOMS = [("201", 30, None), ("305", 32, None), ("Хими-лаб", 24, "Химийн лаборатори"),
         ("Комп-1", 25, "Компьютерийн анги")]
SUBJECTS = [("Физик (гүнзгийрүүлсэн)", 30), ("Хими (гүнзгийрүүлсэн)", 24),
            ("Програмчлал", 25), ("Англи хэл (IELTS)", 30)]


def run():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    for username, name, role in USERS:
        db.add(User(username=username, full_name=name, role=role, class_name=STUDENT_CLASSES.get(username),
                    hashed_password=hash_password("pass1234")))
    for name, cap, req in ROOMS:
        db.add(Room(name=name, capacity=cap, special_requirement=req))
    for name, mx in SUBJECTS:
        db.add(Subject(name=name, max_students=mx))
    db.commit()
    saraa = db.query(User).filter_by(username="t_saraa").one()
    for day in ("Даваа", "Лхагва", "Баасан"):
        for slot in (1, 2, 3, 4):
            db.add(TeacherAvailability(teacher_id=saraa.id, day_of_week=day, time_slot=slot))
    db.commit()
    db.close()
    print("Seed амжилттай. Хэрэглэгчид:", ", ".join(u[0] for u in USERS), "| нууц үг: pass1234")


if __name__ == "__main__":
    run()
