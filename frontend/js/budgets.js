const budgetState = {
  page: 1,
  limit: 10,
  totalPages: 0,
  filters: { month: null, category_id: null },
  editingBudget: null,
};

function showBudgetMessage(text, type = "info") {
  const el = document.getElementById("budget-message");
  if (!el) return;
  el.textContent = text;
  el.className = `message ${type}`;
}

function currentMonthString() {
  return todayLocalDateString().slice(0, 7);
}

function parseBudgetThresholdsInput(value) {
  const trimmed = value.trim();
  if (!trimmed) return { thresholds: [] };

  const parts = trimmed.split(",").map((part) => part.trim()).filter(Boolean);
  if (parts.length > 10) {
    return { error: "At most 10 thresholds are allowed." };
  }

  const thresholds = [];
  for (const part of parts) {
    if (!/^\d+(\.\d{1,2})?$/.test(part)) {
      return {
        error: "Thresholds must be positive numbers with up to 2 decimals.",
      };
    }
    const threshold = Number(part);
    if (!Number.isFinite(threshold) || threshold <= 0 || threshold > 999.99) {
      return { error: "Thresholds must be greater than 0 and at most 999.99." };
    }
    if (thresholds.includes(threshold)) {
      return { error: "Thresholds must not contain duplicates." };
    }
    thresholds.push(threshold);
  }
  thresholds.sort((a, b) => a - b);
  return { thresholds };
}

function populateBudgetCategoryOptions() {
  const select = document.getElementById("budget-category");
  if (!select) return;

  const editing = budgetState.editingBudget;
  const previousValue = editing ? editing.category_id : select.value;

  select.replaceChildren();
  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Select expense category";
  select.appendChild(placeholder);

  categoriesState.items
    .filter((category) => category.type === "expense")
    .forEach((category) => {
      const option = document.createElement("option");
      option.value = category.id;
      option.textContent = category.name;
      select.appendChild(option);
    });

  select.value =
    previousValue && hasSelectOption(select, previousValue) ? previousValue : "";
}

function populateBudgetFilterCategoryOptions() {
  const select = document.getElementById("budget-filter-category");
  if (!select) return;

  const previousValue = select.value;
  select.replaceChildren();
  const allOption = document.createElement("option");
  allOption.value = "";
  allOption.textContent = "All expense categories";
  select.appendChild(allOption);

  categoriesState.items
    .filter((category) => category.type === "expense")
    .forEach((category) => {
      const option = document.createElement("option");
      option.value = category.id;
      option.textContent = category.name;
      select.appendChild(option);
    });

  select.value =
    previousValue && hasSelectOption(select, previousValue) ? previousValue : "";
}

function resetBudgetForm() {
  const form = document.getElementById("budget-form");
  if (!form) return;

  budgetState.editingBudget = null;
  form.reset();

  const categorySelect = document.getElementById("budget-category");
  const monthInput = document.getElementById("budget-month");
  const currencyInput = document.getElementById("budget-currency");
  const thresholdsInput = document.getElementById("budget-thresholds");
  const submitButton = document.getElementById("budget-submit-btn");
  const cancelButton = document.getElementById("budget-cancel-btn");

  if (categorySelect) categorySelect.disabled = false;
  if (monthInput) {
    monthInput.disabled = false;
    monthInput.value = currentMonthString();
  }
  if (currencyInput) {
    currencyInput.value =
      (currentUser && currentUser.preferred_currency) || "INR";
  }
  if (thresholdsInput) thresholdsInput.value = "75, 90, 100";
  if (submitButton) submitButton.textContent = "Add Budget";
  if (cancelButton) cancelButton.classList.add("hidden");

  populateBudgetCategoryOptions();
}

function resetBudgetFilters() {
  const filterForm = document.getElementById("budget-filter-form");
  if (filterForm) filterForm.reset();
  budgetState.filters = { month: null, category_id: null };
  budgetState.page = 1;
}

function startEditBudget(budget) {
  budgetState.editingBudget = budget;

  const categorySelect = document.getElementById("budget-category");
  const monthInput = document.getElementById("budget-month");
  const limitInput = document.getElementById("budget-limit");
  const currencyInput = document.getElementById("budget-currency");
  const thresholdsInput = document.getElementById("budget-thresholds");
  const submitButton = document.getElementById("budget-submit-btn");
  const cancelButton = document.getElementById("budget-cancel-btn");

  populateBudgetCategoryOptions();
  if (categorySelect) {
    categorySelect.value = budget.category_id;
    categorySelect.disabled = true;
  }
  if (monthInput) {
    monthInput.value = budget.period_start.slice(0, 7);
    monthInput.disabled = true;
  }
  if (limitInput) limitInput.value = budget.limit_amount;
  if (currencyInput) currencyInput.value = budget.currency;
  if (thresholdsInput) {
    thresholdsInput.value = (budget.thresholds || []).join(", ");
  }
  if (submitButton) submitButton.textContent = "Update Budget";
  if (cancelButton) cancelButton.classList.remove("hidden");
  showBudgetMessage("", "info");

  const form = document.getElementById("budget-form");
  if (form) form.scrollIntoView({ behavior: "smooth", block: "start" });
}

function createBudgetTextCell(text, className = "") {
  const cell = document.createElement("td");
  if (className) cell.className = className;
  cell.textContent = text;
  return cell;
}

function createBudgetProgressCell(budget) {
  const cell = document.createElement("td");
  const limit = Number(budget.limit_amount);
  const spent = Number(budget.amount_spent);
  const percent = limit > 0 ? (spent / limit) * 100 : 0;
  const isOverspent = Number(budget.remaining_amount) < 0;

  const bar = document.createElement("div");
  bar.className = "progress-bar";
  const fill = document.createElement("div");
  fill.className = `progress-fill${isOverspent ? " over" : ""}`;
  fill.style.width = `${Math.min(percent, 100)}%`;
  bar.appendChild(fill);

  const label = document.createElement("span");
  label.className = "progress-label";
  label.textContent = `${Math.round(percent)}%`;

  cell.append(bar, label);
  return cell;
}

function renderBudgetList(items) {
  const container = document.getElementById("budget-list");
  if (!container) return;
  container.replaceChildren();

  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "No budgets match the current filters.";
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
    "Month",
    "Category",
    "Limit",
    "Spent",
    "Remaining",
    "Progress",
    "Thresholds",
    "Actions",
  ].forEach((label) => {
    const th = document.createElement("th");
    th.textContent = label;
    headerRow.appendChild(th);
  });
  thead.appendChild(headerRow);
  table.appendChild(thead);

  const tbody = document.createElement("tbody");
  items.forEach((budget) => {
    const row = document.createElement("tr");
    const categoryName = getCategoryName(budget.category_id) || UNKNOWN_CATEGORY_LABEL;
    row.appendChild(createBudgetTextCell(budget.period_start.slice(0, 7)));
    row.appendChild(createBudgetTextCell(categoryName));
    row.appendChild(
      createBudgetTextCell(
        `${budget.limit_amount} ${budget.currency}`,
        "amount-cell"
      )
    );
    row.appendChild(
      createBudgetTextCell(
        `${budget.amount_spent} ${budget.currency}`,
        "amount-cell"
      )
    );
    const isOverspent = Number(budget.remaining_amount) < 0;
    row.appendChild(
      createBudgetTextCell(
        `${budget.remaining_amount} ${budget.currency}`,
        isOverspent ? "amount-cell amount-negative" : "amount-cell"
      )
    );
    row.appendChild(createBudgetProgressCell(budget));
    const thresholdLabels = (budget.thresholds || []).map(
      (threshold) => `${threshold}%`
    );
    row.appendChild(
      createBudgetTextCell(
        thresholdLabels.length ? thresholdLabels.join(", ") : "Off"
      )
    );

    const actionsCell = document.createElement("td");
    const actions = document.createElement("div");
    actions.className = "row-actions";

    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "btn btn-outline btn-small";
    editButton.textContent = "Edit";
    editButton.addEventListener("click", () => startEditBudget(budget));

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "btn btn-outline btn-small btn-danger-outline";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", async () => {
      if (
        !window.confirm(
          `Delete budget for "${categoryName}" (${budget.period_start.slice(0, 7)})?`
        )
      ) {
        return;
      }
      deleteButton.disabled = true;
      try {
        await api.deleteBudget(budget.id);
        if (
          budgetState.editingBudget &&
          budgetState.editingBudget.id === budget.id
        ) {
          resetBudgetForm();
        }
        showBudgetMessage("Budget deleted.", "success");
        await loadBudgets();
        if (typeof loadNotifications === "function") {
          await loadNotifications();
        }
      } catch (err) {
        deleteButton.disabled = false;
        showBudgetMessage(err.message, "error");
      }
    });

    actions.append(editButton, deleteButton);
    actionsCell.appendChild(actions);
    row.appendChild(actionsCell);
    tbody.appendChild(row);
  });
  table.appendChild(tbody);
  wrapper.appendChild(table);
  container.appendChild(wrapper);
}

function renderBudgetSummary(data) {
  const summary = document.getElementById("budget-summary");
  if (!summary) return;
  if (data.total === 0) {
    summary.textContent = "No budgets found.";
  } else {
    summary.textContent = `Showing ${data.items.length} of ${data.total} budget(s), page ${data.page} of ${data.total_pages}.`;
  }
}

function renderBudgetPagination(data) {
  const container = document.getElementById("budget-pagination");
  const pageInfo = document.getElementById("budget-page-info");
  const prevButton = document.getElementById("budget-prev-btn");
  const nextButton = document.getElementById("budget-next-btn");
  if (!container || !pageInfo || !prevButton || !nextButton) return;

  const totalPages = data.total_pages || 0;
  budgetState.totalPages = totalPages;
  container.classList.toggle("hidden", totalPages <= 1);
  pageInfo.textContent = `Page ${data.page} of ${Math.max(1, totalPages)}`;
  prevButton.disabled = data.page <= 1;
  nextButton.disabled = data.page >= totalPages;
}

async function loadBudgets() {
  try {
    const data = await api.getBudgets({
      ...budgetState.filters,
      page: budgetState.page,
      limit: budgetState.limit,
    });

    if (budgetState.page > 1 && data.items.length === 0 && data.total > 0) {
      budgetState.page = data.total_pages;
      await loadBudgets();
      return;
    }
    if (budgetState.page > 1 && data.total === 0) {
      budgetState.page = 1;
      await loadBudgets();
      return;
    }

    renderBudgetList(data.items);
    renderBudgetSummary(data);
    renderBudgetPagination(data);
  } catch (err) {
    showBudgetMessage(err.message, "error");
  }
}

async function initializeBudgets() {
  resetBudgetFilters();
  resetBudgetForm();
  showBudgetMessage("", "info");
  populateBudgetFilterCategoryOptions();
  await loadBudgets();
}

function budgetFilterValue(elementId) {
  const element = document.getElementById(elementId);
  if (!element) return null;
  const value = element.value.trim();
  return value || null;
}

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("budget-form");
  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();

      const categorySelect = document.getElementById("budget-category");
      const monthInput = document.getElementById("budget-month");
      const limitInput = document.getElementById("budget-limit");
      const currencyInput = document.getElementById("budget-currency");
      const thresholdsInput = document.getElementById("budget-thresholds");
      const submitButton = document.getElementById("budget-submit-btn");

      const limit = limitInput.value.trim();
      const currency = currencyInput.value.trim().toUpperCase();
      const month = monthInput.value;
      if (!categorySelect.value || !month || !limit || !currency) {
        showBudgetMessage(
          "Category, month, limit amount, and currency are required.",
          "error"
        );
        return;
      }

      const thresholdResult = parseBudgetThresholdsInput(
        thresholdsInput ? thresholdsInput.value : ""
      );
      if (thresholdResult.error) {
        showBudgetMessage(thresholdResult.error, "error");
        return;
      }

      submitButton.disabled = true;
      try {
        const editing = budgetState.editingBudget;
        if (editing) {
          await api.updateBudget(editing.id, {
            limit_amount: limit,
            currency,
            thresholds: thresholdResult.thresholds,
          });
          resetBudgetForm();
          await loadBudgets();
          showBudgetMessage("Budget updated.", "success");
        } else {
          await api.createBudget({
            category_id: categorySelect.value,
            month,
            limit_amount: limit,
            currency,
            thresholds: thresholdResult.thresholds,
          });
          budgetState.page = 1;
          resetBudgetForm();
          await loadBudgets();
          showBudgetMessage("Budget created.", "success");
        }
        if (typeof loadNotifications === "function") {
          await loadNotifications();
        }
      } catch (err) {
        showBudgetMessage(err.message, "error");
      } finally {
        submitButton.disabled = false;
      }
    });
  }

  const cancelButton = document.getElementById("budget-cancel-btn");
  if (cancelButton) {
    cancelButton.addEventListener("click", () => {
      resetBudgetForm();
      showBudgetMessage("", "info");
    });
  }

  const filterForm = document.getElementById("budget-filter-form");
  if (filterForm) {
    filterForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      budgetState.filters = {
        month: budgetFilterValue("budget-filter-month"),
        category_id: budgetFilterValue("budget-filter-category"),
      };
      budgetState.page = 1;
      await loadBudgets();
    });
  }

  const clearButton = document.getElementById("budget-filter-clear-btn");
  if (clearButton) {
    clearButton.addEventListener("click", async () => {
      resetBudgetFilters();
      populateBudgetFilterCategoryOptions();
      await loadBudgets();
    });
  }

  const prevButton = document.getElementById("budget-prev-btn");
  if (prevButton) {
    prevButton.addEventListener("click", async () => {
      if (budgetState.page > 1) {
        budgetState.page -= 1;
        await loadBudgets();
      }
    });
  }

  const nextButton = document.getElementById("budget-next-btn");
  if (nextButton) {
    nextButton.addEventListener("click", async () => {
      if (budgetState.page < budgetState.totalPages) {
        budgetState.page += 1;
        await loadBudgets();
      }
    });
  }

  document.addEventListener("categories-updated", () => {
    populateBudgetCategoryOptions();
    populateBudgetFilterCategoryOptions();
    const filterSelect = document.getElementById("budget-filter-category");
    if (
      budgetState.filters.category_id &&
      filterSelect &&
      !hasSelectOption(filterSelect, budgetState.filters.category_id)
    ) {
      budgetState.filters.category_id = null;
    }
    if (
      budgetState.editingBudget &&
      !categoriesState.items.some(
        (category) => category.id === budgetState.editingBudget.category_id
      )
    ) {
      resetBudgetForm();
    }
  });
});
