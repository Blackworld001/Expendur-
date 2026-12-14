
// EXPENDUR - Live Notification System

// ==========================================
// 1. NOTIFICATION CONFIGURATION
// ==========================================

const notificationApi = "/api/notifications";

let personalNotifications = [];
let notificationLoading = false;


// ==========================================
// 2. COMMUNICATE WITH FLASK BACKEND
// ==========================================

async function notificationRequest(url, method = "GET") {

    const response = await fetch(url, {
        method: method,
        credentials: "same-origin",
        cache: "no-store",
        headers: {
            "Content-Type": "application/json"
        }
    });

    const data = await response.json();

    if (!response.ok || !data.success) {

        throw new Error(
            data.message || "Notification request failed."
        );
    }

    return data;
}


// ==========================================
// 3. SELECT ICON BASED ON EVENT
// ==========================================

function getNotificationIcon(eventType) {

    if (eventType === "EXPENSE_SUBMITTED") {
        return "file-plus";
    }

    if (eventType === "EXPENSE_RESUBMITTED") {
        return "refresh-cw";
    }

    if (eventType === "MANAGER_APPROVED") {
        return "circle-check";
    }

    if (eventType === "MANAGER_REJECTED") {
        return "circle-x";
    }

    if (eventType === "CLARIFICATION_REQUESTED") {
        return "message-square-text";
    }

    if (eventType === "MANAGER_ESCALATED") {
        return "shield-alert";
    }

    return "bell";
}


// ==========================================
// 4. FORMAT NOTIFICATION DATE
// ==========================================

function formatNotificationDate(value) {

    if (!value) {
        return "";
    }

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
        return "";
    }

    const difference = Date.now() - date.getTime();

    const minutes = Math.max(
        0,
        Math.floor(difference / 60000)
    );

    if (minutes < 1) {
        return "Just now";
    }

    if (minutes < 60) {
        return minutes + " min ago";
    }

    const hours = Math.floor(minutes / 60);

    if (hours < 24) {
        return hours + " hr ago";
    }

    return date.toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric"
    });
}


// ==========================================
// 5. CREATE NOTIFICATION INTERFACE
// ==========================================

function createNotificationInterface() {

    const container = document.getElementById(
        "live-notification-container"
    );

    if (!container) {
        return;
    }

    container.innerHTML = `
        <button
            type="button"
            id="live-notification-bell"
            class="live-notification-bell"
            aria-label="Notifications"
            aria-expanded="false"
            aria-controls="live-notification-panel"
        >
            <i data-lucide="bell"></i>

            <span
                id="live-notification-count"
                class="live-notification-count"
                hidden
            >0</span>
        </button>

        <section
            id="live-notification-panel"
            class="live-notification-panel"
            aria-label="Personal notifications"
            hidden
        >

            <div class="live-notification-header">

                <div class="live-notification-heading">
                    <i data-lucide="bell-ring"></i>
                    <div>
                        <h3>Notifications</h3>
                        <p>Stay updated on your activity</p>
                    </div>
                </div>

                <button
                    type="button"
                    id="close-notifications"
                    class="notification-icon-button"
                    aria-label="Close notifications"
                >
                    <i data-lucide="x"></i>
                </button>

            </div>

            <div class="live-notification-toolbar">

                <span id="notification-unread-label">
                    No unread notifications
                </span>

                <button
                    type="button"
                    id="mark-all-notifications"
                    class="notification-read-all"
                >
                    <i data-lucide="check-check"></i>
                    Mark all as read
                </button>

            </div>

            <div
                id="live-notification-list"
                class="live-notification-list"
                aria-live="polite"
            ></div>

            <div class="live-notification-footer">
                <i data-lucide="shield-check"></i>
                Your personal activity updates
            </div>

        </section>
    `;

    refreshNotificationIcons();
    connectNotificationControls();
}


// ==========================================
// 6. REFRESH LUCIDE ICONS
// ==========================================

function refreshNotificationIcons() {

    if (window.lucide) {
        window.lucide.createIcons();
    }
}


// ==========================================
// 7. UPDATE UNREAD COUNTER
// ==========================================

function updateNotificationCounter(unreadCount) {

    const counter = document.getElementById(
        "live-notification-count"
    );

    const label = document.getElementById(
        "notification-unread-label"
    );

    const markAllButton = document.getElementById(
        "mark-all-notifications"
    );

    if (!counter || !label || !markAllButton) {
        return;
    }

    counter.hidden = unreadCount === 0;

    if (unreadCount > 99) {
        counter.textContent = "99+";
    } else {
        counter.textContent = unreadCount;
    }

    if (unreadCount === 0) {

        label.textContent = "No unread notifications";

    } else {

        label.textContent = unreadCount + " unread";
    }

    markAllButton.disabled = unreadCount === 0;
}


// ==========================================
// 8. DISPLAY EMPTY NOTIFICATION STATE
// ==========================================

function renderEmptyNotifications() {

    const container = document.getElementById(
        "live-notification-list"
    );

    container.innerHTML = `
        <div class="notification-empty-state">

            <div class="notification-empty-icon">
                <i data-lucide="bell-off"></i>
            </div>

            <h4>You're all caught up</h4>

            <p>
                New reimbursement updates will appear here.
            </p>

        </div>
    `;

    refreshNotificationIcons();
}


// ==========================================
// 9. DISPLAY PERSONAL NOTIFICATIONS
// ==========================================

function renderPersonalNotifications() {

    const container = document.getElementById(
        "live-notification-list"
    );

    if (!container) {
        return;
    }

    container.replaceChildren();

    if (personalNotifications.length === 0) {

        renderEmptyNotifications();
        return;
    }

    for (const notification of personalNotifications) {

        const item = document.createElement("div");

        item.className = "live-notification-item";

        if (!notification.is_read) {

            item.classList.add("notification-unread");
        }

        const openButton = document.createElement("button");

        openButton.type = "button";
        openButton.className = "notification-open-button";

        // Event icon

        const iconContainer = document.createElement("span");

        iconContainer.className = "notification-event-icon";

        if (
            notification.event_type === "MANAGER_REJECTED" ||
            notification.event_type === "MANAGER_ESCALATED" ||
            notification.event_type === "CLARIFICATION_REQUESTED"
        ) {

            iconContainer.classList.add(
                "notification-event-warning"
            );
        }

        const eventIcon = document.createElement("i");

        eventIcon.setAttribute(
            "data-lucide",
            getNotificationIcon(notification.event_type)
        );

        iconContainer.appendChild(eventIcon);

        // Notification information

        const information = document.createElement("span");

        information.className = "notification-information";

        const title = document.createElement("strong");

        title.textContent = notification.title || "Update";

        const message = document.createElement("span");

        message.className = "notification-message";

        message.textContent = notification.message || "";

        const date = document.createElement("small");

        date.textContent = formatNotificationDate(
            notification.created_at
        );

        information.appendChild(title);
        information.appendChild(message);
        information.appendChild(date);

        openButton.appendChild(iconContainer);
        openButton.appendChild(information);

        openButton.addEventListener("click", function () {

            openPersonalNotification(notification);
        });

        item.appendChild(openButton);

        // Individual mark-as-read button

        if (!notification.is_read) {

            const readButton = document.createElement("button");

            readButton.type = "button";

            readButton.className =
                "notification-individual-read";

            readButton.title = "Mark as read";

            readButton.setAttribute(
                "aria-label",
                "Mark notification as read"
            );

            const dot = document.createElement("span");

            dot.className = "notification-unread-dot";

            readButton.appendChild(dot);

            readButton.addEventListener("click", async function () {

                readButton.disabled = true;

                try {

                    await markPersonalNotificationRead(
                        notification.id
                    );

                    await loadPersonalNotifications();

                } catch (error) {

                    showNotificationError(error.message);

                } finally {

                    readButton.disabled = false;
                }
            });

            item.appendChild(readButton);
        }

        container.appendChild(item);
    }

    refreshNotificationIcons();
}


// ==========================================
// 10. LOAD NOTIFICATIONS FROM FIRESTORE
// ==========================================

async function loadPersonalNotifications() {

    if (notificationLoading) {
        return;
    }

    notificationLoading = true;

    try {

        const data = await notificationRequest(
            notificationApi
        );

        personalNotifications = data.notifications || [];

        updateNotificationCounter(
            Number(data.unread_count || 0)
        );

        renderPersonalNotifications();

    } catch (error) {

        showNotificationError(error.message);

    } finally {

        notificationLoading = false;
    }
}


// ==========================================
// 11. DISPLAY REQUEST ERRORS
// ==========================================

function showNotificationError(message) {

    const container = document.getElementById(
        "live-notification-list"
    );

    if (!container) {
        return;
    }

    container.replaceChildren();

    const errorMessage = document.createElement("div");

    errorMessage.className = "notification-error";

    errorMessage.textContent = message;

    container.appendChild(errorMessage);
}


// ==========================================
// 12. MARK ONE NOTIFICATION AS READ
// ==========================================

async function markPersonalNotificationRead(notificationId) {

    const url =
        notificationApi +
        "/" +
        encodeURIComponent(notificationId) +
        "/read";

    await notificationRequest(url, "POST");
}


// ==========================================
// 13. MARK ALL NOTIFICATIONS AS READ
// ==========================================

async function markAllPersonalNotificationsRead() {

    const button = document.getElementById(
        "mark-all-notifications"
    );

    button.disabled = true;

    try {

        await notificationRequest(
            notificationApi + "/read-all",
            "POST"
        );

        await loadPersonalNotifications();

    } catch (error) {

        showNotificationError(error.message);

        button.disabled = false;
    }
}


// ==========================================
// 14. OPEN ASSOCIATED REIMBURSEMENT
// ==========================================

async function openPersonalNotification(notification) {

    try {

        if (!notification.is_read) {

            await markPersonalNotificationRead(
                notification.id
            );
        }

        const role = document.body.dataset.role;

        const expenseId = encodeURIComponent(
            notification.expense_id || ""
        );

        if (expenseId && role === "manager") {

            window.location.href =
                "/manager/approval-details?id=" + expenseId;

            return;
        }

        if (expenseId && role === "employee") {

            window.location.href =
                "/employee/expense-details?id=" + expenseId;

            return;
        }

        await loadPersonalNotifications();

    } catch (error) {

        showNotificationError(error.message);
    }
}


// ==========================================
// 15. OPEN AND CLOSE NOTIFICATION PANEL
// ==========================================

function setNotificationPanel(open) {

    const panel = document.getElementById(
        "live-notification-panel"
    );

    const bell = document.getElementById(
        "live-notification-bell"
    );

    if (!panel || !bell) {
        return;
    }

    panel.hidden = !open;

    bell.setAttribute(
        "aria-expanded",
        String(open)
    );

    if (open) {

        loadPersonalNotifications();
    }
}


// ==========================================
// 16. CONNECT INTERFACE CONTROLS
// ==========================================

function connectNotificationControls() {

    const bell = document.getElementById(
        "live-notification-bell"
    );

    const panel = document.getElementById(
        "live-notification-panel"
    );

    const closeButton = document.getElementById(
        "close-notifications"
    );

    const markAllButton = document.getElementById(
        "mark-all-notifications"
    );

    const container = document.getElementById(
        "live-notification-container"
    );

    bell.addEventListener("click", function () {

        setNotificationPanel(panel.hidden);
    });

    closeButton.addEventListener("click", function () {

        setNotificationPanel(false);

        bell.focus();
    });

    markAllButton.addEventListener(
        "click",
        markAllPersonalNotificationsRead
    );

    document.addEventListener("click", function (event) {

        if (!container.contains(event.target)) {

            setNotificationPanel(false);
        }
    });

    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape" && !panel.hidden) {

            setNotificationPanel(false);

            bell.focus();
        }
    });
}


// ==========================================
// 17. START LIVE NOTIFICATION SYSTEM
// ==========================================

function startLiveNotifications() {

    const container = document.getElementById(
        "live-notification-container"
    );

    if (!container) {
        return;
    }

    createNotificationInterface();

    loadPersonalNotifications();

    // Refresh every 60 seconds when page is visible

    window.setInterval(function () {

        if (!document.hidden) {

            loadPersonalNotifications();
        }

    }, 60000);

    // Refresh when user returns to the dashboard

    document.addEventListener(
        "visibilitychange",
        function () {

            if (!document.hidden) {

                loadPersonalNotifications();
            }
        }
    );
}

document.addEventListener(
    "DOMContentLoaded",
    startLiveNotifications
);
