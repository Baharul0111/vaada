// Vaada web app on the UI-Pro kit: landing page (#/) + workspace dashboard (#/app).
// Plan, approvals, notifications, typed chat, demo controls, graph view and voice.
import { VoiceSession } from "/static/voice.js";

const R = window.R;
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const I = (name, size = 16) => (R?.icon ? R.icon(name, size) : "");
const ui = { scope: "team", plan: null, mode: "sandbox", lastApprovalIds: new Set(), state: null, voice: null, cy: null, view: null };
window.vaada = ui; // for tests / debugging

async function api(path, opts = {}) {
  const res = await fetch(path, {
    credentials: "same-origin",
    headers: opts.body ? { "Content-Type": "application/json" } : {},
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  let data = {};
  try { data = await res.json(); } catch { /* empty */ }
  if (!res.ok) {
    const err = new Error(data.error || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

function toast(text, ms = 4200) {
  const t = $("#toast");
  t.textContent = text;
  t.hidden = false;
  t.style.animation = "none";
  void t.offsetWidth;
  t.style.animation = "";
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), ms);
}

// ------------------------------------------------------------------ static art + icons
function paintIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => {
    if (!el.dataset.painted) { el.innerHTML = I(el.dataset.icon, el.closest(".orb-mic") ? 22 : 16); el.dataset.painted = "1"; }
  });
}
$("#brandMark").innerHTML = R.brandMark(36, "V");
$("#orbArt").innerHTML = R.heroArt("V");
$("#wakingArt").innerHTML = R.heroArt("V");
$("#aboutBtn").innerHTML = I("info", 18);
paintIcons();

// ------------------------------------------------------------------ waking up
async function wake() {
  const slow = setTimeout(() => $("#waking").classList.remove("hide"), 1500);
  for (let i = 0; i < 90; i++) {
    try {
      const s = await api("/api/state");
      if (s.ready) { clearTimeout(slow); $("#waking").classList.add("hide"); return s; }
    } catch { /* server still waking */ }
    $("#waking").classList.remove("hide");
    await new Promise((r) => setTimeout(r, 2000));
  }
  clearTimeout(slow);
  return null;
}

// ------------------------------------------------------------------ state
async function refreshState() {
  const s = await api("/api/state");
  ui.state = s;
  ui.mode = s.mode;
  const b = $("#modeBadge");
  if (s.mode === "owner") {
    b.className = "tag dot owner app-only";
    b.textContent = "Real mode · owner";
    b.title = "Owner mode: approved actions are real (Calendar, Gmail drafts, Jira)";
    $("#ownerBtn").textContent = "Log out";
    $("#p0Btn").lastChild.nodeValue = "Raise P0 in Jira (real)";
  } else {
    b.className = "tag dot sandbox app-only";
    b.textContent = "Practice mode · simulated";
    b.title = "Practice mode: nothing touches anyone's calendar, email or Jira";
    $("#ownerBtn").textContent = "Owner login";
    $("#p0Btn").lastChild.nodeValue = "Raise P0 in Jira";
  }
  $("#clock").textContent = s.now_label.replace(" IST", "");
  $("#clock").title = "Vaada's demo clock: " + s.now_label;
  if (s.owner_status && s.owner_status !== "ready") $("#demoHint").textContent = "Owner data: " + s.owner_status;
  else $("#demoHint").textContent = s.last_sync ? "Last read Jira and Gmail at " + new Date(s.last_sync).toLocaleTimeString() : "Vaada clock: " + s.now_label;
  return s;
}

// ------------------------------------------------------------------ plan
function srcChips(sources) {
  return sources.map((s) => `<span class="tag src ${esc(s.chip)}" title="${esc(s.title)}: “${esc(s.quote || "")}”">${esc(s.chip)}</span>`).join("");
}

function taskCard(t, i) {
  const merged = t.sources.length > 1 ? `<span class="tag merged-tag" title="Same task found in ${t.sources.length} places">merged ×${t.sources.length}</span>` : "";
  const check = t.needs_check ? `<span class="tag checkme" title="${esc(t.check_reason || "")}">check me</span>` : "";
  const conflicts = t.conflicts.map((c) => `<div class="conflict">${I("alert", 16)}<span>${esc(c)}</span></div>`).join("");
  const blocked = t.blocked_by.length ? `<div class="blocked">${I("clock", 14)}<span>Waiting for: ${esc(t.blocked_by.join(", "))}</span></div>` : "";
  const quote = t.sources[0]?.quote || t.quote;
  return `<li class="card" tabindex="0" data-task="${esc(t.task_id)}">
    <span class="rank">${String(i + 1).padStart(2, "0")}</span>
    <div class="title">${esc(t.title)}</div>
    <div class="meta"><span class="tag prio ${esc(t.priority)}">${esc(t.priority)}</span>
      <span class="who">${I("user", 14)}${esc(t.owner || "No owner")}</span><span class="due">${I("calendar", 14)}${esc(t.due_label || "No date")}</span>
      ${t.jira_key ? `<span class="tag ghost">${esc(t.jira_key)}</span>` : ""}${check}${merged}${srcChips(t.sources)}</div>
    ${conflicts}${blocked}
    ${quote ? `<div class="quote">“${esc(quote)}”</div>` : ""}
  </li>`;
}

function decisionCard(d) {
  return `<li class="card"><div class="title">${esc(d.summary)}</div>
    <div class="meta"><span class="who">${I("users", 14)}${esc(d.decided_by.join(", ") || "the team")}</span><span class="due">${I("pin", 14)}${esc(d.where.join(", "))}</span></div>
    ${d.quote ? `<div class="quote">“${esc(d.quote)}”</div>` : ""}</li>`;
}

async function refreshPlan() {
  ui.plan = await api("/api/plan");
  renderPlan();
  renderKpis();
}

function renderKpis() {
  const p = ui.plan;
  if (!p) return;
  const today = p.now.slice(0, 10);
  $("#kpiOpen").textContent = p.tasks.length;
  $("#kpiToday").textContent = p.tasks.filter((t) => t.due === today).length;
  $("#kpiMerged").textContent = p.tasks.concat(p.done).filter((t) => t.sources.length > 1).length;
}

function renderPlan() {
  const p = ui.plan;
  if (!p) return;
  const list = $("#planList");
  if (ui.scope === "decisions") list.innerHTML = p.decisions.map(decisionCard).join("") || "<li class='empty'>No decisions yet.</li>";
  else {
    const rows = ui.scope === "mine" ? p.mine : p.tasks;
    list.innerHTML = rows.map(taskCard).join("") || "<li class='empty'>Nothing here yet. Load the demo team or paste a meeting.</li>";
  }
}

// ------------------------------------------------------------------ approvals
const TYPE_LABEL = { email_draft: "Email draft", chat_message: "Chat message", calendar_event: "Calendar", date_change: "Date change", jira_comment: "Jira comment", mark_done: "Mark done" };

function approvalBody(a) {
  const p = a.payload;
  if (a.type === "email_draft" || a.type === "chat_message") return `To: ${(p.to_names?.length ? p.to_names : p.to || []).join(", ")}\nSubject: ${p.subject || ""}\n\n${p.body || ""}`;
  if (a.type === "calendar_event") {
    const s = new Date(p.start), e = new Date(p.end);
    const fmt = (d) => d.toLocaleString("en-IN", { timeZone: "Asia/Kolkata", weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
    return `${p.summary}\n${fmt(s)} – ${e.toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit" })} IST\nAttendees: ${(p.attendees || []).join(", ") || "—"}\nInvites go to: ${(p.invite || []).join(", ") || "nobody (no allowed emails)"}`;
  }
  if (a.type === "date_change") return `${p.title}\n${p.old_due || "no date"} → ${p.new_due}${p.jira_key ? `  (${p.jira_key})` : ""}${p.reason ? `\nWhy: ${p.reason}` : ""}`;
  if (a.type === "jira_comment") return `${p.jira_key}: ${p.text}`;
  if (a.type === "mark_done") return `${p.title}${p.jira_key ? ` (${p.jira_key})` : ""}`;
  return JSON.stringify(p, null, 1);
}

function editableFields(a) {
  if (a.type === "email_draft" || a.type === "chat_message") return ["subject", "body"];
  if (a.type === "calendar_event") return ["summary", "start"];
  if (a.type === "date_change") return ["new_due"];
  if (a.type === "jira_comment") return ["text"];
  return [];
}

function approvalCard(a) {
  const pending = a.status === "pending";
  const statusText = { done: "Done for real", simulated: "Simulated (practice mode)", skipped: "Skipped", failed: "Failed", approved: "Working…" }[a.status] || "";
  const resultMsg = a.result?.message || a.result?.error || "";
  const link = a.result?.html_link ? ` <a href="${esc(a.result.html_link)}" target="_blank" rel="noopener">open</a>` : "";
  return `<li class="card ${esc(a.status)}" data-id="${esc(a.approval_id)}">
    <div class="atype">${esc(TYPE_LABEL[a.type] || a.type)} · ${a.mode === "owner" ? "real" : "simulated"}</div>
    <div class="title">${esc(a.title)}</div>
    <div class="abody">${esc(approvalBody(a))}</div>
    ${pending ? `<div class="aactions">
      <button class="btn xs accent" data-act="approve">Approve ${I("check", 14)}</button>
      <button class="btn xs" data-act="edit">Edit</button>
      <button class="btn xs ghost-btn" data-act="skip">Skip</button></div>`
      : `<div class="astatus ${esc(a.status)}">${esc(statusText)} · ${esc(resultMsg)}${link}</div>`}
  </li>`;
}

async function refreshApprovals() {
  const { approvals } = await api("/api/approvals");
  const el = $("#approvals");
  const pending = approvals.filter((a) => a.status === "pending");
  $("#apprCount").textContent = pending.length;
  $("#sideCount").textContent = pending.length;
  el.innerHTML = approvals.slice(0, 30).map(approvalCard).join("") || "<li class='empty'>Nothing waiting. Vaada asks before doing anything.</li>";
  const fresh = pending.filter((a) => !ui.lastApprovalIds.has(a.approval_id));
  fresh.forEach((a) => el.querySelector(`[data-id="${a.approval_id}"]`)?.classList.add("flash"));
  ui.lastApprovalIds = new Set(approvals.map((a) => a.approval_id));
  ui.approvals = approvals;
}

$("#approvals").addEventListener("click", async (ev) => {
  const btn = ev.target.closest("button[data-act]");
  if (!btn) return;
  const card = btn.closest(".card");
  const id = card.dataset.id;
  const a = ui.approvals.find((x) => x.approval_id === id);
  if (btn.dataset.act === "edit") {
    if (card.querySelector(".edit-area")) return;
    const fields = editableFields(a);
    const box = document.createElement("div");
    box.innerHTML = fields.map((f) => `<label class="label muted" style="display:block;margin-top:8px">${f}</label><textarea class="edit-area" data-f="${f}" rows="${f === "body" ? 6 : 1}">${esc(a.payload[f] ?? "")}</textarea>`).join("")
      + `<div class="aactions"><button class="btn xs solid" data-act="save">Save changes</button></div>`;
    card.appendChild(box);
    return;
  }
  btn.disabled = true;
  try {
    if (btn.dataset.act === "save") {
      const changes = {};
      card.querySelectorAll(".edit-area").forEach((t) => (changes[t.dataset.f] = t.value));
      await api(`/api/approvals/${id}`, { method: "PATCH", body: changes });
      toast("Saved. Approve when ready.");
    } else if (btn.dataset.act === "approve") {
      const r = await api(`/api/approvals/${id}/approve`, { method: "POST" });
      toast(r.ok ? (r.message || "Done.") : (r.error || "Failed."));
    } else if (btn.dataset.act === "skip") {
      await api(`/api/approvals/${id}/skip`, { method: "POST" });
    }
  } catch (e) { toast(e.message); }
  await Promise.all([refreshApprovals(), refreshPlan()]);
});

// ------------------------------------------------------------------ notifications (.list rows with .when tiles)
function whenTile(iso) {
  const d = new Date(iso);
  const day = d.toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric" });
  const wd = d.toLocaleString("en-IN", { timeZone: "Asia/Kolkata", weekday: "short" });
  return `<div class="when"><div class="d">${esc(day)}</div><div class="m">${esc(wd)}</div></div>`;
}
const KIND_LABEL = { reminder: "Reminder", followup: "Follow-up", p0: "P0", info: "Info", conflict: "Conflict" };

async function refreshNotifications() {
  const { notifications } = await api("/api/notifications");
  $("#notifications").innerHTML = notifications.map((n) => `<div class="li ${esc(n.kind)}">${whenTile(n.created_at)}
      <div class="grow"><div class="title">${esc(n.text)}</div><div class="tiny muted">${esc(KIND_LABEL[n.kind] || n.kind)} · ${esc(new Date(n.created_at).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit" }))}</div></div></div>`).join("")
    || "<div class='empty-li'>No reminders yet.</div>";
}

async function refreshAll() {
  await refreshState();
  await Promise.all([refreshPlan(), refreshApprovals(), refreshNotifications()]);
  if (!$("#graphPanel").hidden) drawGraph();
}
window.vaadaRefresh = refreshAll;

// ------------------------------------------------------------------ transcript + typed chat
export function addMsg(role, text, via) {
  const el = document.createElement("div");
  el.className = `msg ${role}`;
  el.appendChild(document.createTextNode(text)); // always a text node: live captions update it in place
  if (via) { const v = document.createElement("span"); v.className = "via"; v.textContent = via; el.appendChild(v); }
  $("#transcript").appendChild(el);
  $("#transcript").scrollTop = 1e9;
  return el;
}

async function sendChat(text) {
  if (!text.trim()) return;
  addMsg("user", text, "typed");
  const thinking = addMsg("sys", "Vaada is thinking…");
  try {
    const r = await api("/api/chat", { method: "POST", body: { message: text } });
    thinking.remove();
    addMsg("bot", r.answer || "(no answer)", r.tools?.length ? "used: " + [...new Set(r.tools)].join(", ") : "");
  } catch (e) {
    thinking.remove();
    addMsg("sys", e.message);
  }
  await refreshAll();
}

$("#chatForm").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = $("#chatInput").value;
  $("#chatInput").value = "";
  sendChat(v);
});
$("#suggest").addEventListener("click", (e) => {
  const c = e.target.closest(".chip");
  if (c) sendChat(c.textContent);
});

// ------------------------------------------------------------------ plan tabs
document.querySelectorAll(".seg-btn").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".seg-btn").forEach((x) => { x.classList.toggle("active", x === b); x.setAttribute("aria-pressed", String(x === b)); });
  ui.scope = b.dataset.scope;
  $("#planTitle").textContent = { team: "Today's plan", mine: "My plan (Baharul)", decisions: "Decisions" }[ui.scope];
  renderPlan();
}));

// ------------------------------------------------------------------ side nav, tab bar, demo pill
document.querySelectorAll("[data-go]").forEach((a) => a.addEventListener("click", (e) => {
  e.preventDefault();
  const target = a.dataset.go;
  document.querySelectorAll(`.side .si, .tabbar a`).forEach((x) => x.classList.toggle("active", x.dataset.go === target));
  if (target === "graph") { openGraph(true); return; }
  document.getElementById(target)?.scrollIntoView({ behavior: "smooth", block: "start" });
}));
$("#demoPill").addEventListener("click", () => {
  const open = !$("#demo").classList.contains("open");
  $("#demo").classList.toggle("open", open);
  $("#demoPill").setAttribute("aria-expanded", String(open));
});
document.addEventListener("click", (e) => {
  if (!e.target.closest("#demo")) { $("#demo").classList.remove("open"); $("#demoPill").setAttribute("aria-expanded", "false"); }
});

// ------------------------------------------------------------------ demo controls
async function busy(btn, fn) {
  btn.disabled = true;
  try { await fn(); } catch (e) { toast(e.message, 6000); } finally { btn.disabled = false; }
}

$("#loadBtn").addEventListener("click", (e) => busy(e.currentTarget, async () => {
  await api("/api/demo/load", { method: "POST" });
  toast("Demo team loaded: Team Phoenix — 3 meetings, 2 chats, 3 emails, 8 Jira items.");
  await refreshAll();
}));
$("#resetBtn").addEventListener("click", (e) => busy(e.currentTarget, async () => {
  await api("/api/demo/reset", { method: "POST" });
  $("#transcript").innerHTML = "";
  toast("Demo reset to the start (Monday 1 PM).");
  await refreshAll();
}));
$("#ffBtn").addEventListener("click", (e) => busy(e.currentTarget, async () => {
  const r = await api("/api/demo/clock", { method: "POST", body: { at: "thursday9" } });
  toast(`Clock moved to ${r.now_label}. ${r.new.length} new reminder(s).`);
  await refreshAll();
}));
$("#p0Btn").addEventListener("click", (e) => busy(e.currentTarget, async () => {
  toast(ui.mode === "owner" ? "Creating a real P0 in Jira…" : "Raising a simulated P0…");
  const r = await api("/api/demo/p0", { method: "POST" });
  addMsg("bot", r.summary, `${r.simulated ? "simulated" : "real"} Jira ${r.issue_key} · re-plan ${r.replan_ms} ms`);
  if (ui.voice?.active) ui.voice.say(`A P0 just landed: ${r.issue_key}. ${r.summary}`);
  else speak(r.summary);
  await refreshAll();
}));

function speak(text) {
  try {
    if (!("speechSynthesis" in window)) return;
    const u = new SpeechSynthesisUtterance(text.replace(/->/g, "to"));
    u.rate = 1.05;
    speechSynthesis.cancel();
    speechSynthesis.speak(u);
  } catch { /* optional */ }
}

// paste
$("#pasteBtn").addEventListener("click", () => $("#pasteDlg").showModal());
$("#pasteText").addEventListener("input", () => ($("#pasteCount").textContent = `${$("#pasteText").value.length.toLocaleString()} / 20,000`));
$("#pasteForm").addEventListener("submit", async (e) => {
  if (e.submitter?.value === "cancel") return;
  e.preventDefault();
  const btn = $("#pasteGo");
  btn.disabled = true;
  btn.textContent = "Reading…";
  try {
    const r = await api("/api/ingest/paste", { method: "POST", body: { kind: $("#pasteKind").value, title: $("#pasteTitle").value, text: $("#pasteText").value } });
    $("#pasteDlg").close();
    const found = r.found.map((f) => `• ${f.kind}: ${f.title}${f.owner ? ` (${f.owner}` : " (no owner"}${f.due ? `, ${f.due})` : ", no date)"}`).join("\n");
    addMsg("bot", `I read it and found ${r.found.length} item(s):\n${found}`, "paste");
    $("#pasteText").value = "";
    await refreshAll();
  } catch (err) { toast(err.message, 6000); }
  btn.disabled = false;
  btn.textContent = "Read it";
});

// owner login
$("#ownerBtn").addEventListener("click", async () => {
  if (ui.mode === "owner") {
    await api("/api/owner/logout", { method: "POST" });
    toast("Back in practice mode.");
    return refreshAll();
  }
  $("#ownerErr").textContent = "";
  $("#passcode").value = "";
  $("#ownerDlg").showModal();
});
$("#ownerForm").addEventListener("submit", async (e) => {
  if (e.submitter?.value === "cancel") return;
  e.preventDefault();
  try {
    await api("/api/owner/login", { method: "POST", body: { passcode: $("#passcode").value } });
    $("#ownerDlg").close();
    toast("Real mode unlocked. Approved actions now touch your real Calendar, Gmail drafts and Jira.");
    await refreshAll();
  } catch (err) { $("#ownerErr").textContent = err.message; }
});

// about
$("#aboutBtn").addEventListener("click", async () => {
  const s = ui.state || (await refreshState());
  const names = { live: "Live voice", flash: "Flash (chat, extraction, drafts)", lite: "Flash-Lite (planner, judge)", embed: "Embeddings" };
  $("#aboutModels").innerHTML = Object.entries(s.models || {}).map(([k, v]) => `<dt>${esc(names[k] || k)}</dt><dd>${esc(v)}</dd>`).join("")
    + `<dt>Voice sessions</dt><dd>${s.voice.active}/${s.voice.max_concurrent} now · ${s.voice.today}/${s.voice.max_per_day} today</dd>`;
  $("#aboutDlg").showModal();
});

// ------------------------------------------------------------------ graph view
function openGraph(show) {
  $("#graphPanel").hidden = !show;
  $("#graphBtn").setAttribute("aria-pressed", String(show));
  $("#demo").classList.remove("open");
  if (show) drawGraph();
}
$("#graphBtn").addEventListener("click", () => openGraph($("#graphPanel").hidden));
$("#graphClose").addEventListener("click", () => openGraph(false));

function token(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

async function drawGraph() {
  const g = await api("/api/graph");
  if (!window.cytoscape) { $("#graphInfo").textContent = "Graph library failed to load."; return; }
  const ink = token("--ink"), accent = token("--accent"), soft = token("--accent-soft"), faint = token("--faint"), muted = token("--muted"), ink2 = token("--ink-2");
  ui.cy?.destroy();
  ui.cy = cytoscape({
    container: $("#cy"),
    elements: [...g.nodes, ...g.edges],
    style: [
      { selector: "node", style: { label: "data(label)", "font-family": "Archivo, sans-serif", "font-size": 9, color: ink, "text-wrap": "ellipsis", "text-max-width": 120, "text-valign": "bottom", "text-margin-y": 4, width: 18, height: 18 } },
      { selector: "node[type='person']", style: { "background-color": ink, width: 30, height: 30, "font-size": 11, "font-weight": 800 } },
      { selector: "node[type='task']", style: { "background-color": soft, "border-width": 2, "border-color": accent } },
      { selector: "node[?merged]", style: { "background-color": accent, width: 34, height: 34, "border-width": 3, "border-color": ink, "font-weight": 800 } },
      { selector: "node[?needs_check]", style: { "border-style": "dashed" } },
      { selector: "node[type='decision']", style: { "background-color": ink2, shape: "diamond", width: 24, height: 24 } },
      { selector: "node[type='source']", style: { "background-color": faint, shape: "round-rectangle", width: 22, height: 15, color: muted } },
      { selector: "node[type='jira']", style: { "background-color": faint, shape: "round-rectangle", width: 22, height: 15, color: muted } },
      { selector: "edge", style: { width: 1.2, "line-color": faint, "curve-style": "bezier", "target-arrow-shape": "triangle", "target-arrow-color": faint, "arrow-scale": .7, opacity: .7 } },
      { selector: "edge[kind='depends_on']", style: { "line-color": accent, "target-arrow-color": accent, "line-style": "dashed", width: 2, opacity: 1 } },
      { selector: ".faded", style: { opacity: .12 } },
    ],
    layout: { name: "cose", animate: false, nodeRepulsion: 9000, idealEdgeLength: 70, padding: 24 },
  });
  ui.cy.on("tap", "node", (e) => {
    const n = e.target;
    ui.cy.elements().addClass("faded");
    n.closedNeighborhood().removeClass("faded");
    const d = n.data();
    const links = n.neighborhood("node").map((x) => x.data("label")).join(" · ");
    $("#graphInfo").textContent = `${d.type}: ${d.label}${d.merged ? ` — merged from ${d.n_sources} places` : ""}${d.due ? ` — due ${d.due}` : ""}. Linked to: ${links}`;
  });
  ui.cy.on("tap", (e) => { if (e.target === ui.cy) ui.cy.elements().removeClass("faded"); });
}

// ------------------------------------------------------------------ voice
const orb = $("#orb");
function setOrb(stateName, text) {
  orb.classList.remove("live", "speaking", "connecting");
  if (stateName) orb.classList.add(stateName);
  if (text !== undefined) $("#orbStatus").textContent = text;
}
ui.voice = new VoiceSession({
  addMsg, setOrb, toast,
  onLatency: (ms) => ($("#latency").textContent = `First audio in ${(ms / 1000).toFixed(1)} s`),
  onAction: () => refreshAll(),
  handsFree: () => $("#handsFree").checked,
});
orb.addEventListener("click", () => {
  if ($("#handsFree").checked || !ui.voice.active) ui.voice.toggle();
});
orb.addEventListener("pointerdown", () => { if (!$("#handsFree").checked && ui.voice.active) ui.voice.setTalking(true); });
orb.addEventListener("pointerup", () => { if (!$("#handsFree").checked) ui.voice.setTalking(false); });
document.addEventListener("keydown", (e) => {
  if (e.code === "Space" && !e.repeat && document.activeElement?.tagName !== "INPUT" && document.activeElement?.tagName !== "TEXTAREA" && !$("#handsFree").checked && ui.voice.active) {
    e.preventDefault();
    ui.voice.setTalking(true);
  }
});
document.addEventListener("keyup", (e) => { if (e.code === "Space" && !$("#handsFree").checked) ui.voice.setTalking(false); });

// ------------------------------------------------------------------ landing page (#/)
function landingStats(plan) {
  // Real numbers from the demo team (sandbox plan): tasks per source, merged items, due per weekday.
  const all = plan.tasks.concat(plan.done);
  const per = { Meet: 0, Chat: 0, Mail: 0, Jira: 0 };
  all.forEach((t) => new Set(t.sources.map((s) => s.chip)).forEach((c) => { if (c in per) per[c] += 1; }));
  const merged = all.filter((t) => t.sources.length > 1).length;
  const monday = new Date(plan.now.slice(0, 10) + "T00:00:00");
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri"];
  const dueByDay = days.map((_, i) => {
    const d = new Date(monday.getTime() + i * 86400000);
    const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    return plan.tasks.filter((t) => t.due === key).length;
  });
  return { per, merged, total: all.length, dueByDay, days, dueWeek: dueByDay.reduce((a, b) => a + b, 0), decisions: plan.decisions.length };
}

function renderLanding(plan) {
  const st = plan ? landingStats(plan) : null;
  const hero = `<section class="hero">${R.curveBg("a")}${R.dots("left:46%;top:70px")}${R.twinkle("left:41%;top:18%", 18, true)}
    <div class="container hero-grid">
      <div class="hero-copy">
        <div class="eyebrow fade">Voice knowledge agent</div>
        <h1 class="mega mt-3">${["Every", "Promise", "<em>Kept.</em>"].map((l) => `<span class="w"><span>${l}</span></span>`).join("")}</h1>
        <p class="lead mt-3 fade">Vaada hears what your team promises in meetings, chat, mail and Jira, and tells you what matters now.</p>
        <div class="row wrap mt-4 fade" style="gap:22px"><a class="btn accent" href="#/app">Try the live demo ${I("arrow", 16)}</a><a class="play" href="https://github.com/Baharul0111/vaada" target="_blank" rel="noopener"><span class="c">${I("file", 18)}</span>Read the code</a></div>
      </div>
      <div class="hero-art" style="position:relative">${R.heroArt("V")}
        <div class="float-card" style="left:2%;top:16%"><span class="mini">${I("refresh", 18)}</span><div><b>P0 re-planned</b><span class="muted">2 dates moved</span></div></div>
        <div class="float-card" style="right:0;bottom:16%;animation-delay:-3s"><span class="mini" style="background:var(--accent)">${I("calCheck", 18)}</span><div><b>Invite booked</b><span class="muted">Thu 3:00 PM</span></div></div>
        <div style="position:absolute;left:-4%;bottom:2%">${R.spinBadge("Try it free • No sign-in • ", "#/app")}</div>
      </div>
    </div></section>`;
  const band = R.band(["Meetings", "Chat", "Gmail", "Jira", "Decisions", "Deadlines", "P0 Re-plan", "Voice"]);
  const showcase = st ? `<section class="section">${R.ghost("01", "right:2%;top:10px")}${R.dots("left:3%;bottom:60px")}
    <div class="container split showcase-split">
      <div data-reveal><div class="eyebrow">Dashboard preview</div><h2 class="h2 mt-2">One Team, <em>One Memory.</em></h2>
        <div class="stack mt-3">${[["layers", "Four sources", "Meet, Chat, Mail and Jira in one list."], ["target", "Ranked", "Most important work first."], ["shield", "Grounded", "Every answer names its source."]]
          .map(([ic, t, d]) => `<div class="row" style="align-items:flex-start;gap:14px"><span class="circle-btn" style="background:var(--accent-soft);color:var(--accent);flex:none">${I(ic, 18)}</span><div><div class="h4">${t}</div><div class="small muted">${d}</div></div></div>`).join("")}</div>
        <p class="source-note">Live numbers from the sample team “Team Phoenix”.</p></div>
      <div class="showcase" data-reveal style="--d:1">
        <div class="panel"><div class="row between"><div><div class="label muted">Demo week · open tasks</div><div class="h3 mt-1">Due This Week</div></div><span class="tag lav">${st.dueWeek} due</span></div>
          <div class="mt-2">${R.areaChart(st.dueByDay, st.days, { suffix: "" })}</div></div>
        <div style="display:grid;gap:16px">
          <div class="panel row" style="gap:16px">${R.donut(Math.round((st.merged / Math.max(1, st.total)) * 100))}<div><div class="h4">Merged items</div><div class="small muted">${st.merged} of ${st.total} tasks said in 2+ places</div></div></div>
          <div class="panel"><div class="h4" style="margin-bottom:6px">Tasks per source</div>${R.hbars(Object.entries(st.per).map(([k, v]) => [k, v, Math.max(...Object.values(st.per))]))}</div>
        </div></div>
    </div></section>` : "";
  const services = `<section class="section" style="padding-top:30px">${R.curveBg("b")}${R.ghost("02", "left:1%;top:0")}
    <div class="container split">
      <div data-reveal><div class="eyebrow">What it does</div><h2 class="h2 mt-2">Less Chasing, <em>More Doing.</em></h2><p class="muted mt-2" style="max-width:24rem">Ask, see the plan, approve. That's it.</p>
        <a class="btn sm mt-3" href="#/app">Open the demo ${I("arrow", 16)}</a></div>
      <div class="grid g3 stagger">${[
        { icon: "mic", title: "Ask by<br>Voice", sub: "Short spoken answers with sources.", art: "Hi" },
        { icon: "layers", title: "One Task,<br>One Node", sub: "Same task, three places, one card.", art: "1" },
        { icon: "alert", title: "Re-plan<br>on P0", sub: "See what slips, then approve.", art: "P0" },
      ].map((it, i) => R.serviceCard({ ...it, href: "#/app", art: R.wordArt({ text: it.art }), d: i })).join("")}</div>
    </div></section>`;
  const process = `<section class="section">${R.ghost("03", "right:2%;top:0")}${R.twinkle("left:5%;top:20%", 20)}
    <div class="container process">
      <div class="art" data-reveal>${R.knot({ cls: "" })}</div>
      <div data-reveal style="--d:1"><div class="eyebrow">How it works</div><h2 class="h2 mt-2">Three Steps.<br>Nothing <em>Lost.</em></h2></div>
      <div class="plist" data-reveal style="--d:2">${[["Listen", "Reads meetings, chat, mail and Jira."], ["Remember", "Merges the same task into one node."], ["Decide with you", "Proposes actions; waits for your yes."]]
        .map(([t, d], i) => `<div class="pi"><span class="n">0${i + 1}</span><div><div class="h4">${t}</div><div class="small muted">${d}</div></div></div>`).join("")}</div>
    </div></section>`;
  const facts = `<section class="section sm facts">${R.twinkle("right:8%;top:30%", 22)}
    <div class="container"><div data-reveal><div class="eyebrow">Product facts</div><h2 class="h2 mt-2">Built to <em>Ask First.</em></h2></div>
      <div class="stat3" data-reveal style="--d:1">
        <div><b data-count="4" data-suf="">0</b><span>sources read</span><span class="stat-sub">Meet · Chat · Gmail · Jira</span></div>
        <div><b data-count="1" data-suf="">0</b><span>work graph</span><span class="stat-sub">people, tasks, decisions</span></div>
        <div><b data-count="0" data-suf="">0</b><span>actions without your yes</span><span class="stat-sub">drafts only, never sent</span></div>
      </div></div></section>`;
  const footer = `<footer class="footer"><div class="container">
      ${R.ctaBanner("Ask Vaada <em>What Matters Now.</em>", "Practice mode is free and needs no sign-in.", "#/app", "Try the live demo")}
      <div class="top">
        <a href="#/" class="wordmark">${R.brandMark(36, "V")}<span>Vaada</span></a>
        <div class="footer-links"><a href="#/app">Live demo</a><a href="https://github.com/Baharul0111/vaada" target="_blank" rel="noopener">GitHub</a></div>
      </div>
      <div class="row between wrap mt-2 small muted"><span>© 2026 Team Solidary · MIT licence</span><span>Built with Gemini · runs on free tiers · demo team is sample data</span></div>
    </div></footer>`;
  const root = $("#landing");
  root.innerHTML = hero + band + showcase + services + process + facts + footer;
  R.reveal(root);
}

// ------------------------------------------------------------------ router
let refreshTimer = null;
async function route() {
  const hash = location.hash || "#/";
  if (!hash.startsWith("#/")) return;
  const view = hash.startsWith("#/app") ? "app" : "home";
  const changed = view !== ui.view;
  ui.view = view;
  document.body.classList.toggle("on-landing", view === "home");
  document.body.classList.toggle("on-app", view === "app");
  document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("active", a.dataset.nav === view));
  $("#landing").hidden = view !== "home";
  $("#appView").hidden = view !== "app";
  if (view !== "app") openGraph(false);
  if (changed) scrollTo(0, 0);
  clearInterval(refreshTimer);
  if (view === "app") {
    await refreshAll();
    refreshTimer = setInterval(() => refreshAll().catch(() => {}), 20000);
  } else if (changed || !$("#landing").innerHTML) {
    let plan = null;
    try { plan = await api("/api/plan"); } catch { /* landing still renders */ }
    renderLanding(plan);
  }
}
addEventListener("hashchange", () => route().catch((e) => toast(e.message)));
addEventListener("scroll", () => $("#nav")?.classList.toggle("scrolled", scrollY > 8), { passive: true });

// ------------------------------------------------------------------ boot
(async function boot() {
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  const s = await wake();
  if (!s) { toast("The server did not wake up. Please reload in a minute."); return; }
  await route();
})();
