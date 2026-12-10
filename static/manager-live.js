"use strict";

// ==========================================
// 1. BASIC CONFIGURATION
// ==========================================

// Manager backend API address
const managerApi = "/api/manager";

// Identify the current manager page
const managerPage = document.body.dataset.page;

// Store claims received from the backend
let managerClaims = [];
// Receipts attached to the selected claim
let managerReceipts = [];

// Currently displayed receipt
let selectedReceipt = 0;

// Image zoom percentage
let receiptZoom = 100;
// Currently opened reimbursement claim
let currentManagerClaim = null;

// Prevent repeated decision submissions
let decisionSubmitting = false;


// ==========================================
// 2. REQUEST DATA FROM BACKEND
// ==========================================
async function managerRequest(
    url,
    method = "GET",
    requestData = null
) {

    const options = {

        method: method,
        credentials: "same-origin",
        cache: "no-store"

    };

    // POST requests contain JSON information
    if (requestData !== null) {

        options.headers = {
            "Content-Type": "application/json"
        };

        options.body = JSON.stringify(requestData);

    }

    const response = await fetch(
        managerApi + url,
        options
    );

    const data = await response.json();

    if (!response.ok || !data.success) {

        throw new Error(
            data.message || "Unable to complete request."
        );

    }

    return data;

}

// ==========================================
// 3. FORMAT AMOUNT
// ==========================================

function managerMoney(amount) {

    const number = Number(amount || 0);

    return number.toLocaleString("en-IN", {

        style: "currency",
        currency: "INR",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2

    });

}


// ==========================================
// 4. FORMAT DATE
// ==========================================

function managerDate(value) {

    if (!value) {
        return "Not available";
    }

    const date = new Date(value);

    if (isNaN(date.getTime())) {
        return value;
    }

    return date.toLocaleDateString("en-IN", {

        day: "2-digit",
        month: "short",
        year: "numeric"

    });

}


// ==========================================
// 5. DISPLAY EMPTY STATE
// ==========================================

function managerEmpty(message) {

    return `
        <div class="manager-empty">

            <i data-lucide="inbox"></i>

            <h3>No claims found</h3>

            <p>${esc(message)}</p>

        </div>
    `;

}


// ==========================================
// 6. DISPLAY ERROR MESSAGE
// ==========================================

function managerError(container, message) {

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


// ==========================================
// 7. FILTER CLAIMS ACCORDING TO PAGE
// ==========================================

function getPageClaims() {

    let result = [];

    for (let claim of managerClaims) {

        if (
            managerPage === "overview" ||
            managerPage === "pending-approvals"
        ) {

            if (claim.status === "Pending manager review") {
                result.push(claim);
            }

        } else if (managerPage === "approval-history") {

            if (claim.status !== "Pending manager review") {
                result.push(claim);
            }

        } else {

            result.push(claim);

        }

    }

    return result;

}


// ==========================================
// 8. CREATE CLAIM STATUS LABEL
// ==========================================

function managerStatus(claimStatus) {

    let statusClass = "neutral";
    let statusIcon = "clock";

    if (claimStatus === "Pending manager review") {

        statusClass = "pending";
        statusIcon = "clock";

    } else if (claimStatus === "Rejected") {

        statusClass = "rejected";
        statusIcon = "file-x";

    } else if (
        claimStatus === "Approved" ||
        claimStatus === "Reimbursed"
    ) {

        statusClass = "approved";
        statusIcon = "circle-check";

    }

    return `
        <span class="manager-status ${statusClass}">

            <i data-lucide="${statusIcon}"></i>

            ${esc(claimStatus)}

        </span>
    `;

}


// ==========================================
// 9. DISPLAY CLAIMS IN TABLE
// ==========================================

function renderManagerTable(claims) {

    const container =
        document.getElementById("manager-records");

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

    for (let claim of claims) {

        const claimUrl =
            "/manager/approval-details?id=" +
            encodeURIComponent(claim.id);

        rows = rows + `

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

                <td>
                    ${esc(claim.employee || "Not available")}
                </td>

                <td>
                    ${esc(claim.category || "Not available")}
                </td>

                <td>
                    ${esc(managerDate(claim.submitted_at))}
                </td>

                <td class="manager-table-amount">
                    ${managerMoney(claim.amount)}
                </td>

                <td>
                    ${managerStatus(claim.status)}
                </td>

                <td>

                    <a href="${claimUrl}"
                       class="manager-review-button">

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

                <tbody>
                    ${rows}
                </tbody>

            </table>

        </div>

        <div class="manager-table-footer">
            Showing ${claims.length} claim(s)
        </div>

    `;

    icons();

}


// ==========================================
// 10. CALCULATE DASHBOARD STATISTICS
// ==========================================

function renderManagerMetrics() {

    let totalAmount = 0;
    let pendingAmount = 0;
    let pendingCount = 0;

    for (let claim of managerClaims) {

        const amount = Number(claim.amount || 0);

        totalAmount = totalAmount + amount;

        if (claim.status === "Pending manager review") {

            pendingCount = pendingCount + 1;
            pendingAmount = pendingAmount + amount;

        }

    }

    document.getElementById("total-claims").textContent =
        managerClaims.length;

    document.getElementById("pending-claims").textContent =
        pendingCount;

    document.getElementById("total-amount").textContent =
        managerMoney(totalAmount);

    document.getElementById("pending-amount").textContent =
        managerMoney(pendingAmount);

}


// ==========================================
// 11. LOAD CLAIMS FROM FIRESTORE
// ==========================================

async function loadManagerClaims() {

    const container =
        document.getElementById("manager-records");

    container.textContent = "Loading reimbursement claims...";

    try {

        const data = await managerRequest("/expenses");

        managerClaims = data.expenses;

        if (managerPage === "overview") {

            renderManagerMetrics();

        }

        searchManagerClaims();

    } catch (error) {

        managerError(container, error.message);

    }

}


// ==========================================
// 12. SEARCH REIMBURSEMENT CLAIMS
// ==========================================

function searchManagerClaims() {

    const searchInput =
        document.getElementById("manager-search");

    let searchText = "";

    if (searchInput) {

        searchText =
            searchInput.value.trim().toLowerCase();

    }

    const pageClaims = getPageClaims();

    let matchingClaims = [];

    for (let claim of pageClaims) {

        const title =
            String(claim.title || "").toLowerCase();

        const employee =
            String(claim.employee || "").toLowerCase();

        const reference =
            String(claim.id || "").toLowerCase();

        const category =
            String(claim.category || "").toLowerCase();

        if (
            title.includes(searchText) ||
            employee.includes(searchText) ||
            reference.includes(searchText) ||
            category.includes(searchText)
        ) {

            matchingClaims.push(claim);

        }

    }

    // Only show five recent claims on the overview

    if (managerPage === "overview") {

        matchingClaims = matchingClaims.slice(0, 5);

    }

    renderManagerTable(matchingClaims);

}


// ==========================================
// 13. CREATE A CLAIM INFORMATION FIELD
// ==========================================

function managerDetailField(iconName, label, value) {

    return `

        <div class="manager-detail-field">

            <i data-lucide="${iconName}"></i>

            <div>

                <span>${esc(label)}</span>

                <strong>
                    ${esc(value || "Not available")}
                </strong>

            </div>

        </div>

    `;

}


// ==========================================
// 14. DISPLAY INDIVIDUAL CLAIM DETAILS
// ==========================================
// ==========================================
// 14. DISPLAY CLAIM REVIEW WORKSPACE
// ==========================================

async function loadManagerClaimDetails() {

    const container =
        document.getElementById("manager-claim-details");

    const parameters =
        new URLSearchParams(window.location.search);

    const claimId = parameters.get("id");

    if (!claimId) {

        managerError(container, "Claim reference is missing.");
        return;

    }

    try {

        const data = await managerRequest(
            "/expenses/" + encodeURIComponent(claimId)
        );

        const claim = data.expense;
        currentManagerClaim = claim;

        container.innerHTML = `

            <!-- Claim heading -->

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


            <!-- Claim summary -->

            <section class="review-summary">

                <div class="review-summary-item">

                    <i data-lucide="wallet"></i>

                    <div>
                        <span>Claimed amount</span>
                        <strong class="review-amount">
                            ${managerMoney(claim.amount)}
                        </strong>
                    </div>

                </div>

                <div class="review-summary-item">

                    <i data-lucide="tags"></i>

                    <div>
                        <span>Category</span>
                        <strong>
                            ${esc(claim.category || "Not available")}
                        </strong>
                    </div>

                </div>

                <div class="review-summary-item">

                    <i data-lucide="calendar-days"></i>

                    <div>
                        <span>Submitted on</span>
                        <strong>
                            ${esc(managerDate(claim.submitted_at))}
                        </strong>
                    </div>

                </div>

                <div class="review-summary-item">

                    <i data-lucide="paperclip"></i>

                    <div>
                        <span>Attachments</span>
                        <strong id="review-receipt-count">
                            Loading...
                        </strong>
                    </div>

                </div>

            </section>


            <!-- Employee information -->

            <section class="review-section">

                <div class="review-section-heading">

                    <div class="review-section-icon">
                        <i data-lucide="clipboard-list"></i>
                    </div>

                    <div>
                        <h3>Expense information</h3>
                        <p>Details submitted by the employee.</p>
                    </div>

                </div>

                <div class="review-information-grid">

                    ${managerDetailField(
                        "user-round",
                        "Employee",
                        claim.employee
                    )}

                    ${managerDetailField(
                        "store",
                        "Merchant",
                        claim.merchant
                    )}

                    ${managerDetailField(
                        "calendar-days",
                        "Expense date",
                        managerDate(claim.date)
                    )}

                    ${managerDetailField(
                        "credit-card",
                        "Payment method",
                        claim.method
                    )}

                </div>

                <div class="review-description">

                    <span>Business purpose</span>

                    <p>
                        ${esc(
                            claim.description ||
                            "No description provided."
                        )}
                    </p>

                </div>

            </section>


            <!-- Receipt review workspace -->

            <div class="review-workspace">

                <!-- Left side: Original receipt -->

                <section class="review-section receipt-section">

                    <div class="review-section-heading">

                        <div class="review-section-icon">
                            <i data-lucide="receipt-text"></i>
                        </div>

                        <div>
                            <h3>Original receipt</h3>
                            <p>Employee-submitted evidence.</p>
                        </div>

                    </div>

                    <div id="receipt-navigation"></div>

                    <div id="receipt-viewer"
                         class="receipt-viewer">

                        Loading receipt attachments...

                    </div>

                    <div id="receipt-controls"></div>

                </section>


                <!-- Right side: Intelligence workspace -->

                <section class="review-section">

                    <div class="review-section-heading">

                        <div class="review-section-icon peach">
                            <i data-lucide="scan-text"></i>
                        </div>

                        <div>
                            <h3>Receipt intelligence</h3>
                            <p>Automated analysis workspace.</p>
                        </div>

                    </div>

                    <div class="intelligence-intro">

                        <i data-lucide="brain-circuit"></i>

                        <h3>Intelligent receipt review</h3>

                        <p>
                            Analysis tools will be connected
                            in the upcoming development phases.
                        </p>

                    </div>

                    ${reviewIntelligenceItem(
                        "scan-text",
                        "OCR extraction",
                        "Read text from original receipts."
                    )}

                    ${reviewIntelligenceItem(
                        "brain-circuit",
                        "AI document analysis",
                        "Identify relevant receipt information."
                    )}

                    ${reviewIntelligenceItem(
                        "shield-check",
                        "Policy validation",
                        "Compare claims with company policies."
                    )}

                    ${reviewIntelligenceItem(
                        "copy-check",
                        "Duplicate detection",
                        "Identify repeated receipt submissions."
                    )}

                    ${reviewIntelligenceItem(
                        "chart-no-axes-combined",
                        "ML anomaly detection",
                        "Identify unusual spending patterns."
                    )}

                    ${reviewIntelligenceItem(
                        "fingerprint",
                        "Risk assessment",
                        "Combine findings for human review."
                    )}

                </section>

            </div>

<!-- Decision workspace -->

${renderManagerDecisionSection(claim)}
        `;

        icons();

        await loadManagerReceipts(claimId);
        connectManagerDecisionButtons();

    } catch (error) {

        managerError(container, error.message);

    }

}

// ==========================================
// 15. START MANAGER DASHBOARD
// ==========================================

function startManagerDashboard() {

    if (managerPage === "approval-details") {

        loadManagerClaimDetails();

    } else if (
        document.getElementById("manager-records")
    ) {

        loadManagerClaims();

    }

    const searchInput =
        document.getElementById("manager-search");

    if (searchInput) {

        searchInput.addEventListener(
            "input",
            searchManagerClaims
        );

    }

    const refreshButton =
        document.getElementById("refresh-claims");

    if (refreshButton) {

        refreshButton.addEventListener(
            "click",
            loadManagerClaims
        );

    }

}

document.addEventListener(
    "DOMContentLoaded",
    startManagerDashboard
);
// ==========================================
// 16. INTELLIGENCE FEATURE ROW
// ==========================================

function reviewIntelligenceItem(iconName, title, description) {

    return `

        <div class="intelligence-item">

            <div class="intelligence-item-icon">
                <i data-lucide="${iconName}"></i>
            </div>

            <div class="intelligence-item-text">

                <strong>${esc(title)}</strong>

                <p>${esc(description)}</p>

            </div>

            <span class="intelligence-pending">
                Planned
            </span>

        </div>

    `;

}


// ==========================================
// 17. RETRIEVE RECEIPT ATTACHMENTS
// ==========================================

async function loadManagerReceipts(claimId) {

    const viewer =
        document.getElementById("receipt-viewer");

    const counter =
        document.getElementById("review-receipt-count");

    try {

        const data = await managerRequest(
            "/expenses/" +
            encodeURIComponent(claimId) +
            "/receipts"
        );

        managerReceipts = data.receipts;

        counter.textContent =
            managerReceipts.length + " receipt(s)";

        selectedReceipt = 0;
        receiptZoom = 100;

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


// ==========================================
// 18. FORMAT RECEIPT FILE SIZE
// ==========================================

function formatReceiptSize(size) {

    const bytes = Number(size || 0);

    if (bytes >= 1024 * 1024) {

        return (
            bytes / (1024 * 1024)
        ).toFixed(2) + " MB";

    }

    return (bytes / 1024).toFixed(1) + " KB";

}


// ==========================================
// 19. DISPLAY RECEIPT SELECTION BUTTONS
// ==========================================

function renderReceiptNavigation() {

    const navigation =
        document.getElementById("receipt-navigation");

    let buttons = "";

    for (let index = 0; index < managerReceipts.length; index++) {

        let activeClass = "";

        if (index === selectedReceipt) {
            activeClass = "active";
        }

        buttons = buttons + `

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

        <div class="receipt-tabs">
            ${buttons}
        </div>

    `;

    const receiptButtons =
        navigation.querySelectorAll(".receipt-tab");

    for (let button of receiptButtons) {

        button.addEventListener("click", function () {

            selectedReceipt = Number(
                button.dataset.receiptIndex
            );

            receiptZoom = 100;

            renderReceiptNavigation();
            renderReceiptPreview();

        });

    }

    icons();

}


// ==========================================
// 20. DISPLAY SELECTED RECEIPT
// ==========================================

function renderReceiptPreview() {

    const receipt = managerReceipts[selectedReceipt];

    const viewer =
        document.getElementById("receipt-viewer");

    const controls =
        document.getElementById("receipt-controls");

    const previewUrl = esc(receipt.preview_url);

    let preview = "";

    // PDF receipts use the browser PDF viewer

    if (receipt.mime_type === "application/pdf") {

        preview = `

            <iframe class="receipt-pdf"
                    src="${previewUrl}"
                    title="Original PDF receipt">
            </iframe>

        `;

    } else {

        // Image receipts use an image element

        preview = `

            <img id="original-receipt-image"
                 class="receipt-image"
                 src="${previewUrl}"
                 alt="Original reimbursement receipt">

        `;

    }

    viewer.innerHTML = preview;

    controls.innerHTML = `

        <div class="receipt-toolbar">

            <div class="receipt-zoom-controls">

                <button type="button"
                        id="receipt-zoom-out"
                        title="Zoom out"
                        aria-label="Zoom out">

                    <i data-lucide="zoom-out"></i>

                </button>

                <span id="receipt-zoom-value">100%</span>

                <button type="button"
                        id="receipt-zoom-in"
                        title="Zoom in"
                        aria-label="Zoom in">

                    <i data-lucide="zoom-in"></i>

                </button>

                <button type="button"
                        id="receipt-zoom-reset"
                        title="Reset zoom"
                        aria-label="Reset zoom">

                    <i data-lucide="rotate-ccw"></i>

                </button>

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

                <strong>
                    ${esc(receipt.filename || "Receipt")}
                </strong>

                <span>
                    ${formatReceiptSize(receipt.file_size)}
                    · Original attachment
                </span>

            </div>

        </div>

    `;

    const image =
        document.getElementById("original-receipt-image");

    if (image) {

        image.addEventListener("error", function () {

            managerError(
                viewer,
                "The original receipt could not be opened."
            );

        });

    }

    // PDF viewers provide their own zoom controls

    if (receipt.mime_type === "application/pdf") {

        controls.querySelector(
            ".receipt-zoom-controls"
        ).hidden = true;

    } else {

        connectReceiptZoom();

    }

    icons();

}


// ==========================================
// 21. IMAGE ZOOM BUTTONS
// ==========================================

function connectReceiptZoom() {

    document.getElementById(
        "receipt-zoom-in"
    ).addEventListener("click", function () {

        if (receiptZoom < 250) {

            receiptZoom = receiptZoom + 25;

            applyReceiptZoom();

        }

    });

    document.getElementById(
        "receipt-zoom-out"
    ).addEventListener("click", function () {

        if (receiptZoom > 50) {

            receiptZoom = receiptZoom - 25;

            applyReceiptZoom();

        }

    });

    document.getElementById(
        "receipt-zoom-reset"
    ).addEventListener("click", function () {

        receiptZoom = 100;

        applyReceiptZoom();

    });

}


// ==========================================
// 22. APPLY IMAGE ZOOM
// ==========================================

function applyReceiptZoom() {

    const image =
        document.getElementById("original-receipt-image");

    const zoomLabel =
        document.getElementById("receipt-zoom-value");

    if (image) {

        image.style.width = receiptZoom + "%";

        zoomLabel.textContent = receiptZoom + "%";

    }

}
// ==========================================
// 23. DISPLAY MANAGER DECISION SECTION
// ==========================================

function renderManagerDecisionSection(claim) {

    // Do not display active decision buttons
    // for claims that have already been reviewed.

    if (claim.status !== "Pending manager review") {

        return `

            <section class="review-section">

                <div class="review-section-heading">

                    <div class="review-section-icon">

                        <i data-lucide="clipboard-check"></i>

                    </div>

                    <div>

                        <h3>Review status</h3>

                        <p>
                            This claim is no longer awaiting
                            a manager decision.
                        </p>

                    </div>

                </div>

                ${managerStatus(claim.status)}

            </section>

        `;

    }

    return `

        <section class="review-section">

            <div class="review-section-heading">

                <div class="review-section-icon">

                    <i data-lucide="clipboard-check"></i>

                </div>

                <div>

                    <h3>Manager decision</h3>

                    <p>
                        Review the reimbursement and
                        supporting evidence.
                    </p>

                </div>

            </div>

            <div class="review-decision-grid">

                <button type="button"
                        id="manager-approve"
                        class="review-action approve">

                    <i data-lucide="stamp"></i>

                    Approve

                </button>

                <button type="button"
                        id="manager-reject"
                        class="review-action reject">

                    <i data-lucide="file-x"></i>

                    Reject

                </button>

                <button type="button"
                        id="manager-clarify"
                        class="review-action clarify">

                    <i data-lucide="message-square-text"></i>

                    Request clarification

                </button>

                <button type="button"
                        id="manager-escalate"
                        class="review-action escalate">

                    <i data-lucide="flag"></i>

                    Escalate to auditor

                </button>

            </div>

            <p class="review-development-note">

                Manager approval is a recommendation.
                Final approval belongs to finance.

                Escalation places the claim on hold for investigation.

            </p>

        </section>

    `;

}


// ==========================================
// 24. CONNECT APPROVE AND REJECT BUTTONS
// ==========================================

function connectManagerDecisionButtons() {
    const decisions = ["approve", "reject", "clarify", "escalate"];
    for (const decision of decisions) {
        const button = document.getElementById("manager-" + decision);
        if (button) {
            button.onclick = function () {
                openManagerDecisionForm(decision);
            };
        }
    }
}


// ==========================================
// 25. CREATE REJECTION REASON OPTION
// ==========================================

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


// ==========================================
// 26. CREATE MANAGER DECISION FORM
// ==========================================

function openManagerDecisionForm(decision) {

    const claim = currentManagerClaim;

    if (!claim) {
        return;
    }

    if (claim.status !== "Pending manager review") {
        return;
    }

    // Prevent opening multiple forms
    if (document.getElementById("manager-decision-dialog")) {
        return;
    }

    let title = "";
    let description = "";
    let iconName = "";
    let buttonText = "";
    let reasonFields = "";
    let remarksLabel = "";
    let remarksRequired = "";
    let warning = "";

    if (decision === "approve") {

        title = "Approve reimbursement";

        description =
            "Forward this claim to the finance department.";

        iconName = "stamp";

        buttonText = "Confirm approval";

        remarksLabel = "Approval remarks (optional)";

        warning =
            "This decision forwards the claim to finance. " +
            "It does not authorize payment.";

    } else if (decision === "reject") {

        title = "Reject reimbursement";

        description =
            "Provide a valid reason for rejecting this claim.";

        iconName = "file-x";

        buttonText = "Confirm rejection";

        remarksLabel = "Detailed remarks *";

        remarksRequired = 'required minlength="10"';

        warning =
            "The rejection reason will be visible to the employee. " +
            "This claim will not proceed to payment.";

        reasonFields = `

            <fieldset class="decision-reasons">

                <legend>Reason for rejection *</legend>

                ${rejectionReasonOption(
                    "shield-alert",
                    "Company policy violation"
                )}

                ${rejectionReasonOption(
                    "file-warning",
                    "Invalid supporting receipt"
                )}

                ${rejectionReasonOption(
                    "copy",
                    "Confirmed duplicate expense"
                )}

                ${rejectionReasonOption(
                    "briefcase-business",
                    "Non-business expense"
                )}

                ${rejectionReasonOption(
                    "message-square-text",
                    "Other reason"
                )}

            </fieldset>

        `;

    }

    if (decision === "clarify") {
        title = "Request clarification";
        description = "Ask the employee to correct the reimbursement.";
        iconName = "message-square-text";
        buttonText = "Send clarification request";
        remarksLabel = "Instructions for employee *";
        remarksRequired = 'required minlength="10"';
        warning = "The original submission will be preserved before corrections.";
        reasonFields = `
            <fieldset class="decision-reasons">
                <legend>Reason *</legend>
                ${rejectionReasonOption("file-search", "Missing receipt information")} 
                ${rejectionReasonOption("scan-line", "Unreadable receipt")} 
                ${rejectionReasonOption("calculator", "Incorrect claimed amount")} 
                ${rejectionReasonOption("briefcase-business", "Insufficient business justification")} 
                ${rejectionReasonOption("shield-alert", "Incorrect expense category")} 
                ${rejectionReasonOption("message-square-text", "Other discrepancy")} 
            </fieldset>
        `;
    }

    if (decision === "escalate") {
        title = "Escalate for investigation";
        description = "Forward suspicious details to the auditor.";
        iconName = "flag";
        buttonText = "Create investigation";
        remarksLabel = "Investigation observations *";
        remarksRequired = 'required minlength="10"';
        warning = "The claim will be placed on hold. Escalation does not establish fraud.";
        reasonFields = `
            <fieldset class="decision-reasons">
                <legend>Reason *</legend>
                ${rejectionReasonOption("file-search", "Suspected duplicate receipt")} 
                ${rejectionReasonOption("scan-line", "Suspected receipt manipulation")} 
                ${rejectionReasonOption("calculator", "Unusual expense amount")} 
                ${rejectionReasonOption("briefcase-business", "Suspicious transaction details")} 
                ${rejectionReasonOption("shield-alert", "Possible policy abuse")} 
                ${rejectionReasonOption("message-square-text", "Other suspicious activity")} 
            </fieldset>
        `;
    }

    // Create the decision dialog
    const dialog = document.createElement("dialog");

    dialog.id = "manager-decision-dialog";

    dialog.className =
        "manager-decision-dialog " + decision;

    dialog.setAttribute(
        "aria-labelledby",
        "decision-dialog-title"
    );

    dialog.innerHTML = `

        <form id="manager-decision-form">

            <!-- Dialog heading -->

            <div class="decision-dialog-heading">

                <div class="decision-heading-icon">

                    <i data-lucide="${iconName}"></i>

                </div>

                <div class="decision-heading-text">

                    <h2 id="decision-dialog-title">
                        ${title}
                    </h2>

                    <p>${description}</p>

                </div>

                <button type="button"
                        id="close-decision-form"
                        class="decision-close"
                        aria-label="Close decision form">

                    <i data-lucide="x"></i>

                </button>

            </div>


            <!-- Reimbursement summary -->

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
                    ${managerMoney(claim.amount)}
                </strong>

            </div>


            <!-- Rejection reasons -->

            ${reasonFields}


            <!-- Manager remarks -->

            <div class="decision-remarks">

                <label for="decision-remarks">

                    <i data-lucide="message-square-text"></i>

                    ${remarksLabel}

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


            <!-- Decision information -->

            <div class="decision-warning">

                <i data-lucide="info"></i>

                <p>${warning}</p>

            </div>


            <!-- Validation errors -->

            <div id="decision-form-error"
                 class="decision-form-error"
                 role="alert"
                 hidden>
            </div>


            <!-- Form actions -->

            <div class="decision-form-actions">

                <button type="button"
                        id="cancel-decision"
                        class="decision-cancel">

                    Cancel

                </button>

                <button type="submit"
                        id="confirm-decision"
                        class="decision-confirm ${decision}">

                    <i data-lucide="${iconName}"></i>

                    ${buttonText}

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


// ==========================================
// 27. CLOSE MANAGER DECISION FORM
// ==========================================

function closeManagerDecisionForm() {

    if (decisionSubmitting) {
        return;
    }

    const dialog =
        document.getElementById("manager-decision-dialog");

    if (dialog) {
        dialog.close();
    }

}


// ==========================================
// 28. CONNECT DECISION FORM CONTROLS
// ==========================================

function connectManagerDecisionForm(decision) {

    const form =
        document.getElementById("manager-decision-form");

    const remarks =
        document.getElementById("decision-remarks");

    const characterCount =
        document.getElementById("decision-character-count");

    const closeButton =
        document.getElementById("close-decision-form");

    const cancelButton =
        document.getElementById("cancel-decision");

    // Update character counter
    remarks.addEventListener("input", function () {

        characterCount.textContent = remarks.value.length;

    });

    closeButton.addEventListener(
        "click",
        closeManagerDecisionForm
    );

    cancelButton.addEventListener(
        "click",
        closeManagerDecisionForm
    );

    // Submit the decision
    form.addEventListener("submit", function (event) {

        event.preventDefault();

        submitManagerDecision(decision);

    });

}


// ==========================================
// 29. DISPLAY DECISION FORM ERROR
// ==========================================

function showDecisionError(message) {

    const errorBox =
        document.getElementById("decision-form-error");

    errorBox.textContent = message;

    errorBox.hidden = false;

}


// ==========================================
// 30. SUBMIT MANAGER DECISION
// ==========================================

async function submitManagerDecision(decision) {

    if (decisionSubmitting) {
        return;
    }

    const claim = currentManagerClaim;

    const remarks = document.getElementById(
        "decision-remarks"
    ).value.trim();

    const confirmButton =
        document.getElementById("confirm-decision");

    const errorBox =
        document.getElementById("decision-form-error");

    const cancelButton =
        document.getElementById("cancel-decision");

    const closeButton =
        document.getElementById("close-decision-form");

    let reason = "";

    errorBox.hidden = true;

    // Validate required decision information
    if (decision !== "approve") {

        const selectedReason = document.querySelector(
            'input[name="rejection-reason"]:checked'
        );

        if (!selectedReason) {

            showDecisionError(
                "Please select a reason for this decision."
            );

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

        showDecisionError(
            "Remarks cannot exceed 1000 characters."
        );

        return;

    }

    // Prevent repeated submissions
    decisionSubmitting = true;

    confirmButton.disabled = true;
    cancelButton.disabled = true;
    closeButton.disabled = true;

    const originalButtonText = confirmButton.innerHTML;

    confirmButton.textContent = "Saving decision...";

    try {

        const result = await managerRequest(

            "/expenses/" +
            encodeURIComponent(claim.id) +
            "/decision",

            "POST",

            {
                decision: decision,
                reason: reason,
                remarks: remarks
            }

        );

        decisionSubmitting = false;

        closeManagerDecisionForm();

        // Update the current claim status
        currentManagerClaim.status = result.status;

        // Reload the actual claim from Firestore
        await loadManagerClaimDetails();

        // Display confirmation
        showManagerDecisionSuccess(result.message);

    } catch (error) {

        showDecisionError(error.message);

        confirmButton.disabled = false;
        cancelButton.disabled = false;
        closeButton.disabled = false;

        confirmButton.innerHTML = originalButtonText;

        icons();

    } finally {

        decisionSubmitting = false;

    }

}


// ==========================================
// 31. DISPLAY DECISION SUCCESS MESSAGE
// ==========================================

function showManagerDecisionSuccess(message) {

    const container =
        document.getElementById("manager-claim-details");

    const notice = document.createElement("div");

    notice.className = "manager-decision-success";

    notice.setAttribute("role", "status");

    notice.innerHTML = `

        <i data-lucide="circle-check"></i>

        <div>

            <strong>Decision saved successfully</strong>

            <p>${esc(message)}</p>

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