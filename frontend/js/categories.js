const categoriesState = {
  items: [],
  page: 1,
  pageSize: 10,
  editingCategory: null,
};

const UNKNOWN_CATEGORY_LABEL = "Uncategorized";

function showCategoryMessage(text, type = "info") {
  const el = document.getElementById("category-message");
  if (!el) return;
  el.textContent = text;
  el.className = `message ${type}`;
}

function getCategoryName(categoryId) {
  if (!categoryId) return null;
  const category = categoriesState.items.find((item) => item.id === categoryId);
  return category ? category.name : UNKNOWN_CATEGORY_LABEL;
}

async function fetchAllCategories() {
  const items = [];
  let page = 1;
  let totalPages = 1;
  while (page <= totalPages) {
    const data = await api.getCategories({ page, limit: 100 });
    items.push(...data.items);
    totalPages = data.total_pages;
    page += 1;
  }
  return items;
}

function resetCategoryForm() {
  const form = document.getElementById("category-form");
  if (!form) return;

  categoriesState.editingCategory = null;
  form.reset();

  const typeSelect = document.getElementById("category-type");
  const submitButton = document.getElementById("category-submit-btn");
  const cancelButton = document.getElementById("category-cancel-btn");

  if (typeSelect) typeSelect.value = "expense";
  if (submitButton) submitButton.textContent = "Add Category";
  if (cancelButton) cancelButton.classList.add("hidden");
}

function startEditCategory(category) {
  categoriesState.editingCategory = category;

  const nameInput = document.getElementById("category-name");
  const typeSelect = document.getElementById("category-type");
  const submitButton = document.getElementById("category-submit-btn");
  const cancelButton = document.getElementById("category-cancel-btn");

  if (nameInput) {
    nameInput.value = category.name;
    nameInput.focus();
  }
  if (typeSelect) typeSelect.value = category.type;
  if (submitButton) submitButton.textContent = "Update Category";
  if (cancelButton) cancelButton.classList.remove("hidden");
  showCategoryMessage("", "info");
}

async function refreshTransactions() {
  if (typeof loadTransactions === "function") {
    await loadTransactions();
  }
  if (typeof loadBudgets === "function") {
    await loadBudgets();
  }
}

function renderCategoryList() {
  const list = document.getElementById("category-list");
  if (!list) return;

  const total = categoriesState.items.length;
  const totalPages = Math.max(1, Math.ceil(total / categoriesState.pageSize));
  if (categoriesState.page > totalPages) categoriesState.page = totalPages;
  const start = (categoriesState.page - 1) * categoriesState.pageSize;
  const pageItems = categoriesState.items.slice(start, start + categoriesState.pageSize);

  list.replaceChildren();
  if (pageItems.length === 0) {
    const empty = document.createElement("li");
    empty.className = "empty-state";
    empty.textContent = "No categories yet.";
    list.appendChild(empty);
  } else {
    pageItems.forEach((category) => {
      const item = document.createElement("li");
      item.className = "item-row";

      const main = document.createElement("div");
      main.className = "item-main";

      const name = document.createElement("span");
      name.className = "item-name";
      name.textContent = category.name;

      const badge = document.createElement("span");
      badge.className = `badge badge-${category.type}`;
      badge.textContent = category.type;

      main.append(name, badge);

      const actions = document.createElement("div");
      actions.className = "row-actions";

      const editButton = document.createElement("button");
      editButton.type = "button";
      editButton.className = "btn btn-outline btn-small";
      editButton.textContent = "Edit";
      editButton.addEventListener("click", () => startEditCategory(category));

      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "btn btn-outline btn-small btn-danger-outline";
      deleteButton.textContent = "Delete";
      deleteButton.addEventListener("click", async () => {
        if (
          !window.confirm(
            `Delete category "${category.name}"? Transactions using it will keep their amounts but lose this category.`
          )
        ) {
          return;
        }
        deleteButton.disabled = true;
        try {
          await api.deleteCategory(category.id);
          if (
            categoriesState.editingCategory &&
            categoriesState.editingCategory.id === category.id
          ) {
            resetCategoryForm();
          }
          showCategoryMessage("Category deleted.", "success");
          await loadCategories();
          await refreshTransactions();
        } catch (err) {
          deleteButton.disabled = false;
          showCategoryMessage(err.message, "error");
        }
      });

      actions.append(editButton, deleteButton);
      item.append(main, actions);
      list.appendChild(item);
    });
  }

  const pagination = document.getElementById("category-pagination");
  const pageInfo = document.getElementById("category-page-info");
  const prevButton = document.getElementById("category-prev-btn");
  const nextButton = document.getElementById("category-next-btn");
  if (!pagination || !pageInfo || !prevButton || !nextButton) return;

  pagination.classList.toggle("hidden", totalPages <= 1);
  pageInfo.textContent = `Page ${categoriesState.page} of ${totalPages}`;
  prevButton.disabled = categoriesState.page <= 1;
  nextButton.disabled = categoriesState.page >= totalPages;
}

async function loadCategories() {
  try {
    categoriesState.items = await fetchAllCategories();
    renderCategoryList();
    document.dispatchEvent(new CustomEvent("categories-updated"));
  } catch (err) {
    showCategoryMessage(err.message, "error");
  }
}

async function initializeCategories() {
  categoriesState.page = 1;
  resetCategoryForm();
  showCategoryMessage("", "info");
  await loadCategories();
}

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("category-form");
  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const nameInput = document.getElementById("category-name");
      const typeSelect = document.getElementById("category-type");
      const submitButton = document.getElementById("category-submit-btn");
      const name = nameInput.value.trim();
      if (!name) {
        showCategoryMessage("Category name is required.", "error");
        return;
      }

      submitButton.disabled = true;
      try {
        const editing = categoriesState.editingCategory;
        const payload = { name, type: typeSelect.value };
        if (editing) {
          await api.updateCategory(editing.id, payload);
          resetCategoryForm();
          await loadCategories();
          await refreshTransactions();
          showCategoryMessage("Category updated.", "success");
        } else {
          await api.createCategory(payload);
          categoriesState.page = 1;
          resetCategoryForm();
          await loadCategories();
          await refreshTransactions();
          showCategoryMessage("Category created.", "success");
        }
      } catch (err) {
        showCategoryMessage(err.message, "error");
      } finally {
        submitButton.disabled = false;
      }
    });
  }

  const cancelButton = document.getElementById("category-cancel-btn");
  if (cancelButton) {
    cancelButton.addEventListener("click", () => {
      resetCategoryForm();
      showCategoryMessage("", "info");
    });
  }

  const prevButton = document.getElementById("category-prev-btn");
  const nextButton = document.getElementById("category-next-btn");
  if (prevButton) {
    prevButton.addEventListener("click", () => {
      if (categoriesState.page > 1) {
        categoriesState.page -= 1;
        renderCategoryList();
      }
    });
  }
  if (nextButton) {
    nextButton.addEventListener("click", () => {
      const totalPages = Math.max(
        1,
        Math.ceil(categoriesState.items.length / categoriesState.pageSize)
      );
      if (categoriesState.page < totalPages) {
        categoriesState.page += 1;
        renderCategoryList();
      }
    });
  }
});
