# ЕБС-ийн ахлах ангийн хичээлийн хуваарь боловсруулах систем

![Python CI](https://github.com/Sodonchimeg067/School-schedule-2t/actions/workflows/ci.yml/badge.svg)

Ахлах ангийн сурагчдын сонгон суралцах хичээлийн хуваарийг багшийн цаг, ажлын ачаалал, танхимын хүртээмжийг харгалзан боловсруулах, давхцлыг илрүүлэх, менежерээр батлуулан нийтлэх систем.

## Боломжууд
- JWT нэвтрэлт, 4 эрх (admin, manager, teacher, student), нууц үгийг PBKDF2 + salt-аар hash хийх (US-06, US-14)
- Танхим, хичээлийн CRUD; багшийн боломжит цаг (US-15, US-01)
- Хуваарийн REST CRUD: багш/танхимын давхцал → 409, ачааллын хязгаар → 422 (US-04, US-05, US-09)
- Хуваарь батлах, нийтлэх (draft → published); сурагчид зөвхөн нийтлэгдсэн хуваарь харагдана (US-11, US-16)
- DELETE нь зөөлөн устгал: `status = cancelled` (US-03 мэдэгдэл багшид очно)
- Сурагч сонгон хичээлээ багштай нь сонгоно, багшаа сольж болно; суудлын хязгаар багш тус бүрийн бүлэгт үйлчилнэ (US-07, US-10)
- Анги: сурагч зөвхөн өөрийн анги болон «бүх анги»-д зориулсан нийтлэгдсэн хуваарийг харна (жагсаалтыг `CLASSES` орчны хувьсагчаар өөрчилнө)
- Хэрэглэгч бүртгэх, засах, устгах, эрх олгох (зөвхөн admin; өөрөө бүртгүүлэх боломжгүй)
- Frontend (`frontend/`), эрх бүрд өөр цэстэй:
  - admin: хуваарь, хэрэглэгчид, хичээл/танхим, багшийн ачаалал, систем
  - manager: хуваарь (давхцлын шууд анхааруулгатай), багшийн ачаалал ба танхимын багтаамж
  - teacher: өөрийн хуваарь, боломжит цаг, мэдэгдэл
  - student: нийтлэгдсэн хуваарь, хичээл сонголт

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
│   ├── routers/           # Controller: auth, admin, catalog, teachers, schedules, students
│   ├── services/          # Бизнес логик: schedule_service, selection_service
│   ├── seed.py            # жишээ өгөгдөл
│   └── t.js               # Node.js: хичээл сонголтын урсгалын загвар (өмнөх)
├── frontend/              # index.html, app.js, style.css
├── tests/                 # pytest: TC-01…TC-06 + бизнес дүрэм, эрх, анги (76 тест)
├── docs/                  # arch.png, erd.png, api_evidence.sh
├── schema.sql             # PostgreSQL DDL
├── .env.example
└── requirements.txt
```

## Ажиллуулах заавар
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            

python -m src.seed              # жишээ өгөгдөл (нууц үг: pass1234)
uvicorn src.main:app --reload   # API: http://127.0.0.1:8000/docs

cd frontend && python -m http.server 5500   # UI: http://localhost:5500
python -m pytest -v                         # тест
```
Seed хэрэглэгчид: `admin`, `manager`, `t_bat`, `t_saraa`, `t_temuujin`, `s_anu`, `s_tulga`.

## API endpoint-ууд (`/api`)
| Method | Endpoint | Эрх | Үүрэг |
|---|---|---|---|
| POST | /auth/register | admin | Хэрэглэгч бүртгэх |
| POST | /auth/login | нээлттэй | JWT авах |
| GET | /auth/classes | нэвтэрсэн | Ангиудын жагсаалт |
| GET | /auth/me | нэвтэрсэн | Өөрийн мэдээлэл |
| GET | /users | admin | Хэрэглэгчдийн жагсаалт |
| PATCH, DELETE | /users/{id} | admin | Нэр, эрх, нууц үг өөрчлөх; устгах |
| GET | /system | admin | Системийн төлөв, тохиргоо |
| GET, POST | /rooms, /subjects | бүгд / manager, admin | Жагсаалт, үүсгэх |
| GET, PATCH, DELETE | /rooms/{id}, /subjects/{id} | бүгд / manager, admin | Нэг бичлэг, засах, устгах |
| GET | /teachers | нэвтэрсэн | Багш нар |
| GET | /teachers/workload | manager, admin | Багш нарын ачаалал, боломжит цаг |
| GET, POST | /teachers/{id}/availability | багш өөрөө, manager, admin | Боломжит цаг |
| DELETE | /teachers/{id}/availability/{availability_id} | багш өөрөө, manager, admin | Боломжит цаг хасах |
| GET | /teachers/{id}/schedule | нэвтэрсэн (багш зөвхөн өөрийн) | Багшийн 7 хоногийн хуваарь |
| GET | /schedules | нэвтэрсэн | Хуваарь (сурагчид зөвхөн өөрийн ангийн published) |
| GET | /schedules/{id} | нэвтэрсэн | Нэг хуваарь |
| POST | /schedules | manager, admin | Үүсгэх → 201 / 400 / 409 / 422 |
| POST | /schedules/check | manager, admin | Хадгалахгүйгээр давхцал, ачаалал шалгах |
| PATCH | /schedules/{id} | manager, admin | Засах → 200 / 404 / 409 |
| DELETE | /schedules/{id} | manager, admin | Цуцлах → 204 |
| POST | /schedules/{id}/publish | manager, admin | Батлах, нийтлэх |
| GET | /selections/subjects | student | Сонгож болох хичээл, багш нар, суудлын дүүргэлт |
| GET | /selections/me | student | Миний сонголт |
| POST | /selections | student | Хичээл, багш сонгох → 201 / 409 |
| PATCH | /selections/{subject_id} | student | Багшаа солих → 200 / 409 |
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
