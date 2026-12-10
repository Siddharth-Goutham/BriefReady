(() => {
  const STORAGE_KEY = "briefready.client_scope.v4";

  const SAMPLE_CLIENT_MESSAGE = [
    "Hey! Quick brain dump before our kickoff tomorrow:",
    "We need to refresh our boutique accounting firm's website before tax season (target: 4 weeks).",
    "Right now visitors don't understand our monthly bookkeeping packages vs. one-off tax prep.",
    "Must-haves: clean homepage, 3 service pages, a simple consultation request form, and mobile readability.",
    "Nice-to-have later: client portal login and resource blog (skip for Phase 1 if budget gets tight).",
    "You can reach me at sarah@northstarbooks.example or (415) 555-0148.",
    "Keep the tone calm, trustworthy, and non-salesy.",
  ].join("\n");

  const els = {
    clientMessage: document.getElementById("client-message"),
    charCounter: document.getElementById("char-counter"),
    briefTitle: document.getElementById("brief-title"),
    briefContent: document.getElementById("brief-content"),
    refineInstruction: document.getElementById("refine-instruction"),
    extractionResults: document.getElementById("extraction-results"),
    gateSummary: document.getElementById("gate-summary"),
    extractionGroups: document.getElementById("extraction-groups"),
    generateBtn: document.getElementById("generate-btn"),
    refineBtn: document.getElementById("refine-btn"),
    clearBtn: document.getElementById("clear-btn"),
    loadSampleBtn: document.getElementById("load-sample-btn"),
    copyBriefBtn: document.getElementById("copy-brief-btn"),
    healthBtn: document.getElementById("health-btn"),
    statusBanner: document.getElementById("status-banner"),
  };

  const maxChars = Number(els.clientMessage.dataset.maxChars) || 8000;
  let lastExtraction = null;
  let copyResetTimer = null;

  function updateCharCounter() {
    const length = els.clientMessage.value.length;
    els.charCounter.textContent = `${length} / ${maxChars}`;
    els.charCounter.classList.toggle("is-over", length > maxChars);
  }

  function loadDraft() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) {
        els.briefTitle.value = "";
        return;
      }
      const saved = JSON.parse(raw);
      if (saved.clientMessage) els.clientMessage.value = saved.clientMessage;
      if (saved.briefContent) els.briefContent.value = saved.briefContent;
      if (saved.briefTitle && (saved.briefContent || saved.extractionPayload)) {
        els.briefTitle.value = saved.briefTitle;
      } else {
        els.briefTitle.value = "";
      }
      if (saved.extractionPayload) {
        renderExtraction(saved.extractionPayload);
      }
    } catch {
      els.briefTitle.value = "";
    }
  }

  function saveDraft() {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        clientMessage: els.clientMessage.value,
        briefTitle: els.briefTitle.value,
        briefContent: els.briefContent.value,
        extractionPayload: lastExtraction,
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

  function appendPill(container, text, modifier = "") {
    const pill = document.createElement("span");
    pill.className = "summary-pill" + (modifier ? ` ${modifier}` : "");
    pill.textContent = text;
    container.appendChild(pill);
  }

  function buildItemCard(item, variant) {
    const card = document.createElement("div");
    card.className = `extraction-item is-${variant}`;

    const head = document.createElement("div");
    head.className = "extraction-item-head";

    const topic = document.createElement("span");
    topic.textContent = item.topic;
    head.appendChild(topic);

    if (item.downgraded_from) {
      appendPill(head, `Downgraded from ${item.downgraded_from}`, "is-coral");
    } else if (item.quote_verified) {
      appendPill(head, "Quote verified");
    }

    card.appendChild(head);

    const summary = document.createElement("p");
    summary.className = "extraction-item-summary";
    summary.textContent = item.summary;
    card.appendChild(summary);

    if (item.question) {
      const question = document.createElement("p");
      question.className = "extraction-item-question";
      question.textContent = `Ask: ${item.question}`;
      card.appendChild(question);
    }

    if (item.quote) {
      const quote = document.createElement("blockquote");
      quote.className = "extraction-quote";
      quote.textContent = `"${item.quote}"`;
      card.appendChild(quote);
    }

    return card;
  }

  function toPlainBriefText(text) {
    if (!text) return "";
    return text
      .replace(/^#{1,6}\s+(.+)$/gm, (_, heading) => heading.trim().toUpperCase())
      .replace(/^\s*[-*]\s+/gm, "• ")
      .replace(/^\s*>\s+/gm, "  Quote: ")
      .replace(/\*\*(.+?)\*\*/g, "$1")
      .replace(/\*([^*\n]+)\*/g, "$1")
      .trim();
  }

  function renderSection(title, items, variant) {
    const validItems = Array.isArray(items)
      ? items.filter((item) => item && typeof item === "object" && (item.topic || item.summary))
      : [];
    if (validItems.length === 0) return 0;

    const section = document.createElement("div");
    const heading = document.createElement("h3");
    heading.className = "extraction-group-title";
    heading.textContent = title;
    section.appendChild(heading);

    const list = document.createElement("div");
    list.className = "extraction-list";
    validItems.forEach((item) => list.appendChild(buildItemCard(item, variant)));
    section.appendChild(list);

    els.extractionGroups.appendChild(section);
    return validItems.length;
  }

  function renderExtraction(payload) {
    if (!payload || !payload.extraction) {
      els.extractionResults.hidden = true;
      lastExtraction = null;
      return;
    }

    lastExtraction = payload;
    const { confirmed = [], unclear = [], missing = [] } = payload.extraction;
    const gate = payload.quote_gate || {};
    const guard = payload.guard || {};

    els.extractionGroups.innerHTML = "";
    renderSection("Confirmed", confirmed, "confirmed");
    renderSection("Unclear", unclear, "unclear");
    renderSection("Missing", missing, "missing");

    const renderedConfirmed = els.extractionGroups.querySelectorAll(".extraction-item.is-confirmed").length;
    const renderedUnclear = els.extractionGroups.querySelectorAll(".extraction-item.is-unclear").length;
    const renderedMissing = els.extractionGroups.querySelectorAll(".extraction-item.is-missing").length;

    els.gateSummary.innerHTML = "";
    appendPill(els.gateSummary, `${renderedConfirmed} Confirmed`);
    appendPill(els.gateSummary, `${renderedUnclear} Unclear`, "is-peach");
    appendPill(els.gateSummary, `${renderedMissing} Missing`, "is-coral");

    if (guard.emails_masked || guard.phones_masked) {
      appendPill(
        els.gateSummary,
        `Masked ${guard.emails_masked || 0} email, ${guard.phones_masked || 0} phone`,
        "is-peach"
      );
    }
    if (gate.downgraded_count || gate.rejected_count) {
      appendPill(
        els.gateSummary,
        `Quote Gate: ${gate.downgraded_count || 0} downgraded, ${gate.rejected_count || 0} rejected`,
        "is-coral"
      );
    }

    els.extractionResults.hidden =
      renderedConfirmed === 0 && renderedUnclear === 0 && renderedMissing === 0;
  }

  async function handleGenerate() {
    const message = els.clientMessage.value.trim();
    if (!message) {
      setStatus("Paste a client project message first.", "alert");
      els.clientMessage.focus();
      return;
    }
    if (message.length > maxChars) {
      setStatus(
        `Message exceeds ${maxChars} characters (${message.length} entered). Please shorten it.`,
        "alert"
      );
      return;
    }

    setBusy(true);
    setStatus("Preparing your brief...", "accent");

    try {
      const response = await fetch("/api/extract", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }

      els.briefTitle.value = data.project_title || "Client Project Brief";
      els.briefContent.value = toPlainBriefText(data.brief_markdown || "");
      renderExtraction(data);
      saveDraft();

      const maskNote =
        data.guard && (data.guard.emails_masked || data.guard.phones_masked)
          ? ` Masked ${data.guard.emails_masked} email(s) & ${data.guard.phones_masked} phone(s).`
          : "";
      setStatus(`Brief ready.${maskNote}`);
    } catch (err) {
      setStatus(`Unable to extract brief: ${err.message}`, "alert");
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
      const response = await fetch("/api/brief", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: instruction,
          parent_content: currentBrief,
          branch_label: "Client Scope Refinement",
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }

      els.briefContent.value = toPlainBriefText(data.content);
      els.refineInstruction.value = "";
      saveDraft();
      setStatus("Brief updated.");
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
    const fullText = title ? `${title}\n\n${content}` : content;
    try {
      await navigator.clipboard.writeText(fullText);
      if (copyResetTimer) {
        clearTimeout(copyResetTimer);
      }
      els.copyBriefBtn.textContent = "Copied!";
      els.copyBriefBtn.classList.add("is-copied");
      copyResetTimer = setTimeout(() => {
        els.copyBriefBtn.textContent = "Copy Brief";
        els.copyBriefBtn.classList.remove("is-copied");
        copyResetTimer = null;
      }, 1800);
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
    updateCharCounter();
    saveDraft();
    setStatus("Sample client message loaded. Click Generate Brief to scope it.", "accent");
  });

  els.clearBtn.addEventListener("click", () => {
    els.clientMessage.value = "";
    els.briefTitle.value = "";
    els.briefContent.value = "";
    els.refineInstruction.value = "";
    renderExtraction(null);
    updateCharCounter();
    localStorage.removeItem(STORAGE_KEY);
    setStatus("Cleared workspace.");
  });

  els.generateBtn.addEventListener("click", handleGenerate);
  els.refineBtn.addEventListener("click", handleRefine);
  els.copyBriefBtn.addEventListener("click", handleCopy);
  els.healthBtn.addEventListener("click", checkHealth);

  els.clientMessage.addEventListener("input", () => {
    updateCharCounter();
    saveDraft();
  });
  [els.briefTitle, els.briefContent].forEach((el) => {
    el.addEventListener("input", saveDraft);
  });

  loadDraft();
  updateCharCounter();
  checkHealth();
})();
