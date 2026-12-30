const transactionState = {
  page: 1,
  limit: 10,
  totalPages: 0,
  filters: {},
  editingTransaction: null,
};

function emptyTransactionFilters() {
  return {
    q: null,
    date_from: null,
    date_to: null,
    type: null,
    category_id: null,
    min_amount: null,
    max_amount: null,
  };
}

function showTransactionMessage(text, type = "info") {
  const el = document.getElementById("transaction-message");
  if (!el) return;
  el.textContent = text;
  el.className = `message ${type}`;
}

function todayLocalDateString() {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

function hasSelectOption(select, value) {
  return Array.from(select.options).some((option) => option.value === value);
}

function populateTransactionCategoryOptions() {
  const select = document.getElementById("tx-category");
  const typeSelect = document.getElementById("tx-type");
  if (!select) return;

  const selectedType = typeSelect ? typeSelect.value : "expense";
  const previousValue = select.value;

  select.replaceChildren();
  const noneOption = document.createElement("option");
  noneOption.value = "";
  noneOption.textContent = "No category";
  select.appendChild(noneOption);

  categoriesState.items
    .filter((category) => category.type === selectedType)
    .forEach((category) => {
      const option = document.createElement("option");
      option.value = category.id;
      option.textContent = category.name;
      select.appendChild(option);
    });

  select.value =
    previousValue && hasSelectOption(select, previousValue) ? previousValue : "";
}

function populateFilterCategoryOptions() {
  const select = document.getElementById("filter-category");
  if (!select) return;

  const previousValue = select.value;
  select.replaceChildren();
  const allOption = document.createElement("option");
  allOption.value = "";
  allOption.textContent = "All categories";
  select.appendChild(allOption);

  categoriesState.items.forEach((category) => {
    const option = document.createElement("option");
    option.value = category.id;
    option.textContent = `${category.name} (${category.type})`;
    select.appendChild(option);
  });

  select.value =
    previousValue && hasSelectOption(select, previousValue) ? previousValue : "";
}

function resetTransactionForm() {
  const form = document.getElementById("transaction-form");
  if (!form) return;

  transactionState.editingTransaction = null;
  form.reset();

  const typeSelect = document.getElementById("tx-type");
  const dateInput = document.getElementById("tx-date");
  const currencyInput = document.getElementById("tx-currency");
  const title = document.getElementById("transaction-form-title");
  const submitButton = document.getElementById("tx-submit-btn");
  const cancelButton = document.getElementById("tx-cancel-btn");

  if (typeSelect) typeSelect.value = "expense";
  if (dateInput) dateInput.value = todayLocalDateString();
  if (currencyInput) {
    currencyInput.value =
      (currentUser && currentUser.preferred_currency) || "INR";
  }
  if (title) title.textContent = "Add Transaction";
  if (submitButton) submitButton.textContent = "Add Transaction";
  if (cancelButton) cancelButton.classList.add("hidden");

  populateTransactionCategoryOptions();
}

function resetTransactionFilters() {
  const filterForm = document.getElementById("transaction-filter-form");
  if (filterForm) filterForm.reset();
  transactionState.filters = emptyTransactionFilters();
  transactionState.page = 1;
}

function startEditTransaction(transaction) {
  transactionState.editingTransaction = transaction;

  const typeSelect = document.getElementById("tx-type");
  const categorySelect = document.getElementById("tx-category");
  const amountInput = document.getElementById("tx-amount");
  const dateInput = document.getElementById("tx-date");
  const currencyInput = document.getElementById("tx-currency");
  const descriptionInput = document.getElementById("tx-description");
  const paymentInput = document.getElementById("tx-payment-method");
  const title = document.getElementById("transaction-form-title");
  const submitButton = document.getElementById("tx-submit-btn");
  const cancelButton = document.getElementById("tx-cancel-btn");

  if (typeSelect) typeSelect.value = transaction.type;
  if (amountInput) amountInput.value = transaction.amount;
  if (dateInput) dateInput.value = transaction.transaction_date;
  if (currencyInput) currencyInput.value = transaction.currency;
  if (descriptionInput) descriptionInput.value = transaction.description || "";
  if (paymentInput) paymentInput.value = transaction.payment_method || "";
  if (title) title.textContent = "Edit Transaction";
  if (submitButton) submitButton.textContent = "Update Transaction";
  if (cancelButton) cancelButton.classList.remove("hidden");

  populateTransactionCategoryOptions();
  if (categorySelect) categorySelect.value = transaction.category_id || "";
  showTransactionMessage("", "info");

  const form = document.getElementById("transaction-form");
  if (form) form.scrollIntoView({ behavior: "smooth", block: "start" });
}

function createTextCell(text, className = "") {
  const cell = document.createElement("td");
  if (className) cell.className = className;
  cell.textContent = text;
  return cell;
}

function renderTransactionList(items) {
  const container = document.getElementById("transaction-list");
  if (!container) return;
  container.replaceChildren();

  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "No transactions match the current filters.";
    container.appendChild(empty);
    return;
  }

  const wrapper = document.createElement("div");
  wrapper.className = "table-wrapper";
  const table = document.createElement("table");
  table.className = "data-table";

  const thead = document.createElement("thead");
  const headerRow = document.createElement("tr");
  [
    "Date",
    "Type",
    "Category",
    "Description",
    "Amount",
    "Payment method",
    "Actions",
  ].forEach((label) => {
    const th = document.createElement("th");
    th.textContent = label;
    headerRow.appendChild(th);
  });
  thead.appendChild(headerRow);
  table.appendChild(thead);

  const tbody = document.createElement("tbody");
  items.forEach((transaction) => {
    const row = document.createElement("tr");
    row.appendChild(createTextCell(transaction.transaction_date));

    const typeCell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `badge badge-${transaction.type}`;
    badge.textContent = transaction.type;
    typeCell.appendChild(badge);
    row.appendChild(typeCell);

    const categoryName = transaction.category_id
      ? getCategoryName(transaction.category_id) || UNKNOWN_CATEGORY_LABEL
      : "—";
    row.appendChild(createTextCell(categoryName));
    row.appendChild(
      createTextCell(transaction.description || "—", "cell-wrap")
    );
    row.appendChild(
      createTextCell(`${transaction.amount} ${transaction.currency}`, "amount-cell")
    );
    row.appendChild(createTextCell(transaction.payment_method || "—"));

    const actionsCell = document.createElement("td");
    const actions = document.createElement("div");
    actions.className = "row-actions";

    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "btn btn-outline btn-small";
    editButton.textContent = "Edit";
    editButton.addEventListener("click", () => startEditTransaction(transaction));

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "btn btn-outline btn-small btn-danger-outline";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", () => deleteTransaction(transaction));

    actions.append(editButton, deleteButton);
    actionsCell.appendChild(actions);
    row.appendChild(actionsCell);
    tbody.appendChild(row);
  });
  table.appendChild(tbody);
  wrapper.appendChild(table);
  container.appendChild(wrapper);
}

function renderTransactionSummary(data) {
  const summary = document.getElementById("transaction-summary");
  if (!summary) return;
  if (data.total === 0) {
    summary.textContent = "No transactions found.";
  } else {
    summary.textContent = `Showing ${data.items.length} of ${data.total} transaction(s), page ${data.page} of ${data.total_pages}.`;
  }
}

function renderTransactionPagination(data) {
  const container = document.getElementById("transaction-pagination");
  const pageInfo = document.getElementById("transaction-page-info");
  const prevButton = document.getElementById("transaction-prev-btn");
  const nextButton = document.getElementById("transaction-next-btn");
  if (!container || !pageInfo || !prevButton || !nextButton) return;

  const totalPages = data.total_pages || 0;
  transactionState.totalPages = totalPages;
  container.classList.toggle("hidden", totalPages <= 1);
  pageInfo.textContent = `Page ${data.page} of ${Math.max(1, totalPages)}`;
  prevButton.disabled = data.page <= 1;
  nextButton.disabled = data.page >= totalPages;
}

async function loadTransactions() {
  try {
    const data = await api.getTransactions({
      ...transactionState.filters,
      page: transactionState.page,
      limit: transactionState.limit,
    });

    if (transactionState.page > 1 && data.items.length === 0 && data.total > 0) {
      transactionState.page = data.total_pages;
      await loadTransactions();
      return;
    }
    if (transactionState.page > 1 && data.total === 0) {
      transactionState.page = 1;
      await loadTransactions();
      return;
    }

    renderTransactionList(data.items);
    renderTransactionSummary(data);
    renderTransactionPagination(data);
  } catch (err) {
    showTransactionMessage(err.message, "error");
  }
}

async function deleteTransaction(transaction) {
  if (!window.confirm("Delete this transaction?")) return;
  try {
    await api.deleteTransaction(transaction.id);
    if (
      transactionState.editingTransaction &&
      transactionState.editingTransaction.id === transaction.id
    ) {
      resetTransactionForm();
    }
    showTransactionMessage("Transaction deleted.", "success");
    await loadTransactions();
    if (typeof loadBudgets === "function") await loadBudgets();
    if (typeof loadNotifications === "function") await loadNotifications();
    if (typeof loadAvailableFunds === "function") await loadAvailableFunds();
  } catch (err) {
    showTransactionMessage(err.message, "error");
  }
}

async function handleTransactionSubmit(event) {
  event.preventDefault();

  const typeSelect = document.getElementById("tx-type");
  const amountInput = document.getElementById("tx-amount");
  const dateInput = document.getElementById("tx-date");
  const currencyInput = document.getElementById("tx-currency");
  const categorySelect = document.getElementById("tx-category");
  const descriptionInput = document.getElementById("tx-description");
  const paymentInput = document.getElementById("tx-payment-method");
  const submitButton = document.getElementById("tx-submit-btn");

  const amount = amountInput.value.trim();
  const currency = currencyInput.value.trim().toUpperCase();
  const transactionDate = dateInput.value;
  if (!amount || !transactionDate || !currency) {
    showTransactionMessage("Amount, date, and currency are required.", "error");
    return;
  }

  const payload = {
    amount,
    type: typeSelect.value,
    currency,
    transaction_date: transactionDate,
    category_id: categorySelect.value || null,
    description: descriptionInput.value.trim() || null,
    payment_method: paymentInput.value.trim() || null,
  };

  submitButton.disabled = true;
  try {
    const editing = transactionState.editingTransaction;
    if (editing) {
      await api.updateTransaction(editing.id, payload);
      showTransactionMessage("Transaction updated.", "success");
    } else {
      await api.createTransaction(payload);
      transactionState.page = 1;
      showTransactionMessage("Transaction created.", "success");
    }
    resetTransactionForm();
    await loadTransactions();
    if (typeof loadBudgets === "function") await loadBudgets();
    if (typeof loadNotifications === "function") await loadNotifications();
    if (typeof loadAvailableFunds === "function") await loadAvailableFunds();
  } catch (err) {
    showTransactionMessage(err.message, "error");
  } finally {
    submitButton.disabled = false;
  }
}

function optionalFilterValue(elementId) {
  const element = document.getElementById(elementId);
  if (!element) return null;
  const value = element.value.trim();
  return value || null;
}

async function handleFilterSubmit(event) {
  event.preventDefault();
  transactionState.filters = {
    q: optionalFilterValue("filter-q"),
    date_from: optionalFilterValue("filter-date-from"),
    date_to: optionalFilterValue("filter-date-to"),
    type: optionalFilterValue("filter-type"),
    category_id: optionalFilterValue("filter-category"),
    min_amount: optionalFilterValue("filter-min-amount"),
    max_amount: optionalFilterValue("filter-max-amount"),
  };
  transactionState.page = 1;
  await loadTransactions();
}

async function initializeTransactions() {
  resetTransactionFilters();
  resetTransactionForm();
  showTransactionMessage("", "info");
  populateFilterCategoryOptions();
  await loadTransactions();
}

document.addEventListener("DOMContentLoaded", () => {
  const transactionForm = document.getElementById("transaction-form");
  if (transactionForm) {
    transactionForm.addEventListener("submit", handleTransactionSubmit);
  }

  const typeSelect = document.getElementById("tx-type");
  if (typeSelect) {
    typeSelect.addEventListener("change", populateTransactionCategoryOptions);
  }

  const cancelButton = document.getElementById("tx-cancel-btn");
  if (cancelButton) {
    cancelButton.addEventListener("click", () => {
      resetTransactionForm();
      showTransactionMessage("", "info");
    });
  }

  const filterForm = document.getElementById("transaction-filter-form");
  if (filterForm) {
    filterForm.addEventListener("submit", handleFilterSubmit);
  }

  const clearButton = document.getElementById("filter-clear-btn");
  if (clearButton) {
    clearButton.addEventListener("click", async () => {
      resetTransactionFilters();
      populateFilterCategoryOptions();
      await loadTransactions();
    });
  }

  const prevButton = document.getElementById("transaction-prev-btn");
  if (prevButton) {
    prevButton.addEventListener("click", async () => {
      if (transactionState.page > 1) {
        transactionState.page -= 1;
        await loadTransactions();
      }
    });
  }

  const nextButton = document.getElementById("transaction-next-btn");
  if (nextButton) {
    nextButton.addEventListener("click", async () => {
      if (transactionState.page < transactionState.totalPages) {
        transactionState.page += 1;
        await loadTransactions();
      }
    });
  }

  document.addEventListener("categories-updated", () => {
    populateFilterCategoryOptions();
    populateTransactionCategoryOptions();
  });
});
