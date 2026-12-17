(() => {
  const DEMO_EMAIL = "demo@briefready.in";
  const DEMO_PASSWORD = "DemoUser123";
  const MIN_WAIT_MS = 950;

  const form = document.getElementById("login-form");
  const emailInput = document.getElementById("login-email");
  const passwordInput = document.getElementById("login-password");
  const submitBtn = document.getElementById("login-submit-btn");
  const btnLabel = document.getElementById("login-btn-label");
  const errorBox = document.getElementById("login-error");
  const autofillBtn = document.getElementById("autofill-demo-btn");
  const loginShell = document.getElementById("login-shell");

  function showError(message) {
    if (!errorBox) return;
    errorBox.textContent = message;
    errorBox.hidden = false;
  }

  function clearError() {
    if (!errorBox) return;
    errorBox.textContent = "";
    errorBox.hidden = true;
  }

  function setLoading(loading) {
    if (submitBtn) {
      submitBtn.disabled = loading;
      submitBtn.classList.toggle("is-loading", loading);
    }
    if (autofillBtn) {
      autofillBtn.disabled = loading;
    }
    if (btnLabel) {
      btnLabel.textContent = loading ? "Signing in to your workspace..." : "Sign In";
    }
  }

  if (autofillBtn) {
    autofillBtn.addEventListener("click", () => {
      clearError();
      if (emailInput) emailInput.value = DEMO_EMAIL;
      if (passwordInput) passwordInput.value = DEMO_PASSWORD;
      if (submitBtn) submitBtn.focus();
    });
  }

  if (emailInput) emailInput.addEventListener("input", clearError);
  if (passwordInput) passwordInput.addEventListener("input", clearError);

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearError();

      const email = (emailInput ? emailInput.value : "").trim();
      const password = passwordInput ? passwordInput.value : "";

      if (!email || !password) {
        showError("Please enter both email and password.");
        if (!email && emailInput) emailInput.focus();
        else if (passwordInput) passwordInput.focus();
        return;
      }

      setLoading(true);
      const startedAt = Date.now();

      try {
        const response = await fetch("/api/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password }),
        });
        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Invalid email or password.");
        }

        const elapsed = Date.now() - startedAt;
        const remaining = Math.max(0, MIN_WAIT_MS - elapsed);
        if (remaining > 0) {
          await new Promise((resolve) => setTimeout(resolve, remaining));
        }

        if (loginShell) {
          loginShell.classList.add("is-redirecting");
        }
        window.location.assign(data.redirect_url || "/");
      } catch (err) {
        setLoading(false);
        showError(err.message || "Unable to sign in right now.");
      }
    });
  }
})();
