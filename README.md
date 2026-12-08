# ЕБС-ийн ахлах ангийн хичээлийн хуваарь боловсруулах систем

![Python CI](https://github.com/Sodonchimeg067/School-schedule-2t/actions/workflows/ci.yml/badge.svg)

Ахлах ангийн сурагчдын сонгон суралцах хичээлийн хуваарийг багшийн цаг, ажлын ачаалал, танхимын хүртээмжийг харгалзан боловсруулах, давхцлыг илрүүлэх, менежерээр батлуулан нийтлэх систем.

## Боломжууд
- JWT нэвтрэлт, 4 эрх (admin, manager, teacher, student), нууц үгийг PBKDF2 + salt-аар hash хийх (US-06, US-14)
- Танхим, хичээлийн CRUD; багшийн боломжит цаг (US-15, US-01)
- Хуваарийн REST CRUD: багш/танхимын давхцал → 409, ачааллын хязгаар → 422 (US-04, US-05, US-09)
- Хуваарь батлах, нийтлэх (draft → published); сурагчид зөвхөн нийтлэгдсэн хуваарь харагдана (US-11, US-16)
- DELETE нь зөөлөн устгал: `status = cancelled` (US-03 мэдэгдэл багшид очно)
- Сурагчийн хичээл сонголт, суудлын хязгаар (US-07, US-10)
- Frontend (`frontend/`): нэвтрэх, хуваарьт хичээл нэмэх форм, 7 хоногийн хүснэгт

## Технологи
Python 3.12, FastAPI, SQLAlchemy (SQLite / PostgreSQL), PyJWT, pytest, GitHub Actions

## Төслийн бүтэц
```
├── src/
│   ├── main.py            # app: CORS, validation handler, router бүртгэл
│   ├── config.py          # орчны хувьсагч (.env)
│   ├── database.py        # engine, SessionLocal, get_db()
│   ├── models.py          # ORM (Model)
│   ├── schemas.py         # Pydantic validation (DTO)
│   ├── security.py        # JWT, hash, require_roles()
│   ├── routers/           # Controller: auth, catalog, teachers, schedules, students
│   ├── services/          # Бизнес логик: schedule_service, selection_service
│   ├── seed.py            # жишээ өгөгдөл
│   └── t.js               # Node.js: хичээл сонголтын урсгалын загвар (өмнөх)
├── frontend/              # index.html, app.js, style.css
├── tests/                 # pytest: TC-01…TC-06 + бизнес дүрэм (46 тест)
├── docs/                  # arch.png, erd.png, api_evidence.sh
├── schema.sql             # PostgreSQL DDL
├── .env.example
└── requirements.txt
```

## Ажиллуулах заавар
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # шаардлагатай бол утгуудыг өөрчилнө

python -m src.seed              # жишээ өгөгдөл (нууц үг: pass1234)
uvicorn src.main:app --reload   # API: http://127.0.0.1:8000/docs

cd frontend && python -m http.server 5500   # UI: http://localhost:5500
python -m pytest -v                         # тест
```
Seed хэрэглэгчид: `admin`, `manager`, `t_bat`, `t_saraa`, `t_temuujin`, `s_anu`, `s_tulga`.

## API endpoint-ууд (`/api`)
| Method | Endpoint | Эрх | Үүрэг |
|---|---|---|---|
| POST | /auth/register | нээлттэй (student) / admin | Бүртгүүлэх |
| POST | /auth/login | нээлттэй | JWT авах |
| GET | /auth/me | нэвтэрсэн | Өөрийн мэдээлэл |
| GET, POST | /rooms, /subjects | бүгд / manager, admin | Жагсаалт, үүсгэх |
| GET, PATCH, DELETE | /rooms/{id}, /subjects/{id} | бүгд / manager, admin | Нэг бичлэг, засах, устгах |
| GET | /teachers | нэвтэрсэн | Багш нар |
| GET, POST | /teachers/{id}/availability | бүгд / багш өөрөө, manager | Боломжит цаг |
| GET | /teachers/{id}/schedule | нэвтэрсэн | Багшийн 7 хоногийн хуваарь |
| GET | /schedules | нэвтэрсэн | Хуваарь (сурагчид зөвхөн published) |
| GET | /schedules/{id} | нэвтэрсэн | Нэг хуваарь |
| POST | /schedules | manager, admin | Үүсгэх → 201 / 400 / 409 / 422 |
| PATCH | /schedules/{id} | manager, admin | Засах → 200 / 404 / 409 |
| DELETE | /schedules/{id} | manager, admin | Цуцлах → 204 |
| POST | /schedules/{id}/publish | manager, admin | Батлах, нийтлэх |
| GET | /selections/me | student | Миний сонголт |
| POST | /selections | student | Хичээл сонгох → 201 / 409 |
| DELETE | /selections/{subject_id} | student | Сонголт цуцлах → 204 |
| GET | /notifications/me | нэвтэрсэн | Мэдэгдэл |
| PATCH | /notifications/{id}/read | эзэмшигч | Уншсан болгох |

## CI
`push` болон `pull_request` бүрд GitHub Actions автоматаар тестийг ажиллуулна. Ногоон ✓ байвал нэгтгэж болно.

## Definition of Done
- Код commit хийгдэж, CI ногоон байх
- Өөрчлөлт Pull Request-ээр багийн гишүүний хяналтаар орох
- Автомат тест бичигдсэн, амжилттай ажилласан байх
- README шинэчлэгдсэн байх

## Баг
- Б. Төрболд
- О. Содончимэг
- С. Анхбаяр
