"use strict";
async function startLiveAdmin() {
  const root =
    document.getElementById("view") || document.getElementById("records");
  const base = "/api/admin/";
  async function api(path, method = "GET", data) {
    const r = await fetch(base + path, {
      method,
      credentials: "same-origin",
      cache: "no-store",
      ...(data
        ? {
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data),
          }
        : {}),
    });
    const j = await r.json();
    if (!r.ok || !j.success) throw Error(j.message || "Request failed");
    return j;
  }
  const roleNames = ["employee", "manager", "finance", "auditor"];
  let deps = [],
    users = [],
    cats = [];
  const option = (v, n, sel) =>
    `<option value="${esc(v)}" ${v === sel ? "selected" : ""}>${esc(n)}</option>`;
  function form(title, html, submit) {
    let destination = "employees";
    if (title.includes("department")) destination = "departments";
    if (title.includes("category")) destination = "expense-categories";
    root.innerHTML = `<section class="editor-sheet"><header class="editor-title"><span class="editor-icon">${icon(destination === "employees" ? "user-round-plus" : "building-2")}</span><div><h2>${title}</h2><p>Manage your organization's workspace details.</p></div></header><form id="live-form" class="editor-form">${html}<p id="live-error" role="status"></p><footer class="editor-footer"><a href="/admin/${destination}">Cancel</a><button class="primary" type="submit">${icon("check")} ${title}</button></footer></form></section>`;
    const f = $("#live-form");
    f.onsubmit = async (e) => {
      e.preventDefault();
      const b = f.querySelector("button");
      b.disabled = true;
      try {
        await submit(Object.fromEntries(new FormData(f)));
        toast("Saved successfully");
        await load();
      } catch (e) {
        $("#live-error").textContent = e.message;
      } finally {
        b.disabled = false;
      }
    };
    icons();
  }
  function departmentForm(r) {
    form(
      r ? "Edit department" : "Add department",
      `${r ? "" : field("code")}${field("name", r?.name)}<label>Description<textarea name="description">${esc(r?.description)}</textarea></label>`,
      async (d) => {
        await api(
          "departments" + (r ? "/" + encodeURIComponent(r.id) : ""),
          r ? "PUT" : "POST",
          d,
        );
      },
    );
  }
  function categoryForm(r) {
    form(
      r ? "Edit category" : "Add category",
      `${r ? "" : field("code")}${field("name", r?.name)}<label>Description<textarea name="description">${esc(r?.description)}</textarea></label>`,
      async (d) => {
        await api(
          "categories" + (r ? "/" + encodeURIComponent(r.id) : ""),
          r ? "PUT" : "POST",
          d,
        );
      },
    );
  }
  function employeeForm(r) {
    let departments = '<option value="">Select department</option>';
    for (const department of deps) {
      if (department.active) departments += option(department.id, department.name, r?.department_id);
    }
    let managers = '<option value="">None</option>';
    for (const user of users) {
      if (user.active && user.role === "manager" && user.id !== r?.id) {
        managers += option(user.id, user.name + " / " + user.department, r?.manager_id);
      }
    }
    const descriptions = {employee:"Submit and track claims", manager:"Review team expenses", finance:"Manage reimbursements", auditor:"Investigate flagged claims"};
    const roleIcons = {employee:"user-round", manager:"users", finance:"wallet", auditor:"shield-check"};
    let roles = "";
    for (const role of roleNames) {
      let checked = role === (r?.role || "employee") ? "checked" : "";
      roles += `<label class="role-choice"><input type="radio" name="role" value="${role}" ${checked} required><span>${icon(roleIcons[role])}<strong>${role[0].toUpperCase()+role.slice(1)}</strong><small>${descriptions[role]}</small></span></label>`;
    }
    let personal = field("name", r?.name);
    if (!r) personal += field("employee_id") + field("email", "", "email");
    let password = r ? "" : '<label>Initial password<input name="password" type="password" minlength="12" maxlength="128" autocomplete="new-password" required><small>At least 12 characters.</small></label>';
    form(r ? "Edit employee" : "Add a team member", `
      <section class="editor-section"><header>${icon("contact")}<div><h3>Personal information</h3><p>Basic details of the employee.</p></div></header><div class="editor-grid">${personal}</div></section>
      <section class="editor-section"><header>${icon("building-2")}<div><h3>Organization details</h3><p>Department and reporting structure.</p></div></header><div class="editor-grid"><label>Department<select name="department_id" required>${departments}</select></label><label>Reporting manager<select name="manager_id">${managers}</select></label></div></section>
      <section class="editor-section"><header>${icon("shield-check")}<div><h3>Account and permissions</h3><p>Choose workspace access.</p></div></header><div class="role-grid">${roles}</div>${password}</section>`,
      async (d) => {
        await api(
          "employees" + (r ? "/" + encodeURIComponent(r.id) : ""),
          r ? "PUT" : "POST",
          d,
        );
        location.href = "/admin/employees";
      },
    );
  }
  function actions(r) {
    return r.role === "super_admin"
      ? "Protected"
      : `<button data-live-edit="${esc(r.id)}">Edit</button> <button data-live-status="${esc(r.id)}">${r.active ? "Deactivate" : "Activate"}</button>${r.role && r.active ? ` <button data-live-recovery="${esc(r.id)}">Recovery link</button>` : ""}`;
  }
  async function load() {
    try {
      root.textContent = "Loading live records…";
      if (page === "my-profile") {
        const u = (await api("profile")).profile;
        root.innerHTML = panel(
          "Authenticated profile",
          Object.entries(u)
            .map(
              ([k, v]) =>
                `<p><strong>${esc(k.replaceAll("_", " "))}</strong>: ${esc(v)}</p>`,
            )
            .join(""),
        );
      } else if (page === "roles" || page === "permissions") {
        root.innerHTML = panel(
          "Server-enforced role access",
          table(
            [
              { role: "employee", access: "Own expense workspace" },
              { role: "manager", access: "Manager workspace" },
              { role: "finance", access: "Finance workspace" },
              { role: "auditor", access: "Auditor workspace" },
              { role: "super_admin", access: "Organization administration" },
            ],
            [
              ["role", "Role"],
              ["access", "Workspace"],
            ],
            () => "",
          ) +
            "<p>Expense-level permissions will be implemented with their respective modules.</p>",
        );
      } else if (page === "expense-categories") {
        cats = (await api("categories")).categories;
        root.innerHTML = panel(
          "Expense categories",
          '<button class="primary" id="live-add">Add category</button>' +
            table(
              cats.map((c) => ({
                ...c,
                status: c.active ? "Active" : "Inactive",
              })),
              [
                ["code", "Code"],
                ["name", "Name"],
                ["description", "Description"],
                ["status", "Status"],
              ],
              actions,
            ),
        );
        $("#live-add").onclick = () => categoryForm();
      } else if (page === "audit-logs") {
        const j = await api("audit-logs");
        root.innerHTML = panel(
          "Administrative activity",
          table(
            j.logs,
            [
              ["action", "Action"],
              ["module", "Module"],
              ["target_id", "Reference"],
              ["created_at", "Time"],
            ],
            () => "",
          ),
        );
      } else if (page.includes("department")) {
        deps = (await api("departments")).departments;
        root.innerHTML = panel(
          "Departments",
          `<button class="primary" id="live-add">Add department</button>` +
            table(
              deps.map((d) => ({
                ...d,
                status: d.active ? "Active" : "Inactive",
              })),
              [
                ["code", "Code"],
                ["name", "Name"],
                ["description", "Description"],
                ["employee_count", "Active employees"],
                ["status", "Status"],
              ],
              actions,
            ),
        );
        $("#live-add").onclick = () => departmentForm();
      } else {
        [deps, users] = await Promise.all([
          api("departments").then((j) => j.departments),
          api("employees").then((j) => j.employees),
        ]);
        const id = new URLSearchParams(location.search).get("id");
        const r = users.find((u) => u.id === id);
        if (page === "add-employee") {
          employeeForm();
          return;
        }
        if (page === "edit-employee" && r && r.role !== "super_admin") {
          employeeForm(r);
          return;
        }
        if (page === "overview") {
          $("#metrics").innerHTML =
            metric("users-round", users.length, "Accounts") +
            metric("building-2", deps.length, "Departments") +
            metric("shield", 5, "Roles");
        }
        root.innerHTML = panel(
          "Employee directory",
          '<a class="primary" href="/admin/add-employee">Add employee</a>' +
            table(
              users.map((u) => ({
                ...u,
                status: u.active ? "Active" : "Inactive",
              })),
              [
                ["employee_id", "ID"],
                ["name", "Name"],
                ["email", "Email"],
                ["department", "Department"],
                ["role", "Role"],
                ["status", "Status"],
              ],
              actions,
            ),
        );
      }
      bindTables();
      icons();
      if ($("#export")) $("#export").textContent = "Export CSV";
    } catch (e) {
      root.textContent = e.message;
    }
  }
  root.addEventListener("click", async (e) => {
    const b = e.target.closest(
      "[data-live-edit],[data-live-status],[data-live-recovery]",
    );
    if (!b) return;
    const isDept = page.includes("department"),
      isCat = page === "expense-categories";
    const r = (isCat ? cats : isDept ? deps : users).find(
      (x) =>
        x.id ===
        (b.dataset.liveEdit || b.dataset.liveStatus || b.dataset.liveRecovery),
    );
    if (!r) return;
    if (b.dataset.liveRecovery) {
      if (
        !confirm(
          "Confirm employee identity before generating a private recovery link. Continue?",
        )
      )
        return;
      b.disabled = true;
      try {
        const j = await api(
          "employees/" + encodeURIComponent(r.id) + "/recovery",
          "POST",
          {},
        );
        root.innerHTML = panel(
          "Private password recovery link",
          '<p>Share only with the verified account owner. No email has been sent.</p><textarea readonly id="recovery-link" rows="5" style="width:100%"></textarea><button id="recovery-done">Done</button>',
        );
        $("#recovery-link").value = j.link;
        $("#recovery-done").onclick = load;
      } catch (e) {
        toast(e.message);
      } finally {
        b.disabled = false;
      }
      return;
    }
    if (b.dataset.liveEdit) {
      isCat ? categoryForm(r) : isDept ? departmentForm(r) : employeeForm(r);
      return;
    }
    if (!confirm("Change account or department status?")) return;
    b.disabled = true;
    try {
      await api(
        (isCat ? "categories/" : isDept ? "departments/" : "employees/") +
          encodeURIComponent(r.id) +
          (isCat ? "" : "/status"),
        "PATCH",
        { active: !r.active },
      );
      await load();
    } catch (e) {
      toast(e.message);
    } finally {
      b.disabled = false;
    }
  });
  await load();
}
