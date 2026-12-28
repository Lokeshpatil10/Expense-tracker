function showAvailableFundsMessage(text, type = "info") {
  const el = document.getElementById("available-funds-message");
  if (!el) return;
  el.textContent = text;
  el.className = `message ${type}`;
}

function renderAvailableFundsSummary(summary) {
  const balance = document.getElementById("available-funds-balance");
  const income = document.getElementById("available-funds-income");
  const expenses = document.getElementById("available-funds-expenses");
  const note = document.getElementById("available-funds-note");
  if (!balance || !income || !expenses || !note) return;

  const currency = summary.currency;
  if (summary.has_opening_funds) {
    balance.textContent = `${summary.tracked_available_funds} ${currency}`;
    note.textContent = `Estimate based on recorded ${currency} transactions and your opening funds, not a verified bank balance.`;
  } else {
    balance.textContent = "Not available — set opening funds";
    note.textContent = `Add optional opening funds to calculate a tracked balance. Income and expenses shown are recorded ${currency} transactions.`;
  }

  if (Number(summary.recorded_income) === 0) {
    income.textContent = "No income recorded";
  } else {
    income.textContent = `${summary.recorded_income} ${currency}`;
  }
  expenses.textContent = `${summary.recorded_expenses} ${currency}`;
}

function populateOpeningFundsForm(summary) {
  const amountInput = document.getElementById("opening-amount");
  const currencyInput = document.getElementById("opening-currency");
  if (amountInput) {
    amountInput.value =
      summary.opening_available_funds !== null
        ? summary.opening_available_funds
        : "";
  }
  if (currencyInput) {
    currencyInput.value = summary.opening_funds_currency || summary.currency || "";
  }
}

async function loadAvailableFunds(syncForm = false) {
  try {
    const summary = await api.getAvailableFunds();
    renderAvailableFundsSummary(summary);
    if (syncForm) populateOpeningFundsForm(summary);
    if (currentUser) {
      currentUser.opening_available_funds = summary.opening_available_funds;
      currentUser.opening_funds_currency = summary.opening_funds_currency;
    }
    return true;
  } catch (err) {
    showAvailableFundsMessage(err.message, "error");
    return false;
  }
}

async function initializeAvailableFunds() {
  showAvailableFundsMessage("", "info");
  await loadAvailableFunds(true);
}

async function saveOpeningFunds(payload, successMessage) {
  const form = document.getElementById("opening-funds-form");
  const submitButton = form ? form.querySelector('button[type="submit"]') : null;
  if (submitButton) submitButton.disabled = true;
  try {
    const updated = await api.updateProfile(payload);
    currentUser = updated;
    const loaded = await loadAvailableFunds(true);
    if (loaded) showAvailableFundsMessage(successMessage, "success");
  } catch (err) {
    showAvailableFundsMessage(err.message, "error");
  } finally {
    if (submitButton) submitButton.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("opening-funds-form");
  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const amountInput = document.getElementById("opening-amount");
      const currencyInput = document.getElementById("opening-currency");
      const amount = amountInput.value.trim();
      const currency = currencyInput.value.trim().toUpperCase();

      if (!amount) {
        await saveOpeningFunds(
          { opening_available_funds: null, opening_funds_currency: null },
          "Opening funds cleared."
        );
        return;
      }
      if (!currency) {
        showAvailableFundsMessage(
          "Currency is required when setting opening funds.",
          "error"
        );
        return;
      }
      await saveOpeningFunds(
        {
          opening_available_funds: amount,
          opening_funds_currency: currency,
        },
        "Opening funds saved."
      );
    });
  }

  const clearButton = document.getElementById("opening-clear-btn");
  if (clearButton) {
    clearButton.addEventListener("click", async () => {
      if (!window.confirm("Clear opening funds?")) return;
      await saveOpeningFunds(
        { opening_available_funds: null, opening_funds_currency: null },
        "Opening funds cleared."
      );
    });
  }
});
