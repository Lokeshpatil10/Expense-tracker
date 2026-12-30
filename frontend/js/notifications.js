const notificationState = {
  page: 1,
  limit: 10,
  totalPages: 0,
  unreadOnly: false,
};

function showNotificationMessage(text, type = "info") {
  const el = document.getElementById("notification-message");
  if (!el) return;
  el.textContent = text;
  el.className = `message ${type}`;
}

function renderNotificationList(items) {
  const container = document.getElementById("notification-list");
  if (!container) return;
  container.replaceChildren();

  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "No notifications found.";
    container.appendChild(empty);
    return;
  }

  const list = document.createElement("div");
  list.className = "notification-list";

  items.forEach((notification) => {
    const item = document.createElement("div");
    item.className = `notification-item${notification.is_read ? "" : " unread"}`;

    const content = document.createElement("div");
    content.className = "notification-content";

    const title = document.createElement("strong");
    title.textContent = notification.title;

    const message = document.createElement("p");
    message.textContent = notification.message;

    const meta = document.createElement("span");
    meta.className = "notification-meta";
    const createdAt = new Date(notification.created_at).toLocaleString();
    meta.textContent = `${createdAt} · Email: ${notification.delivery_status}`;

    content.append(title, message, meta);
    item.appendChild(content);

    if (!notification.is_read) {
      const markButton = document.createElement("button");
      markButton.type = "button";
      markButton.className = "btn btn-outline btn-small";
      markButton.textContent = "Mark read";
      markButton.addEventListener("click", async () => {
        markButton.disabled = true;
        try {
          await api.markNotificationRead(notification.id);
          showNotificationMessage("Notification marked as read.", "success");
          await loadNotifications();
        } catch (err) {
          markButton.disabled = false;
          showNotificationMessage(err.message, "error");
        }
      });
      item.appendChild(markButton);
    }

    list.appendChild(item);
  });

  container.appendChild(list);
}

function renderNotificationSummary(data) {
  const summary = document.getElementById("notification-summary");
  if (!summary) return;
  if (data.total === 0) {
    summary.textContent = `No notifications found. Unread: ${data.unread_count}.`;
  } else {
    summary.textContent = `Showing ${data.items.length} of ${data.total} notification(s), page ${data.page} of ${data.total_pages}. Unread: ${data.unread_count}.`;
  }
}

function renderNotificationPagination(data) {
  const container = document.getElementById("notification-pagination");
  const pageInfo = document.getElementById("notification-page-info");
  const prevButton = document.getElementById("notification-prev-btn");
  const nextButton = document.getElementById("notification-next-btn");
  if (!container || !pageInfo || !prevButton || !nextButton) return;

  const totalPages = data.total_pages || 0;
  notificationState.totalPages = totalPages;
  container.classList.toggle("hidden", totalPages <= 1);
  pageInfo.textContent = `Page ${data.page} of ${Math.max(1, totalPages)}`;
  prevButton.disabled = data.page <= 1;
  nextButton.disabled = data.page >= totalPages;
}

async function loadNotifications() {
  try {
    const params = {
      page: notificationState.page,
      limit: notificationState.limit,
    };
    if (notificationState.unreadOnly) params.is_read = false;

    const data = await api.getNotifications(params);

    if (notificationState.page > 1 && data.items.length === 0 && data.total > 0) {
      notificationState.page = data.total_pages;
      await loadNotifications();
      return;
    }
    if (notificationState.page > 1 && data.total === 0) {
      notificationState.page = 1;
      await loadNotifications();
      return;
    }

    renderNotificationList(data.items);
    renderNotificationSummary(data);
    renderNotificationPagination(data);
  } catch (err) {
    showNotificationMessage(err.message, "error");
  }
}

async function initializeNotifications() {
  notificationState.page = 1;
  notificationState.unreadOnly = false;
  const unreadCheckbox = document.getElementById("notification-unread-only");
  if (unreadCheckbox) unreadCheckbox.checked = false;
  showNotificationMessage("", "info");
  await loadNotifications();
}

document.addEventListener("DOMContentLoaded", () => {
  const filterForm = document.getElementById("notification-filter-form");
  if (filterForm) {
    filterForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const unreadCheckbox = document.getElementById("notification-unread-only");
      notificationState.unreadOnly = !!(unreadCheckbox && unreadCheckbox.checked);
      notificationState.page = 1;
      await loadNotifications();
    });
  }

  const refreshButton = document.getElementById("notification-refresh-btn");
  if (refreshButton) {
    refreshButton.addEventListener("click", async () => {
      await loadNotifications();
    });
  }

  const prevButton = document.getElementById("notification-prev-btn");
  if (prevButton) {
    prevButton.addEventListener("click", async () => {
      if (notificationState.page > 1) {
        notificationState.page -= 1;
        await loadNotifications();
      }
    });
  }

  const nextButton = document.getElementById("notification-next-btn");
  if (nextButton) {
    nextButton.addEventListener("click", async () => {
      if (notificationState.page < notificationState.totalPages) {
        notificationState.page += 1;
        await loadNotifications();
      }
    });
  }
});
