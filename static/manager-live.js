"use strict";

// 1. Configuration

const managerApi = "/api/manager";
const managerPage = document.body.dataset.page;

let managerClaims = [];
let managerReceipts = [];
let permanentManagerHistory = [];
let currentManagerClaim = null;
let selectedReceipt = 0;
let receiptZoom = 100;
let decisionSubmitting = false;
let intelligenceRequest = 0;

function managerElement(id) {
    return document.getElementById(id);
}

// 2. Backend communication

async function managerRequest(path, method = "GET", requestData = null) {
    const options = {
        method: method,
        credentials: "same-origin",
        cache: "no-store"
    };

    if (requestData !== null) {
        options.headers = {
            "Content-Type": "application/json"
        };
        options.body = JSON.stringify(requestData);
    }

    const response = await fetch(managerApi + path, options);
    const data = await response.json();

    if (!response.ok || !data.success) {
        throw new Error(data.message || "Unable to complete request.");
    }

    return data;
}

function managerExpensePath(claimId) {
    return "/expenses/" + encodeURIComponent(claimId);
}

// 3. Common formatting

function managerMoney(amount, currency = "INR") {
    return Number(amount || 0).toLocaleString("en-IN", {
        style: "currency",
        currency: currency || "INR",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}

function managerDate(value, includeTime = false) {
    if (!value) {
        return "Not available";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return "Not available";
    }

    const options = {
        day: "2-digit",
        month: "short",
        year: "numeric"
    };

    if (includeTime) {
        options.hour = "2-digit";
        options.minute = "2-digit";
    }

    return date.toLocaleString("en-IN", options);
}

function managerEmpty(message) {
    return `
        <div class="manager-empty">
            <i data-lucide="inbox"></i>
            <h3>No records found</h3>
            <p>${esc(message)}</p>
        </div>
    `;
}

function managerError(container, message) {
    if (!container) {
        return;
    }

    container.innerHTML = `
        <div class="manager-error">
            <i data-lucide="circle-alert"></i>
            <div>
                <strong>Unable to load information</strong>
                <p>${esc(message)}</p>
            </div>
        </div>
    `;

    icons();
}

function managerStatus(status) {
    let style = "neutral";
    let iconName = "clock";

    if (status === "Pending manager review") {
        style = "pending";
    } else if (status === "Rejected") {
        style = "rejected";
        iconName = "file-x";
    } else if (
        status === "Approved" ||
        status === "Reimbursed"
    ) {
        style = "approved";
        iconName = "circle-check";
    }

    return `
        <span class="manager-status ${style}">
            <i data-lucide="${iconName}"></i>
            ${esc(status)}
        </span>
    `;
}

function managerDetailField(iconName, label, value) {
    return `
        <div class="manager-detail-field">
            <i data-lucide="${iconName}"></i>
            <div>
                <span>${esc(label)}</span>
                <strong>${esc(String(value ?? "Not available"))}</strong>
            </div>
        </div>
    `;
}

function reviewSectionHeading(iconName, title, description, style = "") {
    return `
        <div class="review-section-heading">
            <div class="review-section-icon ${style}">
                <i data-lucide="${iconName}"></i>
            </div>
            <div>
                <h3>${esc(title)}</h3>
                <p>${esc(description)}</p>
            </div>
        </div>
    `;
}

// 4. Manager dashboard

function getPageClaims() {
    const claims = [];

    for (const claim of managerClaims) {
        if (
            managerPage === "overview" ||
            managerPage === "pending-approvals"
        ) {
            if (claim.status === "Pending manager review") {
                claims.push(claim);
            }
        } else {
            claims.push(claim);
        }
    }

    return claims;
}

function renderManagerTable(claims) {
    const container = managerElement("manager-records");

    if (!container) {
        return;
    }

    if (claims.length === 0) {
        container.innerHTML = managerEmpty(
            "There are no reimbursement claims to display."
        );
        icons();
        return;
    }

    let rows = "";

    for (const claim of claims) {
        const url = "/manager/approval-details?id=" +
            encodeURIComponent(claim.id);

        rows += `
            <tr>
                <td>
                    <div class="manager-claim-name">
                        <div class="manager-receipt-icon">
                            <i data-lucide="receipt-text"></i>
                        </div>
                        <div>
                            <strong>${esc(claim.title)}</strong>
                            <small>${esc(claim.id)}</small>
                        </div>
                    </div>
                </td>
                <td>${esc(claim.employee || "Not available")}</td>
                <td>${esc(claim.category || "Not available")}</td>
                <td>${esc(managerDate(claim.submitted_at))}</td>
                <td class="manager-table-amount">
                    ${managerMoney(claim.amount, claim.currency)}
                </td>
                <td>${managerStatus(claim.status)}</td>
                <td>
                    <a href="${url}" class="manager-review-button">
                        View
                        <i data-lucide="arrow-up-right"></i>
                    </a>
                </td>
            </tr>
        `;
    }

    container.innerHTML = `
        <div class="table-wrap">
            <table class="manager-table">
                <thead>
                    <tr>
                        <th>Reimbursement</th>
                        <th>Employee</th>
                        <th>Category</th>
                        <th>Submitted</th>
                        <th>Amount</th>
                        <th>Status</th>
                        <th>Action</th>
                    </tr>
                </thead>
                <tbody>${rows}</tbody>
            </table>
        </div>
        <div class="manager-table-footer">
            Showing ${claims.length} claim(s)
        </div>
    `;

    icons();
}

function renderManagerMetrics() {
    let totalAmount = 0;
    let pendingAmount = 0;
    let pendingCount = 0;

    for (const claim of managerClaims) {
        const amount = Number(claim.amount || 0);

        totalAmount += amount;

        if (claim.status === "Pending manager review") {
            pendingCount++;
            pendingAmount += amount;
        }
    }

    const metrics = {
        "total-claims": managerClaims.length,
        "pending-claims": pendingCount,
        "total-amount": managerMoney(totalAmount),
        "pending-amount": managerMoney(pendingAmount)
    };

    for (const id in metrics) {
        const element = managerElement(id);

        if (element) {
            element.textContent = metrics[id];
        }
    }
}

function searchManagerClaims() {
    const input = managerElement("manager-search");
    const search = input ? input.value.trim().toLowerCase() : "";

    let matches = [];

    for (const claim of getPageClaims()) {
        const text = [
            claim.title,
            claim.employee,
            claim.id,
            claim.category
        ].join(" ").toLowerCase();

        if (text.includes(search)) {
            matches.push(claim);
        }
    }

    if (managerPage === "overview") {
        matches = matches.slice(0, 5);
    }

    renderManagerTable(matches);
}

async function loadManagerClaims() {
    const container = managerElement("manager-records");

    if (!container) {
        return;
    }

    container.textContent = "Loading reimbursement claims...";

    try {
        const data = await managerRequest("/expenses");
        managerClaims = data.expenses || [];

        if (managerPage === "overview") {
            renderManagerMetrics();
        }

        searchManagerClaims();

    } catch (error) {
        managerError(container, error.message);
    }
}

// 5. Claim review workspace

function reviewSummaryItem(iconName, label, value, id = "") {
    const idAttribute = id ? `id="${id}"` : "";

    return `
        <div class="review-summary-item">
            <i data-lucide="${iconName}"></i>
            <div>
                <span>${esc(label)}</span>
                <strong ${idAttribute}>${esc(String(value))}</strong>
            </div>
        </div>
    `;
}

async function loadManagerClaimDetails() {
    const container = managerElement("manager-claim-details");
    const parameters = new URLSearchParams(window.location.search);
    const claimId = parameters.get("id");

    if (!claimId) {
        managerError(container, "Claim reference is missing.");
        return;
    }

    intelligenceRequest++;

    try {
        const data = await managerRequest(managerExpensePath(claimId));
        const claim = data.expense;

        currentManagerClaim = claim;

        container.innerHTML = `
            <section class="review-heading">
                <div class="review-heading-symbol">
                    <i data-lucide="file-search"></i>
                </div>

                <div class="review-heading-text">
                    <span class="review-eyebrow">
                        REIMBURSEMENT REVIEW
                    </span>

                    <h2>${esc(claim.title)}</h2>

                    <p>
                        ${esc(claim.id)} ·
                        ${esc(claim.employee || "Employee")}
                    </p>
                </div>

                ${managerStatus(claim.status)}
            </section>

            <section class="review-summary">

                ${reviewSummaryItem(
                    "wallet",
                    "Claimed amount",
                    managerMoney(claim.amount, claim.currency)
                )}

                ${reviewSummaryItem(
                    "tags",
                    "Category",
                    claim.category || "Not available"
                )}

                ${reviewSummaryItem(
                    "calendar-days",
                    "Submitted on",
                    managerDate(claim.submitted_at)
                )}

                ${reviewSummaryItem(
                    "paperclip",
                    "Attachments",
                    "Loading...",
                    "review-receipt-count"
                )}

            </section>

            <section class="review-section">

                ${reviewSectionHeading(
                    "clipboard-list",
                    "Expense information",
                    "Details submitted by the employee."
                )}

                <div class="review-information-grid">

                    ${managerDetailField(
                        "user-round", "Employee", claim.employee
                    )}

                    ${managerDetailField(
                        "store", "Merchant", claim.merchant
                    )}

                    ${managerDetailField(
                        "calendar-days", "Expense date",
                        managerDate(claim.date)
                    )}

                    ${managerDetailField(
                        "credit-card", "Payment method", claim.method
                    )}

                </div>

                <div class="review-description">
                    <span>Business purpose</span>
                    <p>${esc(claim.description || "No description provided.")}</p>
                </div>

            </section>

            <!-- Two-column receipt workspace -->

            <div class="review-workspace">

                <section class="review-section receipt-section">

                    ${reviewSectionHeading(
                        "receipt-text",
                        "Original receipt",
                        "Employee-submitted evidence."
                    )}

                    <div id="receipt-navigation"></div>

                    <div id="receipt-viewer" class="receipt-viewer">
                        Loading receipt attachments...
                    </div>

                    <div id="receipt-controls"></div>

                </section>

                <section class="review-section">

                    ${reviewSectionHeading(
                        "scan-text",
                        "Receipt intelligence",
                        "Information extracted using OCR and AI.",
                        "peach"
                    )}

                    <div id="receipt-intelligence-live" aria-live="polite">
                        Reading receipt information...
                    </div>

                </section>

            </div>

            <!-- Full-width receipt items -->

            <section class="review-section review-full-width">

                ${reviewSectionHeading(
                    "list",
                    "Receipt items",
                    "Individual products and services listed on the receipt."
                )}

                <div id="receipt-items-live">
                    Waiting for receipt analysis...
                </div>

            </section>

            <!-- Full-width claim comparison -->

            <section class="review-section review-full-width">

                ${reviewSectionHeading(
                    "clipboard-check",
                    "Claim comparison",
                    "Compare employee information with the original receipt."
                )}

                <div id="claim-comparison-live">
                    Waiting for receipt analysis...
                </div>

            </section>

            <!-- Full-width duplicate detection -->

            <section class="review-section review-full-width">

                ${reviewSectionHeading(
                    "fingerprint",
                    "Duplicate receipt detection",
                    "Check for matching receipts across submitted expenses.",
                    "peach"
                )}

                <div id="receipt-duplicates-live" aria-live="polite">
                    Waiting for duplicate verification...
                </div>

            </section>

            <!-- Full-width original OCR text -->

            <section class="review-section review-full-width">

                ${reviewSectionHeading(
                    "file-text",
                    "Original OCR text",
                    "Raw text recognised from the uploaded receipt."
                )}

                <div id="receipt-raw-text-live">
                    Waiting for receipt analysis...
                </div>

            </section>

            ${renderManagerDecisionSection(claim)}
        `;

        icons();

        await loadManagerReceipts(claimId);

        connectManagerDecisionButtons();
        startAutomaticIntelligence();

    } catch (error) {
        managerError(container, error.message);
    }
}

// 6. Receipt attachments

async function loadManagerReceipts(claimId) {
    const viewer = managerElement("receipt-viewer");
    const counter = managerElement("review-receipt-count");

    managerReceipts = [];
    selectedReceipt = 0;
    receiptZoom = 100;

    try {
        const data = await managerRequest(
            managerExpensePath(claimId) + "/receipts"
        );

        managerReceipts = data.receipts || [];

        counter.textContent = managerReceipts.length + " receipt(s)";

        if (managerReceipts.length === 0) {
            viewer.innerHTML = managerEmpty(
                "No receipts are attached to this claim."
            );
            icons();
            return;
        }

        renderReceiptNavigation();
        renderReceiptPreview();

    } catch (error) {
        counter.textContent = "Unavailable";
        managerError(viewer, error.message);
    }
}

function formatReceiptSize(size) {
    const bytes = Number(size || 0);

    if (bytes >= 1024 * 1024) {
        return (bytes / (1024 * 1024)).toFixed(2) + " MB";
    }

    return (bytes / 1024).toFixed(1) + " KB";
}

function renderReceiptNavigation() {
    const navigation = managerElement("receipt-navigation");
    let buttons = "";

    for (let index = 0; index < managerReceipts.length; index++) {
        let activeClass = "";

        if (index === selectedReceipt) {
            activeClass = "active";
        }

        buttons += `
            <button type="button"
                    class="receipt-tab ${activeClass}"
                    data-receipt-index="${index}"
                    aria-pressed="${index === selectedReceipt}">
                <i data-lucide="file-text"></i>
                Receipt ${index + 1}
            </button>
        `;
    }

    navigation.innerHTML = `
        <div class="receipt-tabs">${buttons}</div>
    `;

    for (const button of navigation.querySelectorAll(".receipt-tab")) {
        button.onclick = function () {
            selectedReceipt = Number(button.dataset.receiptIndex);
            receiptZoom = 100;

            renderReceiptNavigation();
            renderReceiptPreview();
            startAutomaticIntelligence();
        };
    }

    icons();
}

function receiptToolButton(id, iconName, label) {
    return `
        <button type="button" id="${id}"
                title="${label}" aria-label="${label}">
            <i data-lucide="${iconName}"></i>
        </button>
    `;
}

function renderReceiptPreview() {
    const receipt = managerReceipts[selectedReceipt];
    const viewer = managerElement("receipt-viewer");
    const controls = managerElement("receipt-controls");

    if (!receipt) {
        return;
    }

    const previewUrl = esc(receipt.preview_url);
    const isPdf = receipt.mime_type === "application/pdf";

    if (isPdf) {
        viewer.innerHTML = `
            <iframe class="receipt-pdf"
                    src="${previewUrl}"
                    title="Original PDF receipt">
            </iframe>
        `;
    } else {
        viewer.innerHTML = `
            <img id="original-receipt-image"
                 class="receipt-image"
                 src="${previewUrl}"
                 alt="Original reimbursement receipt">
        `;
    }

    controls.innerHTML = `
        <div class="receipt-toolbar">

            <div class="receipt-zoom-controls">

                ${receiptToolButton(
                    "receipt-zoom-out", "zoom-out", "Zoom out"
                )}

                <span id="receipt-zoom-value">100%</span>

                ${receiptToolButton(
                    "receipt-zoom-in", "zoom-in", "Zoom in"
                )}

                ${receiptToolButton(
                    "receipt-zoom-reset", "rotate-ccw", "Reset zoom"
                )}

            </div>

            <div class="receipt-file-actions">

                <a href="${previewUrl}"
                   target="_blank"
                   rel="noopener noreferrer"
                   title="Open original receipt"
                   aria-label="Open original receipt">
                    <i data-lucide="maximize"></i>
                </a>

                <a href="${previewUrl}?download=1"
                   title="Download receipt"
                   aria-label="Download receipt">
                    <i data-lucide="download"></i>
                </a>

            </div>

        </div>

        <div class="receipt-file-info">

            <i data-lucide="file-check"></i>

            <div>
                <strong>${esc(receipt.filename || "Receipt")}</strong>

                <span>
                    ${formatReceiptSize(receipt.file_size)}
                    · Original attachment
                </span>
            </div>

        </div>
    `;

    if (isPdf) {
        controls.querySelector(".receipt-zoom-controls").hidden = true;
    } else {
        const image = managerElement("original-receipt-image");

        image.onerror = function () {
            managerError(viewer, "The original receipt could not be opened.");
        };

        connectReceiptZoom();
    }

    icons();
}

function connectReceiptZoom() {
    const zoomButtons = {
        "receipt-zoom-in": 25,
        "receipt-zoom-out": -25,
        "receipt-zoom-reset": 0
    };

    for (const id in zoomButtons) {
        managerElement(id).onclick = function () {
            if (id === "receipt-zoom-reset") {
                receiptZoom = 100;
            } else {
                receiptZoom += zoomButtons[id];
                receiptZoom = Math.max(50, Math.min(250, receiptZoom));
            }

            applyReceiptZoom();
        };
    }
}

function applyReceiptZoom() {
    const image = managerElement("original-receipt-image");

    if (image) {
        image.style.width = receiptZoom + "%";
        managerElement("receipt-zoom-value").textContent =
            receiptZoom + "%";
    }
}
// 7. Manager decision configuration

const managerDecisions = {
    approve: {
        title: "Approve reimbursement",
        label: "Approve",
        description: "Forward this claim to the finance department.",
        icon: "stamp",
        button: "Confirm approval",
        remarks: "Approval remarks (optional)",
        warning: "This forwards the claim to finance. It does not authorize payment.",
        reasons: []
    },

    reject: {
        title: "Reject reimbursement",
        label: "Reject",
        description: "Provide a valid reason for rejecting this claim.",
        icon: "file-x",
        button: "Confirm rejection",
        remarks: "Detailed remarks *",
        warning: "The rejection reason will be visible to the employee.",
        reasons: [
            ["shield-alert", "Company policy violation"],
            ["file-warning", "Invalid supporting receipt"],
            ["copy", "Confirmed duplicate expense"],
            ["briefcase-business", "Non-business expense"],
            ["message-square-text", "Other reason"]
        ]
    },

    clarify: {
        title: "Request clarification",
        label: "Request clarification",
        description: "Ask the employee to correct the reimbursement.",
        icon: "message-square-text",
        button: "Send clarification request",
        remarks: "Instructions for employee *",
        warning: "The original submission will be preserved before corrections.",
        reasons: [
            ["file-search", "Missing receipt information"],
            ["scan-line", "Unreadable receipt"],
            ["calculator", "Incorrect claimed amount"],
            ["briefcase-business", "Insufficient business justification"],
            ["shield-alert", "Incorrect expense category"],
            ["message-square-text", "Other discrepancy"]
        ]
    },

    escalate: {
        title: "Escalate for investigation",
        label: "Escalate to auditor",
        description: "Forward suspicious details to the auditor.",
        icon: "flag",
        button: "Create investigation",
        remarks: "Investigation observations *",
        warning: "Escalation places the claim on hold. It does not establish fraud.",
        reasons: [
            ["file-search", "Suspected duplicate receipt"],
            ["scan-line", "Suspected receipt manipulation"],
            ["calculator", "Unusual expense amount"],
            ["briefcase-business", "Suspicious transaction details"],
            ["shield-alert", "Possible policy abuse"],
            ["message-square-text", "Other suspicious activity"]
        ]
    }
};


// 8. Manager decision buttons

function renderManagerDecisionSection(claim) {
    if (claim.status !== "Pending manager review") {
        return `
            <section class="review-section">
                ${reviewSectionHeading(
                    "clipboard-check",
                    "Review status",
                    "This claim is no longer awaiting a manager decision."
                )}

                ${managerStatus(claim.status)}
            </section>
        `;
    }

    let buttons = "";

    for (const decision in managerDecisions) {
        const config = managerDecisions[decision];

        buttons += `
            <button type="button"
                    id="manager-${decision}"
                    class="review-action ${decision}">
                <i data-lucide="${config.icon}"></i>
                ${config.label}
            </button>
        `;
    }

    return `
        <section class="review-section">
            ${reviewSectionHeading(
                "clipboard-check",
                "Manager decision",
                "Review the reimbursement and supporting evidence."
            )}

            <div class="review-decision-grid">
                ${buttons}
            </div>

            <p class="review-development-note">
                Manager approval forwards the claim to finance.
                Escalation places the claim under investigation.
            </p>
        </section>
    `;
}

function connectManagerDecisionButtons() {
    for (const decision in managerDecisions) {
        const button = managerElement("manager-" + decision);

        if (button) {
            button.onclick = function () {
                openManagerDecisionForm(decision);
            };
        }
    }
}


// 9. Reusable decision form

function rejectionReasonOption(iconName, reason) {
    return `
        <label class="decision-reason-option">
            <input type="radio"
                   name="rejection-reason"
                   value="${esc(reason)}"
                   required>

            <i data-lucide="${iconName}"></i>
            <span>${esc(reason)}</span>
        </label>
    `;
}

function openManagerDecisionForm(decision) {
    const claim = currentManagerClaim;
    const config = managerDecisions[decision];

    if (!claim || !config) {
        return;
    }

    if (claim.status !== "Pending manager review") {
        return;
    }

    if (managerElement("manager-decision-dialog")) {
        return;
    }

    let reasonFields = "";
    let remarksRequired = "";

    if (config.reasons.length > 0) {
        let options = "";

        for (const reason of config.reasons) {
            options += rejectionReasonOption(reason[0], reason[1]);
        }

        reasonFields = `
            <fieldset class="decision-reasons">
                <legend>Reason *</legend>
                ${options}
            </fieldset>
        `;

        remarksRequired = 'required minlength="10"';
    }

    const dialog = document.createElement("dialog");

    dialog.id = "manager-decision-dialog";
    dialog.className = "manager-decision-dialog " + decision;
    dialog.setAttribute("aria-labelledby", "decision-dialog-title");

    dialog.innerHTML = `
        <form id="manager-decision-form">

            <div class="decision-dialog-heading">
                <div class="decision-heading-icon">
                    <i data-lucide="${config.icon}"></i>
                </div>

                <div class="decision-heading-text">
                    <h2 id="decision-dialog-title">${config.title}</h2>
                    <p>${config.description}</p>
                </div>

                <button type="button"
                        id="close-decision-form"
                        class="decision-close"
                        aria-label="Close decision form">
                    <i data-lucide="x"></i>
                </button>
            </div>

            <div class="decision-claim-summary">
                <div>
                    <span>REIMBURSEMENT REQUEST</span>
                    <h3>${esc(claim.title)}</h3>

                    <p>
                        ${esc(claim.employee || "Employee")}
                        · ${esc(claim.id)}
                    </p>
                </div>

                <strong>
                    ${managerMoney(claim.amount, claim.currency)}
                </strong>
            </div>

            ${reasonFields}

            <div class="decision-remarks">
                <label for="decision-remarks">
                    <i data-lucide="message-square-text"></i>
                    ${config.remarks}
                </label>

                <textarea id="decision-remarks"
                          rows="4"
                          maxlength="1000"
                          placeholder="Enter your remarks..."
                          ${remarksRequired}></textarea>

                <div class="decision-character-count">
                    <span id="decision-character-count">0</span>
                    / 1000 characters
                </div>
            </div>

            <div class="decision-warning">
                <i data-lucide="info"></i>
                <p>${config.warning}</p>
            </div>

            <div id="decision-form-error"
                 class="decision-form-error"
                 role="alert"
                 hidden>
            </div>

            <div class="decision-form-actions">
                <button type="button"
                        id="cancel-decision"
                        class="decision-cancel">
                    Cancel
                </button>

                <button type="submit"
                        id="confirm-decision"
                        class="decision-confirm ${decision}">
                    <i data-lucide="${config.icon}"></i>
                    ${config.button}
                </button>
            </div>

        </form>
    `;

    document.body.appendChild(dialog);

    connectManagerDecisionForm(decision);

    dialog.addEventListener("close", function () {
        dialog.remove();
    });

    dialog.addEventListener("cancel", function (event) {
        if (decisionSubmitting) {
            event.preventDefault();
        }
    });

    icons();
    dialog.showModal();
}

function closeManagerDecisionForm() {
    const dialog = managerElement("manager-decision-dialog");

    if (dialog && !decisionSubmitting) {
        dialog.close();
    }
}

function connectManagerDecisionForm(decision) {
    const remarks = managerElement("decision-remarks");

    remarks.oninput = function () {
        managerElement("decision-character-count").textContent =
            remarks.value.length;
    };

    managerElement("close-decision-form").onclick =
        closeManagerDecisionForm;

    managerElement("cancel-decision").onclick =
        closeManagerDecisionForm;

    managerElement("manager-decision-form").onsubmit = function (event) {
        event.preventDefault();
        submitManagerDecision(decision);
    };
}

function showDecisionError(message) {
    const errorBox = managerElement("decision-form-error");

    if (errorBox) {
        errorBox.textContent = message;
        errorBox.hidden = false;
    }
}

function disableDecisionButtons(disabled) {
    const buttons = [
        "confirm-decision",
        "cancel-decision",
        "close-decision-form"
    ];

    for (const id of buttons) {
        const button = managerElement(id);

        if (button) {
            button.disabled = disabled;
        }
    }
}


// 10. Save manager decision

async function submitManagerDecision(decision) {
    if (decisionSubmitting || !currentManagerClaim) {
        return;
    }

    const claim = currentManagerClaim;
    const remarks = managerElement("decision-remarks").value.trim();
    const confirmButton = managerElement("confirm-decision");

    let reason = "";

    managerElement("decision-form-error").hidden = true;

    if (decision !== "approve") {
        const selectedReason = document.querySelector(
            'input[name="rejection-reason"]:checked'
        );

        if (!selectedReason) {
            showDecisionError("Please select a reason.");
            return;
        }

        reason = selectedReason.value;

        if (remarks.length < 10) {
            showDecisionError(
                "Please provide an explanation of at least 10 characters."
            );
            return;
        }
    }

    if (remarks.length > 1000) {
        showDecisionError("Remarks cannot exceed 1000 characters.");
        return;
    }

    decisionSubmitting = true;
    disableDecisionButtons(true);

    const originalButtonText = confirmButton.innerHTML;

    confirmButton.textContent = "Saving decision...";

    let result;

    try {
        result = await managerRequest(
            managerExpensePath(claim.id) + "/decision",
            "POST",
            {
                decision: decision,
                reason: reason,
                remarks: remarks
            }
        );

    } catch (error) {
        decisionSubmitting = false;
        disableDecisionButtons(false);

        confirmButton.innerHTML = originalButtonText;

        showDecisionError(error.message);
        icons();

        return;
    }

    decisionSubmitting = false;
    closeManagerDecisionForm();

    currentManagerClaim.status = result.status;

    await loadManagerClaimDetails();

    showManagerDecisionSuccess(result.message);
}

function showManagerDecisionSuccess(message) {
    const container = managerElement("manager-claim-details");
    const notice = document.createElement("div");

    notice.className = "manager-decision-success";
    notice.setAttribute("role", "status");

    notice.innerHTML = `
        <i data-lucide="circle-check"></i>

        <div>
            <strong>Decision saved successfully</strong>
            <p>${esc(message || "The reimbursement has been updated.")}</p>
        </div>

        <a href="/manager/pending-approvals">
            Return to review queue
            <i data-lucide="arrow-right"></i>
        </a>
    `;

    container.prepend(notice);

    icons();

    window.scrollTo({
        top: 0,
        behavior: "smooth"
    });
}


// 11. Permanent manager history

const managerHistoryActions = {
    approve: {
        label: "Approved",
        icon: "circle-check",
        style: "approved"
    },

    reject: {
        label: "Rejected",
        icon: "circle-x",
        style: "rejected"
    },

    clarify: {
        label: "Clarification requested",
        icon: "message-square-text",
        style: "clarification"
    },

    escalate: {
        label: "Escalated",
        icon: "shield-alert",
        style: "escalated"
    }
};

function getManagerHistoryAction(decision) {
    return managerHistoryActions[decision] || {
        label: "Unknown decision",
        icon: "history",
        style: "unknown"
    };
}

function formatManagerHistoryAmount(amount, currency) {
    if (amount === null || amount === undefined) {
        return "Not recorded";
    }

    return managerMoney(amount, currency || "INR");
}

function formatManagerHistoryDate(value) {
    if (!value) {
        return "Not recorded";
    }

    return managerDate(value, true);
}

function managerHistoryMetric(iconName, label, elementId, style) {
    return `
        <div class="manager-history-metric">
            <div class="manager-history-icon ${style}">
                <i data-lucide="${iconName}"></i>
            </div>

            <div>
                <span>${esc(label)}</span>
                <strong id="${elementId}">0</strong>
            </div>
        </div>
    `;
}

function startManagerHistory() {
    const container = managerElement("manager-records");

    if (!container) {
        return;
    }

    const oldControls = ["manager-search", "refresh-claims"];

    for (const id of oldControls) {
        const element = managerElement(id);

        if (element && !container.contains(element)) {
            element.hidden = true;
        }
    }

    const historyMetrics = [
        ["circle-check", "Approved", "approved"],
        ["circle-x", "Rejected", "rejected"],
        ["message-square-text", "Clarifications", "clarification"],
        ["shield-alert", "Escalated", "escalated"]
    ];

    let metrics = "";

    for (const metric of historyMetrics) {
        metrics += managerHistoryMetric(
            metric[0],
            metric[1],
            "history-" + metric[2] + "-count",
            metric[2]
        );
    }

    container.innerHTML = `
        <section class="manager-history-workspace">

            <div class="manager-history-heading">
                <div class="manager-history-heading-icon">
                    <i data-lucide="history"></i>
                </div>

                <div>
                    <h2>Decision records</h2>
                    <p>Permanent history of your reimbursement decisions.</p>
                </div>
            </div>

            <div class="manager-history-metrics">
                ${metrics}
            </div>

            <div class="manager-history-toolbar">
                <div class="manager-history-search">
                    <i data-lucide="search"></i>

                    <input type="search"
                           id="permanent-history-search"
                           aria-label="Search decision history"
                           placeholder="Search claims, employees or reasons">
                </div>

                <select id="permanent-history-filter"
                        aria-label="Filter decision history">

                    <option value="all">All decisions</option>
                    <option value="approve">Approved</option>
                    <option value="reject">Rejected</option>
                    <option value="clarify">Clarifications</option>
                    <option value="escalate">Escalated</option>

                </select>

                <button type="button"
                        id="permanent-history-refresh"
                        class="manager-history-refresh">
                    <i data-lucide="refresh-cw"></i>
                    Refresh
                </button>
            </div>

            <div id="permanent-history-count"
                 class="manager-history-count"
                 aria-live="polite">
                Loading decision records...
            </div>

            <div id="permanent-history-list"></div>

        </section>
    `;

    managerElement("permanent-history-search").oninput =
        filterPermanentManagerHistory;

    managerElement("permanent-history-filter").onchange =
        filterPermanentManagerHistory;

    managerElement("permanent-history-refresh").onclick =
        loadPermanentManagerHistory;

    icons();
    loadPermanentManagerHistory();
}

function updateManagerHistoryStatistics(statistics) {
    const fields = [
        "approved",
        "rejected",
        "clarification",
        "escalated"
    ];

    for (const field of fields) {
        managerElement("history-" + field + "-count").textContent =
            statistics[field] || 0;
    }
}

async function loadPermanentManagerHistory() {
    const container = managerElement("permanent-history-list");
    const count = managerElement("permanent-history-count");

    const controls = [
        managerElement("permanent-history-search"),
        managerElement("permanent-history-filter"),
        managerElement("permanent-history-refresh")
    ];

    for (const control of controls) {
        control.disabled = true;
    }

    count.textContent = "Loading decision records...";

    container.innerHTML = `
        <div class="manager-history-empty">
            <i data-lucide="loader-circle"
               class="manager-history-spinner"></i>

            <h3>Loading decision history</h3>
            <p>Retrieving permanent records.</p>
        </div>
    `;

    icons();

    try {
        const data = await managerRequest("/decision-history");

        if (!Array.isArray(data.history)) {
            throw new Error("Invalid decision history response.");
        }

        permanentManagerHistory = data.history;

        updateManagerHistoryStatistics(data.statistics || {});
        filterPermanentManagerHistory();

    } catch (error) {
        permanentManagerHistory = [];

        updateManagerHistoryStatistics({});

        count.textContent = "Decision history unavailable";

        managerError(container, error.message);

    } finally {
        for (const control of controls) {
            control.disabled = false;
        }

        icons();
    }
}


// 12. History filtering and display

function filterPermanentManagerHistory() {
    const search = managerElement(
        "permanent-history-search"
    ).value.trim().toLowerCase();

    const selectedDecision = managerElement(
        "permanent-history-filter"
    ).value;

    const matches = [];

    for (const record of permanentManagerHistory) {
        const action = getManagerHistoryAction(record.decision);

        const text = [
            record.title,
            record.expense_id,
            record.employee_name,
            record.merchant,
            record.category,
            record.reason,
            record.remarks,
            record.description,
            action.label
        ].join(" ").toLowerCase();

        const matchesDecision =
            selectedDecision === "all" ||
            selectedDecision === record.decision;

        if (text.includes(search) && matchesDecision) {
            matches.push(record);
        }
    }

    renderPermanentManagerHistory(matches);
}

function managerHistoryField(iconName, label, value) {
    if (value === null || value === undefined || value === "") {
        value = "Not recorded";
    }

    return `
        <div class="manager-history-field">
            <i data-lucide="${iconName}"></i>

            <div>
                <span>${esc(label)}</span>
                <strong>${esc(String(value))}</strong>
            </div>
        </div>
    `;
}

function managerHistoryNote(iconName, title, value) {
    return `
        <div class="manager-history-notes">
            <h4>
                <i data-lucide="${iconName}"></i>
                ${esc(title)}
            </h4>

            <p>${esc(value || "Not recorded")}</p>
        </div>
    `;
}

function renderManagerHistoryRecord(record) {
    const action = getManagerHistoryAction(record.decision);

    const amount = formatManagerHistoryAmount(
        record.amount,
        record.currency
    );

    const date = formatManagerHistoryDate(record.decided_at);

    let version = "Not recorded";
    let reason = record.reason || "Not recorded";
    let legacyNotice = "";

    if (
        record.resubmission_count !== null &&
        record.resubmission_count !== undefined
    ) {
        version = Number(record.resubmission_count) + 1;
    }

    if (!record.reason && record.decision === "approve") {
        reason = "Not required";
    }

    if (record.legacy === true) {
        legacyNotice = `
            <div class="manager-history-legacy">
                <i data-lucide="info"></i>

                <div>
                    <strong>Older decision record</strong>
                    <p>Some historical information is unavailable.</p>
                </div>
            </div>
        `;
    }

    // All historical fields use one reusable function.

    const fields = [
        ["user-round", "Employee", record.employee_name],
        ["store", "Merchant", record.merchant],
        ["tags", "Category", record.category],
        ["calendar-days", "Expense date", managerDate(record.expense_date)],
        ["wallet", "Claimed amount", amount],
        ["credit-card", "Payment method", record.payment_method],
        ["layers", "Submission version", version],
        ["clock", "Decision date", date],
        ["clipboard-check", "Decision", action.label]
    ];

    let historyFields = "";

    for (const field of fields) {
        historyFields += managerHistoryField(
            field[0],
            field[1],
            field[2]
        );
    }

    return `
        <details class="manager-history-record">

            <summary class="manager-history-summary">

                <div class="manager-history-icon ${action.style}">
                    <i data-lucide="${action.icon}"></i>
                </div>

                <div class="manager-history-record-title">
                    <strong>
                        ${esc(record.title || "Historical reimbursement")}
                    </strong>

                    <span>
                        ${esc(record.employee_name || "Employee name not recorded")}
                    </span>

                    <small>${esc(record.expense_id || "")}</small>
                </div>

                <div class="manager-history-record-action">
                    <span class="manager-history-status ${action.style}">
                        ${action.label}
                    </span>

                    <small>${esc(date)}</small>
                </div>

                <div class="manager-history-record-amount">
                    <strong>${esc(amount)}</strong>
                    <small>Historical amount</small>
                </div>

                <i data-lucide="chevron-down"></i>

            </summary>

            <div class="manager-history-details">

                ${legacyNotice}

                <div class="manager-history-fields">
                    ${historyFields}
                </div>

                ${managerHistoryNote(
                    "file-text",
                    "Decision reason",
                    reason
                )}

                ${managerHistoryNote(
                    "message-square-text",
                    "Manager remarks",
                    record.remarks || "No remarks recorded."
                )}

                ${managerHistoryNote(
                    "briefcase-business",
                    "Original description",
                    record.description
                )}

            </div>

        </details>
    `;
}

function renderPermanentManagerHistory(records) {
    const container = managerElement("permanent-history-list");
    const count = managerElement("permanent-history-count");

    count.textContent = "Showing " + records.length + " decision(s)";

    if (records.length === 0) {
        container.innerHTML = managerEmpty(
            "No matching decision records were found."
        );

        icons();
        return;
    }

    let content = "";

    for (const record of records) {
        content += renderManagerHistoryRecord(record);
    }

    container.innerHTML = content;

    icons();
}
// 13. Receipt intelligence API

function getIntelligencePath(claimId, receiptId) {
    return managerExpensePath(claimId) +
        "/receipts/" +
        encodeURIComponent(receiptId) +
        "/intelligence";
}

function analysisMessage(message, iconName = "info") {
    return `
        <div class="receipt-analysis-message">
            <i data-lucide="${iconName}"></i>
            <span>${esc(message)}</span>
        </div>
    `;
}

function resetIntelligenceContainers(message) {
    const containers = [
        "receipt-items-live",
        "claim-comparison-live",
        "receipt-raw-text-live"
    ];

    for (const id of containers) {
        const container = managerElement(id);

        if (container) {
            container.innerHTML = analysisMessage(message);
        }
    }

    icons();
}

function showIntelligenceStatus(status, message, receiptNumber) {
    if (receiptNumber !== selectedReceipt + 1) {
        return;
    }

    const container = managerElement("receipt-intelligence-live");

    if (!container) {
        return;
    }

    const statusIcons = {
        Processing: "loader",
        Queued: "clock",
        Completed: "circle-check",
        Partial: "triangle-alert",
        Failed: "circle-x"
    };

    const iconName = statusIcons[status] || "clock";

    container.innerHTML = `
        <div class="intelligence-item">
            <div class="intelligence-item-icon">
                <i data-lucide="${iconName}"></i>
            </div>

            <div class="intelligence-item-text">
                <strong>
                    Receipt ${receiptNumber}: ${esc(status)}
                </strong>

                <p>${esc(message || "")}</p>
            </div>
        </div>
    `;

    if (status === "Failed" || status === "Not processed") {
        resetIntelligenceContainers(
            message || "Receipt analysis is unavailable."
        );
    }

    icons();
}

function waitForIntelligence(milliseconds) {
    return new Promise(function (resolve) {
        setTimeout(resolve, milliseconds);
    });
}


// 14. Reusable receipt formatting

function receiptValue(value) {
    if (value === null || value === undefined || value === "") {
        return "Not available";
    }

    if (typeof value === "object") {
        if (value.certainty === "missing") {
            return "Not available";
        }

        if (value.certainty === "unreadable") {
            return "Unreadable";
        }

        let text = value.value
            ?? value.original_value
            ?? value.normalized_value
            ?? value.amount
            ?? "Not available";

        if (value.currency) {
            text += " " + value.currency;
        }

        if (value.certainty === "uncertain") {
            text += " (Uncertain)";
        }

        return esc(String(text));
    }

    return esc(String(value));
}

function receiptInformationRow(label, value) {
    return `
        <div class="extracted-field">
            <span>${esc(label)}</span>
            <strong>${receiptValue(value)}</strong>
        </div>
    `;
}

function receiptTable(headers, rows) {
    let headings = "";

    for (const heading of headers) {
        headings += `<th>${esc(heading)}</th>`;
    }

    return `
        <div class="table-wrap receipt-analysis-table">
            <table>
                <thead>
                    <tr>${headings}</tr>
                </thead>

                <tbody>${rows}</tbody>
            </table>
        </div>
    `;
}

function comparisonMetric(iconName, label, value, style) {
    return `
        <div class="comparison-metric ${style}">
            <div class="comparison-metric-icon">
                <i data-lucide="${iconName}"></i>
            </div>

            <div>
                <span>${esc(label)}</span>
                <strong>${Number(value || 0)}</strong>
            </div>
        </div>
    `;
}

function comparisonStatus(status) {
    let style = "neutral";
    let iconName = "minus-circle";

    if (status === "Match") {
        style = "match";
        iconName = "circle-check";

    } else if (status === "Mismatch") {
        style = "mismatch";
        iconName = "circle-x";

    } else if (
        status === "Uncertain" ||
        status === "Partial match"
    ) {
        style = "uncertain";
        iconName = "triangle-alert";
    }

    return `
        <span class="comparison-result ${style}">
            <i data-lucide="${iconName}"></i>
            ${esc(status || "Unknown")}
        </span>
    `;
}


// 15. Display OCR and AI extracted information
// 15. Display OCR and AI extracted information

function hasReceiptValue(value) {

    if (
        value === null ||
        value === undefined ||
        value === ""
    ) {
        return false;
    }

    if (typeof value === "object") {

        if (
            value.certainty === "missing" ||
            value.certainty === "unreadable"
        ) {
            return false;
        }

        const actualValue =
            value.normalized_value ??
            value.value ??
            value.amount ??
            value.original_value;

        return hasReceiptValue(actualValue);
    }

    return String(value).trim() !== "";
}


function selectReceiptValue(...values) {

    for (const value of values) {

        if (hasReceiptValue(value)) {
            return value;
        }
    }

    return null;
}


function renderExtractedReceiptDetails(
    intelligence,
    receiptNumber
) {
    const container = managerElement(
        "receipt-intelligence-live"
    );

    const data = intelligence.structured_data || {};

    const merchant = data.merchant || {};
    const transaction = data.transaction || {};
    const financial = data.financial || {};

    const ai = intelligence.ai_fields || {};
    const local = intelligence.local_fields || {};

    const validation = intelligence.validation || {};

    const reconciled =
        validation.reconciled_fields || {};

    // Select available information without
    // allowing missing AI objects to hide OCR values.

    function getField(fieldName, structuredValue) {

        const field = reconciled[fieldName] || {};

        return selectReceiptValue(
            structuredValue,
            field.display_value,
            ai[fieldName],
            local[fieldName]
        );
    }

    const fields = {

        "Merchant": getField(
            "merchant",
            merchant.name
        ),

        "Address": selectReceiptValue(
            merchant.address
        ),

        "Invoice number": getField(
            "invoice_number",
            transaction.invoice_number
        ),

        "Receipt number": getField(
            "receipt_number",
            transaction.receipt_number
        ),

        "Transaction reference": getField(
            "transaction_reference",
            transaction.transaction_reference
        ),

        "Date": getField(
            "date",
            transaction.transaction_date
        ),

        "Time": getField(
            "transaction_time",
            transaction.transaction_time
        ),

        "Payment method": getField(
            "payment_method",
            transaction.payment_method
        ),

        "Currency": getField(
            "currency",
            transaction.currency
        ),

        "Tax registration": getField(
            "tax_registration",
            merchant.tax_registration
        ),

        "Subtotal": selectReceiptValue(
            financial.subtotal
        ),

        "Discount": selectReceiptValue(
            financial.discount
        ),

        "Tax": getField(
            "tax_amount",
            financial.total_tax
        ),

        "Total amount": getField(
            "amount",
            financial.grand_total
        )
    };

    let extractedFields = "";

    for (const label in fields) {

        extractedFields += receiptInformationRow(
            label,
            fields[label]
        );
    }

    // Display additional information found by AI.

    for (const field of data.dynamic_fields || []) {

        if (hasReceiptValue(field)) {

            extractedFields += receiptInformationRow(
                field.label || "Additional information",
                field
            );
        }
    }

    const processingMode =
        intelligence.processing_mode ||
        "Processing mode unavailable";

    let warning = "";

    if (processingMode !== "Hybrid") {

        warning = analysisMessage(
            "Extraction is incomplete. Verify the original receipt.",
            "triangle-alert"
        );
    }

    container.innerHTML = `
        <div class="extraction-status">

            <i data-lucide="scan-text"></i>

            <div>
                <strong>
                    Receipt ${receiptNumber} analysed
                </strong>

                <p>${esc(processingMode)}</p>
            </div>

        </div>

        ${warning}

        <div class="extracted-fields">
            ${extractedFields}
        </div>
    `;

    icons();
}
// 16. Display individual receipt items

function renderReceiptItems(intelligence) {
    const container = managerElement("receipt-items-live");

    const data = intelligence.structured_data || {};
    const items = data.line_items || [];

    if (items.length === 0) {
        container.innerHTML = analysisMessage(
            "No individual receipt items are available.",
            "list"
        );

        return;
    }

    let rows = "";

    for (let index = 0; index < items.length; index++) {
        const item = items[index];

        rows += `
            <tr>
                <td>${index + 1}</td>
                <td>${receiptValue(item.description)}</td>
                <td>${receiptValue(item.quantity)}</td>
                <td>${receiptValue(item.unit_price)}</td>

                <td>
                    ${receiptValue(item.amount)}
                    ${esc(item.currency || "")}
                </td>
            </tr>
        `;
    }

    container.innerHTML = receiptTable(
        [
            "No.",
            "Item description",
            "Quantity",
            "Unit price",
            "Amount"
        ],
        rows
    );
}


// 17. Compare employee claim with receipt

function comparisonFieldLabel(field) {
    const labels = {
        currency: "Currency",
        amount: "Claimed amount",
        merchant: "Merchant",
        date: "Expense date",
        payment_method: "Payment method",
        category: "Expense category"
    };

    return labels[field] || field || "Unknown field";
}

function renderClaimComparison(comparison) {
    const container = managerElement("claim-comparison-live");

    if (!comparison || !Array.isArray(comparison.comparisons)) {
        container.innerHTML = analysisMessage(
            "No claim comparison is available."
        );

        return;
    }

    const statistics = comparison.statistics || {};

    const metrics = [
        ["circle-check", "Matches", statistics.matches, "match"],
        ["circle-x", "Mismatches", statistics.mismatches, "mismatch"],
        ["triangle-alert", "Uncertain", statistics.uncertain, "uncertain"],
        ["circle-help", "Partial matches", statistics.partial_matches, "uncertain"],
        ["minus-circle", "Not comparable", statistics.not_comparable, "neutral"]
    ];

    let metricCards = "";
    let rows = "";

    for (const metric of metrics) {
        metricCards += comparisonMetric(
            metric[0],
            metric[1],
            metric[2],
            metric[3]
        );
    }

    for (const field of comparison.comparisons) {
        rows += `
            <tr>
                <td>
                    <strong>
                        ${esc(comparisonFieldLabel(field.field))}
                    </strong>
                </td>

                <td>${receiptValue(field.claim_value)}</td>
                <td>${receiptValue(field.receipt_value)}</td>
                <td>${comparisonStatus(field.status)}</td>
                <td>${esc(field.message || "No observation")}</td>
            </tr>
        `;
    }

    if (!rows) {
        rows = `
            <tr>
                <td colspan="5">No comparison fields available.</td>
            </tr>
        `;
    }

    container.innerHTML = `
        <div class="comparison-metrics">
            ${metricCards}
        </div>

        ${receiptTable(
            [
                "Field",
                "Employee claim",
                "Receipt value",
                "Result",
                "Observation"
            ],
            rows
        )}

        <div class="comparison-review-note">
            <i data-lucide="shield-check"></i>

            <div>
                <strong>Human review required</strong>

                <p>
                    Automated comparisons assist the manager.
                    They do not independently establish fraud.
                </p>
            </div>
        </div>
    `;
}


// 18. Display original OCR text

function renderOriginalOCRText(intelligence) {
    const container = managerElement("receipt-raw-text-live");

    const rawText =
        intelligence.raw_text ||
        intelligence.ocr_text ||
        "";

    if (!rawText) {
        container.innerHTML = analysisMessage(
            "No original OCR text is available.",
            "file-text"
        );

        return;
    }

    container.innerHTML = `
        <details class="receipt-ocr-details">

            <summary>
                <i data-lucide="file-text"></i>
                View original extracted text
                <i data-lucide="chevron-down"></i>
            </summary>

            <pre>${esc(rawText)}</pre>

        </details>
    `;
}

function showIntelligenceResult(result, receiptNumber) {
    if (receiptNumber !== selectedReceipt + 1) {
        return;
    }

    const intelligence = result.intelligence;

    if (!intelligence) {
        showIntelligenceStatus(
            "Not processed",
            "Receipt intelligence is unavailable.",
            receiptNumber
        );

        return;
    }

    renderExtractedReceiptDetails(intelligence, receiptNumber);
    renderReceiptItems(intelligence);
    renderClaimComparison(result.comparison);
    renderOriginalOCRText(intelligence);

    icons();
}


// 19. Process receipt automatically
async function processManagerReceipt(
    claimId,
    receipt,
    receiptNumber,
    requestNumber
) {
    const path = getIntelligencePath(claimId, receipt.id);

    const initialStatus = await managerRequest(
        path + "/status"
    );

    if (requestNumber !== intelligenceRequest) {
        return;
    }

    const job = initialStatus.job || {};
    const currentStatus = job.status;

    const pendingReview =
        currentManagerClaim.status === "Pending manager review";

    // 1. Retrieve previously saved information.

    if (
        currentStatus === "Completed" ||
        currentStatus === "Partial"
    ) {
        const result = await managerRequest(path);

        if (requestNumber !== intelligenceRequest) {
            return;
        }

        if (result.intelligence) {

            const intelligence = result.intelligence;

            const completeResult =
                intelligence.processing_mode === "Hybrid" &&
                intelligence.status === "Completed";

            // Reuse complete analysis or historical claims.

            if (
                !pendingReview ||
                (completeResult && result.comparison)
            ) {
                showIntelligenceResult(
                    result,
                    receiptNumber
                );

                return;
            }
        }
    }

    // 2. Do not modify historical claims.

    if (!pendingReview) {
        showIntelligenceStatus(
            "Not processed",
            "No saved analysis is available.",
            receiptNumber
        );

        return;
    }

    // 3. Start processing or recover incomplete analysis.

    const response = await managerRequest(
        path + "/process",
        "POST",
        {}
    );

    if (requestNumber !== intelligenceRequest) {
        return;
    }

    const initialJob = response.job || {};

    showIntelligenceStatus(
        initialJob.status || "Queued",
        initialJob.message || "Reading receipt using OCR and AI.",
        receiptNumber
    );

    // 4. Wait for processing to finish.

    for (let attempt = 0; attempt < 180; attempt++) {

        await waitForIntelligence(5000);

        if (requestNumber !== intelligenceRequest) {
            return;
        }

        const response = await managerRequest(
            path + "/status"
        );

        if (requestNumber !== intelligenceRequest) {
            return;
        }

        const job = response.job || {};

        showIntelligenceStatus(
            job.status,
            job.message,
            receiptNumber
        );

        // 5. Display the latest saved result.

        if (
            job.status === "Completed" ||
            job.status === "Partial"
        ) {
            const result = await managerRequest(path);

            if (requestNumber !== intelligenceRequest) {
                return;
            }

            if (!result.intelligence) {
                throw new Error(
                    "Receipt intelligence is unavailable."
                );
            }

            showIntelligenceResult(
                result,
                receiptNumber
            );

            return;
        }

        if (job.status === "Failed") {
            return;
        }
    }

    showIntelligenceStatus(
        "Processing",
        "Processing is taking longer than expected.",
        receiptNumber
    );
}
async function startAutomaticIntelligence() {
    if (!currentManagerClaim) {
        return;
    }

    const receipt = managerReceipts[selectedReceipt];
    const receiptNumber = selectedReceipt + 1;
    const claimId = currentManagerClaim.id;

    intelligenceRequest++;

    const requestNumber = intelligenceRequest;

    // Close comparison of a previously selected receipt.

    const oldDialog = managerElement("duplicate-comparison-dialog");

    if (oldDialog) {
        oldDialog.close();
    }

    resetIntelligenceContainers(
        "Waiting for receipt analysis..."
    );

    showDuplicateMessage(
        "Waiting for receipt analysis before duplicate checking.",
        "clock"
    );

    if (!receipt) {
        showIntelligenceStatus(
            "Not processed",
            "No receipt available.",
            receiptNumber
        );

        showDuplicateMessage(
            "No receipt available for duplicate checking."
        );

        return;
    }

    try {
        showIntelligenceStatus(
            "Processing",
            "Checking receipt information...",
            receiptNumber
        );

        await processManagerReceipt(
            claimId,
            receipt,
            receiptNumber,
            requestNumber
        );

    } catch (error) {
        if (requestNumber === intelligenceRequest) {
            showIntelligenceStatus(
                "Failed",
                error.message,
                receiptNumber
            );
        }
    }

    // Duplicate checking runs even when OCR fails.

    if (requestNumber === intelligenceRequest) {
        await checkManagerDuplicates(
            claimId,
            receipt,
            requestNumber
        );
    }
}


// 20. Duplicate receipt formatting

function showDuplicateMessage(message, iconName = "info") {
    const container = managerElement("receipt-duplicates-live");

    if (container) {
        container.innerHTML = analysisMessage(message, iconName);
        icons();
    }
}

function duplicateMetric(iconName, label, count) {
    return `
        <div class="duplicate-metric">
            <div class="duplicate-metric-icon">
                <i data-lucide="${iconName}"></i>
            </div>

            <div>
                <span>${esc(label)}</span>
                <strong>${Number(count || 0)}</strong>
            </div>
        </div>
    `;
}

function duplicateSummaryItem(label, value) {
    return `
        <div>
            <span>${esc(label)}</span>
            <strong>${receiptValue(value)}</strong>
        </div>
    `;
}

// Build the existing protected Flask preview URL.
// Restricted records must never receive a preview link.

function duplicatePreviewUrl(record) {
    if (
        !record ||
        record.restricted !== false ||
        !record.expense_id ||
        !record.receipt_id
    ) {
        return "";
    }

    return managerApi +
        managerExpensePath(record.expense_id) +
        "/receipts/" +
        encodeURIComponent(record.receipt_id) +
        "/preview";
}

function duplicateTransactionAmount(transaction) {
    if (
        transaction.amount === null ||
        transaction.amount === undefined ||
        transaction.amount === ""
    ) {
        return "Not available";
    }

    return String(transaction.amount) +
        " " +
        (transaction.currency || "");
}


// 21. Display matching employees and receipts

function renderDuplicateRecords(records, heading, group) {
    if (!Array.isArray(records) || records.length === 0) {
        return `
            <div style="margin-top:20px">
                <h3>${esc(heading)}</h3>

                ${analysisMessage("No records found in this category.")}
            </div>
        `;
    }

    let rows = "";

    for (let index = 0; index < records.length; index++) {
        const record = records[index];

        const employeeType = record.same_employee
            ? "Same employee"
            : "Other employee";

        // Do not expose private records belonging to another team.

        if (record.restricted !== false) {
            rows += `
                <tr>
                    <td>
                        <strong>Restricted employee</strong>
                        <small>${employeeType}</small>
                    </td>

                    <td colspan="5">
                        Employee and receipt details are restricted.
                    </td>

                    <td>${receiptValue(record.match_type)}</td>
                    <td>Access restricted</td>
                </tr>
            `;

            continue;
        }

        const transaction = record.transaction || {};
        const previewUrl = duplicatePreviewUrl(record);

        let actions = "Receipt unavailable";

        if (previewUrl) {
            actions = `
                <div style="display:flex;flex-wrap:wrap;gap:8px">

                    <a class="manager-review-button"
                       href="${esc(previewUrl)}"
                       target="_blank"
                       rel="noopener noreferrer">

                        <i data-lucide="eye"></i>
                        View receipt

                    </a>

                    <button type="button"
                            class="duplicate-retry"
                            data-duplicate-group="${group}"
                            data-duplicate-index="${index}">

                        <i data-lucide="columns-2"></i>
                        Compare

                    </button>

                </div>
            `;
        }

        rows += `
            <tr>

                <td>
                    <div class="manager-claim-name">

                        <div class="manager-receipt-icon">
                            <i data-lucide="user-round"></i>
                        </div>

                        <div>
                            <strong>
                                ${receiptValue(record.employee_name)}
                            </strong>

                            <small>
                                ${receiptValue(record.employee_number)}
                            </small>

                            <small>${employeeType}</small>
                        </div>

                    </div>
                </td>

                <td>
                    <strong>
                        ${receiptValue(transaction.invoice_number)}
                    </strong>

                    <small>
                        Receipt: ${receiptValue(transaction.receipt_number)}
                    </small>

                    <small>
                        Ref: ${receiptValue(transaction.transaction_reference)}
                    </small>
                </td>

                <td>
                    ${receiptValue(transaction.merchant)}
                </td>

                <td>
                    ${esc(managerDate(transaction.date))}
                    <small>${receiptValue(transaction.time)}</small>
                </td>

                <td>
                    ${receiptValue(duplicateTransactionAmount(transaction))}
                </td>

                <td>
                    ${esc(managerDate(record.submitted_at, true))}

                    <small>
                        ${receiptValue(record.expense_id)}
                    </small>

                    ${managerStatus(record.claim_status || "Unknown")}
                </td>

                <td>
                    <strong>${receiptValue(record.match_type)}</strong>
                    <small>${receiptValue(record.reason)}</small>
                </td>

                <td>${actions}</td>

            </tr>
        `;
    }

    return `
        <div style="margin-top:24px">

            ${reviewSectionHeading(
                "files",
                heading,
                records.length + " record(s) available for review."
            )}

            ${receiptTable(
                [
                    "Employee",
                    "Invoice / receipt number",
                    "Merchant",
                    "Transaction date",
                    "Receipt amount",
                    "Submitted on / status",
                    "Matching reason",
                    "Actions"
                ],
                rows
            )}

        </div>
    `;
}


// 22. Side-by-side receipt comparison

function comparisonReceiptPreview(url, mimeType, title) {
    if (!url) {
        return analysisMessage("Receipt preview unavailable.");
    }

    if (mimeType === "application/pdf") {
        return `
            <iframe
                src="${esc(url)}"
                title="${esc(title)}"
                style="width:100%;height:360px;border:0">
            </iframe>
        `;
    }

    return `
        <img
            src="${esc(url)}"
            alt="${esc(title)}"
            style="width:100%;height:360px;object-fit:contain">
    `;
}

function duplicateFieldResult(field, first, second, comparison) {
    const matchingFields = comparison.matching_fields || [];
    const differentFields = comparison.different_fields || [];

    if (matchingFields.includes(field)) {
        return comparisonStatus("Match");
    }

    if (differentFields.includes(field)) {
        return comparisonStatus("Mismatch");
    }

    // Do not invent a comparison result for unavailable fields.

    if (
        first === null ||
        first === undefined ||
        first === "" ||
        second === null ||
        second === undefined ||
        second === ""
    ) {
        return comparisonStatus("Not comparable");
    }

    return comparisonStatus("Uncertain");
}

function openDuplicateComparison(record, currentTransaction) {
    if (
        !record ||
        record.restricted !== false ||
        !currentManagerClaim
    ) {
        return;
    }

    const currentReceipt = managerReceipts[selectedReceipt];

    if (!currentReceipt) {
        return;
    }

    const matchingUrl = duplicatePreviewUrl(record);

    if (!matchingUrl) {
        return;
    }

    if (managerElement("duplicate-comparison-dialog")) {
        return;
    }

    const currentUrl = managerApi +
        managerExpensePath(currentManagerClaim.id) +
        "/receipts/" +
        encodeURIComponent(currentReceipt.id) +
        "/preview";

    const first = currentTransaction || {};
    const second = record.transaction || {};
    const comparison = record.comparison || {};

    const fields = {
        merchant: "Merchant",
        invoice_number: "Invoice number",
        receipt_number: "Receipt number",
        transaction_reference: "Transaction reference",
        date: "Transaction date",
        time: "Transaction time",
        amount: "Receipt amount",
        currency: "Currency",
        tax_registration: "Tax registration"
    };

    let rows = "";

    for (const field in fields) {
        rows += `
            <tr>
                <td>
                    <strong>${esc(fields[field])}</strong>
                </td>

                <td>${receiptValue(first[field])}</td>
                <td>${receiptValue(second[field])}</td>

                <td>
                    ${duplicateFieldResult(
                        field,
                        first[field],
                        second[field],
                        comparison
                    )}
                </td>
            </tr>
        `;
    }

    const dialog = document.createElement("dialog");

    dialog.id = "duplicate-comparison-dialog";
    dialog.className = "manager-decision-dialog";

    dialog.style.width = "min(1100px, 94vw)";
    dialog.style.maxWidth = "1100px";
    dialog.style.maxHeight = "90vh";
    dialog.style.overflowY = "auto";

    dialog.setAttribute(
        "aria-labelledby",
        "duplicate-comparison-title"
    );

    dialog.innerHTML = `
        <div style="padding:20px">

            <div class="decision-dialog-heading">

                <div class="decision-heading-icon">
                    <i data-lucide="files"></i>
                </div>

                <div class="decision-heading-text">
                    <h2 id="duplicate-comparison-title">
                        Compare receipts
                    </h2>

                    <p>
                        Review both original receipts and transaction details.
                    </p>
                </div>

                <button type="button"
                        id="close-duplicate-comparison"
                        class="decision-close"
                        aria-label="Close comparison">

                    <i data-lucide="x"></i>

                </button>

            </div>

            <div class="duplicate-result warning">

                <i data-lucide="triangle-alert"></i>

                <div>
                    <strong>${receiptValue(record.match_type)}</strong>
                    <p>${receiptValue(record.reason)}</p>
                </div>

            </div>

            <div class="review-workspace" style="margin-top:20px">

                <section class="review-section">

                    ${reviewSectionHeading(
                        "receipt-text",
                        "Current receipt",
                        currentManagerClaim.employee || "Current employee"
                    )}

                    ${comparisonReceiptPreview(
                        currentUrl,
                        currentReceipt.mime_type,
                        "Current receipt"
                    )}

                    <p>
                        <a href="${esc(currentUrl)}"
                           target="_blank"
                           rel="noopener noreferrer"
                           class="manager-review-button">

                            <i data-lucide="maximize"></i>
                            Open original

                        </a>
                    </p>

                </section>

                <section class="review-section">

                    ${reviewSectionHeading(
                        "copy",
                        "Previously submitted receipt",
                        record.employee_name || "Employee",
                        "peach"
                    )}

                    ${comparisonReceiptPreview(
                        matchingUrl,
                        record.mime_type,
                        "Previously submitted receipt"
                    )}

                    <p>
                        <a href="${esc(matchingUrl)}"
                           target="_blank"
                           rel="noopener noreferrer"
                           class="manager-review-button">

                            <i data-lucide="maximize"></i>
                            Open original

                        </a>
                    </p>

                </section>

            </div>

            <div class="review-information-grid">

                ${managerDetailField(
                    "user-round",
                    "Previous employee",
                    record.employee_name
                )}

                ${managerDetailField(
                    "id-card",
                    "Employee number",
                    record.employee_number
                )}

                ${managerDetailField(
                    "calendar-days",
                    "Previously submitted on",
                    managerDate(record.submitted_at, true)
                )}

                ${managerDetailField(
                    "clipboard-check",
                    "Claim status",
                    record.claim_status
                )}

            </div>

            <div style="margin-top:24px">

                ${reviewSectionHeading(
                    "clipboard-check",
                    "Transaction comparison",
                    "Compare the identifiers and transaction details."
                )}

                ${receiptTable(
                    [
                        "Field",
                        "Current receipt",
                        "Previous receipt",
                        "Result"
                    ],
                    rows
                )}

            </div>

            <div class="comparison-review-note"
                 style="margin-top:16px">

                <i data-lucide="shield-check"></i>

                <div>
                    <strong>Manager verification required</strong>

                    <p>
                        Similar items alone do not establish a duplicate.
                        Review the transaction identifiers and original
                        documents before making a decision.
                    </p>
                </div>

            </div>

        </div>
    `;

    document.body.appendChild(dialog);

    managerElement("close-duplicate-comparison").onclick =
        function () {
            dialog.close();
        };

    dialog.addEventListener("close", function () {
        dialog.remove();
    });

    icons();
    dialog.showModal();
}


// 23. Display duplicate detection results
function renderDuplicateResults(result) {

    const container = managerElement(
        "receipt-duplicates-live"
    );

    if (!container) {
        return;
    }

    const coverage = result.coverage || {};

    const matchingRecords =
        result.matching_records || [];

    const reviewRecords =
        result.review_records || [];

    // 1. Determine duplicate detection status.

    let style = "clear";
    let iconName = "circle-check";

    if (result.status === "Potential duplicate") {

        style = "warning";
        iconName = "triangle-alert";

    } else if (result.status !== "No duplicate found") {

        style = "limited";
        iconName = "info";
    }

    // 2. Configure duplicate detection metrics.

    const metrics = [
        [
            "files",
            "Total duplicate receipts",
            result.total_matches
        ],
        [
            "fingerprint",
            "Exact file matches",
            result.exact_matches
        ],
        [
            "scan-text",
            "Transaction matches",
            result.transaction_matches
        ],
        [
            "scan-eye",
            "Manual review alerts",
            result.visual_review_count
        ],
        [
            "user-round",
            "Same employee matches",
            result.same_employee_matches
        ],
        [
            "users-round",
            "Other employee matches",
            result.other_employee_matches
        ]
    ];

    // 3. Generate metric cards.

    let metricCards = "";

    for (const metric of metrics) {

        metricCards += duplicateMetric(
            metric[0],
            metric[1],
            metric[2]
        );
    }

    // 4. Explain incomplete verification.

    let coverageNote = "";

    if (coverage.status !== "Completed") {

        coverageNote = `
            <div class="duplicate-coverage-note">

                <i data-lucide="info"></i>

                <span>
                    Some receipts or transaction fields
                    were unavailable. No matching result
                    does not guarantee uniqueness.
                </span>

            </div>
        `;
    }

    let incompleteNote = "";

    if (Number(result.incomplete_exact_matches || 0) > 0) {

        incompleteNote = `
            <div class="duplicate-coverage-note">

                <i data-lucide="file-warning"></i>

                <span>
                    ${Number(result.incomplete_exact_matches)}
                    exact file match(es) contain incomplete
                    transaction information.
                </span>

            </div>
        `;
    }

    // 5. Display duplicate detection results.

    container.innerHTML = `

        <div class="extraction-status ${style}">

            <i data-lucide="${iconName}"></i>

            <div>

                <strong>
                    ${esc(result.status || "Status unavailable")}
                </strong>

                <p>
                    ${esc(result.message || "")}
                </p>

            </div>

        </div>

        <div class="duplicate-metrics">

            ${metricCards}

        </div>

        <div class="duplicate-summary">

            ${duplicateSummaryItem(
                "Receipts scanned",
                coverage.scanned_receipts ?? "Unavailable"
            )}

            ${duplicateSummaryItem(
                "Total matching receipts",
                result.total_matches ?? "Unavailable"
            )}

            ${duplicateSummaryItem(
                "Verification coverage",
                coverage.status || "Unavailable"
            )}

        </div>

        <div class="duplicate-coverage-note">

            <i data-lucide="info"></i>

            <span>
                File and transaction matches may overlap.
                Each duplicate receipt is counted only
                once in the total.
            </span>

        </div>

        ${incompleteNote}

        ${coverageNote}

        ${renderDuplicateRecords(
            matchingRecords,
            "Previously submitted matching receipts",
            "matching"
        )}

        ${renderDuplicateRecords(
            reviewRecords,
            "Receipts requiring manual review",
            "review"
        )}

        <div class="duplicate-footer">

            <span>

                <i data-lucide="shield-check"></i>

                SHA-256 · Transaction identifiers ·
                Visual verification

            </span>

            <button type="button"
                    id="retry-duplicate-check"
                    class="duplicate-retry">

                <i data-lucide="refresh-cw"></i>

                Recheck

            </button>

        </div>
    `;

    // 6. Connect receipt comparison buttons.

    const buttons = container.querySelectorAll(
        "[data-duplicate-index]"
    );

    for (const button of buttons) {

        button.onclick = function () {

            const index = Number(
                button.dataset.duplicateIndex
            );

            const group =
                button.dataset.duplicateGroup;

            let record;

            if (group === "matching") {

                record = matchingRecords[index];

            } else {

                record = reviewRecords[index];
            }

            openDuplicateComparison(
                record,
                result.current_transaction
            );
        };
    }

    // 7. Connect recheck button and refresh icons.

    connectDuplicateRetry();

    icons();
}

// 24. Request duplicate detection from backend

function connectDuplicateRetry() {
    const button = managerElement("retry-duplicate-check");

    if (!button) {
        return;
    }

    button.onclick = function () {
        const receipt = managerReceipts[selectedReceipt];

        if (!receipt || !currentManagerClaim) {
            return;
        }

        checkManagerDuplicates(
            currentManagerClaim.id,
            receipt,
            intelligenceRequest
        );
    };
}

async function checkManagerDuplicates(
    claimId,
    receipt,
    requestNumber
) {
    if (requestNumber !== intelligenceRequest) {
        return;
    }

    showDuplicateMessage(
        "Checking for matching receipts across submitted expenses...",
        "loader-circle"
    );

    const path = managerExpensePath(claimId) +
        "/receipts/" +
        encodeURIComponent(receipt.id) +
        "/duplicates";

    try {
        const response = await managerRequest(
            path,
            "POST",
            {}
        );

        // Ignore results from a previously selected receipt.

        if (requestNumber !== intelligenceRequest) {
            return;
        }

        if (!response.duplicates) {
            throw new Error("Duplicate results are unavailable.");
        }

        renderDuplicateResults(response.duplicates);

    } catch (error) {
        if (requestNumber !== intelligenceRequest) {
            return;
        }

        const container = managerElement("receipt-duplicates-live");

        if (!container) {
            return;
        }

        container.innerHTML = `
            <div class="duplicate-result limited">

                <i data-lucide="triangle-alert"></i>

                <div>
                    <strong>Duplicate check unavailable</strong>
                    <p>${esc(error.message)}</p>
                </div>

            </div>

            <div class="duplicate-footer">

                <button type="button"
                        id="retry-duplicate-check"
                        class="duplicate-retry">

                    <i data-lucide="refresh-cw"></i>
                    Try again

                </button>

            </div>
        `;

        connectDuplicateRetry();
        icons();
    }
}


// 25. Start manager dashboard

function startManagerDashboard() {
    if (managerPage === "approval-history") {
        startManagerHistory();
        return;
    }

    if (managerPage === "approval-details") {
        loadManagerClaimDetails();
        return;
    }

    if (managerElement("manager-records")) {
        loadManagerClaims();
    }

    const search = managerElement("manager-search");
    const refresh = managerElement("refresh-claims");

    if (search) {
        search.oninput = searchManagerClaims;
    }

    if (refresh) {
        refresh.onclick = loadManagerClaims;
    }
}

document.addEventListener(
    "DOMContentLoaded",
    startManagerDashboard
);

// END OF MANAGER-LIVE.JS