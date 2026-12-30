const API_BASE = "http://localhost:8000/api/v1";

function getToken() {
  return localStorage.getItem("access_token");
}

function setToken(token) {
  localStorage.setItem("access_token", token);
}

function clearToken() {
  localStorage.removeItem("access_token");
}

function buildQuery(params = {}) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;
    search.append(key, value);
  });
  const query = search.toString();
  return query ? `?${query}` : "";
}

async function apiRequest(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = res.status === 204 ? null : await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg =
      data?.error?.message || data?.detail || data?.message || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return data;
}

const api = {
  register: (payload) => apiRequest("/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) => apiRequest("/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  googleAuth: (idToken) => apiRequest("/auth/google", { method: "POST", body: JSON.stringify({ id_token: idToken }) }),
  logout: () => apiRequest("/auth/logout", { method: "POST" }),
  getProfile: () => apiRequest("/users/me"),
  updateProfile: (payload) => apiRequest("/users/me", { method: "PATCH", body: JSON.stringify(payload) }),
  getAvailableFunds: () => apiRequest("/users/me/available-funds"),

  getCategories: (params = {}) => apiRequest(`/categories${buildQuery(params)}`),
  createCategory: (payload) =>
    apiRequest("/categories", { method: "POST", body: JSON.stringify(payload) }),
  updateCategory: (categoryId, payload) =>
    apiRequest(`/categories/${categoryId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteCategory: (categoryId) =>
    apiRequest(`/categories/${categoryId}`, { method: "DELETE" }),

  getTransactions: (params = {}) => apiRequest(`/transactions${buildQuery(params)}`),
  createTransaction: (payload) =>
    apiRequest("/transactions", { method: "POST", body: JSON.stringify(payload) }),
  updateTransaction: (transactionId, payload) =>
    apiRequest(`/transactions/${transactionId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteTransaction: (transactionId) =>
    apiRequest(`/transactions/${transactionId}`, { method: "DELETE" }),

  getBudgets: (params = {}) => apiRequest(`/budgets${buildQuery(params)}`),
  createBudget: (payload) =>
    apiRequest("/budgets", { method: "POST", body: JSON.stringify(payload) }),
  updateBudget: (budgetId, payload) =>
    apiRequest(`/budgets/${budgetId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteBudget: (budgetId) =>
    apiRequest(`/budgets/${budgetId}`, { method: "DELETE" }),

  getNotifications: (params = {}) =>
    apiRequest(`/notifications${buildQuery(params)}`),
  markNotificationRead: (notificationId) =>
    apiRequest(`/notifications/${notificationId}/read`, { method: "PATCH" }),
};
