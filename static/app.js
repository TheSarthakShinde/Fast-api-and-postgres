"use strict";
const BASE_URL = "https://studentsmanager-5pqh.onrender.com/"; // no trailing slash
const $ = (id) => document.getElementById(id);
const GRADES = [["A+", 90, "#7ce0c3"], ["A", 80, "#8fb4ff"], ["B", 70, "#c3a6ff"], ["C", 60, "#ffd37a"], ["F", 0, "#ff8a93"]];
const state = { page: 1, total: 0, editing: null, deleting: null, request: 0 };
const form = $("studentForm");

/* ---------- Helpers ---------- */
const gradeOf = (marks) => GRADES.find(([, min]) => marks >= min);
const escapeHtml = (value) =>
  String(value).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const studentUrl = (prefix, id) => `${prefix}/${encodeURIComponent(id)}`;

async function api(url, method = "GET", body) {
  const res = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (res.ok) return data;
  // FastAPI returns a string for HTTPException and a list for validation errors
  const detail = Array.isArray(data.detail)
    ? data.detail.map((e) => `${e.loc.at(-1)}: ${e.msg}`).join(". ")
    : data.detail;
  throw new Error(detail || `Request failed (${res.status})`);
}

let toastTimer;
function toast(message) {
  $("toast").textContent = message;
  $("toast").classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").classList.remove("show"), 3000);
}

/* ---------- Table ---------- */
function rowHtml(s) {
  const [grade, , color] = gradeOf(s.marks);
  const id = escapeHtml(s.id);
  return `<tr>
    <td><strong>${escapeHtml(s.name)}</strong><small>${id}, ${escapeHtml(s.email)}</small></td>
    <td data-label="Course">${escapeHtml(s.course)}</td>
    <td data-label="Age">${s.age}</td>
    <td data-label="Marks">${s.marks}<meter min="0" max="100" value="${s.marks}"></meter></td>
    <td data-label="Grade"><span class="grade" style="background:${color}">${grade}</span></td>
    <td><div class="row-actions" data-id="${id}">
      <button class="btn" data-action="view">View</button>
      <button class="btn" data-action="edit">Edit</button>
      <button class="btn danger" data-action="delete">Delete</button>
    </div></td>
  </tr>`;
}

const emptyRow = (message) => `<tr><td class="empty" colspan="6">${escapeHtml(message)}</td></tr>`;

async function loadTable() {
  const request = ++state.request;
  const limit = Number($("limit").value);
  const params = new URLSearchParams({ page: state.page, limit, order_by: $("orderBy").value });
  if ($("course").value) params.set("course", $("course").value);
  if ($("sortBy").value) params.set("sort_by", $("sortBy").value);

  try {
    const data = await api(`/students?${params}`);
    if (request !== state.request) return; // a newer request replaced this one
    state.total = data["total student"];
    const pages = Math.max(1, Math.ceil(state.total / limit));
    if (state.page > pages) { state.page = pages; return loadTable(); }

    $("rows").innerHTML = data.students.map(rowHtml).join("") || emptyRow("No students yet. Choose Add student to create the first record.");
    const start = state.total ? (state.page - 1) * limit + 1 : 0;
    $("range").textContent = `${start}–${Math.min(state.page * limit, state.total)} of ${state.total}`;
    $("prev").disabled = state.page === 1;
    $("next").disabled = state.page === pages;
    $("status").textContent = "Connected to your student database";
  } catch (error) {
    if (request !== state.request) return;
    $("rows").innerHTML = emptyRow(`Could not load students. ${error.message}`);
    $("status").textContent = "Not connected. Check that the server is running.";
  }
}

/* ---------- Overview ---------- */
async function loadOverview() {
  const all = [];
  let total = 0;
  try {
    let page = 1;
    do {
      const data = await api(`/students?limit=100&page=${page++}`);
      total = data["total student"];
      all.push(...data.students);
      if (!data.students.length) break;
    } while (all.length < total);
  } catch { return; }

  const n = all.length;
  const top = all.reduce((best, s) => (!best || s.marks > best.marks ? s : best), null);
  $("sTotal").textContent = n;
  $("sAvg").textContent = n ? (all.reduce((sum, s) => sum + s.marks, 0) / n).toFixed(1) : "–";
  $("sPass").textContent = n ? `${Math.round((all.filter((s) => s.marks >= 60).length / n) * 100)}%` : "–";
  $("sTop").textContent = top ? top.name : "–";

  const counts = GRADES.map(([g]) => all.filter((s) => gradeOf(s.marks)[0] === g).length);
  if (!$("spreadBar").children.length) {
    $("spreadBar").innerHTML = GRADES.map(([, , c]) => `<span style="background:${c};flex-grow:0"></span>`).join("");
  }
  requestAnimationFrame(() => [...$("spreadBar").children].forEach((el, i) => (el.style.flexGrow = counts[i])));
  $("legend").innerHTML = GRADES.map(([g, , c], i) => `<li><i style="background:${c}"></i>${g}: ${counts[i]}</li>`).join("");

  // Rebuild course choices, keeping the current selection
  const selected = $("course").value;
  const courses = [...new Map(all.map((s) => [s.course.toLowerCase(), s.course])).values()].sort();
  const options = courses.map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`).join("");
  $("courseList").innerHTML = options;
  $("course").innerHTML = `<option value="">All courses</option>${options}`;
  $("course").value = courses.includes(selected) ? selected : "";
  if (selected && !$("course").value) loadTable();
}

const refresh = () => Promise.all([loadTable(), loadOverview()]);

/* ---------- Dialogs ---------- */
function openForm(student = null) {
  state.editing = student;
  form.reset();
  $("formError").textContent = "";
  $("formTitle").textContent = student ? "Edit student" : "Add student";
  $("saveBtn").textContent = student ? "Save changes" : "Add student";
  form.elements.id.disabled = Boolean(student);
  if (student) {
    for (const key of ["id", "name", "email", "course", "age", "marks"]) form.elements[key].value = student[key];
  }
  $("formDialog").showModal();
}

function showStudent(s) {
  $("vName").textContent = s.name;
  const fields = { "Student ID": s.id, Email: s.email, Course: s.course, Age: s.age, Marks: s.marks, Grade: s.grade };
  $("vBody").innerHTML = Object.entries(fields).map(([k, v]) => `<dt>${k}</dt><dd>${escapeHtml(v)}</dd>`).join("");
  $("viewDialog").showModal();
}

/* ---------- Events ---------- */
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!form.reportValidity()) return;
  const data = Object.fromEntries(new FormData(form));
  for (const key in data) data[key] = data[key].trim();
  data.age = Number(data.age);
  data.marks = Number(data.marks);

  $("saveBtn").disabled = true;
  try {
    if (state.editing) {
      // Send only the fields that changed
      const changes = Object.fromEntries(Object.entries(data).filter(([k, v]) => v !== state.editing[k]));
      await api(studentUrl("/updatestu", state.editing.id), "PUT", changes);
    } else {
      await api("/create", "POST", data);
    }
    $("formDialog").close();
    toast(state.editing ? "Changes saved" : "Student added");
    refresh();
  } catch (error) {
    $("formError").textContent = error.message;
  } finally {
    $("saveBtn").disabled = false;
  }
});

$("rows").addEventListener("click", async (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  const { id } = button.parentElement.dataset;
  const { action } = button.dataset;

  if (action === "delete") {
    state.deleting = id;
    $("deleteText").textContent = `The record for ${id} will be removed permanently.`;
    return $("deleteDialog").showModal();
  }
  try {
    const student = await api(studentUrl("/student", id));
    action === "edit" ? openForm(student) : showStudent(student);
  } catch (error) { toast(error.message); }
});

$("confirmDelete").addEventListener("click", async () => {
  $("confirmDelete").disabled = true;
  try {
    await api(studentUrl("/deletestu", state.deleting), "DELETE");
    toast("Student deleted");
    refresh();
  } catch (error) {
    toast(error.message);
  } finally {
    $("confirmDelete").disabled = false;
    $("deleteDialog").close();
  }
});

$("findForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  try { showStudent(await api(studentUrl("/student", $("findId").value.trim()))); }
  catch (error) { toast(error.message); }
});

for (const id of ["course", "sortBy", "orderBy", "limit"]) {
  $(id).addEventListener("change", () => { state.page = 1; loadTable(); });
}
$("prev").addEventListener("click", () => { state.page--; loadTable(); });
$("next").addEventListener("click", () => { state.page++; loadTable(); });
$("addBtn").addEventListener("click", () => openForm());
document.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));

refresh();
