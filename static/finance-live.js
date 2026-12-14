"use strict";

// ==========================================
// EXPENDUR - LIVE FINANCE DASHBOARD
// ==========================================

const financeApi = "/api/finance";


// ==========================================
// 1. CONNECT TO FINANCE BACKEND
// ==========================================

async function financeRequest(path, options = {}) {

    const response = await fetch(
        financeApi + path,
        {
            ...options,
            credentials: "same-origin",
            cache: "no-store"
        }
    );

    if (response.status === 401) {

        window.location.replace("/session-expired");

        throw new Error("Session expired.");
    }

    if (response.status === 403) {

        window.location.replace("/unauthorized");

        throw new Error("Access denied.");
    }

    const result = await response.json();

    if (!response.ok || !result.success) {

        throw new Error(
            result.message || "Finance request failed."
        );
    }

    return result;
}


// ==========================================
// 2. FORMAT FINANCIAL AMOUNTS
// ==========================================

function financeMoney(amount, currency = "INR") {

    if (amount === null || amount === undefined) {

        return "Unavailable";
    }

    const value = Number(amount);

    if (!Number.isFinite(value)) {

        return "Unavailable";
    }

    try {

        return value.toLocaleString("en-IN", {

            style: "currency",

            currency: currency,

            minimumFractionDigits: 2,

            maximumFractionDigits: 2

        });

    } catch {

        return value.toFixed(2) + " " + currency;
    }
}


// ==========================================
// 3. FORMAT DATES
// ==========================================

function financeDate(value) {

    if (!value) {

        return "Unavailable";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {

        return "Unavailable";
    }

    return date.toLocaleDateString("en-IN", {

        day: "2-digit",

        month: "short",

        year: "numeric"

    });
}


// ==========================================
// 4. DISPLAY FINANCIAL TOTALS
// ==========================================

function financeTotal(totals, field) {

    const currencies = Object.keys(totals);

    if (currencies.length === 0) {

        return financeMoney(0);
    }

    const amounts = [];

    for (const currency of currencies) {

        const information = totals[currency];

        amounts.push(
            financeMoney(
                information[field],
                currency
            )
        );
    }

    return amounts.join(" / ");
}


// ==========================================
// 5. DISPLAY DASHBOARD METRICS
// ==========================================

function renderFinanceMetrics(result) {

    const container = $("#metrics");

    if (!container) {

        return;
    }

    const statistics = result.statistics || {};

    const totals = result.financial_totals || {};

    container.innerHTML =

        metric(
            "wallet",
            esc(financeTotal(totals, "total_amount")),
            "Total claim value"
        )

        +

        metric(
            "clipboard-list",
            esc(statistics.pending_claims || 0),
            "Pending finance review"
        )

        +

        metric(
            "stamp",
            esc(statistics.approved_claims || 0),
            "Awaiting payment"
        )

        +

        metric(
            "banknote",
            esc(financeTotal(totals, "reimbursed_amount")),
            "Total reimbursed"
        );
}


// ==========================================
// 6. DISPLAY CLAIM STATUS CHART
// ==========================================

function renderFinanceChart(statistics) {

    const container = $("#trend");

    if (!container) {

        return;
    }

    const records = [

        {
            label: "Pending review",
            count: statistics.pending_claims || 0,
            color: "#5145E5"
        },

        {
            label: "Awaiting payment",
            count: statistics.approved_claims || 0,
            color: "#8B83F6"
        },

        {
            label: "Reimbursed",
            count: statistics.reimbursed_claims || 0,
            color: "#24246B"
        },

        {
            label: "On hold",
            count: statistics.on_hold_claims || 0,
            color: "#F4A77E"
        },

        {
            label: "Rejected",
            count: statistics.rejected_claims || 0,
            color: "#B85C50"
        }

    ];

    let maximum = 1;

    for (const record of records) {

        if (record.count > maximum) {

            maximum = record.count;
        }
    }

    let chartRows = "";

    for (const record of records) {

        const percentage = (
            record.count / maximum
        ) * 100;

        chartRows += `

            <div class="finance-chart-row">

                <span class="finance-chart-label">
                    ${esc(record.label)}
                </span>

                <div class="finance-chart-track">

                    <div
                        class="finance-chart-bar"
                        style="
                            width: ${percentage}%;
                            background: ${record.color};
                        "
                    ></div>

                </div>

                <strong>
                    ${esc(record.count)}
                </strong>

            </div>

        `;
    }

    container.innerHTML = `

        <div class="finance-status-chart">

            ${chartRows}

        </div>

        <p class="finance-chart-note">

            Current status of manager-approved claims.

        </p>

    `;
}


// ==========================================
// 7. DISPLAY LIVE FINANCE CLAIMS
// ==========================================

function renderFinanceTable(claims) {

    if (!Array.isArray(claims) || claims.length === 0) {

        return empty(
            "No claims awaiting finance review."
        );
    }

    let rows = "";

    for (const claim of claims) {

        const claimId = claim.id || claim.expense_id;

        let detailsLink = "Unavailable";

        if (claimId) {

            detailsLink = `

                <a
                    href="/finance/approval-details?id=${encodeURIComponent(claimId)}"
                    class="finance-view-link"
                    title="Open claim"
                >

                    ${icon("arrow-up-right")}

                    View

                </a>

            `;
        }

        rows += `

            <tr>

                <td>

                    <strong>
                        ${esc(claimId || "Unavailable")}
                    </strong>

                </td>

                <td>
                    ${esc(claim.employee || claim.employee_name || "Unavailable")}
                </td>

                <td>
                    ${esc(claim.title || "Untitled claim")}
                </td>

                <td>
                    ${esc(financeDate(claim.date))}
                </td>

                <td>

                    <strong>

                        ${esc(
                            financeMoney(
                                claim.amount,
                                claim.currency || "INR"
                            )
                        )}

                    </strong>

                </td>

                <td>

                    ${status(claim.status || "Unavailable")}

                </td>

                <td>

                    ${detailsLink}

                </td>

            </tr>

        `;
    }

    return `

        <div class="table-wrap">

            <table>

                <thead>

                    <tr>

                        <th>Reference</th>

                        <th>Employee</th>

                        <th>Expense</th>

                        <th>Expense date</th>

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

    `;
}


// ==========================================
// 8. LOAD LIVE FINANCE OVERVIEW
// ==========================================

async function loadFinanceOverview() {

    const metricsContainer = $("#metrics");

    const recordsContainer = $("#records");

    const trendContainer = $("#trend");

    const refreshButton = $("#finance-refresh");

    if (refreshButton) {

        refreshButton.disabled = true;
    }

    if (metricsContainer) {

        metricsContainer.innerHTML = `
            <p>Loading financial statistics...</p>
        `;
    }

    if (recordsContainer) {

        recordsContainer.innerHTML = `
            <p>Loading finance claims...</p>
        `;
    }

    if (trendContainer) {

        trendContainer.innerHTML = `
            <p>Loading claim statistics...</p>
        `;
    }

    try {

        const result = await financeRequest(
            "/dashboard"
        );

        renderFinanceMetrics(result);

        renderFinanceChart(
            result.statistics || {}
        );

        if (recordsContainer) {

            recordsContainer.innerHTML =
                renderFinanceTable(
                    result.recent_approvals || []
                );
        }

        const updated = $("#finance-last-updated");

        if (updated) {

            updated.textContent =
                "Updated at " +
                new Date().toLocaleTimeString("en-IN");
        }

        icons();

    } catch (error) {

        console.error(
            "Finance overview failed:",
            error
        );

        const message = esc(error.message);

        if (metricsContainer) {

            metricsContainer.innerHTML = empty(message);
        }

        if (recordsContainer) {

            recordsContainer.innerHTML = empty(
                "Unable to retrieve finance claims."
            );
        }

        if (trendContainer) {

            trendContainer.innerHTML = empty(
                "Financial statistics unavailable."
            );
        }

        const updated = $("#finance-last-updated");

        if (updated) {

            updated.textContent = "Update failed";
        }

        toast("Unable to load finance overview.");

        icons();

    } finally {

        if (refreshButton) {

            refreshButton.disabled = false;
        }
    }
}

// ==========================================
// 9. LIVE FINANCE APPROVAL QUEUE
// ==========================================

let financeApprovalClaims = [];


// 9.1 Display approval queue statistics
function renderFinanceQueueMetrics(claims) {

    const container = $("#finance-queue-metrics");

    if (!container) {

        return;
    }

    let pendingCount = 0;

    let holdCount = 0;

    const totals = {};


    // 1. Count claims and calculate pending amounts.

    for (const claim of claims) {

        if (claim.status === "On hold") {

            holdCount += 1;

            continue;
        }

        if (claim.status !== "Pending finance review") {

            continue;
        }

        pendingCount += 1;

        const currency = claim.currency || "INR";

        const amount = Number(claim.amount);

        if (

            claim.amount !== null &&

            claim.amount !== undefined &&

            Number.isFinite(amount)

        ) {

            if (!totals[currency]) {

                totals[currency] = 0;

            }

            totals[currency] += Math.round(amount * 100);

        }
    }


    // 2. Format currency totals.

    const formattedTotals = [];

    for (const currency of Object.keys(totals)) {

        formattedTotals.push(

            financeMoney(

                totals[currency] / 100,

                currency

            )

        );
    }

    let totalAmount = "Unavailable";

    if (pendingCount === 0) {

        totalAmount = financeMoney(0);

    } else if (formattedTotals.length > 0) {

        totalAmount = formattedTotals.join(" / ");

    }


    // 3. Display queue metrics.

    container.innerHTML =

        metric(

            "clipboard-list",

            esc(pendingCount),

            "Pending finance review"

        )

        +

        metric(

            "wallet",

            esc(totalAmount),

            "Pending claim value"

        )

        +

        metric(

            "pause-circle",

            esc(holdCount),

            "Claims on hold"

        );

    icons();
}

// 9.2 Search approval records

function filterFinanceApprovalClaims() {

    const searchInput = $("#finance-queue-search");

    const recordsContainer = $("#records");

    const countContainer = $("#finance-queue-count");

    if (!recordsContainer) {
        return;
    }

    let searchText = "";

    if (searchInput) {

        searchText = searchInput.value
            .trim()
            .toLowerCase();
    }

    const filteredClaims = [];

    for (const claim of financeApprovalClaims) {

        const searchableInformation = [

            claim.id,

            claim.expense_id,

            claim.employee,

            claim.employee_name,

            claim.employee_id,

            claim.title,

            claim.merchant,

            claim.category,

            claim.amount,

            claim.status

        ].join(" ").toLowerCase();

        if (searchableInformation.includes(searchText)) {

            filteredClaims.push(claim);
        }
    }

    if (
        filteredClaims.length === 0 &&
        searchText !== ""
    ) {

        recordsContainer.innerHTML = empty(
            "No claims match your search."
        );

    } else {

        recordsContainer.innerHTML =
            renderFinanceTable(filteredClaims);
    }

    if (countContainer) {

        countContainer.textContent =

            filteredClaims.length +

            " of " +

            financeApprovalClaims.length +

            " claims";
    }

    icons();
}


// 9.3 Retrieve manager-approved claims

async function loadFinanceApprovalQueue() {

    const recordsContainer = $("#records");

    const refreshButton = $("#finance-queue-refresh");

    const metricsContainer = $("#finance-queue-metrics");

    const countContainer = $("#finance-queue-count");

    if (!recordsContainer) {
        return;
    }

    if (refreshButton) {
        refreshButton.disabled = true;
    }

    financeApprovalClaims = [];

    if (metricsContainer) {
        metricsContainer.innerHTML = "";
    }

    if (countContainer) {
        countContainer.textContent = "Loading...";
    }

    recordsContainer.innerHTML = `
        <p>Loading finance approval queue...</p>
    `;

    try {

        const result = await financeRequest(
            "/approvals"
        );

        financeApprovalClaims = result.expenses || [];

        renderFinanceQueueMetrics(
            financeApprovalClaims
        );

        filterFinanceApprovalClaims();

    } catch (error) {

        console.error(
            "Finance approval queue failed:",
            error
        );

        recordsContainer.innerHTML = empty(
            esc(error.message)
        );

        if (countContainer) {

            countContainer.textContent =
                "Records unavailable";
        }

        toast("Unable to retrieve finance claims.");

        icons();

    } finally {

        if (refreshButton) {
            refreshButton.disabled = false;
        }
    }
}
// ==========================================
// 9A. LIVE FINANCE CLAIM REVIEW
// ==========================================

let financeReviewExpenseId = "";

let financeReviewReceipts = [];

let financeReviewReceiptId = "";

let financeReviewRequestNumber = 0;


// 9A.1 Format displayed values

function financeReviewValue(value) {

    if (
        value === null ||
        value === undefined ||
        value === ""
    ) {

        return "Unavailable";
    }

    if (typeof value === "object") {

        return financeReviewValue(
            value.normalized_value ??
            value.display_value ??
            value.value ??
            value.amount ??
            value.original_value
        );
    }

    return String(value);
}


// 9A.2 Create information rows

function financeReviewRow(label, value) {

    return `

        <div class="finance-information-row">

            <span>${esc(label)}</span>

            <strong>
                ${esc(financeReviewValue(value))}
            </strong>

        </div>

    `;
}


// 9A.3 Generate receipt API path

function financeReceiptPath(receiptId) {

    return (

        "/expenses/" +

        encodeURIComponent(financeReviewExpenseId) +

        "/receipts/" +

        encodeURIComponent(receiptId)

    );
}


// 9A.4 Display claim information

function renderFinanceClaimDetails(claim) {

    $("#finance-claim-summary").innerHTML = `

        <div class="finance-claim-heading">

            <div>

                <small>
                    ${esc(claim.id || claim.expense_id)}
                </small>

                <h2>
                    ${esc(claim.title)}
                </h2>

                ${status(claim.status)}

            </div>

            <div>

                <small>Claimed amount</small>

                <h2>
                    ${esc(financeMoney(
                        claim.amount,
                        claim.currency || "INR"
                    ))}
                </h2>

            </div>

        </div>

        <div class="finance-information-grid">

            ${financeReviewRow(
                "Employee",
                claim.employee || claim.employee_name
            )}

            ${financeReviewRow(
                "Employee ID",
                claim.employee_id
            )}

            ${financeReviewRow(
                "Department",
                claim.department
            )}

            ${financeReviewRow(
                "Category",
                claim.category
            )}

            ${financeReviewRow(
                "Merchant",
                claim.merchant
            )}

            ${financeReviewRow(
                "Expense date",
                claim.date
            )}

            ${financeReviewRow(
                "Payment method",
                claim.payment_method || claim.method
            )}

            ${financeReviewRow(
                "Submitted at",
                financeDate(claim.submitted_at)
            )}

        </div>

        ${financeReviewRow(
            "Description",
            claim.description
        )}

    `;

    const decision = claim.manager_decision || {};

    $("#finance-manager-decision").innerHTML = `

        <h3>
            ${icon("shield-check")}
            Manager approval
        </h3>

        <div class="finance-information-grid">

            ${financeReviewRow(
                "Manager",
                decision.manager_name
            )}

            ${financeReviewRow(
                "Decision",
                decision.decision
            )}

            ${financeReviewRow(
                "Decision date",
                financeDate(decision.decided_at)
            )}

            ${financeReviewRow(
                "Remarks",
                decision.remarks || decision.reason
            )}

        </div>

    `;

    icons();
    renderFinanceDecisionPanel(claim);
}
// ==========================================
// 9B. ORIGINAL RECEIPT PREVIEW
// ==========================================

function renderFinanceReceiptPreview(receipt) {

    const container = $("#finance-original-receipt");

    const previewUrl =

        financeApi +

        financeReceiptPath(receipt.receipt_id) +

        "/preview";

    let preview = "";

    if (receipt.mime_type === "application/pdf") {

        preview = `

            <iframe

                src="${esc(previewUrl)}"

                class="finance-receipt-pdf"

                title="Original receipt PDF">

            </iframe>

        `;

    } else if (

        receipt.mime_type === "image/jpeg" ||

        receipt.mime_type === "image/png"

    ) {

        preview = `

            <img

                src="${esc(previewUrl)}"

                class="finance-receipt-image"

                alt="Original expense receipt">

        `;

    } else {

        preview = empty(
            "Unsupported receipt format."
        );
    }

    container.innerHTML = `

        <p>
            ${esc(receipt.filename)}
        </p>

        <div class="finance-receipt-preview">

            ${preview}

        </div>

        <a href="${esc(previewUrl)}"

           target="_blank"

           rel="noopener noreferrer"

           class="finance-view-link">

            ${icon("external-link")}

            Open original receipt

        </a>

    `;

    icons();
}
// ==========================================
// 9C. DISPLAY SAVED RECEIPT INTELLIGENCE
// ==========================================

function getFinanceExtractedValue(intelligence, field) {

    const validation = intelligence.validation || {};

    const reconciled = validation.reconciled_fields || {};

    const result = reconciled[field] || {};

    const aiFields = intelligence.ai_fields || {};

    const localFields = intelligence.local_fields || {};

    return (

        result.display_value ??

        result.suggested_value ??

        aiFields[field] ??

        localFields[field] ??

        null

    );
}


function renderFinanceIntelligence(result) {

    const intelligence = result.intelligence;

    const details = $("#finance-extracted-details");

    const items = $("#finance-receipt-items");

    const comparison = $("#finance-claim-comparison");

    const rawText = $("#finance-ocr-text");


    // 1. Handle unavailable intelligence.

    if (!intelligence) {

        details.innerHTML = empty(
            "No saved receipt analysis is available."
        );

        items.innerHTML = empty(
            "Receipt items unavailable."
        );

        comparison.innerHTML = empty(
            "Claim comparison unavailable."
        );

        rawText.textContent = "No saved OCR text.";

        return;
    }


    // 2. Retrieve structured AI information.

    const structured = intelligence.structured_data || {};

    const merchant = structured.merchant || {};

    const transaction = structured.transaction || {};

    const financial = structured.financial || {};


    // 3. Display extracted fields.

    const fields = [

        ["Merchant", "merchant"],

        ["Total amount", "amount"],

        ["Transaction date", "date"],

        ["Invoice number", "invoice_number"],

        ["Receipt number", "receipt_number"],

        ["Currency", "currency"],

        ["Tax amount", "tax_amount"],

        ["Transaction reference", "transaction_reference"],

        ["Transaction time", "transaction_time"],

        ["Tax registration", "tax_registration"]

    ];

    let rows = "";

    for (const field of fields) {

        rows += financeReviewRow(

            field[0],

            getFinanceExtractedValue(
                intelligence,
                field[1]
            )

        );
    }

    rows += financeReviewRow(
        "Merchant address",
        merchant.address
    );

    rows += financeReviewRow(
        "Payment method",
        transaction.payment_method
    );

    rows += financeReviewRow(
        "Subtotal",
        financial.subtotal
    );

    rows += financeReviewRow(
        "Discount",
        financial.discount
    );

    details.innerHTML = `

        <p class="finance-analysis-note">

            Processing mode:

            <strong>
                ${esc(intelligence.processing_mode)}
            </strong>

        </p>

        ${rows}

        <p class="finance-analysis-note">

            Extracted information requires human review.

        </p>

    `;


    // 4. Display receipt items.

    renderFinanceReceiptItems(
        structured.line_items || []
    );


    // 5. Display saved claim comparison.

    renderFinanceClaimComparison(
        result.comparison
    );


    // 6. Display original OCR text.

    rawText.textContent =

        intelligence.raw_text ||

        "No saved OCR text.";

    icons();
}
// ==========================================
// 9D. RECEIPT ITEMS AND CLAIM COMPARISON
// ==========================================

function renderFinanceReceiptItems(items) {

    const container = $("#finance-receipt-items");

    if (!Array.isArray(items) || items.length === 0) {

        container.innerHTML = empty(
            "No receipt items were extracted."
        );

        return;
    }

    let rows = "";

    for (const item of items) {

        rows += `

            <tr>

                <td>
                    ${esc(financeReviewValue(
                        item.description
                    ))}
                </td>

                <td>
                    ${esc(financeReviewValue(
                        item.quantity
                    ))}
                </td>

                <td>
                    ${esc(financeReviewValue(
                        item.unit_price
                    ))}
                </td>

                <td>
                    ${esc(financeReviewValue(
                        item.amount
                    ))}
                </td>

                <td>
                    ${esc(financeReviewValue(
                        item.currency
                    ))}
                </td>

            </tr>

        `;
    }

    container.innerHTML = `

        <div class="table-wrap">

            <table>

                <thead>

                    <tr>

                        <th>Description</th>

                        <th>Quantity</th>

                        <th>Unit price</th>

                        <th>Amount</th>

                        <th>Currency</th>

                    </tr>

                </thead>

                <tbody>

                    ${rows}

                </tbody>

            </table>

        </div>

    `;
}
function renderFinanceClaimComparison(comparison) {

    const container = $("#finance-claim-comparison");

    // 1. Verify comparison availability.

    if (
        !comparison ||
        !Array.isArray(comparison.comparisons)
    ) {

        container.innerHTML = empty(
            "No saved claim comparison is available."
        );

        return;
    }


    // 2. Retrieve actual comparison statistics.

    const statistics = comparison.statistics || {};

    const summary = comparison.summary || {};


    // 3. Configure comparison metrics.

    const metrics = [

        ["circle-check", "Matches",
            statistics.matches, "match"],

        ["circle-help", "Partial matches",
            statistics.partial_matches, "uncertain"],

        ["circle-x", "Mismatches",
            statistics.mismatches, "mismatch"],

        ["triangle-alert", "Uncertain",
            statistics.uncertain ?? statistics.unsure,
            "uncertain"],

        ["minus-circle", "Not comparable",
            statistics.not_comparable, "neutral"]

    ];

    let metricCards = "";

    for (const metric of metrics) {

        metricCards += `

            <div class="comparison-metric ${metric[3]}">

                ${icon(metric[0])}

                <strong>
                    ${esc(financeReviewValue(metric[2]))}
                </strong>

                <span>${esc(metric[1])}</span>

            </div>

        `;
    }


    // 4. Define readable field names.

    const fieldLabels = {

        currency: "Currency",

        amount: "Claimed amount",

        merchant: "Merchant",

        date: "Expense date",

        payment_method: "Payment method",

        category: "Expense category"

    };


    // 5. Define comparison status styles.

    const statusStyles = {

        "Match": "match",

        "Mismatch": "mismatch",

        "Partial match": "uncertain",

        "Uncertain": "uncertain",

        "Not comparable": "neutral"

    };


    // 6. Generate comparison table rows.

    let rows = "";

    for (const field of comparison.comparisons) {

        const fieldName =

            fieldLabels[field.field] ||

            field.field;

        const statusClass =

            statusStyles[field.status] ||

            "neutral";

        rows += `

            <tr>

                <td>
                    <strong>
                        ${esc(fieldName)}
                    </strong>
                </td>

                <td>
                    ${esc(financeReviewValue(
                        field.claim_value
                    ))}
                </td>

                <td>
                    ${esc(financeReviewValue(
                        field.receipt_value
                    ))}
                </td>

                <td>

                    <span class="comparison-result ${statusClass}">

                        ${esc(financeReviewValue(
                            field.status
                        ))}

                    </span>

                </td>

                <td>
                    ${esc(financeReviewValue(
                        field.message
                    ))}
                </td>

            </tr>

        `;
    }


    // 7. Prepare review findings.

    let reviewPoints = "";

    for (const point of summary.review_points || []) {

        reviewPoints += `

            <li>${esc(point)}</li>

        `;
    }


    // 8. Display complete comparison.

    container.innerHTML = `

        <div class="finance-analysis-note">

            ${icon("git-compare")}

            <strong>
                ${esc(financeReviewValue(
                    comparison.status
                ))}
            </strong>

        </div>

        <div class="comparison-metrics">

            ${metricCards}

        </div>

        <div class="table-wrap">

            <table class="receipt-analysis-table">

                <thead>

                    <tr>

                        <th>Field</th>

                        <th>Employee claim</th>

                        <th>Receipt information</th>

                        <th>Result</th>

                        <th>Findings</th>

                    </tr>

                </thead>

                <tbody>

                    ${rows}

                </tbody>

            </table>

        </div>

        <div class="comparison-review-note">

            <h4>

                ${icon("clipboard-check")}

                Review findings

            </h4>

            <ul>

                ${reviewPoints}

            </ul>

            <p>

                ${esc(
                    summary.conclusion ||
                    "Findings require human review."
                )}

            </p>

        </div>

    `;

    icons();
}
// ==========================================
// 9E. FINANCE DUPLICATE VERIFICATION
// ==========================================

function renderFinanceDuplicates(result) {

    const container = $("#finance-duplicate-results");

    const duplicates = result.duplicates || {};

    const fields = [

        ["Total matches", "total_matches"],

        ["Exact matches", "exact_matches"],

        ["Transaction matches", "transaction_matches"],

        ["Visual review", "visual_review_count"],

        ["Same employee", "same_employee_matches"],

        ["Other employees", "other_employee_matches"]

    ];

    let metrics = "";

    for (const field of fields) {

        metrics += financeReviewRow(

            field[0],

            duplicates[field[1]]

        );
    }

    container.innerHTML = `

        <p class="finance-analysis-note">

            ${esc(financeReviewValue(duplicates.status))}

        </p>

        <div class="finance-information-grid">

            ${metrics}

        </div>

        <div id="finance-duplicate-records"></div>

        <p class="finance-analysis-note">

            Potential duplicate matches require manual review.

        </p>

    `;

    const records = duplicates.records || [];

    const recordsContainer = $("#finance-duplicate-records");

    let rows = "";

    for (const record of records) {

        let previewLink = "Restricted";

        if (

            !record.restricted &&

            record.expense_id &&

            record.receipt_id

        ) {

            const previewUrl =

                financeApi +

                "/expenses/" +

                encodeURIComponent(record.expense_id) +

                "/receipts/" +

                encodeURIComponent(record.receipt_id) +

                "/preview";

            previewLink = `

                <a href="${esc(previewUrl)}"

                   target="_blank"

                   rel="noopener noreferrer">

                    View receipt

                </a>

            `;
        }

        rows += `

            <tr>

                <td>
                    ${esc(record.employee_name)}
                </td>

                <td>
                    ${esc(record.employee_number)}
                </td>

                <td>
                    ${esc(record.match_type)}
                </td>

                <td>
                    ${esc(financeReviewValue(
                        record.claim_status
                    ))}
                </td>

                <td>
                    ${previewLink}
                </td>

            </tr>

        `;
    }

    if (rows) {

        recordsContainer.innerHTML = `

            <div class="table-wrap">

                <table>

                    <thead>

                        <tr>

                            <th>Employee</th>

                            <th>Employee ID</th>

                            <th>Match type</th>

                            <th>Claim status</th>

                            <th>Receipt</th>

                        </tr>

                    </thead>

                    <tbody>

                        ${rows}

                    </tbody>

                </table>

            </div>

        `;

    } else {

        recordsContainer.innerHTML =

            "<p>No matching records returned.</p>";

    }

    icons();
}


async function checkFinanceDuplicates() {

    const receiptId = financeReviewReceiptId;

    const requestNumber = financeReviewRequestNumber;

    if (!receiptId) {

        return;
    }

    const button = $("#finance-duplicate-check");

    const container = $("#finance-duplicate-results");

    button.disabled = true;

    container.textContent =

        "Checking receipts across submitted claims...";

    try {

        const result = await financeRequest(

            financeReceiptPath(receiptId) + "/duplicates",

            {

                method: "POST"

            }

        );

        if (requestNumber !== financeReviewRequestNumber) {

            return;
        }

        renderFinanceDuplicates(result);

    } catch (error) {

        if (requestNumber === financeReviewRequestNumber) {

            container.textContent = error.message;

        }

    } finally {

        if (requestNumber === financeReviewRequestNumber) {

            button.disabled = false;

        }
    }
}// ==========================================
// 9F. LOAD FINANCE REVIEW INFORMATION
// ==========================================

async function loadFinanceSelectedReceipt() {

    const selector = $("#finance-receipt-select");

    financeReviewReceiptId = selector.value;

    financeReviewRequestNumber += 1;

    const requestNumber = financeReviewRequestNumber;

    const receipt = financeReviewReceipts.find(

        item => item.receipt_id === financeReviewReceiptId

    );

    $("#finance-duplicate-check").disabled = true;

    $("#finance-extracted-details").textContent =

        "Loading saved intelligence...";

    $("#finance-receipt-items").textContent = "";

    $("#finance-claim-comparison").textContent = "";

    $("#finance-ocr-text").textContent = "";

    $("#finance-duplicate-results").textContent =

        "Duplicate verification pending.";

    if (!receipt) {

        $("#finance-original-receipt").textContent =

            "No receipt available.";

        $("#finance-extracted-details").textContent =

            "No saved intelligence available.";

        return;
    }

    renderFinanceReceiptPreview(receipt);

    try {

        const result = await financeRequest(

            financeReceiptPath(receipt.receipt_id) +

            "/intelligence"

        );

        if (requestNumber !== financeReviewRequestNumber) {

            return;
        }

        renderFinanceIntelligence(result);

    } catch (error) {

        if (requestNumber !== financeReviewRequestNumber) {

            return;
        }

        $("#finance-extracted-details").textContent =

            error.message;

    }

    if (requestNumber === financeReviewRequestNumber) {

        $("#finance-duplicate-check").disabled = false;

        await checkFinanceDuplicates();

    }
}


async function loadFinanceClaimReview() {
        financeCurrentClaim = null;

    $("#finance-approve").disabled = true;

    $("#finance-reject").disabled = true;

    $("#finance-hold").disabled = true;

    const parameters = new URLSearchParams(

        window.location.search

    );

    financeReviewExpenseId = parameters.get("id") || "";

    const selector = $("#finance-receipt-select");

    if (!financeReviewExpenseId) {

        $("#finance-claim-summary").textContent =

            "No expense reference was provided.";

        return;
    }

    const claimPath =

        "/expenses/" +

        encodeURIComponent(financeReviewExpenseId);

    try {

        // 1. Retrieve real expense.

        const claimResult = await financeRequest(

            claimPath

        );

        renderFinanceClaimDetails(

            claimResult.expense

        );


        // 2. Retrieve linked receipts.

        const receiptResult = await financeRequest(

            claimPath + "/receipts"

        );

        financeReviewReceipts = receiptResult.receipts || [];

        selector.innerHTML = "";


        // 3. Handle claims without receipts.

        if (financeReviewReceipts.length === 0) {

            selector.disabled = true;

            selector.add(new Option("No receipts", ""));

            await loadFinanceSelectedReceipt();

            return;
        }


        // 4. Populate receipt selector.

        for (const receipt of financeReviewReceipts) {

            const option = new Option(

                receipt.filename || receipt.receipt_id,

                receipt.receipt_id

            );

            selector.add(option);
        }

        selector.disabled = false;


        // 5. Connect receipt selection.

        selector.onchange = loadFinanceSelectedReceipt;


        // 6. Connect duplicate verification.

        $("#finance-duplicate-check").onclick =

            checkFinanceDuplicates;


        // 7. Load first receipt.

        await loadFinanceSelectedReceipt();

    } catch (error) {
            financeCurrentClaim = null;

    $("#finance-approve").disabled = true;

    $("#finance-reject").disabled = true;

    $("#finance-hold").disabled = true;

        $("#finance-claim-summary").textContent =

            error.message;

        $("#finance-manager-decision").textContent =

            "Manager approval or receipt information unavailable.";

        $("#finance-original-receipt").textContent =

            "Receipt unavailable.";

        $("#finance-extracted-details").textContent =

            "Intelligence unavailable.";

        selector.disabled = true;

    }
}
// ==========================================
// 9G. FINANCE DECISION CONFIGURATION
// ==========================================

let financeCurrentClaim = null;

let financeSelectedDecision = "";

let financeDecisionSaving = false;


const financeDecisionOptions = {

    approve: {

        title: "Approve expense",

        icon: "stamp",

        description:
            "Approve this claim for reimbursement.",

        button: "Confirm approval",

        reasons: []

    },

    reject: {

        title: "Reject expense",

        icon: "file-x",

        description:
            "Reject this claim and record the reason.",

        button: "Confirm rejection",

        reasons: [

            "Confirmed duplicate expense",

            "Invalid supporting receipt",

            "Incorrect claimed amount",

            "Company policy violation",

            "Non-business expense",

            "Other reason"

        ]

    },

    hold: {

        title: "Place expense on hold",

        icon: "pause-circle",

        description:
            "Temporarily suspend this claim for further review.",

        button: "Confirm hold",

        reasons: [

            "Potential duplicate receipt",

            "Receipt information mismatch",

            "Additional verification required",

            "Policy verification required",

            "Other reason"

        ]

    }

};
// ==========================================
// 9H. CONTROL FINANCE DECISION BUTTONS
// ==========================================

function renderFinanceDecisionPanel(claim) {

    financeCurrentClaim = claim;

    const approveButton = $("#finance-approve");

    const rejectButton = $("#finance-reject");

    const holdButton = $("#finance-hold");

    const summary = $("#finance-decision-summary");

    const message = $("#finance-decision-message");


    // 1. Check current claim status.

    const pending = (

        claim.status === "Pending finance review"

    );

    const onHold = (

        claim.status === "On hold"

    );


    // 2. Enable permitted actions.

    approveButton.disabled = !(pending || onHold);

    rejectButton.disabled = !(pending || onHold);

    holdButton.disabled = !pending;


    // 3. Retrieve previous finance decision.

    const decision = claim.finance_decision || {};


    // 4. Display saved decision information.

    if (decision.decision) {

        summary.innerHTML = `

            <div class="finance-information-grid">

                ${financeReviewRow(
                    "Finance officer",
                    decision.finance_name
                )}

                ${financeReviewRow(
                    "Decision",
                    decision.decision
                )}

                ${financeReviewRow(
                    "Reason",
                    decision.reason
                )}

                ${financeReviewRow(
                    "Decision date",
                    financeDate(decision.decided_at)
                )}

                ${financeReviewRow(
                    "Remarks",
                    decision.remarks
                )}

                ${financeReviewRow(
                    "Current status",
                    claim.status
                )}

            </div>

        `;

    } else {

        summary.textContent =

            "Review the receipt evidence before making a decision.";

    }


    // 5. Display current workflow information.

    if (claim.status === "Approved") {

        message.textContent =

            "Approved. This claim is awaiting reimbursement.";

    } else if (claim.status === "Rejected") {

        message.textContent =

            "This claim has been rejected.";

    } else if (onHold) {

        message.textContent =

            "This claim is on hold. Approve or reject after verification.";

    } else if (claim.status === "Reimbursed") {

        message.textContent =

            "Reimbursement has been completed.";

    } else {

        message.textContent =

            "Awaiting finance decision.";

    }

    icons();
}
// ==========================================
// 9I. OPEN FINANCE DECISION FORM
// ==========================================

function openFinanceDecision(decision) {

    // 1. Verify claim availability.

    if (!financeCurrentClaim || financeDecisionSaving) {

        return;
    }

    const configuration = financeDecisionOptions[decision];

    if (!configuration) {

        return;
    }

    const currentStatus = financeCurrentClaim.status;

    if (

        currentStatus !== "Pending finance review" &&

        currentStatus !== "On hold"

    ) {

        return;
    }

    if (currentStatus === "On hold" && decision === "hold") {

        return;
    }


    // 2. Store selected decision.

    financeSelectedDecision = decision;


    // 3. Retrieve form elements.

    const dialog = $("#finance-decision-dialog");

    const reasonGroup = $("#finance-reason-group");

    const reasonSelect = $("#finance-decision-reason");

    const remarks = $("#finance-decision-remarks");

    const confirmButton = $("#finance-dialog-confirm");


    // 4. Reset previous form information.

    $("#finance-decision-form").reset();

    $("#finance-dialog-error").textContent = "";

    dialog.dataset.decision = decision;


    // 5. Set heading and icon.

    $("#finance-dialog-title").textContent =

        configuration.title;

    $("#finance-dialog-description").textContent =

        configuration.description;

    $("#finance-dialog-icon").innerHTML =

        icon(configuration.icon);

    confirmButton.textContent =

        configuration.button;


    // 6. Display claim summary.

    $("#finance-dialog-claim").innerHTML = `

        <strong>
            ${esc(financeCurrentClaim.title)}
        </strong>

        ${financeReviewRow(
            "Reference",
            financeReviewExpenseId
        )}

        ${financeReviewRow(
            "Employee",
            financeCurrentClaim.employee ||
            financeCurrentClaim.employee_name
        )}

        ${financeReviewRow(
            "Amount",
            financeMoney(
                financeCurrentClaim.amount,
                financeCurrentClaim.currency
            )
        )}

    `;


    // 7. Configure reason options.

    reasonSelect.innerHTML = "";

    reasonSelect.add(

        new Option("Select reason", "")

    );

    for (const reason of configuration.reasons) {

        reasonSelect.add(

            new Option(reason, reason)

        );
    }


    // 8. Configure mandatory fields.

    const requiresReason = decision !== "approve";

    reasonGroup.hidden = !requiresReason;

    reasonSelect.required = requiresReason;

    remarks.required = requiresReason;

    remarks.minLength = requiresReason ? 10 : 0;

    remarks.value = "";

    if (requiresReason) {

        $("#finance-remarks-label").textContent =

            "Explanation (required)";

    } else {

        $("#finance-remarks-label").textContent =

            "Remarks (optional)";

    }


    // 9. Open confirmation form.

    dialog.showModal();

    icons();
}
// ==========================================
// 9J. SUBMIT FINANCE DECISION
// ==========================================

async function submitFinanceDecision(event) {

    event.preventDefault();

    if (financeDecisionSaving || !financeCurrentClaim) {

        return;
    }

    const errorContainer = $("#finance-dialog-error");

    const confirmButton = $("#finance-dialog-confirm");

    const cancelButton = $("#finance-dialog-cancel");

    const decision = financeSelectedDecision;

    const configuration = financeDecisionOptions[decision];

    if (!configuration) {

        return;
    }


    // 1. Retrieve form values.

    const reason = $("#finance-decision-reason")

        .value.trim();

    const remarks = $("#finance-decision-remarks")

        .value.trim();

    errorContainer.textContent = "";


    // 2. Validate explanation.

    if (decision !== "approve") {

        if (!configuration.reasons.includes(reason)) {

            errorContainer.textContent =

                "Please select a valid reason.";

            return;
        }

        if (remarks.length < 10) {

            errorContainer.textContent =

                "Provide at least 10 characters of explanation.";

            return;
        }
    }

    if (remarks.length > 1000) {

        errorContainer.textContent =

            "Remarks cannot exceed 1000 characters.";

        return;
    }


    // 3. Prepare API request.

    const decisionData = {

        decision: decision,

        reason: reason,

        remarks: remarks,

        expected_status: financeCurrentClaim.status

    };


    // 4. Prevent repeated submission.

    financeDecisionSaving = true;

    confirmButton.disabled = true;

    cancelButton.disabled = true;

    confirmButton.textContent = "Saving decision...";


    try {

        // 5. Send decision to Flask.

        const result = await financeRequest(

            "/expenses/" +

            encodeURIComponent(financeReviewExpenseId) +

            "/decision",

            {

                method: "POST",

                headers: {

                    "Content-Type": "application/json"

                },

                body: JSON.stringify(decisionData)

            }

        );


        // 6. Close confirmation form.

        $("#finance-decision-dialog").close();


        // 7. Disable actions until fresh data is loaded.

        $("#finance-approve").disabled = true;

        $("#finance-reject").disabled = true;

        $("#finance-hold").disabled = true;

        financeCurrentClaim = null;


        // 8. Display success message.

        toast(result.message);


        // 9. Retrieve updated claim from Firestore.

        await loadFinanceClaimReview();

    } catch (error) {

        errorContainer.textContent =

            error.message +

            " Refresh the claim before attempting another decision.";

        // Prevent blind retries after an uncertain result.

        financeCurrentClaim = null;

        $("#finance-approve").disabled = true;

        $("#finance-reject").disabled = true;

        $("#finance-hold").disabled = true;

    } finally {

        financeDecisionSaving = false;

        confirmButton.disabled = !financeCurrentClaim;

        cancelButton.disabled = false;

        confirmButton.textContent = configuration.button;

    }
}
// ==========================================
// 9K. CONNECT FINANCE DECISION EVENTS
// ==========================================

function bindFinanceDecisionEvents() {

    $("#finance-approve").onclick = function () {

        openFinanceDecision("approve");

    };

    $("#finance-reject").onclick = function () {

        openFinanceDecision("reject");

    };

    $("#finance-hold").onclick = function () {

        openFinanceDecision("hold");

    };

    $("#finance-dialog-cancel").onclick = function () {

        if (!financeDecisionSaving) {

            $("#finance-decision-dialog").close();

        }

    };

    $("#finance-decision-form").onsubmit =

        submitFinanceDecision;


    // Prevent closing the dialog while saving.

    $("#finance-decision-dialog").oncancel = function (event) {

        if (financeDecisionSaving) {

            event.preventDefault();

        }

    };

}
// ==========================================
// 10. START FINANCE DASHBOARD
// ==========================================

function startFinanceDashboard() {

    if (document.body.dataset.role !== "finance") {

        return;
    }

    const currentPage = document.body.dataset.page;


    // 10.1 Finance overview

    if (currentPage === "overview") {

        const refreshButton = $("#finance-refresh");

        if (refreshButton) {

            refreshButton.addEventListener(
                "click",
                loadFinanceOverview
            );
        }

        loadFinanceOverview();
    }


    // 10.2 Finance approval queue

    else if (currentPage === "finance-approvals") {

        const refreshButton = $("#finance-queue-refresh");

        const searchInput = $("#finance-queue-search");

        if (refreshButton) {

            refreshButton.addEventListener(
                "click",
                loadFinanceApprovalQueue
            );
        }

        if (searchInput) {

            searchInput.addEventListener(
                "input",
                filterFinanceApprovalClaims
            );
        }

        loadFinanceApprovalQueue();
    }
        // 10.3 Live finance approval details

   else if (currentPage === "approval-details") {

    bindFinanceDecisionEvents();

    loadFinanceClaimReview();

}
}


document.addEventListener(
    "DOMContentLoaded",
    startFinanceDashboard
);