"use strict";
// Find an element by its CSS selector.
function $(selector) {
  return document.querySelector(selector);
}
const role = document.body.dataset.role;
const page = document.body.dataset.page;
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icon = (n) => `<i data-lucide="${n}"></i>`,
  icons = () => window.lucide?.createIcons(),
  money = (n) =>
    Number(n || 0).toLocaleString("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    });
function toast(t) {
  const e = $("#toast");
  e.textContent = t;
  e.style.display = "block";
  clearTimeout(window.toastTimer);
  window.toastTimer = setTimeout(() => (e.style.display = "none"), 2800);
}
const link = (p, label, i) =>
  `<a class="tile" href="/${role}/${p}">${icon(i)}<span>${label}</span></a>`;
function status(s) {
  return `<span class="status ${esc(s.toLowerCase())}">${icon(/^(approved|paid|reimbursed|active|resolved)$/i.test(s) ? "check-circle" : /reject/i.test(s) ? "x-circle" : "clock")}${esc(s)}</span>`;
}
function panel(t, c) {
  return `<section class="panel"><h2>${t}</h2>${c}</section>`;
}

function empty(t) {
  return `<div class="empty">${icon("folder-open")}<p>${t}</p></div>`;
}
function field(n, v = "", type = "text") {
  let fieldIcon = "text-cursor-input";
  if (type === "email") fieldIcon = "mail";
  if (type === "date") fieldIcon = "calendar";
  if (type === "number") fieldIcon = "hash";
  if (type === "password") fieldIcon = "lock-keyhole";
  return `<label><span class="form-label-icon">${icon(fieldIcon)}${esc(({name:"Full name",employee_id:"Employee ID",email:"Work email",code:"Code",limit:"Spending limit",description:"Description"})[n] || n.replace(/_/g," ").replace(/^./, c => c.toUpperCase()))}</span><input name="${esc(n)}" type="${esc(type)}" value="${esc(v)}" required></label>`;
}
function modal(html, cb) {
  $("#dialog-content").innerHTML = html;
  $("#dialog").showModal();
  $("#dialog-form").onsubmit = (e) => {
    e.preventDefault();
    cb(new FormData(e.target));
    $("#dialog").close();
    render();
    toast("Demo record updated");
  };
  icons();
}

function table(rows, cols, action) {
  return `<div class="toolbar"><input id="search" placeholder="Search records" aria-label="Search records"><button id="export">${icon("download")} CSV</button></div><div class="table-wrap"><table><thead><tr>${cols.map(([k, t]) => `<th data-sort="${k}">${t} ↕</th>`).join("")}<th>Action</th></tr></thead><tbody>${rows.map((r) => `<tr>${cols.map(([k]) => `<td>${k === "status" ? status(r[k]) : k === "amount" || k === "limit" ? money(r[k]) : esc(r[k])}</td>`).join("")}<td>${action(r)}</td></tr>`).join("")}</tbody></table></div>${rows.length ? "" : empty("No records")}`;
}
const expenseCols = [
  ["id", "Reference"],
  ["title", "Expense"],
  ["date", "Date"],
  ["amount", "Amount"],
  ["status", "Status"],
];
const detail = (r, p = "expense-details") =>
  `<a href="/${role}/${p}?id=${encodeURIComponent(r.id)}" aria-label="View ${esc(r.id)}">${icon("arrow-up-right")}</a>`;
function expenseTable(rows) {
  return table(rows, expenseCols, (r) =>
    detail(
      r,
      role === "manager" || role === "finance"
        ? "approval-details"
        : role === "auditor"
          ? "risk-analysis"
          : "expense-details",
    ),
  );
}

function metric(i, v, n) {
  return `<div class="metric">${icon(i)}<strong>${v}</strong><span>${n}</span></div>`;
}
function chart() {
  const vals = Array.from({ length: 6 }, (_, i) =>
    db.expenses
      .filter((x) => Number(x.date.slice(-2)) === i + 1)
      .reduce((a, x) => a + Number(x.amount), 0),
  );
  return `<div class="chart" aria-label="Spending by day">${vals.map((v, i) => `<div class="bar" title="${money(v)}" style="height:${Math.max(3, (v / Math.max(...vals, 1)) * 100)}%"><span>${i + 1} Dec</span></div>`).join("")}</div><div style="height:24px"></div>`;
}

const navigationIcons = {
  overview: "layout-dashboard",
  "new-expense": "file-plus",
  "my-expenses": "wallet",
  drafts: "files",
  "expense-details": "file-text",
  "edit-expense": "file-pen-line",
  "receipt-upload": "upload-cloud",
  "receipt-vault": "archive",
  "receipt-verification": "scan-line",
  reimbursements: "hand-coins",
  "expense-history": "history",
  notifications: "bell",
  "my-profile": "circle-user-round",
  settings: "settings",
  "pending-approvals": "clipboard-list",
  "approval-details": "clipboard-check",
  "approval-history": "list-checks",
  "clarification-requests": "message-square-text",
  "team-expenses": "users",
  "team-members": "contact-round",
  "team-analytics": "chart-column",
  "all-expenses": "layers",
  "finance-approvals": "badge-check",
  "payment-queue": "credit-card",
  "payment-details": "receipt-text",
  "payment-history": "calendar-clock",
  policies: "book-open",
  "policy-editor": "book-open-check",
  "compliance-overview": "shield-check",
  reports: "file-chart-column",
  analytics: "chart-pie",
  "ai-assistant": "messages-square",
  "fraud-alerts": "shield-alert",
  "fraud-alert-details": "siren",
  "risk-analysis": "gauge",
  "receipt-forensics": "fingerprint",
  "duplicate-receipts": "copy",
  "duplicate-comparison": "scan-search",
  investigations: "folder-search",
  "investigation-details": "folder-open",
  "evidence-viewer": "microscope",
  "investigation-history": "folder-clock",
  "audit-logs": "scroll-text",
  employees: "users-round",
  "add-employee": "user-plus",
  "edit-employee": "user-round-pen",
  "employee-details": "contact",
  departments: "building-2",
  "department-details": "building",
  roles: "shield",
  permissions: "key-round",
  "expense-categories": "tags",
  "system-settings": "settings-2",
};
function navIcon(name) {
  return (
    navigationIcons[name.toLowerCase().replaceAll(" ", "-")] || "arrow-up-right"
  );
}

function bindTables() {
  let search = $("#search");
  if (search)
    search.oninput = () =>
      document
        .querySelectorAll("tbody tr")
        .forEach(
          (tr) =>
            (tr.hidden = !tr.textContent
              .toLowerCase()
              .includes(search.value.toLowerCase())),
        );
  document.querySelectorAll("th[data-sort]").forEach(
    (th, i) =>
      (th.onclick = () => {
        let body = th.closest("table").tBodies[0];
        let dir = th.dataset.dir === "1" ? -1 : 1;
        th.dataset.dir = dir;
        [...body.rows]
          .sort(
            (a, b) =>
              dir *
              a.cells[i].textContent.localeCompare(
                b.cells[i].textContent,
                undefined,
                { numeric: true },
              ),
          )
          .forEach((r) => body.append(r));
      }),
  );
  if ($("#export"))
    $("#export").onclick = () => {
      let csv = [...document.querySelectorAll("table tr")]
        .filter((r) => !r.hidden)
        .map((r) =>
          [...r.cells]
            .map((c) => '"' + c.textContent.replaceAll('"', '""') + '"')
            .join(","),
        )
        .join("\n");
      let a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
      a.download = "expendur-demo.csv";
      a.click();
      URL.revokeObjectURL(a.href);
    };
}

function upload() {
  return `<div class="drop" id="drop">${icon("upload-cloud")}<p>Drop a receipt</p><input id="file" type="file" accept="image/*,application/pdf"><div id="preview"></div><button type="button" id="rotate">${icon("rotate-cw")} Rotate</button> <button type="button" id="zoom">${icon("zoom-in")} Zoom</button></div>`;
}
function receipt(r) {
  return `<div class="receipt"><h2>${esc(r.merchant)}</h2><p>${esc(r.date)}</p><hr><p>${esc(r.title)}</p><hr><strong>${money(r.amount)}</strong><p>${esc(r.id)}</p><hr><small>DEMO RECEIPT</small></div>`;
}
function analysis() {
  let r = selected();
  return `<div class="split">${panel("Receipt", receipt(r))}${panel("Demo findings", `<div class="risk">${r.risk}<small>/100</small></div><progress max="100" value="${r.risk}"></progress><p>${r.risk >= 60 ? "High" : r.risk >= 30 ? "Moderate" : "Low"} risk · simulated</p><div class="form-grid">${field("Merchant", r.merchant)}${field("Amount", r.amount)}${field("Date", r.date)}${field("Invoice", r.id)}</div><p>Illustrative findings, not evidence of fraud.</p><button data-toast="Demo fields reviewed">${icon("check")} Verify</button>`)}</div>`;
}

const selected = () =>
  db.expenses.find(
    (x) => x.id === new URLSearchParams(location.search).get("id"),
  ) || db.expenses[0];
function decisions(r) {
  let actions =
    role === "employee"
      ? [["message-square", "Respond", "Pending manager review"]]
      : role === "finance" && r.status === "Approved"
        ? [["banknote", "Mark paid", "Reimbursed"]]
        : [
            [
              "stamp",
              "Approve",
              role === "manager" ? "Pending finance review" : "Approved",
            ],
            ["file-x", "Reject", "Rejected"],
            ["message-square", "Clarify", "Information required"],
            ["pause-circle", "Hold", "On hold"],
            ["flag", "Investigate", "Under investigation"],
          ];
  return `<div class="decision">${actions.map(([i, n, s]) => `<button data-decision="${s}" data-id="${r.id}" ${n === "Approve" ? 'class="primary"' : ""}>${icon(i)}${n}</button>`).join("")}</div>`;
}
function review() {
  let r = selected();
  return `<div class="split">${panel("Receipt / original", receipt(r))}${panel(esc(r.id), `<h1>${money(r.amount)}</h1><p>${esc(r.title)}</p>${status(r.status)}<div class="timeline"><span>Submitted</span><span>Review</span><span>Payment</span></div><p>${esc(r.notes)}</p>${decisions(r)}`)}</div>`;
}

function org(key) {
  let rows = db[key],
    cols =
      key === "employees"
        ? [
            ["id", "ID"],
            ["name", "Name"],
            ["department", "Department"],
            ["status", "Status"],
          ]
        : key === "policies"
          ? [
              ["id", "ID"],
              ["name", "Policy"],
              ["limit", "Limit"],
              ["status", "Status"],
            ]
          : [
              ["id", "ID"],
              ["name", "Name"],
              ["status", "Status"],
            ];
  return panel(
    "Records",
    `<button class="primary" data-org="${key}">${icon("plus")} Add</button>${table(rows, cols, (r) => `<button data-org="${key}" data-record="${r.id}" aria-label="Edit">${icon("pencil")}</button> <button data-toggle="${key}" data-record="${r.id}" aria-label="Change status">${icon("power")}</button>`)}`,
  );
}

function bindPreferences() {
  if ($("#reset-demo"))
    $("#reset-demo").onclick = () => {
      if (confirm("Reset demo records?")) {
        db = structuredClone(seed);
        save();
        render();
      }
    };
}
function bindPermissions() {
  document
    .querySelectorAll("[data-perm]")
    .forEach(
      (x) =>
        (x.onchange = () =>
          localStorage.setItem("perm-" + x.dataset.perm, x.checked)),
    );
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.hasAttribute("data-close")) $("#dialog").close();
  if (button.dataset.toast) toast(button.dataset.toast);
  if (typeof handleDecision === "function") handleDecision(button);
  if (typeof handleOrganization === "function") handleOrganization(button);
});

if ($("#shell")) {
  let shell = $("#shell");
  shell.classList.toggle(
    "collapsed",
    localStorage.getItem("sidebar-collapsed") === "true",
  );

  function arrow() {
    $("#collapse").innerHTML = icon(
      shell.classList.contains("collapsed") ? "chevron-right" : "chevron-left",
    );
    icons();
  }
  $("#collapse").onclick = () => {
    if (innerWidth <= 650) {
      shell.classList.remove("mobile-open");
      return;
    }
    shell.classList.toggle("collapsed");
    localStorage.setItem(
      "sidebar-collapsed",
      shell.classList.contains("collapsed"),
    );
    arrow();
  };
  $("#mobile").onclick = () => {
    shell.classList.remove("collapsed");
    shell.classList.toggle("mobile-open");
    arrow();
  };
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") shell.classList.remove("mobile-open");
  });
  arrow();
}
icons();
// ==========================================
// REAL LOGOUT FUNCTIONALITY
// ==========================================

const logoutButton = document.getElementById("logoutButton");

if (logoutButton) {
  let logoutInProgress = false;

  logoutButton.addEventListener("click", async (event) => {
    event.preventDefault();

    if (logoutInProgress) {
      return;
    }

    const confirmed = window.confirm("Are you sure you want to logout?");

    if (!confirmed) {
      return;
    }

    logoutInProgress = true;

    try {
      const response = await fetch("/api/auth/logout", {
        method: "POST",
        credentials: "same-origin",
        cache: "no-store",
      });

      const data = await response.json();

      if (!response.ok || !data.success) {
        throw new Error(data.message || "Logout failed.");
      }

      window.location.replace("/login");
    } catch (error) {
      console.error("Logout failed:", error);

      toast("Unable to logout. Please try again.");
    } finally {
      logoutInProgress = false;
    }
  });
}

// Revalidate restored dashboard pages

window.addEventListener("pageshow", async (event) => {
  if (!role || !event.persisted) {
    return;
  }

  try {
    const response = await fetch("/api/auth/me", {
      credentials: "same-origin",
      cache: "no-store",
    });

    if (!response.ok) {
      window.location.replace("/login");

      return;
    }

    const data = await response.json();

    const expectedRole = role === "admin" ? "super_admin" : role;

    if (!data.authenticated || data.role !== expectedRole) {
      window.location.replace("/login");
    }
  } catch (error) {
    window.location.replace("/login");
  }
});
