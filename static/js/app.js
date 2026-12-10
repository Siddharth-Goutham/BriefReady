(() => {
  const STORAGE_KEY = "briefready.client_scope.v4";

  const SAMPLE_WEBSITE_MESSAGE = [
    "Hey! Quick brain dump before our kickoff tomorrow:",
    "We need to refresh our boutique accounting firm's website before tax season (target: 4 weeks).",
    "Right now visitors don't understand our monthly bookkeeping packages vs. one-off tax prep.",
    "Must-haves: clean homepage, 3 service pages, a simple consultation request form, and mobile readability.",
    "Nice-to-have later: client portal login and resource blog (skip for Phase 1 if budget gets tight).",
    "You can reach me at sarah@northstarbooks.example or (415) 555-0148.",
    "Keep the tone calm, trustworthy, and non-salesy.",
  ].join("\n");

  const SAMPLE_BAKERY_MESSAGE = [
    "Hi! Need a custom two-tier birthday cake for next Saturday—vanilla sponge with raspberry filling and buttercream.",
    "Feeds around 30 guests, maybe 35 if my cousins come. Can you write 'Happy 30th Maya' on top in dark teal?",
    "Not sure yet about matching cupcakes or a gluten-free option for two guests, still checking with family.",
    "Text me at (503) 555-0174 or email orders@sweetcrumb.example to confirm!",
  ].join("\n");

  const els = {
    clientMessage: document.getElementById("client-message"),
    charCounter: document.getElementById("char-counter"),
    briefTitle: document.getElementById("brief-title"),
    briefContent: document.getElementById("brief-content"),
    refineInstruction: document.getElementById("refine-instruction"),
    extractionResults: document.getElementById("extraction-results"),
    gateSummary: document.getElementById("gate-summary"),
    toggleSourceBtn: document.getElementById("toggle-source-btn"),
    sourceHighlightBox: document.getElementById("source-highlight-box"),
    sourceHighlightedText: document.getElementById("source-highlighted-text"),
    extractionGroups: document.getElementById("extraction-groups"),
    deliverablesBox: document.getElementById("deliverables-box"),
    deliverablesList: document.getElementById("deliverables-list"),
    questionsBox: document.getElementById("questions-box"),
    questionsList: document.getElementById("questions-list"),
    checklistEmpty: document.getElementById("checklist-empty"),
    copyQuestionsBtn: document.getElementById("copy-questions-btn"),
    tabs: Array.from(document.querySelectorAll(".scope-tab")),
    tabPanels: Array.from(document.querySelectorAll(".tab-panel")),
    generateBtn: document.getElementById("generate-btn"),
    refineBtn: document.getElementById("refine-btn"),
    clearBtn: document.getElementById("clear-btn"),
    loadSampleBtn: document.getElementById("load-sample-btn"),
    loadBakerySampleBtn: document.getElementById("load-bakery-sample-btn"),
    copyBriefBtn: document.getElementById("copy-brief-btn"),
    healthBtn: document.getElementById("health-btn"),
    statusBanner: document.getElementById("status-banner"),
  };

  const maxChars = Number(els.clientMessage.dataset.maxChars) || 8000;
  let lastExtraction = null;
  let checkedDeliverables = {};
  let sourceVisible = true;
  const copyTimers = new WeakMap();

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
      if (saved.checkedDeliverables && typeof saved.checkedDeliverables === "object") {
        checkedDeliverables = saved.checkedDeliverables;
      }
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
        checkedDeliverables,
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

  function activateTab(tabName) {
    els.tabs.forEach((tab) => {
      const active = tab.dataset.tab === tabName;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    els.tabPanels.forEach((panel) => {
      panel.hidden = panel.dataset.panel !== tabName;
    });
  }

  function setSourceVisible(visible) {
    sourceVisible = visible;
    els.sourceHighlightedText.hidden = !visible;
    els.toggleSourceBtn.textContent = visible ? "Hide Source Quotes" : "Show Source Quotes";
  }

  function focusMatchingSourceQuote(quoteText) {
    if (!quoteText) return;
    activateTab("overview");
    if (!sourceVisible) setSourceVisible(true);
    const marks = els.sourceHighlightedText.querySelectorAll(".source-mark");
    marks.forEach((mark) => {
      const match = mark.dataset.quote === quoteText;
      mark.classList.toggle("is-active", match);
      if (match) {
        mark.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });
  }

  function renderHighlightedSource(sourceText, confirmed, unclear) {
    els.sourceHighlightedText.innerHTML = "";
    if (!sourceText) {
      els.sourceHighlightedText.textContent =
        "Generate a brief to highlight verified Confirmed and Unclear quotes in the original message.";
      return;
    }

    const candidates = [];
    confirmed.forEach((item) => {
      if (item && item.quote) {
        const idx = sourceText.indexOf(item.quote);
        if (idx !== -1) {
          candidates.push({
            start: idx,
            end: idx + item.quote.length,
            variant: "confirmed",
            topic: item.topic,
            quote: item.quote,
          });
        }
      }
    });
    unclear.forEach((item) => {
      if (item && item.quote) {
        const idx = sourceText.indexOf(item.quote);
        if (idx !== -1) {
          candidates.push({
            start: idx,
            end: idx + item.quote.length,
            variant: "unclear",
            topic: item.topic,
            quote: item.quote,
          });
        }
      }
    });

    candidates.sort((a, b) => a.start - b.start || b.end - a.end);

    const nonOverlapping = [];
    let cursor = 0;
    candidates.forEach((span) => {
      if (span.start >= cursor) {
        nonOverlapping.push(span);
        cursor = span.end;
      }
    });

    let pos = 0;
    nonOverlapping.forEach((span) => {
      if (span.start > pos) {
        els.sourceHighlightedText.appendChild(
          document.createTextNode(sourceText.slice(pos, span.start))
        );
      }
      const mark = document.createElement("mark");
      mark.className = `source-mark is-${span.variant}`;
      mark.dataset.quote = span.quote;
      mark.title = `${span.variant === "confirmed" ? "Confirmed" : "Unclear"}: ${span.topic}`;
      mark.textContent = sourceText.slice(span.start, span.end);
      els.sourceHighlightedText.appendChild(mark);
      pos = span.end;
    });

    if (pos < sourceText.length) {
      els.sourceHighlightedText.appendChild(
        document.createTextNode(sourceText.slice(pos))
      );
    }

    setSourceVisible(sourceVisible);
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
      appendPill(head, `To be confirmed (was ${item.downgraded_from})`, "is-coral");
    } else if (variant === "confirmed" && item.quote_verified) {
      appendPill(head, "Quote verified", "is-confirmed");
    } else if (variant !== "confirmed") {
      appendPill(
        head,
        "To be confirmed",
        variant === "unclear" ? "is-amber" : "is-coral"
      );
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
      quote.title = "Click to highlight in original request";
      quote.style.cursor = "pointer";
      quote.addEventListener("click", () => focusMatchingSourceQuote(item.quote));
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

  function renderDeliverables(confirmed) {
    els.deliverablesList.innerHTML = "";
    const verifiedConfirmed = (confirmed || []).filter(
      (item) => item && item.quote_verified !== false
    );
    const flagged = verifiedConfirmed.filter((item) => item.is_deliverable);
    const deliverables = flagged.length > 0 ? flagged : verifiedConfirmed;

    if (deliverables.length === 0) {
      els.deliverablesBox.hidden = true;
      return;
    }

    deliverables.forEach((item, index) => {
      const key = `${item.topic}::${item.summary}`;
      const li = document.createElement("li");
      li.className = "checklist-item" + (checkedDeliverables[key] ? " is-checked" : "");

      const label = document.createElement("label");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.id = `deliverable-${index}`;
      checkbox.checked = Boolean(checkedDeliverables[key]);
      checkbox.addEventListener("change", () => {
        checkedDeliverables[key] = checkbox.checked;
        li.classList.toggle("is-checked", checkbox.checked);
        saveDraft();
      });

      const textSpan = document.createElement("span");
      textSpan.className = "checklist-text";
      textSpan.textContent = `${item.topic}: ${item.summary}`;

      label.append(checkbox, textSpan);
      li.appendChild(label);
      els.deliverablesList.appendChild(li);
    });

    els.deliverablesBox.hidden = false;
  }

  function buildQuestionsData(unclear, missing) {
    const combined = [];
    (unclear || []).forEach((item) => {
      if (item && item.question) {
        combined.push({
          source: "Unclear",
          topic: item.topic,
          question: item.question,
        });
      }
    });
    (missing || []).forEach((item) => {
      if (item && item.question) {
        combined.push({
          source: "Missing",
          topic: item.topic,
          question: item.question,
        });
      }
    });
    return combined;
  }

  function renderQuestions(unclear, missing) {
    els.questionsList.innerHTML = "";
    const questions = buildQuestionsData(unclear, missing);

    if (questions.length === 0) {
      els.questionsBox.hidden = true;
      return;
    }

    questions.forEach((entry) => {
      const li = document.createElement("li");
      const tag = document.createElement("span");
      tag.className =
        "question-row-tag" + (entry.source === "Missing" ? " is-missing" : "");
      tag.textContent = `${entry.source} · ${entry.topic}`;

      li.appendChild(tag);
      li.appendChild(document.createTextNode(entry.question));
      els.questionsList.appendChild(li);
    });

    els.questionsBox.hidden = false;
  }

  function renderExtraction(payload) {
    if (!payload || !payload.extraction) {
      els.extractionResults.hidden = true;
      els.deliverablesBox.hidden = true;
      els.questionsBox.hidden = true;
      els.checklistEmpty.hidden = false;
      els.extractionGroups.innerHTML =
        '<p class="empty-tab-note">Generate a brief to review quote-verified Confirmed, Unclear, and Missing items.</p>';
      renderHighlightedSource("", [], []);
      lastExtraction = null;
      return;
    }

    lastExtraction = payload;
    const { confirmed = [], unclear = [], missing = [] } = payload.extraction;
    const gate = payload.quote_gate || {};
    const guard = payload.guard || {};

    els.extractionGroups.innerHTML = "";
    renderSection("Confirmed", confirmed, "confirmed");
    renderSection("Unclear (To Be Confirmed)", unclear, "unclear");
    renderSection("Missing (To Be Confirmed)", missing, "missing");

    const renderedConfirmed = els.extractionGroups.querySelectorAll(".extraction-item.is-confirmed").length;
    const renderedUnclear = els.extractionGroups.querySelectorAll(".extraction-item.is-unclear").length;
    const renderedMissing = els.extractionGroups.querySelectorAll(".extraction-item.is-missing").length;

    els.gateSummary.innerHTML = "";
    appendPill(els.gateSummary, `${renderedConfirmed} Confirmed`, "is-confirmed");
    appendPill(els.gateSummary, `${renderedUnclear} Unclear`, "is-amber");
    appendPill(els.gateSummary, `${renderedMissing} Missing`, "is-coral");

    if (guard.emails_masked || guard.phones_masked) {
      appendPill(
        els.gateSummary,
        `Masked ${guard.emails_masked || 0} email, ${guard.phones_masked || 0} phone`,
        "is-blue"
      );
    }
    if (gate.downgraded_count || gate.rejected_count) {
      appendPill(
        els.gateSummary,
        `Quote Gate: ${gate.downgraded_count || 0} downgraded, ${gate.rejected_count || 0} rejected`,
        "is-coral"
      );
    }

    const sourceForHighlight = payload.sanitized_text || els.clientMessage.value.trim();
    renderHighlightedSource(sourceForHighlight, confirmed, unclear);
    renderDeliverables(confirmed);
    renderQuestions(unclear, missing);

    els.checklistEmpty.hidden = !(els.deliverablesBox.hidden && els.questionsBox.hidden);

    els.extractionResults.hidden =
      renderedConfirmed === 0 && renderedUnclear === 0 && renderedMissing === 0;
  }

  async function copyWithFeedback(buttonEl, defaultLabel, text) {
    try {
      await navigator.clipboard.writeText(text);
      const existingTimer = copyTimers.get(buttonEl);
      if (existingTimer) {
        clearTimeout(existingTimer);
      }
      buttonEl.textContent = "Copied!";
      buttonEl.classList.add("is-copied");
      const timer = setTimeout(() => {
        buttonEl.textContent = defaultLabel;
        buttonEl.classList.remove("is-copied");
        copyTimers.delete(buttonEl);
      }, 1800);
      copyTimers.set(buttonEl, timer);
    } catch {
      setStatus("Clipboard copy blocked by browser; select text manually.", "alert");
    }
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

      checkedDeliverables = {};
      els.briefTitle.value = data.project_title || "Client Project Brief";
      els.briefContent.value = toPlainBriefText(data.brief_markdown || "");
      renderExtraction(data);
      activateTab("breakdown");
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

  async function handleCopyBrief() {
    const title = els.briefTitle.value.trim();
    const content = els.briefContent.value.trim();
    if (!content) {
      setStatus("Nothing to copy yet.", "alert");
      return;
    }
    const fullText = title ? `${title}\n\n${content}` : content;
    await copyWithFeedback(els.copyBriefBtn, "Copy Brief", fullText);
  }

  async function handleCopyQuestions() {
    if (!lastExtraction || !lastExtraction.extraction) {
      setStatus("No client questions to copy yet.", "alert");
      return;
    }
    const { unclear = [], missing = [] } = lastExtraction.extraction;
    const questions = buildQuestionsData(unclear, missing);
    if (questions.length === 0) {
      setStatus("No client questions to copy yet.", "alert");
      return;
    }
    const formatted = questions
      .map((q, idx) => `${idx + 1}. [${q.topic}] ${q.question}`)
      .join("\n");
    await copyWithFeedback(els.copyQuestionsBtn, "Copy Questions", formatted);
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

  function applySample(sampleText, label) {
    els.clientMessage.value = sampleText;
    updateCharCounter();
    saveDraft();
    setStatus(`${label} sample loaded. Click Generate Brief to scope it.`, "accent");
  }

  els.loadSampleBtn.addEventListener("click", () =>
    applySample(SAMPLE_WEBSITE_MESSAGE, "Website")
  );
  els.loadBakerySampleBtn.addEventListener("click", () =>
    applySample(SAMPLE_BAKERY_MESSAGE, "Cake order")
  );

  els.toggleSourceBtn.addEventListener("click", () => {
    setSourceVisible(!sourceVisible);
  });

  els.clearBtn.addEventListener("click", () => {
    els.clientMessage.value = "";
    els.briefTitle.value = "";
    els.briefContent.value = "";
    els.refineInstruction.value = "";
    checkedDeliverables = {};
    renderExtraction(null);
    activateTab("draft");
    updateCharCounter();
    localStorage.removeItem(STORAGE_KEY);
    setStatus("Cleared workspace.");
  });

  els.tabs.forEach((tab) => {
    tab.addEventListener("click", () => activateTab(tab.dataset.tab));
  });

  els.generateBtn.addEventListener("click", handleGenerate);
  els.refineBtn.addEventListener("click", handleRefine);
  els.copyBriefBtn.addEventListener("click", handleCopyBrief);
  els.copyQuestionsBtn.addEventListener("click", handleCopyQuestions);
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
