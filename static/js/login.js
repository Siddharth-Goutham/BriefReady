(() => {
  const DEMO_EMAIL = "demo@briefready.in";
  const DEMO_PASSWORD = "DemoUser123";
  const EMAIL_REGEX = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
  const MIN_WAIT_MS = 950;

  const form = document.getElementById("login-form");
  const fullNameGroup = document.getElementById("full-name-group");
  const fullNameInput = document.getElementById("login-full-name");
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
  const instantDemoBtn = document.getElementById("instant-demo-btn");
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
        ? "Create an isolated Starter workspace."
        : "Enter your workspace credentials to access client briefs and scope forks.";
    }
    if (fullNameGroup) {
      fullNameGroup.hidden = !isRegister;
    }
    if (fullNameInput) {
      fullNameInput.required = isRegister;
      if (!isRegister) fullNameInput.value = "";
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
    if (instantDemoBtn) {
      instantDemoBtn.disabled = loading;
      instantDemoBtn.textContent = loading
        ? "Opening Demo Workspace..."
        : "Open Demo Workspace";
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
      if (authMode === "register" && fullNameInput) fullNameInput.focus();
      else if (emailInput) emailInput.focus();
    });
  });

  async function performLogin(email, password) {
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
  }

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

  if (instantDemoBtn) {
    instantDemoBtn.addEventListener("click", () => {
      if (authMode !== "signin") {
        setAuthMode("signin");
      }
      clearError();
      if (emailInput) emailInput.value = DEMO_EMAIL;
      if (passwordInput) passwordInput.value = DEMO_PASSWORD;
      performLogin(DEMO_EMAIL, DEMO_PASSWORD);
    });
  }

  if (fullNameInput) fullNameInput.addEventListener("input", clearError);
  if (emailInput) emailInput.addEventListener("input", clearError);
  if (passwordInput) passwordInput.addEventListener("input", clearError);
  if (confirmInput) confirmInput.addEventListener("input", clearError);

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearError();

      const fullName = (fullNameInput ? fullNameInput.value : "")
        .trim()
        .replace(/\s+/g, " ");
      const email = (emailInput ? emailInput.value : "").trim().toLowerCase();
      const password = passwordInput ? passwordInput.value : "";
      const confirmPassword = confirmInput ? confirmInput.value : "";

      if (authMode === "register") {
        if (!fullName || fullName.length < 2) {
          showError("Please enter your full name (at least 2 characters).");
          if (fullNameInput) fullNameInput.focus();
          return;
        }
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

      if (authMode === "signin") {
        await performLogin(email, password);
        return;
      }

      setLoading(true);
      const startedAt = Date.now();
      const endpoint = "/api/auth/register";
      const payload = {
        display_name: fullName,
        email,
        password,
        confirm_password: confirmPassword,
      };

      try {
        const response = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Unable to create account.");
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
        showError(err.message || "Unable to create account right now.");
      }
    });
  }
})();
