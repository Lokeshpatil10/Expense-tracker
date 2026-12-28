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

async function apiRequest(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data.detail || data.message || `Request failed (${res.status})`;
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
};