document.addEventListener("DOMContentLoaded", () => {
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");
  const forgotPasswordBtn = document.getElementById("forgot-password-btn");

  if (forgotPasswordBtn) {
    forgotPasswordBtn.addEventListener("click", () => {
      showMessage("Password reset is a future feature.", "info");
    });
  }

  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      clearMessage();
      const email = document.getElementById("login-email").value.trim();
      const password = document.getElementById("login-password").value;
      try {
        const res = await api.login({ email, password });
        setToken(res.access_token);
        await loadDashboard();
      } catch (err) {
        showMessage(err.message);
      }
    });
  }

  if (registerForm) {
    registerForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      clearMessage();
      const payload = {
        display_name: document.getElementById("register-name").value.trim(),
        email: document.getElementById("register-email").value.trim(),
        password: document.getElementById("register-password").value,
        phone_number: document.getElementById("register-phone").value.trim() || null,
        preferred_currency: document.getElementById("register-currency").value.trim() || "INR",
      };
      try {
        const res = await api.register(payload);
        setToken(res.access_token);
        await loadDashboard();
      } catch (err) {
        showMessage(err.message);
      }
    });
  }
});