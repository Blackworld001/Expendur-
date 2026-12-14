
// ==========================================
// EXPENDUR - LIVE REIMBURSEMENT SYSTEM
// Task 13.7B + 13.7C
// ==========================================

(() => {

    "use strict";

    const API = "/api/finance/reimbursements";

    const state = {
        queue: [],
        history: [],
        summary: null,
        tab: "queue",
        search: "",
        department: "",
        sort: "oldest",
        from: "",
        to: "",
        saving: false
    };

    let root;


    // ======================================
    // 1. GENERAL UTILITIES
    // ======================================

    const escape = value => String(value ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");


    function money(amount, currency = "INR") {

        if (
            amount === null ||
            amount === undefined ||
            !Number.isFinite(Number(amount))
        ) {
            return "Unavailable";
        }

        try {

            return new Intl.NumberFormat("en-IN", {
                style: "currency",
                currency: currency
            }).format(Number(amount));

        } catch {

            return `${currency} ${Number(amount).toFixed(2)}`;

        }
    }


    function dateText(value) {

        if (!value) return "Unavailable";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return String(value);
        }

        return date.toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric",
            timeZone: "Asia/Kolkata"
        });
    }


    function dateKey(value = new Date()) {

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "";
        }

        const parts = new Intl.DateTimeFormat(
            "en-GB",
            {
                timeZone: "Asia/Kolkata",
                year: "numeric",
                month: "2-digit",
                day: "2-digit"
            }
        ).formatToParts(date);

        const get = type =>
            parts.find(p => p.type === type)?.value;

        return `${get("year")}-${get("month")}-${get("day")}`;
    }


    function icon(name) {

        return `<i data-lucide="${name}"></i>`;

    }


    function refreshIcons() {

        if (window.lucide) {
            window.lucide.createIcons();
        }

    }


    function amountOf(record) {

        return Number.isInteger(record.amount_minor)
            ? record.amount_minor / 100
            : null;

    }


    function claimId(record) {

        return record.expense_id || record.id || "";

    }


    function detailsURL(id) {

        return "/finance/payment-details?expense_id=" +
            encodeURIComponent(id);

    }


    // ======================================
    // 2. SECURE API REQUESTS
    // ======================================

    async function api(path = "", options = {}) {

        const response = await fetch(API + path, {

            ...options,

            credentials: "same-origin",

            cache: "no-store",

            headers: {
                "Accept": "application/json",
                ...(options.headers || {})
            }

        });

        if (response.status === 401) {

            window.location.href = "/session-expired";

            throw new Error("Session expired.");

        }

        if (response.status === 403) {

            window.location.href = "/unauthorized";

            throw new Error("Access denied.");

        }

        let data;

        try {

            data = await response.json();

        } catch {

            throw new Error(
                "Invalid server response. Please refresh."
            );

        }

        if (!response.ok || data.success !== true) {

            const error = new Error(
                data.message || "Request failed."
            );

            error.status = response.status;

            throw error;

        }

        return data;

    }


    // ======================================
    // 3. LOADING AND ERROR STATES
    // ======================================

    function loading(message = "Loading live records...") {

        root.innerHTML = `
            <div class="rb-loading" role="status">
                <div class="rb-spinner"></div>
                <p>${escape(message)}</p>
            </div>
        `;

    }


    function showError(error, retry) {

        root.innerHTML = `
            <section class="rb-panel rb-error-state">
                ${icon("alert-circle")}
                <h3>Unable to load information</h3>
                <p>${escape(error.message)}</p>
                <button class="rb-primary" id="rb-retry">
                    Try again
                </button>
            </section>
        `;

        root.querySelector("#rb-retry")
            .addEventListener("click", retry);

        refreshIcons();

    }


    // ======================================
    // 4. LOAD LIVE DASHBOARD
    // ======================================

    async function loadDashboard() {

        loading("Retrieving reimbursement records...");

        try {

            const [queue, summary, history] =
                await Promise.all([

                    api(),

                    api("/summary"),

                    api("/history")

                ]);

            state.queue = queue.expenses || [];

            state.summary = summary;

            state.history = history.reimbursements || [];

            renderDashboard();

        } catch (error) {

            showError(error, loadDashboard);

        }

    }


    // ======================================
    // 5. CURRENCY TOTALS
    // ======================================

    function totalHTML(field) {

        const totals =
            state.summary?.financial_totals || {};

        const currencies = Object.entries(totals);

        if (!currencies.length) {

            return `<strong>0</strong>`;

        }

        return currencies.map(([currency, values]) => `
            <strong>
                ${escape(money(values[field], currency))}
            </strong>
        `).join("");

    }


    function metric(label, value, symbol, note) {

        return `
            <article class="rb-metric">

                <div class="rb-metric-top">
                    <span>${escape(label)}</span>

                    <div class="rb-metric-icon">
                        ${icon(symbol)}
                    </div>
                </div>

                <div class="rb-metric-value">
                    ${value}
                </div>

                <small>${escape(note)}</small>

            </article>
        `;

    }


    // ======================================
    // 6. PAYMENT AGING
    // ======================================

    function renderAging() {

        const aging = state.summary?.aging || {};

        const buckets = [

            ["0_3_days", "0–3 days", "normal"],

            ["4_7_days", "4–7 days", "moderate"],

            ["8_15_days", "8–15 days", "warning"],

            ["over_15_days", "Over 15 days", "critical"],

            ["unknown", "Unknown", "unknown"]

        ];

        const total = Object.values(aging)
            .reduce((sum, n) => sum + Number(n || 0), 0);

        return `
            <section class="rb-panel">

                <div class="rb-section-heading">

                    <div>
                        <h3>Payment aging</h3>
                        <p>Days since finance approval</p>
                    </div>

                    ${icon("chart-no-axes-column")}

                </div>

                <div class="rb-aging">

                    ${buckets.map(([key, label, color]) => {

                        const count = Number(aging[key] || 0);

                        const percentage = total
                            ? Math.min(100, count / total * 100)
                            : 0;

                        return `
                            <div class="rb-aging-row">

                                <span>${label}</span>

                                <div class="rb-aging-track">

                                    <div
                                        class="rb-aging-fill ${color}"
                                        style="width:${percentage}%">
                                    </div>

                                </div>

                                <strong>${count}</strong>

                            </div>
                        `;

                    }).join("")}

                </div>

            </section>
        `;

    }


    // ======================================
    // 7. DASHBOARD STRUCTURE
    // ======================================

    function renderDashboard() {

        const stats = state.summary?.statistics || {};

        root.innerHTML = `

            <header class="rb-header">

                <div>

                    <span class="rb-eyebrow">
                        FINANCE / PAYMENT OPERATIONS
                    </span>

                    <h2>Reimbursements</h2>

                    <p>
                        Manage approved expenses and record
                        completed employee payments.
                    </p>

                </div>

                <button class="rb-primary" id="rb-refresh">
                    ${icon("refresh-cw")}
                    Refresh
                </button>

            </header>

            <div class="rb-metrics">

                ${metric(
                    "Awaiting payment",
                    `<strong>${Number(
                        stats.pending_reimbursements || 0
                    )}</strong>`,
                    "clock",
                    "Finance-approved claims"
                )}

                ${metric(
                    "Outstanding amount",
                    totalHTML("pending_amount"),
                    "wallet",
                    "Total awaiting reimbursement"
                )}

                ${metric(
                    "Completed payments",
                    `<strong>${Number(
                        stats.completed_reimbursements || 0
                    )}</strong>`,
                    "circle-check",
                    "Recorded reimbursements"
                )}

                ${metric(
                    "Total reimbursed",
                    totalHTML("reimbursed_amount"),
                    "landmark",
                    "Completed payment value"
                )}

            </div>

            ${renderAging()}

            <section class="rb-panel">

                <div class="rb-tabs">

                    <button
                        type="button"
                        data-rb-tab="queue"
                        class="${state.tab === "queue"
                            ? "active" : ""}">

                        ${icon("clock")}

                        Awaiting payment

                        <span>${state.queue.length}</span>

                    </button>

                    <button
                        type="button"
                        data-rb-tab="history"
                        class="${state.tab === "history"
                            ? "active" : ""}">

                        ${icon("history")}

                        Payment history

                        <span>${state.history.length}</span>

                    </button>

                </div>

                <div class="rb-filters">

                    <label>
                        Search

                        <input
                            type="search"
                            id="rb-search"
                            placeholder="Employee, claim or reference"
                            value="${escape(state.search)}">
                    </label>

                    <label>
                        Department

                        <select id="rb-department"></select>
                    </label>

                    <label>
                        Sort by

                        <select id="rb-sort">

                            <option value="oldest">
                                Oldest first
                            </option>

                            <option value="newest">
                                Newest first
                            </option>

                            <option value="employee">
                                Employee name
                            </option>

                            <option value="amount">
                                Currency, then highest amount
                            </option>

                        </select>

                    </label>

                    <label>
                        From date
                        <input type="date" id="rb-from"
                            value="${escape(state.from)}">
                    </label>

                    <label>
                        To date
                        <input type="date" id="rb-to"
                            value="${escape(state.to)}">
                    </label>

                    <button class="rb-secondary"
                            id="rb-clear-filters">
                        Clear filters
                    </button>

                </div>

                <div id="rb-table-count"></div>

                <div id="rb-table"></div>

            </section>

            <div class="rb-note">

                ${icon("shield-check")}

                Payments are made externally.
                EXPENDUR records completed transactions
                and maintains their activity history.

            </div>

        `;

        bindDashboard();

        renderDepartmentOptions();

        renderTable();

        refreshIcons();

    }


    // ======================================
    // 8. DASHBOARD EVENT HANDLERS
    // ======================================

    function bindDashboard() {

        root.querySelector("#rb-refresh")
            .addEventListener("click", loadDashboard);

        root.querySelectorAll("[data-rb-tab]")
            .forEach(button => {

                button.addEventListener("click", () => {

                    state.tab = button.dataset.rbTab;

                    state.department = "";

                    state.search = "";

                    state.from = "";

                    state.to = "";

                    state.sort = state.tab === "queue"
                        ? "oldest"
                        : "newest";

                    renderDashboard();

                });

            });

        root.querySelector("#rb-search")
            .addEventListener("input", event => {

                state.search = event.target.value;

                renderTable();

            });

        root.querySelector("#rb-department")
            .addEventListener("change", event => {

                state.department = event.target.value;

                renderTable();

            });

        const sort = root.querySelector("#rb-sort");

        sort.value = state.sort;

        sort.addEventListener("change", event => {

            state.sort = event.target.value;

            renderTable();

        });

        root.querySelector("#rb-from")
            .addEventListener("change", event => {

                state.from = event.target.value;

                renderTable();

            });

        root.querySelector("#rb-to")
            .addEventListener("change", event => {

                state.to = event.target.value;

                renderTable();

            });

        root.querySelector("#rb-clear-filters")
            .addEventListener("click", () => {

                state.search = "";

                state.department = "";

                state.from = "";

                state.to = "";

                state.sort = state.tab === "queue"
                    ? "oldest"
                    : "newest";

                renderDashboard();

            });

    }


    function currentRecords() {

        return state.tab === "queue"
            ? state.queue
            : state.history;

    }


    function renderDepartmentOptions() {

        const departments = [...new Set(

            currentRecords()

                .map(record => record.department)

                .filter(Boolean)

        )].sort();

        const select = root.querySelector("#rb-department");

        select.innerHTML = `
            <option value="">All departments</option>

            ${departments.map(department => `
                <option value="${escape(department)}">
                    ${escape(department)}
                </option>
            `).join("")}
        `;

        select.value = state.department;

    }


    // ======================================
    // 9. FILTERING AND SORTING
    // ======================================

    function filteredRecords() {

        const search = state.search.trim().toLowerCase();

        const dateField = state.tab === "queue"
            ? "approved_at"
            : "payment_date";

        const records = currentRecords().filter(record => {

            const searchable = [

                claimId(record),

                record.reimbursement_id,

                record.employee_name,

                record.employee_id,

                record.department,

                record.title,

                record.category,

                record.category_name,

                record.transaction_reference

            ].filter(Boolean).join(" ").toLowerCase();

            if (search && !searchable.includes(search)) {
                return false;
            }

            if (
                state.department &&
                record.department !== state.department
            ) {
                return false;
            }

            const recordDate = record[dateField]
                ? dateKey(record[dateField])
                : "";

            if (
                state.from &&
                (!recordDate || recordDate < state.from)
            ) {
                return false;
            }

            if (
                state.to &&
                (!recordDate || recordDate > state.to)
            ) {
                return false;
            }

            return true;

        });

        records.sort((a, b) => {

            if (state.sort === "amount") {

                const currencyOrder =
                    String(a.currency || "").localeCompare(
                        String(b.currency || "")
                    );

                return currencyOrder ||
                    (b.amount_minor || 0) -
                    (a.amount_minor || 0);

            }

            if (state.sort === "employee") {

                return String(a.employee_name || "")
                    .localeCompare(
                        String(b.employee_name || "")
                    );

            }

            const first = String(a[dateField] || "");

            const second = String(b[dateField] || "");

            return state.sort === "oldest"
                ? first.localeCompare(second)
                : second.localeCompare(first);

        });

        return records;

    }


    // ======================================
    // 10. REIMBURSEMENT TABLE
    // ======================================

    function renderTable() {

        const records = filteredRecords();

        const container = root.querySelector("#rb-table");

        root.querySelector("#rb-table-count").textContent =
            `${records.length} of ${currentRecords().length} records`;

        if (
            state.from &&
            state.to &&
            state.from > state.to
        ) {

            container.innerHTML = `
                <p class="rb-form-error">
                    From date cannot be after To date.
                </p>
            `;

            return;

        }

        if (!records.length) {

            container.innerHTML = `
                <div class="rb-empty">

                    ${icon("inbox")}

                    <h3>No records found</h3>

                    <p>
                        ${state.tab === "queue"
                            ? "No matching approved claims awaiting payment."
                            : "No matching completed payments."}
                    </p>

                </div>
            `;

            refreshIcons();

            return;

        }

        const history = state.tab === "history";

        container.innerHTML = `

            <div class="rb-table-scroll">

                <table class="rb-table">

                    <thead>

                        <tr>

                            <th>Employee</th>

                            <th>Expense / Reference</th>

                            <th>Amount</th>

                            <th>
                                ${history
                                    ? "Payment date"
                                    : "Approved date"}
                            </th>

                            <th>
                                ${history
                                    ? "Payment method"
                                    : "Waiting period"}
                            </th>

                            <th>Status</th>

                            <th>Action</th>

                        </tr>

                    </thead>

                    <tbody>

                        ${records.map(record => {

                            const id = claimId(record);

                            const days = record.waiting_days;

                            const agingClass =
                                days > 15 ? "critical" :
                                days > 7 ? "warning" :
                                "normal";

                            return `

                                <tr>

                                    <td>

                                        <strong>
                                            ${escape(
                                                record.employee_name ||
                                                "Unavailable"
                                            )}
                                        </strong>

                                        <small>
                                            ${escape(
                                                record.department ||
                                                "Department unavailable"
                                            )}
                                        </small>

                                    </td>

                                    <td>

                                        <strong>
                                            ${escape(
                                                record.title ||
                                                "Expense claim"
                                            )}
                                        </strong>

                                        <small>
                                            ${escape(id)}
                                        </small>

                                        <small>
                                            ${escape(
                                                record.category_name ||
                                                record.category ||
                                                ""
                                            )}
                                        </small>

                                    </td>

                                    <td class="rb-amount">

                                        ${escape(money(
                                            amountOf(record),
                                            record.currency
                                        ))}

                                    </td>

                                    <td>

                                        ${escape(dateText(
                                            history
                                                ? record.payment_date
                                                : record.approved_at
                                        ))}

                                    </td>

                                    <td>

                                        ${history

                                            ? `
                                                ${escape(
                                                    record.payment_method
                                                )}

                                                <small>
                                                    ${escape(
                                                        record.transaction_reference
                                                    )}
                                                </small>
                                            `

                                            : `
                                                <span class="rb-age ${agingClass}">

                                                    ${days == null
                                                        ? "Unknown"
                                                        : escape(days) + " days"}

                                                </span>
                                            `

                                        }

                                    </td>

                                    <td>

                                        <span class="rb-status ${
                                            history ? "paid" : "pending"
                                        }">

                                            ${history
                                                ? "Reimbursed"
                                                : "Awaiting payment"}

                                        </span>

                                    </td>

                                    <td>

                                        <a
                                            class="rb-view-link"
                                            href="${escape(detailsURL(id))}">

                                            ${history
                                                ? "View record"
                                                : "View payment"}

                                            ${icon("arrow-up-right")}

                                        </a>

                                    </td>

                                </tr>

                            `;

                        }).join("")}

                    </tbody>

                </table>

            </div>

        `;

        refreshIcons();

    }


    // ======================================
    // 11. PAYMENT DETAILS
    // ======================================

    async function loadDetails() {

        const params = new URLSearchParams(
            window.location.search
        );

        const id = params.get("expense_id");

        if (!id) {

            root.innerHTML = `
                <section class="rb-panel rb-empty">

                    ${icon("file-search")}

                    <h3>No claim selected</h3>

                    <a class="rb-primary"
                       href="/finance/reimbursements">

                        Open reimbursement queue

                    </a>

                </section>
            `;

            refreshIcons();

            return;

        }

        loading("Retrieving payment details...");

        try {

            const data = await api(
                "/" + encodeURIComponent(id)
            );

            renderDetails(data, id);

        } catch (error) {

            showError(error, loadDetails);

        }

    }


    function detail(label, value) {

        return `

            <div class="rb-detail-item">

                <span>${escape(label)}</span>

                <strong>
                    ${escape(value ?? "Unavailable")}
                </strong>

            </div>

        `;

    }


    function approvalCard(title, decision, officer) {

        return `

            <div class="rb-approval-card">

                <div class="rb-approval-icon">
                    ${icon("circle-check")}
                </div>

                <div>

                    <h4>${escape(title)}</h4>

                    <strong>
                        ${escape(officer || "Unavailable")}
                    </strong>

                    <p>
                        ${escape(dateText(decision.decided_at))}
                    </p>

                    <p>
                        ${escape(
                            decision.remarks ||
                            "No additional remarks."
                        )}
                    </p>

                </div>

            </div>

        `;

    }


    function renderDetails(data, id) {

        const expense = data.expense || {};

        const payment = data.reimbursement;

        const manager = expense.manager_decision || {};

        const finance = expense.finance_decision || {};

        root.innerHTML = `

            <header class="rb-header">

                <div>

                    <a class="rb-view-link"
                       href="/finance/reimbursements">

                        ${icon("arrow-left")}
                        Back to reimbursements

                    </a>

                    <h2>Payment details</h2>

                    <p>${escape(id)}</p>

                </div>

                <span class="rb-status ${
                    payment ? "paid" : "pending"
                }">

                    ${escape(expense.status || "Unavailable")}

                </span>

            </header>

            <section class="rb-payment-hero">

                <span>APPROVED REIMBURSEMENT</span>

                <h2>

                    ${escape(money(
                        amountOf(expense),
                        expense.currency
                    ))}

                </h2>

                <p>

                    ${escape(
                        expense.employee_name ||
                        "Employee unavailable"
                    )}

                    ·

                    ${escape(
                        expense.title || "Expense claim"
                    )}

                </p>

            </section>

            <div class="rb-detail-layout">

                <div class="rb-detail-column">

                    <section class="rb-panel">

                        <h3>Expense information</h3>

                        <div class="rb-detail-grid">

                            ${detail(
                                "Expense reference",
                                id
                            )}

                            ${detail(
                                "Employee",
                                expense.employee_name
                            )}

                            ${detail(
                                "Employee ID",
                                expense.employee_id
                            )}

                            ${detail(
                                "Department",
                                expense.department
                            )}

                            ${detail(
                                "Expense title",
                                expense.title
                            )}

                            ${detail(
                                "Category",
                                expense.category_name ||
                                expense.category
                            )}

                            ${detail(
                                "Merchant",
                                expense.merchant
                            )}

                            ${detail(
                                "Expense date",
                                dateText(expense.expense_date)
                            )}

                            ${detail(
                                "Finance approval date",
                                dateText(expense.approved_at)
                            )}

                            ${detail(
                                "Currency",
                                expense.currency
                            )}

                        </div>

                        <div class="rb-receipt-section">

                            <h4>Supporting receipts</h4>

                            <div id="rb-receipts">
                                Loading receipts...
                            </div>

                        </div>

                    </section>

                    <section class="rb-panel">

                        <h3>Approval trail</h3>

                        ${approvalCard(
                            "Manager approval",
                            manager,
                            manager.manager_name
                        )}

                        ${approvalCard(
                            "Finance approval",
                            finance,
                            finance.finance_name
                        )}

                    </section>

                </div>

                <div class="rb-detail-column">

                    ${payment

                        ? renderPaymentRecord(payment)

                        : data.can_record_payment

                            ? renderPaymentForm(expense)

                            : `
                                <section class="rb-panel">

                                    <h3>Payment unavailable</h3>

                                    <p>
                                        This expense cannot currently
                                        be reimbursed.
                                    </p>

                                </section>
                            `

                    }

                </div>

            </div>

        `;

        if (data.can_record_payment && !payment) {

            bindPaymentForm(id);

        }

        loadReceipts(id);

        refreshIcons();

    }


    // ======================================
    // 12. EXISTING RECEIPT ACCESS
    // ======================================

    async function loadReceipts(id) {

        const container = root.querySelector("#rb-receipts");

        if (!container) return;

        try {

            const base = "/api/finance/expenses/" +
                encodeURIComponent(id) + "/receipts";

            const response = await fetch(base, {
                credentials: "same-origin",
                cache: "no-store"
            });

            if (response.status === 401) {
                window.location.href = "/session-expired";
                return;
            }

            if (response.status === 403) {
                window.location.href = "/unauthorized";
                return;
            }

            const data = await response.json();

            if (!response.ok || !data.success) {

                throw new Error("Receipts unavailable.");

            }

            const receipts = data.receipts || [];

            container.innerHTML = receipts.length

                ? receipts.map(receipt => {

                    const url = base + "/" +
                        encodeURIComponent(receipt.receipt_id) +
                        "/preview";

                    return `

                        <a class="rb-receipt-link"
                           href="${escape(url)}"
                           target="_blank"
                           rel="noopener noreferrer">

                            ${icon("file-text")}

                            ${escape(
                                receipt.filename || "Receipt"
                            )}

                            ${icon("external-link")}

                        </a>

                    `;

                }).join("")

                : `<p>No supporting receipts found.</p>`;

            refreshIcons();

        } catch (error) {

            container.textContent = error.message;

        }

    }


    // ======================================
    // 13. PAYMENT RECORDING FORM
    // ======================================

    function renderPaymentForm(expense) {

        const today = dateKey();

        const minimum = expense.approved_at
            ? dateKey(expense.approved_at)
            : "";

        return `

            <section class="rb-panel rb-payment-panel">

                <h3>
                    ${icon("credit-card")}
                    Record payment
                </h3>

                <div class="rb-payment-warning">

                    ${icon("info")}

                    <p>
                        Complete the payment outside EXPENDUR
                        before recording it here.
                        This form does not transfer money.
                    </p>

                </div>

                <form id="rb-payment-form">

                    <label>

                        Approved amount

                        <input
                            type="text"
                            value="${escape(money(
                                amountOf(expense),
                                expense.currency
                            ))}"
                            readonly>

                        <small>
                            Amount locked to finance approval.
                        </small>

                    </label>

                    <label>

                        Payment method *

                        <select
                            name="payment_method"
                            id="rb-method"
                            required>

                            <option value="">
                                Select payment method
                            </option>

                            <option value="NEFT">NEFT</option>

                            <option value="IMPS">IMPS</option>

                            <option value="RTGS">RTGS</option>

                            <option value="UPI">UPI</option>

                            <option value="Cheque">Cheque</option>

                            <option value="Cash">Cash</option>

                        </select>

                    </label>

                    <label>

                        Payment date *

                        <input
                            type="date"
                            name="payment_date"
                            value="${today}"
                            min="${minimum}"
                            max="${today}"
                            required>

                    </label>

                    <label>

                        <span id="rb-reference-label">
                            Transaction reference *
                        </span>

                        <input
                            name="transaction_reference"
                            id="rb-reference"
                            minlength="3"
                            maxlength="100"
                            placeholder="Enter payment reference"
                            required>

                    </label>

                    <label>

                        Remarks

                        <textarea
                            name="remarks"
                            rows="4"
                            maxlength="1000"
                            placeholder="Optional payment remarks">
                        </textarea>

                    </label>

                    <label class="rb-confirmation">

                        <input
                            type="checkbox"
                            name="confirmed"
                            required>

                        <span>
                            I confirm that the full approved amount
                            has been successfully paid to the employee.
                        </span>

                    </label>

                    <p id="rb-payment-message"
                       role="alert"></p>

                    <button
                        type="submit"
                        id="rb-submit-payment"
                        class="rb-primary rb-full-width">

                        ${icon("check-circle")}

                        Record reimbursement

                    </button>

                </form>

            </section>

        `;

    }


    // ======================================
    // 14. PAYMENT METHOD INTERACTIONS
    // ======================================

    function bindPaymentForm(id) {

        const form = root.querySelector("#rb-payment-form");

        const method = root.querySelector("#rb-method");

        const reference = root.querySelector("#rb-reference");

        const label = root.querySelector("#rb-reference-label");

        method.addEventListener("change", () => {

            if (method.value === "Cash") {

                label.textContent = "Cash voucher number *";

                reference.placeholder = "Enter cash voucher number";

            } else if (method.value === "Cheque") {

                label.textContent = "Cheque reference *";

                reference.placeholder = "Enter cheque reference";

            } else if (method.value === "UPI") {

                label.textContent = "UPI transaction reference *";

                reference.placeholder = "Enter UPI transaction ID";

            } else {

                label.textContent = "Transaction reference / UTR *";

                reference.placeholder = "Enter bank payment reference";

            }

        });

        form.addEventListener("submit", event => {

            event.preventDefault();

            submitPayment(id, form);

        });

    }


    // ======================================
    // 15. SECURE PAYMENT SUBMISSION
    // ======================================

    async function submitPayment(id, form) {

        if (state.saving) return;

        const button = root.querySelector("#rb-submit-payment");

        const message = root.querySelector("#rb-payment-message");

        const formData = new FormData(form);

        const payment = {

            payment_method: formData.get("payment_method"),

            payment_date: formData.get("payment_date"),

            transaction_reference: String(
                formData.get("transaction_reference") || ""
            ).trim(),

            remarks: String(
                formData.get("remarks") || ""
            ).trim(),

            expected_status: "Approved",

            confirmed: formData.get("confirmed") === "on"

        };

        message.textContent = "";

        if (!/^[A-Za-z0-9][A-Za-z0-9._/-]{2,99}$/
            .test(payment.transaction_reference)) {

            message.className = "rb-form-error";

            message.textContent =
                "Enter a valid payment reference.";

            return;

        }

        if (!payment.confirmed) {

            message.className = "rb-form-error";

            message.textContent =
                "Confirm that payment has been completed.";

            return;

        }

        const confirmed = window.confirm(

            "Record this completed reimbursement?\n\n" +

            "Payment method: " + payment.payment_method + "\n" +

            "Reference: " + payment.transaction_reference + "\n\n" +

            "This will permanently record the payment " +

            "and mark the claim as Reimbursed."

        );

        if (!confirmed) return;

        state.saving = true;

        button.disabled = true;

        button.textContent = "Recording payment...";

        const controls = form.querySelectorAll(
            "input, select, textarea"
        );

        controls.forEach(control => {
            control.disabled = true;
        });

        try {

            const result = await api(

                "/" + encodeURIComponent(id) + "/payment",

                {

                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify(payment)

                }

            );

            // Payment was committed successfully.
            // Reload the details from Firestore.

            message.className = "rb-form-success";

            message.textContent = result.message;

            await loadDetails();

        } catch (error) {

            message.className = "rb-form-error";

            message.textContent = error.message;

            if (error.status === 400) {

                // Validation failed before committing.
                // Allow the officer to correct the form.

                button.disabled = false;

                button.textContent = "Record reimbursement";

                controls.forEach(control => {
                    control.disabled = false;
                });

            } else {

                // Status conflict or uncertain network result.
                // Do not allow blind resubmission.

                button.disabled = true;

                button.textContent = "Refresh required";

                const refresh = document.createElement("button");

                refresh.type = "button";

                refresh.className = "rb-secondary rb-full-width";

                refresh.textContent = "Refresh payment status";

                refresh.addEventListener("click", loadDetails);

                form.appendChild(refresh);

            }

        } finally {

            state.saving = false;

        }

    }


    // ======================================
    // 16. COMPLETED PAYMENT RECORD
    // ======================================

    function renderPaymentRecord(payment) {

        return `

            <section class="rb-panel">

                <div class="rb-success-banner">

                    ${icon("circle-check")}

                    <div>

                        <h3>Reimbursement recorded</h3>

                        <p>
                            Payment information has been saved.
                        </p>

                    </div>

                </div>

                <div class="rb-payment-record">

                    ${detail(
                        "Reimbursement ID",
                        payment.reimbursement_id
                    )}

                    ${detail(
                        "Paid amount",
                        money(
                            amountOf(payment),
                            payment.currency
                        )
                    )}

                    ${detail(
                        "Payment method",
                        payment.payment_method
                    )}

                    ${detail(
                        "Transaction reference",
                        payment.transaction_reference
                    )}

                    ${detail(
                        "Payment date",
                        dateText(payment.payment_date)
                    )}

                    ${detail(
                        "Processed by",
                        payment.processed_by_name
                    )}

                    ${detail(
                        "Recorded on",
                        dateText(payment.processed_at)
                    )}

                    ${detail(
                        "Verification",
                        payment.payment_verification ||
                        "Manually confirmed"
                    )}

                    ${detail(
                        "Remarks",
                        payment.remarks || "No remarks"
                    )}

                </div>

                <div class="rb-note">

                    ${icon("lock")}

                    This reimbursement has already been recorded.
                    Additional payment recording is disabled.

                </div>

                <a class="rb-primary rb-full-width"
                   href="/finance/payment-history">

                    ${icon("history")}

                    View payment history

                </a>

            </section>

        `;

    }


    // ======================================
    // 17. INITIALIZE REIMBURSEMENT MODULE
    // ======================================

    function initialize() {

        root = document.getElementById(
            "reimbursement-root"
        );

        if (!root) return;

        const currentPage = root.dataset.page;

        if (currentPage === "details") {

            loadDetails();

            return;

        }

        if (currentPage === "history") {

            state.tab = "history";

            state.sort = "newest";

        } else {

            state.tab = "queue";

            state.sort = "oldest";

        }

        loadDashboard();

    }


    if (document.readyState === "loading") {

        document.addEventListener(
            "DOMContentLoaded",
            initialize
        );

    } else {

        initialize();

    }

})();
