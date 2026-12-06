// Vaada web app: plan, approvals, notifications, typed chat, demo controls, graph view.
import { VoiceSession } from "/static/voice.js";

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ui = { scope: "team", plan: null, mode: "sandbox", lastApprovalIds: new Set(), state: null, voice: null, cy: null };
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
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), ms);
}

// ------------------------------------------------------------------ waking up
async function wake() {
  const slow = setTimeout(() => $("#waking").classList.remove("hide"), 1500);
  $("#waking").classList.add("hide");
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
    b.className = "badge owner";
    b.textContent = "Real mode · owner";
    b.title = "Owner mode: approved actions are real (Calendar, Gmail drafts, Jira)";
    $("#ownerBtn").textContent = "Log out";
    $("#p0Btn").textContent = "Raise P0 in Jira (real)";
  } else {
    b.className = "badge sandbox";
    b.textContent = "Practice mode · simulated";
    b.title = "Practice mode: nothing touches anyone's calendar, email or Jira";
    $("#ownerBtn").textContent = "Owner login";
    $("#p0Btn").textContent = "Raise P0 in Jira";
  }
  $("#clock").textContent = "Vaada clock: " + s.now_label;
  if (s.owner_status && s.owner_status !== "ready") $("#demoHint").textContent = "Owner data: " + s.owner_status;
  else $("#demoHint").textContent = s.last_sync ? "Last read Jira/Gmail: " + new Date(s.last_sync).toLocaleTimeString() : "";
  return s;
}

// ------------------------------------------------------------------ plan
function srcChips(sources) {
  return sources.map((s) => `<span class="src ${esc(s.chip)}" title="${esc(s.title)}: “${esc(s.quote || "")}”">${esc(s.chip)}</span>`).join("");
}

function taskCard(t, i) {
  const merged = t.sources.length > 1 ? `<span class="merged-tag" title="Same task found in ${t.sources.length} places">merged ×${t.sources.length}</span>` : "";
  const check = t.needs_check ? `<span class="checkme" title="${esc(t.check_reason || "")}">check me</span>` : "";
  const conflicts = t.conflicts.map((c) => `<div class="conflict">⚠ ${esc(c)}</div>`).join("");
  const blocked = t.blocked_by.length ? `<div class="blocked">⏸ Waiting for: ${esc(t.blocked_by.join(", "))}</div>` : "";
  const quote = t.sources[0]?.quote || t.quote;
  return `<li class="card" tabindex="0" data-task="${esc(t.task_id)}">
    <span class="rank">#${i + 1}</span>
    <div class="title">${esc(t.title)}</div>
    <div class="meta"><span class="prio ${esc(t.priority)}">${esc(t.priority)}</span>
      <span>👤 ${esc(t.owner || "No owner")}</span><span>📅 ${esc(t.due_label || "No date")}</span>
      ${t.jira_key ? `<span>${esc(t.jira_key)}</span>` : ""}${check}${merged}${srcChips(t.sources)}</div>
    ${conflicts}${blocked}
    ${quote ? `<div class="quote">“${esc(quote)}”</div>` : ""}
  </li>`;
}

function decisionCard(d) {
  return `<li class="card"><div class="title">${esc(d.summary)}</div>
    <div class="meta"><span>🧑‍⚖️ ${esc(d.decided_by.join(", ") || "the team")}</span><span>📍 ${esc(d.where.join(", "))}</span></div>
    ${d.quote ? `<div class="quote">“${esc(d.quote)}”</div>` : ""}</li>`;
}

async function refreshPlan() {
  ui.plan = await api("/api/plan");
  renderPlan();
}

function renderPlan() {
  const p = ui.plan;
  if (!p) return;
  const list = $("#planList");
  if (ui.scope === "decisions") list.innerHTML = p.decisions.map(decisionCard).join("") || "<li class='muted'>No decisions yet.</li>";
  else {
    const rows = ui.scope === "mine" ? p.mine : p.tasks;
    list.innerHTML = rows.map(taskCard).join("") || "<li class='muted'>Nothing here yet. Load the demo team or paste a meeting.</li>";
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
  const statusText = { done: "✓ Done for real", simulated: "✓ Simulated (practice mode)", skipped: "Skipped", failed: "✗ Failed", approved: "Working…" }[a.status] || "";
  const resultMsg = a.result?.message || a.result?.error || "";
  const link = a.result?.html_link ? ` <a href="${esc(a.result.html_link)}" target="_blank" rel="noopener">open</a>` : "";
  return `<li class="card ${esc(a.status)}" data-id="${esc(a.approval_id)}">
    <div class="atype">${esc(TYPE_LABEL[a.type] || a.type)} · ${a.mode === "owner" ? "real" : "simulated"}</div>
    <div class="title">${esc(a.title)}</div>
    <div class="abody">${esc(approvalBody(a))}</div>
    ${pending ? `<div class="aactions">
      <button class="btn small ok" data-act="approve">Approve</button>
      <button class="btn small" data-act="edit">Edit</button>
      <button class="btn small ghost" data-act="skip">Skip</button></div>`
      : `<div class="astatus ${esc(a.status)}">${esc(statusText)} ${esc(resultMsg)}${link}</div>`}
  </li>`;
}

async function refreshApprovals() {
  const { approvals } = await api("/api/approvals");
  const el = $("#approvals");
  const pending = approvals.filter((a) => a.status === "pending");
  $("#apprCount").textContent = pending.length;
  el.innerHTML = approvals.slice(0, 30).map(approvalCard).join("") || "<li class='muted'>Nothing waiting. Vaada asks before doing anything.</li>";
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
    box.innerHTML = fields.map((f) => `<label class="muted" style="font-size:12px">${f}</label><textarea class="edit-area" data-f="${f}" rows="${f === "body" ? 6 : 1}">${esc(a.payload[f] ?? "")}</textarea>`).join("")
      + `<div class="aactions"><button class="btn small primary" data-act="save">Save changes</button></div>`;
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

// ------------------------------------------------------------------ notifications
async function refreshNotifications() {
  const { notifications } = await api("/api/notifications");
  $("#notifications").innerHTML = notifications.map((n) => `<li class="${esc(n.kind)}">${esc(n.text)}<time>${esc(new Date(n.created_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", weekday: "short", hour: "numeric", minute: "2-digit" }))}</time></li>`).join("")
    || "<li class='muted'>No reminders yet.</li>";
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
  el.textContent = text;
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
  document.querySelectorAll(".seg-btn").forEach((x) => x.classList.toggle("active", x === b));
  ui.scope = b.dataset.scope;
  $("#planTitle").textContent = { team: "Today's plan", mine: "My plan (Baharul)", decisions: "Decisions" }[ui.scope];
  renderPlan();
}));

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
$("#graphBtn").addEventListener("click", () => {
  const show = $("#graphPanel").hidden;
  $("#graphPanel").hidden = !show;
  $("#graphBtn").setAttribute("aria-pressed", String(show));
  if (show) drawGraph();
});
$("#graphClose").addEventListener("click", () => { $("#graphPanel").hidden = true; $("#graphBtn").setAttribute("aria-pressed", "false"); });

async function drawGraph() {
  const g = await api("/api/graph");
  if (!window.cytoscape) { $("#graphInfo").textContent = "Graph library failed to load."; return; }
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  const ink = dark ? "#ecebf5" : "#1b1830";
  ui.cy?.destroy();
  ui.cy = cytoscape({
    container: $("#cy"),
    elements: [...g.nodes, ...g.edges],
    style: [
      { selector: "node", style: { label: "data(label)", "font-size": 9, color: ink, "text-wrap": "ellipsis", "text-max-width": 110, "text-valign": "bottom", "text-margin-y": 3, width: 18, height: 18 } },
      { selector: "node[type='person']", style: { "background-color": "#f59e0b", width: 26, height: 26, "font-size": 11, "font-weight": 700 } },
      { selector: "node[type='task']", style: { "background-color": "#94a3b8" } },
      { selector: "node[?merged]", style: { "background-color": "#6d4aff", width: 30, height: 30, "border-width": 3, "border-color": "#b9a8ff", "font-weight": 700 } },
      { selector: "node[?needs_check]", style: { "border-width": 3, "border-color": "#f0a845" } },
      { selector: "node[type='decision']", style: { "background-color": "#10b981", shape: "diamond", width: 24, height: 24 } },
      { selector: "node[type='source']", style: { "background-color": "#60a5fa", shape: "round-rectangle", width: 22, height: 16 } },
      { selector: "node[type='jira']", style: { "background-color": "#0c66e4", shape: "round-rectangle", width: 22, height: 16 } },
      { selector: "edge", style: { width: 1.2, "line-color": dark ? "#4a4560" : "#cfcbe0", "curve-style": "bezier", "target-arrow-shape": "triangle", "target-arrow-color": dark ? "#4a4560" : "#cfcbe0", "arrow-scale": .7 } },
      { selector: "edge[kind='depends_on']", style: { "line-color": "#f0a845", "target-arrow-color": "#f0a845", "line-style": "dashed", width: 2 } },
      { selector: "edge[kind='from_source']", style: { "line-color": "#93b4f5", "target-arrow-color": "#93b4f5" } },
      { selector: ".faded", style: { opacity: .15 } },
    ],
    layout: { name: "cose", animate: false, nodeRepulsion: 9000, idealEdgeLength: 70, padding: 20 },
  });
  ui.cy.on("tap", "node", (e) => {
    const n = e.target;
    const hood = n.closedNeighborhood();
    ui.cy.elements().addClass("faded");
    hood.removeClass("faded");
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

// ------------------------------------------------------------------ boot
(async function boot() {
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  const s = await wake();
  if (!s) { toast("The server did not wake up. Please reload in a minute."); return; }
  await refreshAll();
  setInterval(() => refreshAll().catch(() => {}), 20000);
})();
