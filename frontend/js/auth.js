function showView(id) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  document.getElementById(id).classList.add("active");
}

function showMessage(text, type = "error") {
  const el = document.getElementById("auth-message");
  if (!el) return;
  el.textContent = text;
  el.className = `message ${type}`;
}

function clearMessage() {
  const el = document.getElementById("auth-message");
  if (el) { el.textContent = ""; el.className = "message"; }
}

function isLoggedIn() {
  return !!getToken();
}

let currentUser = null;

async function loadDashboard() {
  try {
    const user = await api.getProfile();
    currentUser = user;
    document.getElementById("user-name").textContent = user.display_name || user.email;
    const info = document.getElementById("profile-info");
    info.innerHTML = `
      <p><strong>Name:</strong> ${user.display_name}</p>
      <p><strong>Email:</strong> ${user.email || "—"}</p>
      <p><strong>Phone:</strong> ${user.phone_number || "—"}</p>
      <p><strong>Currency:</strong> ${user.preferred_currency}</p>
      <p><strong>Theme:</strong> ${user.theme}</p>
    `;
    showView("dashboard-view");
  } catch (e) {
    clearToken();
    showView("auth-view");
    return;
  }

  if (typeof initializeCategories === "function") {
    await initializeCategories();
  }
  if (typeof initializeTransactions === "function") {
    await initializeTransactions();
  }
  if (typeof initializeBudgets === "function") {
    await initializeBudgets();
  }
  if (typeof initializeNotifications === "function") {
    await initializeNotifications();
  }
  if (typeof initializeAvailableFunds === "function") {
    await initializeAvailableFunds();
  }
}

async function logout() {
  try {
    await api.logout();
  } catch (e) {
    // Local logout still succeeds if the server request fails.
  } finally {
    clearToken();
    currentUser = null;
    showView("auth-view");
  }
}

function handleGoogleCredential(response) {
  const idToken = response.credential;
  api.googleAuth(idToken)
    .then((res) => {
      setToken(res.access_token);
      loadDashboard();
    })
    .catch((err) => showMessage(err.message));
}

// Initialize Google Sign-In button
function initGoogleSignIn() {
  const clientId = "108726697711-dj9uvoqide37kgrhvatp1v4o4rpu33f4.apps.googleusercontent.com";
  if (typeof google === "undefined") {
    setTimeout(initGoogleSignIn, 300);
    return;
  }
  google.accounts.id.initialize({
    client_id: clientId,
    callback: handleGoogleCredential,
  });
  const loginContainer = document.getElementById("google-login-btn");
  const registerContainer = document.getElementById("google-register-btn");
  if (loginContainer) {
    google.accounts.id.renderButton(loginContainer, { theme: "outline", size: "large", width: 320 });
  }
  if (registerContainer) {
    google.accounts.id.renderButton(registerContainer, { theme: "outline", size: "large", width: 320 });
  }
}

// On page load
document.addEventListener("DOMContentLoaded", () => {
  initGoogleSignIn();

  if (isLoggedIn()) {
    loadDashboard();
  } else {
    showView("auth-view");
  }

  // Tab switching
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const target = tab.dataset.tab;
      document.querySelectorAll(".form").forEach((f) => f.classList.remove("active"));
      document.getElementById(`${target}-form`).classList.add("active");
      clearMessage();
    });
  });

  // Logout
  const logoutBtn = document.getElementById("logout-btn");
  if (logoutBtn) logoutBtn.addEventListener("click", logout);
});