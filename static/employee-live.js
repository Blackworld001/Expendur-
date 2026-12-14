"use strict";

// Employee workspace: all expense writes go through authenticated Flask APIs.
(() => {
    const apiRoot = '/api/employee';
    const expenseId = new URLSearchParams(location.search).get('id');
    function expensePath(id) {
        return '/expenses/' + encodeURIComponent(id);
    }

    async function api(path, method = 'GET', body) {
        const response = await fetch(apiRoot + path, {
            method, credentials: 'same-origin', cache: 'no-store',
            headers: { 'Content-Type': 'application/json' },
            ...(body === undefined ? {} : { body: JSON.stringify(body) })
        });
        const result = await response.json();
        if (response.status === 401) location.replace('/login');
        if (!response.ok || !result.success) throw new Error(result.message || 'Request failed.');
        return result;
    }

    // Receipt uploads use multipart data, not JSON.
    async function uploadReceipt(id, file) {
        const body = new FormData();
        body.append('receipt', file);
        const response = await fetch(apiRoot + expensePath(id) + '/receipts', {
            method: 'POST', credentials: 'same-origin', body
        });
        const result = await response.json().catch(() => ({}));
        if (response.status === 401) location.replace('/login');
        if (!response.ok || !result.success) {
            throw new Error(result.message || (response.status === 413 ? 'File too large.' : 'Upload failed.'));
        }
    }

    async function receiptList(id) {
        const { receipts } = await api(expensePath(id) + '/receipts');
        return receipts.map(receipt => {
            const url = apiRoot + '/receipts/' + encodeURIComponent(receipt.id) + '/preview';
            return `<div class="panel"><strong>${esc(receipt.filename)}</strong>
                <p>${Math.ceil(receipt.file_size / 1024)} KB</p>
                ${receipt.mime_type.startsWith('image/') ? `<img src="${url}" alt="Receipt preview" loading="lazy" style="max-width:100%;max-height:220px;object-fit:contain">` : ''}
                <p><a href="${url}" target="_blank" rel="noopener">${receipt.mime_type === 'application/pdf' ? 'Download PDF' : 'Open original'}</a></p></div>`;
        }).join('') || '<p>No receipts attached.</p>';
    }

    function displayError(error) {
        toast(error.message);
        const target = $('#records') || $('#view') || $('#attachment');
        if (target) target.textContent = error.message;
    }

    function renderTable(expenses) {
        $('#records').innerHTML = expenseTable(expenses);
        bindTables();
        icons();
    }

    // Load categories and existing draft values before enabling the form.
    async function renderForm() {
        const form = $('#expense-form');
        const buttons = [...form.querySelectorAll('button')];
        for (const button of buttons) {
            button.disabled = true;
        }
        const { categories } = await api('/categories');
        const categorySelect = form.elements.category;
        categorySelect.innerHTML = '<option value="">Select category</option>' + categories.map(category =>
            `<option value="${esc(category.id)}">${esc(category.name)}</option>`).join('');
        categorySelect.required = true;
        let savedId = null;
        if (page === 'edit-expense') {
            if (!expenseId) throw new Error('Choose a draft from My expenses.');
            const { expense } = await api(expensePath(expenseId));
            if (expense.status !== 'Draft' && expense.status !== 'Information required') {
                throw new Error('This expense cannot be edited.');
            }
            savedId = expense.id;
            if (expense.status === 'Information required') {
                form.insertAdjacentHTML('afterbegin', clarificationNotice(expense, false));
                for (const button of buttons) {
                    if (button.value === 'Draft') button.innerHTML = '<i data-lucide="save"></i> Save corrections';
                    if (button.value === 'Pending manager review') button.innerHTML = '<i data-lucide="send"></i> Resubmit reimbursement';
                }
            }
            const values = { title: expense.title, merchant: expense.merchant, amount: expense.amount,
                date: expense.date, category: expense.category_id, method: expense.method, notes: expense.description };
            Object.entries(values).forEach(([name, value]) => form.elements[name].value = value ?? '');
        } else {
            const now = new Date();
            form.elements.date.value = `${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`;
        }
        const attachment = $('#attachment');
        attachment.innerHTML = `<h3>Supporting receipts</h3>
            <label class="drop"><i data-lucide="cloud-upload"></i><strong>Drop supporting bills here</strong><span>or browse files</span>
                <input id="receipt-files" type="file" accept=".jpg,.jpeg,.png,.pdf" multiple>
            </label><p>Up to five receipts, 10 MB each. Required for submission.</p>
            <div id="receipt-selection" aria-live="polite"></div>
            <div id="attached-receipts"></div>`;
        const input = $('#receipt-files');
        const selection = $('#receipt-selection');
        let pending = [];
        function selectFiles(files) {
            pending = Array.from(files);
            const names = [];
            for (const file of pending) {
                names.push(file.name);
            }
            selection.textContent = names.join(', ');
        }
        input.onchange = () => selectFiles(input.files);
        const drop = attachment.querySelector('.drop');
        drop.ondragover = event => event.preventDefault();
        drop.ondrop = event => { event.preventDefault(); if (!input.disabled) selectFiles(event.dataTransfer.files); };
        if (savedId) $('#attached-receipts').innerHTML = await receiptList(savedId);
        icons();
        buttons.forEach(button => button.disabled = false);
        form.onsubmit = async event => {
            event.preventDefault();
            const submit = event.submitter?.value === 'Pending manager review';
            buttons.forEach(button => button.disabled = true);
            input.disabled = true;
            const fields = new FormData(form);
            const data = { title: fields.get('title'), merchant: fields.get('merchant'),
                amount: fields.get('amount'), expense_date: fields.get('date'),
                category_id: fields.get('category'), payment_method: fields.get('method'),
                description: fields.get('notes') };
            try {
                if (pending.some(file => file.size === 0 || file.size > 10 * 1024 * 1024 || !/\.(jpg|jpeg|png|pdf)$/i.test(file.name))) {
                    throw new Error('Select nonempty JPG, PNG or PDF files up to 10 MB.');
                }
                if (savedId) await api(expensePath(savedId), 'PUT', data);
                else savedId = (await api('/expenses', 'POST', data)).expense_id;
                const existing = await api(expensePath(savedId) + '/receipts');
                if (existing.count + pending.length > 5) throw new Error('Maximum five receipts per expense.');
                while (pending.length) {
                    selection.textContent = `Uploading ${pending[0].name}…`;
                    await uploadReceipt(savedId, pending[0]);
                    pending.shift();
                }
                input.value = '';
                selection.textContent = '';
                $('#attached-receipts').innerHTML = await receiptList(savedId);
                if (submit) await api(expensePath(savedId) + '/submit', 'POST', {});
                location.assign('/employee/my-expenses');
            } catch (error) {
                toast(error.message);
                input.disabled = false;
                buttons.forEach(button => button.disabled = false);
                if (savedId) { try { $('#attached-receipts').innerHTML = await receiptList(savedId); } catch (_) {} }
            }
        };
    }

    // Display manager instructions or investigation hold.
    function clarificationNotice(expense, showLink) {
        if (expense.status === 'Under investigation') {
            return `<section class="employee-clarification-notice">
                <h3><i data-lucide="shield-alert"></i> Claim under investigation</h3>
                <p>Your reimbursement is on hold pending further review.</p>
            </section>`;
        }
        if (expense.status !== 'Information required') return '';
        const clarification = expense.clarification || {};
        let link = '';
        if (showLink) {
            link = `<a class="clarification-edit-button" href="/employee/edit-expense?id=${encodeURIComponent(expense.id)}">
                <i data-lucide="file-pen"></i> Correct and resubmit</a>`;
        }
        return `<section class="employee-clarification-notice">
            <h3><i data-lucide="message-square-text"></i> Clarification requested</h3>
            <p>Correct the following information before resubmitting.</p>
            <div class="clarification-information">
                <strong>Requested by</strong><p>${esc(clarification.manager_name || 'Manager')}</p>
                <strong>Reason</strong><p>${esc(clarification.reason || '')}</p>
                <strong>Manager instructions</strong><p>${esc(clarification.instructions || '')}</p>
            </div>${link}
        </section>`;
    }
    


    // ==========================================
// EMPLOYEE HISTORY ACTION INFORMATION
// ==========================================

function getHistoryAction(action) {

    const actions = {

        EXPENSE_CREATED: {
            title: "Reimbursement created",
            icon: "file-plus"
        },

        EXPENSE_EDITED: {
            title: "Reimbursement updated",
            icon: "file-pen"
        },

        EXPENSE_SUBMITTED: {
            title: "Reimbursement submitted",
            icon: "send"
        },

        MANAGER_APPROVED: {
            title: "Manager approved",
            icon: "circle-check"
        },

        MANAGER_REJECTED: {
            title: "Manager rejected",
            icon: "circle-x"
        },

        CLARIFICATION_REQUESTED: {
            title: "Clarification requested",
            icon: "message-square-text"
        },

        CLARIFICATION_EDITED: {
            title: "Corrections saved",
            icon: "file-pen"
        },

        EXPENSE_RESUBMITTED: {
            title: "Reimbursement resubmitted",
            icon: "refresh-cw"
        },

        MANAGER_ESCALATED: {
            title: "Claim escalated for investigation",
            icon: "shield-alert"
        },

        RECEIPT_UPLOADED: {
            title: "Supporting receipt uploaded",
            icon: "paperclip"
        }

    };

    if (Object.prototype.hasOwnProperty.call(actions, action)) {

        return actions[action];

    }

    return {

        title: String(action || "Activity")
            .replace(/_/g, " "),

        icon: "history"

    };

}
// ==========================================
// FORMAT HISTORY DATE AND TIME
// ==========================================

function formatHistoryDate(value) {

    if (!value) {

        return "Date unavailable";

    }

    const date = new Date(value);

    if (isNaN(date.getTime())) {

        return String(value);

    }

    return date.toLocaleString("en-IN", {

        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: true

    });

}
// ==========================================
// BUILD EMPLOYEE ACTIVITY TIMELINE
// ==========================================

function renderExpenseTimeline(history) {

    if (!history || history.length === 0) {

        return `
            <div class="claim-history-empty">

                <i data-lucide="history"></i>

                <h3>No activity recorded</h3>

                <p>
                    Reimbursement activity will appear here.
                </p>

            </div>
        `;

    }

    // Create a copy without modifying the original data.

    const records = history.slice();

    // Display the newest activity first.

    records.sort(function(first, second) {

        const firstDate =
            new Date(first.created_at).getTime() || 0;

        const secondDate =
            new Date(second.created_at).getTime() || 0;

        return secondDate - firstDate;

    });

    let timeline = "";

    for (const record of records) {

        const action = getHistoryAction(record.action);

        let statusChange = "";

        if (
            record.previous_status &&
            record.new_status &&
            record.previous_status !== record.new_status
        ) {

            statusChange = `

                <div class="claim-history-status">

                    <span>
                        ${esc(record.previous_status)}
                    </span>

                    <i data-lucide="arrow-right"></i>

                    <strong>
                        ${esc(record.new_status)}
                    </strong>

                </div>

            `;

        }

        let iconClass = "claim-history-icon";

        if (
            record.action === "MANAGER_REJECTED" ||
            record.action === "CLARIFICATION_REQUESTED" ||
            record.action === "MANAGER_ESCALATED"
        ) {

            iconClass += " history-attention";

        }

        timeline += `

            <article class="claim-history-item">

                <div class="${iconClass}">

                    <i data-lucide="${action.icon}"></i>

                </div>

                <div class="claim-history-content">

                    <div class="claim-history-heading">

                        <h3>${esc(action.title)}</h3>

                        <time>
                            ${esc(
                                formatHistoryDate(
                                    record.created_at
                                )
                            )}
                        </time>

                    </div>

                    <p>
                        ${esc(record.description || "")}
                    </p>

                    ${statusChange}

                </div>

            </article>

        `;

    }

    return `

        <div class="claim-history-timeline">

            ${timeline}

        </div>

    `;

}
// ==========================================
// BUILD PREVIOUS REIMBURSEMENT VERSIONS
// ==========================================

function renderExpenseRevisions(revisions) {

    if (!revisions || revisions.length === 0) {

        return `

            <div class="claim-history-empty">

                <i data-lucide="files"></i>

                <h3>No previous versions</h3>

                <p>
                    Previous claim snapshots will appear
                    when a manager requests corrections.
                </p>

            </div>

        `;

    }

    let revisionCards = "";

    for (const revision of revisions) {

        let amount = "Unavailable";

        if (
            revision.amount !== null &&
            revision.amount !== undefined
        ) {

            amount = money(revision.amount);

        }

        revisionCards += `

            <details class="claim-revision-card">

                <summary class="claim-revision-summary">

                    <div class="claim-revision-icon">

                        <i data-lucide="history"></i>

                    </div>

                    <div class="claim-revision-heading">

                        <strong>
                            Version ${esc(revision.version)}
                        </strong>

                        <span>
                            ${esc(
                                formatHistoryDate(
                                    revision.created_at
                                )
                            )}
                        </span>

                    </div>

                    <strong class="claim-revision-amount">

                        ${esc(amount)}

                    </strong>

                    <i data-lucide="chevron-down"></i>

                </summary>

                <div class="claim-revision-body">

                    <div class="claim-revision-grid">

                        ${revisionField(
                            "file-text",
                            "Claim title",
                            revision.title
                        )}

                        ${revisionField(
                            "store",
                            "Merchant",
                            revision.merchant
                        )}

                        ${revisionField(
                            "wallet",
                            "Claimed amount",
                            amount
                        )}

                        ${revisionField(
                            "calendar-days",
                            "Expense date",
                            revision.expense_date
                        )}

                        ${revisionField(
                            "tags",
                            "Category",
                            revision.category
                        )}

                        ${revisionField(
                            "credit-card",
                            "Payment method",
                            revision.payment_method
                        )}

                        ${revisionField(
                            "paperclip",
                            "Supporting receipts",
                            revision.receipt_count
                        )}

                        ${revisionField(
                            "send",
                            "Submitted on",
                            formatHistoryDate(
                                revision.submitted_at
                            )
                        )}

                    </div>

                    <div class="claim-revision-description">

                        <strong>Business purpose</strong>

                        <p>
                            ${esc(
                                revision.description ||
                                "Not provided"
                            )}
                        </p>

                    </div>

                    <div class="claim-revision-reason">

                        <h3>
                            <i data-lucide="message-square-text"></i>
                            Manager clarification
                        </h3>

                        <strong>Reason</strong>

                        <p>
                            ${esc(
                                revision.reason ||
                                "Not recorded"
                            )}
                        </p>

                        <strong>Instructions</strong>

                        <p>
                            ${esc(
                                revision.remarks ||
                                "Not recorded"
                            )}
                        </p>

                    </div>

                </div>

            </details>

        `;

    }

    return revisionCards;

}


// Create an individual revision information field.

function revisionField(iconName, label, value) {

    let displayValue = value;

    if (
        value === null ||
        value === undefined ||
        value === ""
    ) {

        displayValue = "Not available";

    }

    return `

        <div class="claim-revision-field">

            <i data-lucide="${iconName}"></i>

            <div>

                <span>${esc(label)}</span>

                <strong>
                    ${esc(String(displayValue))}
                </strong>

            </div>

        </div>

    `;

}
    // Display only the requested, authorized expense and its activity history.
   // ==========================================
// DISPLAY EMPLOYEE REIMBURSEMENT DETAILS
// ==========================================

async function renderDetails() {

    // 1. Verify that a claim has been selected.

    if (!expenseId) {

        throw new Error(
            "Choose an expense from My expenses."
        );

    }

    // 2. Retrieve the current reimbursement.

    const expenseResponse = await api(
        expensePath(expenseId)
    );

    const expense = expenseResponse.expense;

    // 3. Retrieve the recorded activity history.

    const historyResponse = await api(
        expensePath(expenseId) + "/history"
    );

    const history = historyResponse.history;

    // 4. Retrieve previous reimbursement snapshots.

    let revisions = [];

    let revisionError = "";

    let resubmissionCount =
        expense.resubmission_count || 0;

    try {

        const revisionResponse = await api(
            expensePath(expenseId) + "/revisions"
        );

        revisions = revisionResponse.revisions;

        resubmissionCount =
            revisionResponse.resubmission_count;

    } catch (error) {

        revisionError = error.message;

    }

    // 5. Prepare reimbursement information.

    const fields = [

        ["Reference", expense.id],

        ["Title", expense.title],

        ["Merchant", expense.merchant],

        ["Amount", money(expense.amount)],

        ["Date", expense.date],

        ["Category", expense.category],

        ["Payment method", expense.method],

        ["Status", expense.status],

        ["Description", expense.description]

    ];

    let expenseInformation = "";

    for (const field of fields) {

        expenseInformation += `

            <p>

                <strong>${esc(field[0])}:</strong>

                ${esc(field[1] ?? "")}

            </p>

        `;

    }

    // 6. Display draft controls when permitted.

    let draftActions = "";

    if (expense.status === "Draft") {

        draftActions = `

            <div class="actions">

                <a class="tile"
                   href="/employee/edit-expense?id=${encodeURIComponent(expense.id)}">

                    <i data-lucide="file-pen"></i>

                    Edit draft

                </a>

                <button class="primary"
                        id="submit-draft">

                    <i data-lucide="send"></i>

                    Submit

                </button>

            </div>

        `;

    }

    // 7. Prepare history summary information.

    let previousAmount = "No previous version";

    let versionCount = String(revisions.length);

    if (revisions.length > 0) {

        const latestRevision =
            revisions[revisions.length - 1];

        if (
            latestRevision.amount !== null &&
            latestRevision.amount !== undefined
        ) {

            previousAmount = money(
                latestRevision.amount
            );

        } else {

            previousAmount = "Unavailable";

        }

    }

    if (revisionError) {

        previousAmount = "Unavailable";

        versionCount = "Unavailable";

    }

    const historySummary = `

        <section class="claim-history-summary">

            <div class="claim-history-metric">

                <i data-lucide="wallet"></i>

                <span>Current claimed amount</span>

                <strong>
                    ${esc(money(expense.amount))}
                </strong>

            </div>

            <div class="claim-history-metric">

                <i data-lucide="history"></i>

                <span>Previous claimed amount</span>

                <strong>${esc(previousAmount)}</strong>

            </div>

            <div class="claim-history-metric">

                <i data-lucide="refresh-cw"></i>

                <span>Resubmissions</span>

                <strong>
                    ${esc(String(resubmissionCount))}
                </strong>

            </div>

            <div class="claim-history-metric">

                <i data-lucide="files"></i>

                <span>Saved previous versions</span>

                <strong>
                    ${esc(versionCount)}
                </strong>

            </div>

        </section>

    `;

    // 8. Prepare the revision section.

    let revisionContent = "";

    if (revisionError) {

        revisionContent = `

            <div class="claim-history-empty">

                <i data-lucide="circle-alert"></i>

                <h3>Unable to load previous versions</h3>

                <p>${esc(revisionError)}</p>

            </div>

        `;

    } else {

        revisionContent = renderExpenseRevisions(
            revisions
        );

    }

    // 9. Retrieve original supporting receipts.

    const supportingReceipts = await receiptList(
        expenseId
    );

    // 10. Display the complete claim workspace.

    $("#view").innerHTML =

        clarificationNotice(expense, true) +

        historySummary +

        panel(
            "Expense details",
            expenseInformation + draftActions
        ) +

        panel(
            "Supporting receipts",
            supportingReceipts
        ) +

        panel(
            "Reimbursement activity timeline",
            renderExpenseTimeline(history)
        ) +

        panel(
            "Previous claim versions",
            revisionContent
        );

    // 11. Connect the existing draft submission button.

    const submitButton = $("#submit-draft");

    if (submitButton) {

        submitButton.onclick = async function() {

            submitButton.disabled = true;

            try {

                await api(
                    expensePath(expenseId) + "/submit",
                    "POST",
                    {}
                );

                await renderDetails();

            } catch (error) {

                toast(error.message);

                submitButton.disabled = false;

            }

        };

    }

    // 12. Display Lucide icons.

    icons();

}
    async function renderOverview(expenses) {
        const submitted = expenses.filter(expense => expense.status !== 'Draft');
        const paid = submitted.filter(expense => expense.status === 'Reimbursed');
        const total = records => records.reduce((sum, expense) => sum + Number(expense.amount), 0);
        $('#metrics').innerHTML = metric('wallet', money(total(submitted)), 'Submitted expenses') +
            metric('clock', submitted.filter(expense => expense.status.startsWith('Pending')).length, 'Pending') +
            metric('stamp', submitted.filter(expense => expense.status === 'Approved').length, 'Approved') +
            metric('banknote', money(total(paid)), 'Paid');
        renderTable(expenses.slice(0, 8));
        if ($('#trend')) $('#trend').innerHTML = panel('Spending by date', submitted.length ?
            Object.entries(submitted.reduce((groups, expense) => { groups[expense.date] = (groups[expense.date] || 0) + expense.amount; return groups; }, {})).sort().map(([date, amount]) => `<p>${esc(date)} — ${money(amount)}</p>`).join('') : empty('No submitted expenses'));
    }

    async function renderProfile() {
        const { employee } = await api('/profile');
        const form = $('#profile-form');
        if (form) {
            form.elements.name.value = employee.name;
            form.elements.email.value = employee.email;
            [...form.elements].forEach(element => element.disabled = true);
            form.insertAdjacentHTML('afterend', '<p>Contact Admin to update account information.</p>');
        }
    }

    async function renderEmployee() {
        try {
            if (['new-expense', 'edit-expense'].includes(page)) return await renderForm();
            if (page === 'expense-details') return await renderDetails();
            if (['my-profile', 'settings'].includes(page)) return await renderProfile();
            if (['overview', 'my-expenses', 'drafts', 'expense-history', 'reimbursements'].includes(page)) {
                const { expenses } = await api('/expenses');
                if (page === 'overview') return await renderOverview(expenses);
                const records = page === 'drafts' ? expenses.filter(expense => expense.status === 'Draft') :
                    page === 'reimbursements' ? expenses.filter(expense => expense.status === 'Reimbursed') : expenses;
                return renderTable(records);
            }
            if (['receipt-upload', 'receipt-vault', 'receipt-verification'].includes(page)) {
                const { expenses } = await api('/expenses');
                const records = page === 'receipt-upload' ? expenses.filter(expense => expense.status === 'Draft') : expenses;
                $('#view').innerHTML = panel('Receipts by expense', records.map(expense =>
                    `<p>${esc(expense.title)} — ${esc(expense.status)} <a href="/employee/${page === 'receipt-upload' ? 'edit-expense' : 'expense-details'}?id=${encodeURIComponent(expense.id)}">${page === 'receipt-upload' ? 'Attach receipts' : 'View receipts'}</a></p>`).join('') || empty('No expenses available'));
                return;
            }
            const target = $('#view');
            if (target) target.innerHTML = empty('This module will be connected in a later phase.');
        } catch (error) { displayError(error); }
    }

    document.addEventListener('DOMContentLoaded', renderEmployee);
})();
