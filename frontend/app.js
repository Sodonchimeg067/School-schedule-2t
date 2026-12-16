// Frontend ↔ Backend холболт (Лаб 11, Даалгавар 5). Backend: FastAPI, 8000 порт.
// Эрх бүр өөрийн цэстэй. Жинхэнэ хамгаалалт нь backend дээр (401/403), энд зөвхөн харагдацыг ялгана.
const HOST = ["", "localhost"].includes(location.hostname) ? "127.0.0.1" : location.hostname;
const API = window.API_BASE || `http://${HOST}:8000/api`;
const DAYS = ["Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан"];
const SLOTS = [1, 2, 3, 4, 5, 6, 7, 8];
const ROLES = { admin: "Админ", manager: "Менежер", teacher: "Багш", student: "Сурагч" };
const STATUS = { draft: "Ноорог", published: "Нийтлэгдсэн", cancelled: "Цуцлагдсан" };
const TABS = {
  admin: [["schedule", "Хуваарь"], ["users", "Хэрэглэгчид"], ["catalog", "Хичээл, танхим"], ["workload", "Багшийн ачаалал"], ["system", "Систем"]],
  manager: [["schedule", "Хуваарь"], ["workload", "Багшийн ачаалал, танхим"]],
  teacher: [["schedule", "Миний хуваарь"], ["availability", "Боломжит цаг"], ["notifications", "Мэдэгдэл"]],
  student: [["schedule", "Хуваарь"], ["electives", "Хичээл сонголт"]],
};

let token = sessionStorage.getItem("token");
let me = null;
let classes = [];
let schedules = [];
let editingId = null;
let lastSavedId = null;

const $ = (id) => document.getElementById(id);
// Хэрэглэгчийн оруулсан бичвэрийг HTML болгон ажиллуулахаас хамгаална (XSS)
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const isEditor = () => ["admin", "manager"].includes(me.role);
const formData = (form) => Object.fromEntries(new FormData(form));

async function api(path, { method = "GET", body } = {}) {
  let res;
  try {
    res = await fetch(`${API}${path}`, {
      method,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Сервертэй холбогдож чадсангүй. Backend ажиллаж байгаа эсэхийг шалгана уу.");
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && me) logout();
    const extra = data.errors ? " (" + data.errors.map((e) => e.field).join(", ") + ")" : "";
    const err = new Error((data.detail || "Алдаа гарлаа") + extra);
    err.status = res.status;
    throw err;
  }
  return data;
}

function show(el, text, ok) { el.textContent = text; el.className = "msg " + (text ? (ok ? "ok" : "err") : ""); }
const notify = (text, ok = true) => show($("app-msg"), text, ok);

// Үйлдэл хийж, амжилт эсвэл алдааг нэг газар харуулна
async function run(action, okText) {
  try { await action(); if (okText) notify(okText); return true; }
  catch (err) { notify(`${err.status ? err.status + ": " : ""}${err.message}`, false); return false; }
}

const classOptions = (empty, sel) => `<option value="">${empty}</option>` +
  classes.map((c) => `<option value="${esc(c)}" ${c === sel ? "selected" : ""}>${esc(c)}</option>`).join("");

// ---------- Нэвтрэх ----------
async function login(username, password) {
  const data = await api("/auth/login", { method: "POST", body: { username, password } });
  token = data.access_token;
  sessionStorage.setItem("token", token);
  await start();
}

$("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = formData(e.target);
  try { await login(f.username, f.password); } catch (err) { show($("login-msg"), err.message, false); }
});

function logout() { sessionStorage.clear(); location.reload(); }

async function start() {
  me = await api("/auth/me");  // эрх өөрчлөгдсөн байж болох тул серверээс авна
  classes = await api("/auth/classes");
  $("login-view").hidden = true;
  $("app-view").hidden = false;
  $("whoami").innerHTML = `${esc(me.full_name || me.username)} · ${ROLES[me.role]}${me.class_name ? " " + esc(me.class_name) : ""} <button id="logout">Гарах</button>`;
  $("logout").addEventListener("click", logout);
  $("tabs").innerHTML = TABS[me.role].map(([id, name]) => `<button data-tab="${id}">${name}</button>`).join("");
  $("create-card").hidden = !isEditor();
  $("cancelled-toggle").hidden = $("class-filter-label").hidden = !isEditor();
  $("class-filter").innerHTML = classOptions("Бүгд");
  form.elements.class_name.innerHTML = classOptions("Бүх анги");
  $("user-form").elements.class_name.innerHTML = classOptions("—");
  $("mine-toggle").hidden = me.role !== "student";
  $("capacity-card").hidden = me.role !== "manager";
  $("grid-title").textContent = { student: me.class_name ? `${me.class_name} ангийн батлагдсан хуваарь` : "Батлагдсан хуваарь", teacher: "Миний 7 хоногийн хуваарь" }[me.role] || "7 хоногийн хуваарь";
  const visible = me.role === "student" ? ["published"] : isEditor() ? Object.keys(STATUS) : ["draft", "published"];
  $("legend").innerHTML = visible.map((s) => `<i class="${s}"></i>${STATUS[s]}`).join(" ");
  await openTab("schedule");
}

const loaders = {
  schedule: async () => { if (isEditor()) await fillSelects(); await loadGrid(); },
  electives: loadElectives, availability: loadAvailability, notifications: loadNotifications,
  workload: loadWorkload, users: loadUsers, catalog: loadCatalog, system: loadSystem,
};

async function openTab(id) {
  notify("");
  document.querySelectorAll("[data-view]").forEach((v) => { v.hidden = v.dataset.view !== id; });
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-current", b.dataset.tab === id ? "page" : "false"));
  await run(loaders[id]);
}
$("tabs").addEventListener("click", (e) => { if (e.target.dataset.tab) openTab(e.target.dataset.tab); });

// ---------- Хуваарь ----------
function weekTable(cell) {
  return "<tr><th class='slot'>Цаг</th>" + DAYS.map((d) => `<th>${d}</th>`).join("") + "</tr>" +
    SLOTS.map((n) => `<tr><td class="slot">${n}</td>${DAYS.map((d) => `<td>${cell(d, n)}</td>`).join("")}</tr>`).join("");
}

function lessonHtml(s) {
  const actions = !isEditor() || s.status === "cancelled" ? "" : `<div class="actions">
    ${s.status === "draft" ? `<button class="small" data-act="publish" data-id="${s.id}">Нийтлэх</button>` : ""}
    <button class="small secondary" data-act="edit" data-id="${s.id}">Засах</button>
    <button class="small danger" data-act="cancel" data-id="${s.id}">Цуцлах</button></div>`;
  return `<div class="lesson ${s.status} ${s.id === lastSavedId ? "new" : ""}">
    <b>${esc(s.subject_name)}</b>${esc(s.teacher_name)}<br>${esc(s.class_name || "Бүх анги")} · Танхим ${esc(s.room_name)}${actions}</div>`;
}

async function loadGrid() {
  schedules = await api("/schedules" + (isEditor() && $("show-cancelled").checked ? "?include_cancelled=true" : ""));
  let items = schedules;
  const cls = $("class-filter").value;  // тухайн ангийн сурагчид харагдах хуваарь
  if (isEditor() && cls) items = items.filter((s) => !s.class_name || s.class_name === cls);
  if (me.role === "student" && $("only-mine").checked) {
    const mine = await api("/selections/me");
    items = items.filter((s) => mine.some((m) => m.subject_id === s.subject_id && m.teacher_id === s.teacher_id));
  }
  $("grid").innerHTML = weekTable((day, slot) => items.filter((s) => s.day_of_week === day && s.time_slot === slot).map(lessonHtml).join(""));
  $("grid-empty").hidden = items.length > 0;
  $("grid-empty").textContent = me.role === "student" ? "Харуулах нийтлэгдсэн хуваарь алга." : "Хуваарь алга.";
}
$("show-cancelled").addEventListener("change", () => run(loadGrid));
$("class-filter").addEventListener("change", () => run(loadGrid));
$("only-mine").addEventListener("change", () => run(loadGrid));

const form = $("schedule-form");
async function fillSelects() {
  const [subjects, teachers, rooms] = await Promise.all([api("/subjects"), api("/teachers"), api("/rooms")]);
  const fill = (name, items) => {
    const old = form.elements[name].value;
    form.elements[name].innerHTML = items.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("");
    if (items.some(([v]) => String(v) === old)) form.elements[name].value = old;
  };
  fill("subject_id", subjects.map((s) => [s.id, `${s.name} (${s.max_students})`]));
  fill("teacher_id", teachers.map((t) => [t.id, t.full_name || t.username]));
  fill("room_id", rooms.map((r) => [r.id, `${r.name} (${r.capacity})`]));
  fill("day_of_week", DAYS.map((d) => [d, d]));
  fill("time_slot", SLOTS.map((n) => [n, `${n}-р цаг`]));
  await checkForm();
}

function payload() {
  const f = formData(form);
  return { subject_id: +f.subject_id, teacher_id: +f.teacher_id, room_id: +f.room_id, day_of_week: f.day_of_week, time_slot: +f.time_slot, class_name: f.class_name || null };
}

// Давхцал, ачааллыг хадгалахаас өмнө шууд анхааруулна
let checkSeq = 0;
async function checkForm() {
  const seq = ++checkSeq;
  try {
    const r = await api("/schedules/check" + (editingId ? `?exclude_id=${editingId}` : ""), { method: "POST", body: payload() });
    if (seq !== checkSeq) return;  // хожуу ирсэн хуучин хариу
    show($("check-msg"), r.ok ? "✓ Давхцалгүй, хадгалах боломжтой." : `⚠ ${r.status}: ${r.detail}`, r.ok);
  } catch (err) { if (seq === checkSeq) show($("check-msg"), err.message, false); }
}
form.addEventListener("change", checkForm);

function setEditing(s) {
  editingId = s ? s.id : null;
  $("form-title").textContent = s ? `Хуваарь #${s.id} засах` : "Хуваарьт хичээл нэмэх";
  $("edit-cancel").hidden = !s;
  if (s) for (const k of ["subject_id", "teacher_id", "room_id", "day_of_week", "time_slot", "class_name"]) form.elements[k].value = s[k] ?? "";
}
$("edit-cancel").addEventListener("click", () => { setEditing(null); checkForm(); });

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const saved = await run(async () => {
    const wasEdit = editingId;
    const s = wasEdit ? await api(`/schedules/${wasEdit}`, { method: "PATCH", body: payload() })
      : await api("/schedules", { method: "POST", body: payload() });
    lastSavedId = s.id;
    setEditing(null);
    await loadGrid();
    notify(`✓ ${wasEdit ? "Засагдлаа" : "Нэмэгдлээ"}: #${s.id} ${s.subject_name} — ${s.teacher_name}, ${s.room_name} танхим, ${s.day_of_week} ${s.time_slot}-р цаг. Төлөв: ${STATUS[s.status]}.`);
  });
  // Амжилттай бол саяхан хадгалсан хичээлтэйгээ "давхцсан" анхааруулга гаргахгүй
  if (saved) { checkSeq++; show($("check-msg"), ""); } else checkForm();
});

$("grid").addEventListener("click", async (e) => {
  const { act, id } = e.target.dataset;
  if (!act) return;
  if (act === "edit") {
    setEditing(schedules.find((s) => s.id === +id));
    checkForm();
    $("create-card").scrollIntoView({ behavior: "smooth" });
    return;
  }
  if (act === "cancel" && !confirm("Энэ хичээлийг хуваариас цуцлах уу?")) return;
  await run(async () => {
    await api(act === "publish" ? `/schedules/${id}/publish` : `/schedules/${id}`, { method: act === "publish" ? "POST" : "DELETE" });
    if (act === "cancel" && editingId === +id) setEditing(null);
    await loadGrid();
  }, act === "publish" ? "✓ Нийтлэгдлээ. Сурагчдад харагдана." : "✓ Цуцлагдлаа.");
  checkForm();
});

// ---------- Жагсаалтын хүснэгт ----------
const listTable = (head, rows) => `<tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr>` +
  (rows.length ? rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("") : `<tr><td colspan="${head.length}">Бүртгэл алга.</td></tr>`);

// ---------- Сурагч: хичээл, багш сонголт ----------
async function loadElectives() {
  const items = await api("/selections/subjects");
  $("electives").innerHTML = listTable(["Хичээл", "Багш", "Төлөв", ""], items.map((s) => {
    const teachers = s.teachers.map((t) => {
      const mine = t.teacher_id === s.teacher_id, full = t.taken >= s.max_students && !mine;
      return `<label class="teacher"><input type="radio" name="teacher-${s.subject_id}" value="${t.teacher_id}"
        ${mine || (!s.selected && !full && s.teachers.length === 1) ? "checked" : ""} ${full ? "disabled" : ""}>
        <span><b>${esc(t.teacher_name)}</b> ${esc(t.times.join(", "))} · ${full ? "Суудал дүүрсэн" : `Суудал ${t.taken} / ${s.max_students}`}</span></label>`;
    }).join("") || "Нийтлэгдсэн хуваарь хараахан алга";
    const stale = s.selected && !s.teachers.some((t) => t.teacher_id === s.teacher_id);
    const status = !s.selected ? "Сонгоогүй"
      : `<b>Сонгосон</b><br>${esc(s.teacher_name || "Багш сонгоогүй")}${stale && s.teacher_name ? "<br>Энэ багшийн хуваарь одоо алга" : ""}`;
    const btn = (act, text, cls = "") => `<button class="small ${cls}" data-act="${act}" data-id="${s.subject_id}">${text}</button>`;
    const canSwitch = s.teachers.some((t) => t.teacher_id !== s.teacher_id && t.taken < s.max_students);
    return [esc(s.name), teachers, status, s.selected
      ? (canSwitch ? btn("switch", "Багш солих") : "") + " " + btn("drop", "Сонголт цуцлах", "danger")
      : canSwitch ? btn("pick", "Сонгох") : ""];
  }));
}
$("electives").addEventListener("click", async (e) => {
  const { act, id } = e.target.dataset;
  if (!act) return;
  if (act === "drop") {
    await run(() => api(`/selections/${id}`, { method: "DELETE" }), "✓ Сонголт цуцлагдлаа.");
  } else {
    const radio = document.querySelector(`input[name="teacher-${id}"]:checked`);
    if (!radio) return notify("Эхлээд багшаа сонгоно уу.", false);
    const teacher_id = +radio.value;
    await run(() => act === "pick" ? api("/selections", { method: "POST", body: { subject_id: +id, teacher_id } })
      : api(`/selections/${id}`, { method: "PATCH", body: { teacher_id } }), act === "pick" ? "✓ Хичээл, багш сонгогдлоо." : "✓ Багш солигдлоо.");
  }
  await loadElectives().catch(() => {});
});

// ---------- Багш: боломжит цаг, мэдэгдэл ----------
async function loadAvailability() {
  const items = await api(`/teachers/${me.id}/availability`);
  $("availability").innerHTML = weekTable((day, slot) => {
    const av = items.find((a) => a.day_of_week === day && a.time_slot === slot);
    return `<button class="slot-btn" aria-pressed="${!!av}" aria-label="${day} ${slot}-р цаг" data-day="${day}" data-slot="${slot}" data-id="${av ? av.id : ""}">${av ? "✓ Боломжтой" : "—"}</button>`;
  });
}
$("availability").addEventListener("click", async (e) => {
  const { day, slot, id } = e.target.dataset;
  if (!day) return;
  const path = `/teachers/${me.id}/availability`;
  e.target.disabled = true;
  await run(() => id ? api(`${path}/${id}`, { method: "DELETE" })
    : api(path, { method: "POST", body: { day_of_week: day, time_slot: +slot } }), "✓ Боломжит цаг хадгалагдлаа.");
  await loadAvailability().catch(() => {});
});

async function loadNotifications() {
  const items = await api("/notifications/me");
  $("notifications").innerHTML = items.length ? items.map((n) => `<li class="${n.is_read ? "" : "unread"}"><span>${esc(n.message)}</span>
    ${n.is_read ? "" : `<button class="small secondary" data-id="${n.id}">Уншсан</button>`}</li>`).join("") : "<li>Мэдэгдэл алга.</li>";
}
$("notifications").addEventListener("click", (e) => {
  if (e.target.dataset.id) run(async () => { await api(`/notifications/${e.target.dataset.id}/read`, { method: "PATCH" }); await loadNotifications(); });
});

// ---------- Менежер, админ: ачаалал, танхим ----------
async function loadWorkload() {
  const rows = await api("/teachers/workload");
  $("workload").innerHTML = listTable(["Багш", "Ачаалал (7 хоног)", "Боломжит цаг"], rows.map((t) => [esc(t.teacher_name),
    `<meter min="0" max="${t.max_lessons}" value="${t.lessons}"></meter> ${t.lessons} / ${t.max_lessons} цаг`,
    DAYS.map((d) => [d, t.availability.filter((a) => a.day_of_week === d).map((a) => a.time_slot).sort()])
      .filter(([, s]) => s.length).map(([d, s]) => `${d}: ${s.join(", ")}`).join("<br>") || "Хязгаарлаагүй"]));
  if (me.role === "manager") {
    $("capacity").innerHTML = listTable(["Танхим", "Багтаамж", "Тусгай зориулалт"],
      (await api("/rooms")).map((r) => [esc(r.name), r.capacity, esc(r.special_requirement || "—")]));
  }
}

// ---------- Админ: хэрэглэгчид ----------
const roleOptions = (sel) => Object.entries(ROLES).map(([v, t]) => `<option value="${v}" ${v === sel ? "selected" : ""}>${t}</option>`).join("");
$("user-form").elements.role.innerHTML = roleOptions("student");

async function loadUsers() {
  const users = await api("/users");
  $("users").innerHTML = listTable(["Нэвтрэх нэр", "Овог, нэр", "Эрх", "Анги", "Шинэ нууц үг", ""], users.map((u) => {
    const self = u.id === me.id ? "disabled" : "";
    return [esc(u.username), `<input data-f="full_name" aria-label="Овог, нэр" maxlength="100" value="${esc(u.full_name)}">`,
      `<select data-f="role" aria-label="Эрх" ${self}>${roleOptions(u.role)}</select>`,
      `<select data-f="class_name" aria-label="Анги" ${u.role === "student" ? "" : "disabled"}>${classOptions("—", u.class_name)}</select>`,
      `<input data-f="password" type="password" aria-label="Шинэ нууц үг" autocomplete="new-password" placeholder="Өөрчлөхгүй">`,
      `<button class="small" data-act="save" data-id="${u.id}">Хадгалах</button>
       <button class="small danger" data-act="delete" data-id="${u.id}" data-name="${esc(u.username)}" ${self}>Устгах</button>`];
  }));
}
$("user-form").addEventListener("submit", (e) => {
  e.preventDefault();
  run(async () => { await api("/auth/register", { method: "POST", body: formData(e.target) }); e.target.reset(); e.target.elements.class_name.disabled = false; await loadUsers(); }, "✓ Хэрэглэгч бүртгэгдлээ.");
});

// Мөр засах/устгах нийтлэг логик: data-f талбаруудыг цуглуулж PATCH, эсвэл DELETE
function rowActions(table, path, reload) {
  $(table).addEventListener("click", async (e) => {
    const { act, id, name } = e.target.dataset;
    if (!act) return;
    if (act === "delete") {
      if (!confirm(`«${name}»-г устгах уу?`)) return;
      await run(async () => { await api(`${path}/${id}`, { method: "DELETE" }); await reload(); }, "✓ Устгагдлаа.");
      return;
    }
    const body = {};
    e.target.closest("tr").querySelectorAll("[data-f]").forEach((el) => {
      if (!el.disabled && (el.value || el.dataset.f !== "password")) body[el.dataset.f] = el.type === "number" ? +el.value : el.value;
    });
    await run(async () => { await api(`${path}/${id}`, { method: "PATCH", body }); await reload(); }, "✓ Хадгалагдлаа.");
  });
}
rowActions("users", "/users", loadUsers);
// Анги зөвхөн сурагчид хамаарна
const syncClass = (role, cls) => { cls.disabled = role.value !== "student"; if (cls.disabled) cls.value = ""; };
$("users").addEventListener("change", (e) => {
  if (e.target.dataset.f === "role") syncClass(e.target, e.target.closest("tr").querySelector("[data-f=class_name]"));
});
$("user-form").elements.role.addEventListener("change", (e) => syncClass(e.target, $("user-form").elements.class_name));

// ---------- Админ: хичээл, танхим ----------
async function loadCatalog() {
  const [subjects, rooms] = await Promise.all([api("/subjects"), api("/rooms")]);
  const btns = (x) => `<button class="small" data-act="save" data-id="${x.id}">Хадгалах</button>
    <button class="small danger" data-act="delete" data-id="${x.id}" data-name="${esc(x.name)}">Устгах</button>`;
  const text = (f, v, label) => `<input data-f="${f}" aria-label="${label}" value="${esc(v)}">`;
  const num = (f, v, label) => `<input data-f="${f}" aria-label="${label}" type="number" min="1" max="500" value="${v}">`;
  $("subjects").innerHTML = listTable(["Нэр", "Суудлын хязгаар", ""], subjects.map((s) => [text("name", s.name, "Нэр"), num("max_students", s.max_students, "Суудлын хязгаар"), btns(s)]));
  $("rooms").innerHTML = listTable(["Нэр", "Багтаамж", "Тусгай зориулалт", ""], rooms.map((r) => [text("name", r.name, "Нэр"),
    num("capacity", r.capacity, "Багтаамж"), text("special_requirement", r.special_requirement, "Тусгай зориулалт"), btns(r)]));
}
rowActions("subjects", "/subjects", loadCatalog);
rowActions("rooms", "/rooms", loadCatalog);
for (const [id, path, num] of [["subject-form", "/subjects", "max_students"], ["room-form", "/rooms", "capacity"]]) {
  $(id).addEventListener("submit", (e) => {
    e.preventDefault();
    const body = formData(e.target);
    body[num] = +body[num];
    run(async () => { await api(path, { method: "POST", body }); e.target.reset(); await loadCatalog(); }, "✓ Нэмэгдлээ.");
  });
}

// ---------- Админ: систем ----------
async function loadSystem() {
  const s = await api("/system");
  $("system").innerHTML = listTable(["Үзүүлэлт", "Утга"], [
    ["Сервер, өгөгдлийн сан", `Хэвийн (${esc(s.database)})`],
    ["Хэрэглэгч / хичээл / танхим", `${s.users} / ${s.subjects} / ${s.rooms}`],
    ["Хуваарь", Object.entries(s.schedules).map(([k, n]) => `${STATUS[k]}: ${n}`).join(", ")],
    ["Багшийн 7 хоногийн ачааллын хязгаар", `${s.max_teacher_weekly_lessons} цаг`],
    ["Нэвтрэлт хүчинтэй хугацаа", `${s.jwt_expire_minutes} минут`],
  ]);
}

if (token) start().catch((err) => {
  if (err.status === 401) sessionStorage.clear();
  token = null;
  show($("login-msg"), err.message, false);
});
