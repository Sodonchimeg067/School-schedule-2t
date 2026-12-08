// Frontend ↔ Backend холболт (Лаб 11, Даалгавар 5). Backend: FastAPI, http://127.0.0.1:8000
const API = window.API_BASE || "http://127.0.0.1:8000/api";
const DAYS = ["Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан"];
let token = sessionStorage.getItem("token");
let me = JSON.parse(sessionStorage.getItem("me") || "null");
let lastCreatedId = null;

async function api(path, { method = "GET", body } = {}) {
  const res = await fetch(`${API}${path}`, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 204) return null;
  const data = await res.json();
  if (!res.ok) {
    const extra = data.errors ? " (" + data.errors.map(e => e.field).join(", ") + ")" : "";
    const err = new Error((data.detail || "Алдаа гарлаа") + extra);
    err.status = res.status;
    throw err;
  }
  return data;
}

function show(el, text, ok) { el.textContent = text; el.className = "msg " + (ok ? "ok" : "err"); }

// ---- Нэвтрэх ----
document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  try {
    const data = await api("/auth/login", { method: "POST", body: { username: f.get("username"), password: f.get("password") } });
    token = data.access_token; me = data.user;
    sessionStorage.setItem("token", token); sessionStorage.setItem("me", JSON.stringify(me));
    start();
  } catch (err) { show(document.getElementById("login-msg"), err.message, false); }
});

function logout() { sessionStorage.clear(); token = null; me = null; location.reload(); }

// ---- Хуваарьт хичээл нэмэх: POST /api/schedules ----
async function createSchedule(data) {
  return api("/schedules", { method: "POST", body: data });
}

document.getElementById("schedule-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const payload = {
    subject_id: Number(f.get("subject_id")), teacher_id: Number(f.get("teacher_id")),
    room_id: Number(f.get("room_id")), day_of_week: f.get("day_of_week"), time_slot: Number(f.get("time_slot")),
  };
  const msg = document.getElementById("form-msg");
  try {
    const s = await createSchedule(payload);
    lastCreatedId = s.id;
    show(msg, `✓ Хадгалагдлаа (201 Created): #${s.id} ${s.subject_name} — ${s.teacher_name}, ${s.room_name} танхим, ${s.day_of_week} ${s.time_slot}-р цаг. Төлөв: ноорог.`, true);
    await loadGrid();
  } catch (err) { show(msg, `✗ ${err.status}: ${err.message}`, false); }
});

async function fillSelects() {
  const [subjects, teachers, rooms] = await Promise.all([api("/subjects"), api("/teachers"), api("/rooms")]);
  const opt = (v, t) => `<option value="${v}">${t}</option>`;
  const form = document.getElementById("schedule-form");
  form.subject_id.innerHTML = subjects.map(s => opt(s.id, `${s.name} (${s.max_students})`)).join("");
  form.teacher_id.innerHTML = teachers.map(t => opt(t.id, t.full_name || t.username)).join("");
  form.room_id.innerHTML = rooms.map(r => opt(r.id, `${r.name} (${r.capacity})`)).join("");
  form.day_of_week.innerHTML = DAYS.map(d => opt(d, d)).join("");
  form.time_slot.innerHTML = [1,2,3,4,5,6,7,8].map(n => opt(n, `${n}-р цаг`)).join("");
}

// ---- 7 хоногийн хуваарь: GET /api/schedules ----
async function loadGrid() {
  const items = await api("/schedules");
  const isEditor = ["manager", "admin"].includes(me.role);
  let html = "<tr><th style='width:56px'>Цаг</th>" + DAYS.map(d => `<th>${d}</th>`).join("") + "</tr>";
  for (let slot = 1; slot <= 6; slot++) {
    html += `<tr><td class="slot">${slot}</td>`;
    for (const day of DAYS) {
      const cell = items.filter(s => s.day_of_week === day && s.time_slot === slot);
      html += "<td>" + cell.map(s => `<div class="lesson ${s.status} ${s.id === lastCreatedId ? "new" : ""}">
          <b>${s.subject_name}</b>${s.teacher_name}<br>Танхим ${s.room_name}
          ${isEditor && s.status === "draft" ? `<br><button class="small" onclick="publish(${s.id})">Нийтлэх</button>` : ""}
          ${isEditor ? `<button class="small danger" onclick="cancelSchedule(${s.id})">Цуцлах</button>` : ""}
        </div>`).join("") + "</td>";
    }
    html += "</tr>";
  }
  document.getElementById("grid").innerHTML = html;
}

async function publish(id) { await api(`/schedules/${id}/publish`, { method: "POST" }); await loadGrid(); }
async function cancelSchedule(id) { await api(`/schedules/${id}`, { method: "DELETE" }); await loadGrid(); }

async function start() {
  document.getElementById("login-view").hidden = true;
  document.getElementById("app-view").hidden = false;
  const labels = { admin: "Админ", manager: "Менежер", teacher: "Багш", student: "Сурагч" };
  document.getElementById("whoami").innerHTML = `${me.full_name || me.username} · ${labels[me.role]} <button onclick="logout()">Гарах</button>`;
  const isEditor = ["manager", "admin"].includes(me.role);
  document.getElementById("create-card").hidden = !isEditor;
  document.getElementById("grid-title").textContent =
    me.role === "student" ? "Нийтлэгдсэн хуваарь" : me.role === "teacher" ? "Миний 7 хоногийн хуваарь" : "7 хоногийн хуваарь";
  try {
    if (isEditor) await fillSelects();
    await loadGrid();
  } catch (err) { if (err.status === 401) logout(); }
}

if (token && me) start();
