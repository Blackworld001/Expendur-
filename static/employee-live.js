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

    // Display only the requested, authorized expense and its activity history.
    async function renderDetails() {
        if (!expenseId) throw new Error('Choose an expense from My expenses.');
        const { expense } = await api(expensePath(expenseId));
        const { history } = await api(expensePath(expenseId) + '/history');
        const fields = [['Reference', expense.id], ['Title', expense.title], ['Merchant', expense.merchant],
            ['Amount', money(expense.amount)], ['Date', expense.date], ['Category', expense.category],
            ['Payment method', expense.method], ['Status', expense.status], ['Description', expense.description]];
        $('#view').innerHTML = clarificationNotice(expense, true) + panel('Expense details', fields.map(([name, value]) =>
            `<p><strong>${esc(name)}:</strong> ${esc(value ?? '')}</p>`).join('') +
            (expense.status === 'Draft' ? `<div class="actions"><a class="tile" href="/employee/edit-expense?id=${encodeURIComponent(expense.id)}">Edit draft</a><button class="primary" id="submit-draft">Submit</button></div>` : '')) +
            panel('Supporting receipts', await receiptList(expenseId)) +
            panel('Activity history', history.map(record => `<p><strong>${esc(record.action)}</strong> — ${esc(record.description)} · ${esc(record.created_at || '')}</p>`).join('') || empty('No history'));
        const submitButton = $('#submit-draft');
        if (submitButton) submitButton.onclick = async () => {
            submitButton.disabled = true;
            try { await api(expensePath(expenseId) + '/submit', 'POST', {}); await renderDetails(); }
            catch (error) { toast(error.message); submitButton.disabled = false; }
        };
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
