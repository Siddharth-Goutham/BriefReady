(() => {
  const STORAGE_KEY = "briefready.client_scope.v2";

  const SAMPLE_CLIENT_MESSAGE = [
    "Hey! Quick brain dump before our kickoff tomorrow:",
    "We need to refresh our boutique accounting firm's website before tax season (target: 4 weeks).",
    "Right now visitors don't understand our monthly bookkeeping packages vs. one-off tax prep.",
    "Must-haves: clean homepage, 3 service pages, a simple consultation request form, and mobile readability.",
    "Nice-to-have later: client portal login and resource blog (skip for Phase 1 if budget gets tight).",
    "Keep the tone calm, trustworthy, and non-salesy.",
  ].join("\n");

  const els = {
    clientMessage: document.getElementById("client-message"),
    briefTitle: document.getElementById("brief-title"),
    briefContent: document.getElementById("brief-content"),
    refineInstruction: document.getElementById("refine-instruction"),
    generateBtn: document.getElementById("generate-btn"),
    refineBtn: document.getElementById("refine-btn"),
    clearBtn: document.getElementById("clear-btn"),
    loadSampleBtn: document.getElementById("load-sample-btn"),
    copyBriefBtn: document.getElementById("copy-brief-btn"),
    healthBtn: document.getElementById("health-btn"),
    providerTag: document.getElementById("provider-tag"),
    statusBanner: document.getElementById("status-banner"),
  };

  function loadDraft() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const saved = JSON.parse(raw);
      if (saved.clientMessage) els.clientMessage.value = saved.clientMessage;
      if (saved.briefTitle) els.briefTitle.value = saved.briefTitle;
      if (saved.briefContent) els.briefContent.value = saved.briefContent;
    } catch {
      // Ignore malformed local storage state.
    }
  }

  function saveDraft() {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        clientMessage: els.clientMessage.value,
        briefTitle: els.briefTitle.value,
        briefContent: els.briefContent.value,
      })
    );
  }

  function setStatus(message, tone = "default") {
    els.statusBanner.textContent = message;
    els.statusBanner.classList.remove("is-accent", "is-alert");
    if (tone === "accent") els.statusBanner.classList.add("is-accent");
    if (tone === "alert") els.statusBanner.classList.add("is-alert");
  }

  function setBusy(busy) {
    els.generateBtn.disabled = busy;
    els.refineBtn.disabled = busy;
  }

  function deriveTitle(sourceText) {
    const firstLine = sourceText
      .split("\n")
      .map((line) => line.replace(/^#+\s*/, "").trim())
      .find(Boolean);
    if (!firstLine) return "Client Project Brief";
    return firstLine.length > 60 ? `${firstLine.slice(0, 57)}...` : firstLine;
  }

  async function requestBrief({ prompt, parentContent = null, branchLabel = null }) {
    const response = await fetch("/api/brief", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        prompt,
        parent_content: parentContent,
        branch_label: branchLabel,
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || `Request failed (${response.status})`);
    }
    return data;
  }

  async function handleGenerate() {
    const message = els.clientMessage.value.trim();
    if (!message) {
      setStatus("Paste a client project message first.", "alert");
      els.clientMessage.focus();
      return;
    }

    setBusy(true);
    setStatus("Structuring client message into a clear brief...", "accent");

    try {
      const data = await requestBrief({
        prompt: `Turn this client project message into a clear, structured scoping brief:\n\n${message}`,
      });
      els.briefContent.value = data.content;
      if (!els.briefTitle.value.trim()) {
        els.briefTitle.value = deriveTitle(message);
      }
      els.providerTag.hidden = false;
      els.providerTag.textContent = data.fallback_used
        ? `Fallback · ${data.model}`
        : data.model;
      saveDraft();
      setStatus(
        data.fallback_used
          ? `Brief ready via fallback model (${data.model}).`
          : `Brief ready (${data.model}).`
      );
    } catch (err) {
      setStatus(`Unable to generate brief: ${err.message}`, "alert");
    } finally {
      setBusy(false);
    }
  }

  async function handleRefine() {
    const instruction = els.refineInstruction.value.trim();
    const currentBrief = els.briefContent.value.trim();
    if (!currentBrief) {
      setStatus("Generate or paste a brief draft before refining.", "alert");
      return;
    }
    if (!instruction) {
      setStatus("Enter a refinement note (e.g., 'Shorten timeline to 2 weeks').", "alert");
      els.refineInstruction.focus();
      return;
    }

    setBusy(true);
    setStatus("Refining scope brief...", "accent");

    try {
      const data = await requestBrief({
        prompt: instruction,
        parentContent: currentBrief,
        branchLabel: "Client Scope Refinement",
      });
      els.briefContent.value = data.content;
      els.refineInstruction.value = "";
      els.providerTag.hidden = false;
      els.providerTag.textContent = data.fallback_used
        ? `Fallback · ${data.model}`
        : data.model;
      saveDraft();
      setStatus(
        data.fallback_used
          ? `Brief refined via fallback model (${data.model}).`
          : `Brief refined (${data.model}).`
      );
    } catch (err) {
      setStatus(`Unable to refine brief: ${err.message}`, "alert");
    } finally {
      setBusy(false);
    }
  }

  async function handleCopy() {
    const title = els.briefTitle.value.trim();
    const content = els.briefContent.value.trim();
    if (!content) {
      setStatus("Nothing to copy yet.", "alert");
      return;
    }
    const fullText = title ? `# ${title}\n\n${content}` : content;
    try {
      await navigator.clipboard.writeText(fullText);
      setStatus("Copied brief to clipboard.", "accent");
    } catch {
      setStatus("Clipboard copy blocked by browser; select text manually.", "alert");
    }
  }

  async function checkHealth() {
    try {
      const response = await fetch("/health");
      const data = await response.json();
      if (response.ok && data.status === "ok") {
        const primary = data.providers?.primary?.configured;
        const fallback = data.providers?.fallback?.configured;
        const summary = primary || fallback ? "Ready" : "Unconfigured";
        els.healthBtn.textContent = `API: ${summary}`;
      } else {
        els.healthBtn.textContent = "API: Error";
      }
    } catch {
      els.healthBtn.textContent = "API: Offline";
    }
  }

  els.loadSampleBtn.addEventListener("click", () => {
    els.clientMessage.value = SAMPLE_CLIENT_MESSAGE;
    if (!els.briefTitle.value.trim()) {
      els.briefTitle.value = "Accounting Firm Website Refresh";
    }
    saveDraft();
    setStatus("Sample client message loaded. Click Generate Brief to scope it.", "accent");
  });

  els.clearBtn.addEventListener("click", () => {
    els.clientMessage.value = "";
    els.briefTitle.value = "";
    els.briefContent.value = "";
    els.refineInstruction.value = "";
    els.providerTag.hidden = true;
    saveDraft();
    setStatus("Cleared workspace.");
  });

  els.generateBtn.addEventListener("click", handleGenerate);
  els.refineBtn.addEventListener("click", handleRefine);
  els.copyBriefBtn.addEventListener("click", handleCopy);
  els.healthBtn.addEventListener("click", checkHealth);

  [els.clientMessage, els.briefTitle, els.briefContent].forEach((el) => {
    el.addEventListener("input", saveDraft);
  });

  loadDraft();
  checkHealth();
})();
