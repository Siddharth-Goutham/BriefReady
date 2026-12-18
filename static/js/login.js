(() => {
  const DEMO_EMAIL = "demo@briefready.in";
  const DEMO_PASSWORD = "DemoUser123";
  const EMAIL_REGEX = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
  const MIN_WAIT_MS = 950;

  const form = document.getElementById("login-form");
  const emailInput = document.getElementById("login-email");
  const passwordInput = document.getElementById("login-password");
  const confirmGroup = document.getElementById("confirm-password-group");
  const confirmInput = document.getElementById("login-confirm-password");
  const submitBtn = document.getElementById("login-submit-btn");
  const btnLabel = document.getElementById("login-btn-label");
  const cardTitle = document.getElementById("login-card-title");
  const cardSubtitle = document.getElementById("login-card-subtitle");
  const errorBox = document.getElementById("login-error");
  const autofillBtn = document.getElementById("autofill-demo-btn");
  const loginShell = document.getElementById("login-shell");
  const modeTabs = Array.from(document.querySelectorAll(".auth-mode-tab"));

  let authMode = "signin";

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

  function setAuthMode(nextMode) {
    authMode = nextMode === "register" ? "register" : "signin";
    const isRegister = authMode === "register";
    clearError();

    modeTabs.forEach((tab) => {
      const active = tab.dataset.authMode === authMode;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });

    if (cardTitle) {
      cardTitle.textContent = isRegister ? "Create Account" : "Sign In";
    }
    if (cardSubtitle) {
      cardSubtitle.textContent = isRegister
        ? "Create an isolated Starter workspace (0/3 briefs) with your own email."
        : "Enter your workspace credentials to access client briefs and scope forks.";
    }
    if (confirmGroup) {
      confirmGroup.hidden = !isRegister;
    }
    if (confirmInput) {
      confirmInput.required = isRegister;
      if (!isRegister) confirmInput.value = "";
    }
    if (passwordInput) {
      passwordInput.autocomplete = isRegister ? "new-password" : "current-password";
      passwordInput.placeholder = isRegister
        ? "Create a password (min 6 characters)"
        : "Enter your password";
    }
    if (emailInput) {
      emailInput.placeholder = isRegister ? "you@studio.in" : DEMO_EMAIL;
    }
    if (btnLabel) {
      btnLabel.textContent = isRegister ? "Create Account" : "Sign In";
    }
  }

  function setLoading(loading) {
    const isRegister = authMode === "register";
    if (submitBtn) {
      submitBtn.disabled = loading;
      submitBtn.classList.toggle("is-loading", loading);
    }
    if (autofillBtn) {
      autofillBtn.disabled = loading;
    }
    modeTabs.forEach((tab) => {
      tab.disabled = loading;
    });
    if (btnLabel) {
      if (loading) {
        btnLabel.textContent = isRegister
          ? "Creating your workspace..."
          : "Signing in to your workspace...";
      } else {
        btnLabel.textContent = isRegister ? "Create Account" : "Sign In";
      }
    }
  }

  modeTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      setAuthMode(tab.dataset.authMode);
      if (emailInput) emailInput.focus();
    });
  });

  if (autofillBtn) {
    autofillBtn.addEventListener("click", () => {
      if (authMode !== "signin") {
        setAuthMode("signin");
      }
      clearError();
      if (emailInput) emailInput.value = DEMO_EMAIL;
      if (passwordInput) passwordInput.value = DEMO_PASSWORD;
      if (submitBtn) submitBtn.focus();
    });
  }

  if (emailInput) emailInput.addEventListener("input", clearError);
  if (passwordInput) passwordInput.addEventListener("input", clearError);
  if (confirmInput) confirmInput.addEventListener("input", clearError);

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearError();

      const email = (emailInput ? emailInput.value : "").trim().toLowerCase();
      const password = passwordInput ? passwordInput.value : "";
      const confirmPassword = confirmInput ? confirmInput.value : "";

      if (authMode === "register") {
        if (!email || !EMAIL_REGEX.test(email)) {
          showError("Please enter a valid email address.");
          if (emailInput) emailInput.focus();
          return;
        }
        if (password.length < 6) {
          showError("Password must be at least 6 characters.");
          if (passwordInput) passwordInput.focus();
          return;
        }
        if (password !== confirmPassword) {
          showError("Passwords do not match.");
          if (confirmInput) confirmInput.focus();
          return;
        }
      } else if (!email || !password) {
        showError("Please enter both email and password.");
        if (!email && emailInput) emailInput.focus();
        else if (passwordInput) passwordInput.focus();
        return;
      }

      setLoading(true);
      const startedAt = Date.now();
      const endpoint = authMode === "register" ? "/api/auth/register" : "/api/auth/login";
      const payload =
        authMode === "register"
          ? { email, password, confirm_password: confirmPassword }
          : { email, password };

      try {
        const response = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await response.json();

        if (!response.ok) {
          throw new Error(
            data.error ||
              (authMode === "register"
                ? "Unable to create account."
                : "Invalid email or password.")
          );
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
        showError(
          err.message ||
            (authMode === "register"
              ? "Unable to create account right now."
              : "Unable to sign in right now.")
        );
      }
    });
  }
})();
