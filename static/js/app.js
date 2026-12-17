(() => {
  const STORAGE_KEY = "briefready.client_scope.v5";

  const SAMPLE_WEBSITE_MESSAGE = [
    "Namaste! Quick brief before our call tomorrow at 11:00 AM IST:",
    "We need to refresh our Bengaluru CA firm's website (Mehta & Kulkarni Associates) before the March GST season (target: 4 weeks).",
    "Right now visitors don't understand our monthly GST bookkeeping retainers vs. one-time ITR filing.",
    "Must-haves: clean homepage, 3 service pages, a simple consultation enquiry form, and mobile readability.",
    "Nice-to-have later: client document portal login and tax updates blog (skip for Phase 1 if budget gets tight around ₹40,000).",
    "You can reach me at ananya@mehtakulkarni.in or +91 98450 12345.",
    "Keep the tone calm, trustworthy, and straightforward.",
  ].join("\n");

  const SAMPLE_BAKERY_MESSAGE = [
    "Hi! Need a custom 2 kg two-tier birthday cake for next Saturday at 6:00 PM IST—vanilla sponge with mango filling and light buttercream.",
    "Feeds around 25 guests, maybe 30 if cousins join from Pune. Can you pipe 'Happy 30th Aarav' on top in dark teal?",
    "Not sure yet about 12 matching cupcakes or an eggless 500g option for grandparents, still checking with family.",
    "WhatsApp me at +91 98765 43210 or email orders@mithaasbakery.in to confirm UPI advance and pickup/delivery!",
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
    forksEmpty: document.getElementById("forks-empty"),
    forksErrorBox: document.getElementById("forks-error-box"),
    forksErrorText: document.getElementById("forks-error-text"),
    retryForksBtn: document.getElementById("retry-forks-btn"),
    forksPanelContent: document.getElementById("forks-panel-content"),
    hourlyRateInput: document.getElementById("hourly-rate-input"),
    forksList: document.getElementById("forks-list"),
    forksMissingNote: document.getElementById("forks-missing-note"),
    refreshForksBtn: document.getElementById("refresh-forks-btn"),
    appendForksBtn: document.getElementById("append-forks-btn"),
    shareClientLinkBtn: document.getElementById("share-client-link-btn"),
    tabs: Array.from(document.querySelectorAll(".scope-tab")),
    tabPanels: Array.from(document.querySelectorAll(".tab-panel")),
    generateBtn: document.getElementById("generate-btn"),
    refineBtn: document.getElementById("refine-btn"),
    clearBtn: document.getElementById("clear-btn"),
    loadSampleBtn: document.getElementById("load-sample-btn"),
    loadBakerySampleBtn: document.getElementById("load-bakery-sample-btn"),
    copyBriefBtn: document.getElementById("copy-brief-btn"),
    statusBanner: document.getElementById("status-banner"),
    signOutBtn: document.getElementById("sign-out-btn"),
  };

  const maxChars = Number(els.clientMessage.dataset.maxChars) || 8000;
  let lastExtraction = null;
  let forkAnalysis = null;
  let shareSlug = null;
  let lockedShareData = null;
  const previewSides = {};
  let sharePollTimer = null;
  let checkedDeliverables = {};
  let sourceVisible = true;
  const copyTimers = new WeakMap();

  function isClientLocked() {
    return Boolean(lockedShareData && lockedShareData.locked_at);
  }

  function updateShareButtonState() {
    const hasShareableBrief = Boolean(
      lastExtraction || (els.briefContent && els.briefContent.value.trim())
    );
    const hasCopyableBrief = Boolean(els.briefContent && els.briefContent.value.trim());

    if (els.copyBriefBtn) {
      if (!hasCopyableBrief) {
        const copyTimer = copyTimers.get(els.copyBriefBtn);
        if (copyTimer) {
          clearTimeout(copyTimer);
          copyTimers.delete(els.copyBriefBtn);
        }
        els.copyBriefBtn.disabled = true;
        els.copyBriefBtn.classList.remove("is-copied");
        els.copyBriefBtn.textContent = "Copy Brief";
      } else {
        els.copyBriefBtn.disabled = false;
      }
    }

    if (!els.shareClientLinkBtn) return;
    if (isClientLocked()) {
      const existingTimer = copyTimers.get(els.shareClientLinkBtn);
      if (existingTimer) {
        clearTimeout(existingTimer);
        copyTimers.delete(els.shareClientLinkBtn);
      }
      els.shareClientLinkBtn.disabled = true;
      els.shareClientLinkBtn.classList.remove("is-copied");
      els.shareClientLinkBtn.classList.add("is-locked");
      els.shareClientLinkBtn.textContent = "Choices Locked";
      els.shareClientLinkBtn.title = `Choices locked by client (${lockedShareData.locked_at})`;
      return;
    }

    els.shareClientLinkBtn.classList.remove("is-locked");
    els.shareClientLinkBtn.removeAttribute("title");
    if (!hasShareableBrief) {
      const existingTimer = copyTimers.get(els.shareClientLinkBtn);
      if (existingTimer) {
        clearTimeout(existingTimer);
        copyTimers.delete(els.shareClientLinkBtn);
      }
      els.shareClientLinkBtn.disabled = true;
      els.shareClientLinkBtn.classList.remove("is-copied");
      els.shareClientLinkBtn.textContent = "Share Client Link";
      return;
    }

    els.shareClientLinkBtn.disabled = false;
    if (!copyTimers.has(els.shareClientLinkBtn)) {
      els.shareClientLinkBtn.classList.remove("is-copied");
      els.shareClientLinkBtn.textContent = "Share Client Link";
    }
  }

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
        updateShareButtonState();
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
      if (saved.shareSlug) shareSlug = saved.shareSlug;
      if (saved.lockedShareData) lockedShareData = saved.lockedShareData;
      if (saved.extractionPayload) {
        renderExtraction(saved.extractionPayload);
      }
      if (saved.forkAnalysis) {
        renderForks(saved.forkAnalysis);
      }
      updateShareButtonState();
      if (shareSlug) {
        syncShareStatus();
        if (!(lockedShareData && lockedShareData.locked_at)) {
          startShareLockPolling();
        }
      }
    } catch {
      els.briefTitle.value = "";
    }
    updateShareButtonState();
  }

  function saveDraft() {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        clientMessage: els.clientMessage.value,
        briefTitle: els.briefTitle.value,
        briefContent: els.briefContent.value,
        extractionPayload: lastExtraction,
        forkAnalysis,
        shareSlug,
        lockedShareData,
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
    let scrolled = false;
    marks.forEach((mark) => {
      let quotesList = [];
      try {
        quotesList = JSON.parse(mark.dataset.quotes || "[]");
      } catch {
        quotesList = [];
      }
      const match = mark.dataset.quote === quoteText || quotesList.includes(quoteText);
      mark.classList.toggle("is-active", match);
      if (match && !scrolled) {
        mark.scrollIntoView({ behavior: "smooth", block: "nearest" });
        scrolled = true;
      }
    });
  }

  function renderHighlightedSource(sourceText, confirmed, unclear) {
    els.sourceHighlightedText.innerHTML = "";
    if (!sourceText) {
      els.sourceHighlightedText.classList.add("is-empty");
      els.sourceHighlightedText.textContent =
        "Generate a brief to highlight verified Confirmed and Unclear quotes in the original message.";
      return;
    }
    els.sourceHighlightedText.classList.remove("is-empty");

    const spans = [];
    const addSpan = (item, variant) => {
      if (!item || !item.quote) return;
      const idx = sourceText.indexOf(item.quote);
      if (idx !== -1) {
        spans.push({
          start: idx,
          end: idx + item.quote.length,
          variant,
          topic: item.topic,
          quote: item.quote,
        });
      }
    };

    (confirmed || []).forEach((item) => addSpan(item, "confirmed"));
    (unclear || []).forEach((item) => addSpan(item, "unclear"));

    if (spans.length === 0) {
      els.sourceHighlightedText.appendChild(document.createTextNode(sourceText));
      setSourceVisible(sourceVisible);
      return;
    }

    // Split text into atomic intervals so nested/overlapping Unclear spans
    // always render in yellow rather than being swallowed by outer Confirmed spans.
    const pointSet = new Set([0, sourceText.length]);
    spans.forEach((span) => {
      pointSet.add(span.start);
      pointSet.add(span.end);
    });
    const points = Array.from(pointSet).sort((a, b) => a - b);

    const segments = [];
    for (let i = 0; i < points.length - 1; i += 1) {
      const segStart = points[i];
      const segEnd = points[i + 1];
      if (segEnd <= segStart) continue;

      const covering = spans.filter((s) => s.start <= segStart && s.end >= segEnd);
      if (covering.length === 0) {
        segments.push({ start: segStart, end: segEnd, variant: null, covering: [] });
        continue;
      }

      const unclearCovering = covering.filter((s) => s.variant === "unclear");
      const variant = unclearCovering.length > 0 ? "unclear" : "confirmed";
      const relevant = unclearCovering.length > 0 ? unclearCovering : covering;
      const quotesKey = covering.map((s) => `${s.variant}:${s.quote}`).join("|");

      const prev = segments[segments.length - 1];
      if (prev && prev.variant === variant && prev.quotesKey === quotesKey && prev.end === segStart) {
        prev.end = segEnd;
      } else {
        segments.push({
          start: segStart,
          end: segEnd,
          variant,
          covering,
          relevant,
          quotesKey,
        });
      }
    }

    segments.forEach((seg) => {
      const slice = sourceText.slice(seg.start, seg.end);
      if (!seg.variant) {
        els.sourceHighlightedText.appendChild(document.createTextNode(slice));
        return;
      }

      const mark = document.createElement("mark");
      mark.className = `source-mark is-${seg.variant}`;
      mark.dataset.quote = seg.relevant[0].quote;
      mark.dataset.quotes = JSON.stringify(seg.covering.map((s) => s.quote));
      mark.title = seg.relevant
        .map((s) => `${s.variant === "confirmed" ? "Confirmed" : "Unclear"}: ${s.topic}`)
        .join(" | ");
      mark.textContent = slice;
      els.sourceHighlightedText.appendChild(mark);
    });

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
    if (lockedShareData && lockedShareData.locked_at) {
      appendPill(
        els.gateSummary,
        `Client Locked · ${formatCurrency(lockedShareData.locked_total_cost)}`,
        "is-confirmed"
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

  function formatHours(val) {
    const rounded = Math.round(Number(val || 0) * 10) / 10;
    return Number.isInteger(rounded) ? `${rounded}h` : `${rounded.toFixed(1)}h`;
  }

  function formatCurrency(val) {
    return `₹${Math.round(Number(val || 0)).toLocaleString("en-IN")}`;
  }

  function getHourlyRate() {
    const parsed = Number(els.hourlyRateInput.value);
    return parsed > 0 ? parsed : 1000;
  }

  function recalculateForkTotals() {
    if (!forkAnalysis || !Array.isArray(forkAnalysis.forks)) {
      return;
    }

    const rate = getHourlyRate();
    forkAnalysis.hourly_rate = rate;

    forkAnalysis.forks.forEach((fork, idx) => {
      const hoursA = Math.max(0, Number(fork.option_a.hours) || 0);
      const hoursB = Math.max(0, Number(fork.option_b.hours) || 0);
      fork.option_a.hours = hoursA;
      fork.option_b.hours = hoursB;
      fork.option_a.cost = Math.round(hoursA * rate * 100) / 100;
      fork.option_b.cost = Math.round(hoursB * rate * 100) / 100;
      fork.hours_swing = Math.round((hoursB - hoursA) * 100) / 100;
      fork.cost_swing = Math.round((fork.option_b.cost - fork.option_a.cost) * 100) / 100;

      const card = els.forksList.children[idx];
      if (card) {
        card.classList.toggle("is-excluded", fork.included === false);
        const costAEl = card.querySelector("[data-role='cost-a']");
        const costBEl = card.querySelector("[data-role='cost-b']");
        if (costAEl) costAEl.textContent = formatCurrency(fork.option_a.cost);
        if (costBEl) costBEl.textContent = formatCurrency(fork.option_b.cost);
        if (typeof card._refreshPreview === "function") {
          card._refreshPreview();
        }
      }
    });
  }

  function renderForks(analysis) {
    const isLocked = isClientLocked();
    els.hourlyRateInput.readOnly = isLocked;
    if (isLocked) {
      els.hourlyRateInput.setAttribute("aria-readonly", "true");
    } else {
      els.hourlyRateInput.removeAttribute("aria-readonly");
    }
    els.refreshForksBtn.disabled = isLocked;

    els.forksErrorBox.hidden = true;
    if (!analysis) {
      forkAnalysis = null;
      els.forksEmpty.hidden = false;
      els.forksEmpty.textContent =
        "Generate a brief to compare Lean, Typical, and Thorough builders and rank top scope forks.";
      els.forksPanelContent.hidden = true;
      els.forksList.innerHTML = "";
      els.forksMissingNote.hidden = true;
      return;
    }

    forkAnalysis = analysis;
    if (analysis.hourly_rate) {
      els.hourlyRateInput.value = analysis.hourly_rate;
    }
    els.forksEmpty.hidden = true;
    els.forksPanelContent.hidden = false;
    els.forksList.innerHTML = "";

    const previewContext = {
      domain: analysis.domain || "digital_web",
      projectTitle: els.briefTitle.value.trim() || (lastExtraction && lastExtraction.project_title) || "Client Project",
      summaryText: (lastExtraction && lastExtraction.sanitized_text) || "",
      confirmed: (lastExtraction && lastExtraction.extraction && lastExtraction.extraction.confirmed) || [],
    };

    const forks = analysis.forks || [];
    if (forks.length === 0) {
      const noneMsg = document.createElement("p");
      noneMsg.className = "empty-tab-note";
      noneMsg.textContent = "All builders aligned across the 10 slots—no major scope forks detected.";
      els.forksList.appendChild(noneMsg);
    } else {
      forks.forEach((fork) => {
        const lockedPick =
          lockedShareData && lockedShareData.locked_choices
            ? lockedShareData.locked_choices[fork.slot]
            : null;
        if (!previewSides[fork.slot]) {
          previewSides[fork.slot] = lockedPick === "option_b" ? "b" : "a";
        } else if (lockedPick) {
          previewSides[fork.slot] = lockedPick === "option_b" ? "b" : "a";
        }

        const card = document.createElement("div");
        card.className = "fork-card" + (fork.included === false ? " is-excluded" : "");

        const head = document.createElement("div");
        head.className = "fork-card-head";

        const titleGroup = document.createElement("div");
        titleGroup.className = "fork-title-group";
        titleGroup.textContent = fork.slot_label;
        head.appendChild(titleGroup);

        if (!isLocked) {
          const controls = document.createElement("div");
          controls.className = "fork-head-controls";

          const includeLabel = document.createElement("label");
          includeLabel.className = "fork-include-toggle";
          const includeBox = document.createElement("input");
          includeBox.type = "checkbox";
          includeBox.checked = fork.included !== false;
          includeBox.addEventListener("change", () => {
            fork.included = includeBox.checked;
            recalculateForkTotals();
            saveDraft();
          });
          includeLabel.append(includeBox, document.createTextNode("Include"));
          controls.appendChild(includeLabel);

          head.appendChild(controls);
        }

        card.appendChild(head);

        const previewContainer = document.createElement("div");
        previewContainer.className = "fork-preview-slot";

        const grid = document.createElement("div");
        grid.className = "fork-options-grid";

        const refreshPreview = () => {
          if (window.BriefReadyPreviews) {
            window.BriefReadyPreviews.renderPreview(
              previewContainer,
              fork,
              previewSides[fork.slot],
              previewContext,
              (side) => {
                previewSides[fork.slot] = side;
                updatePreviewSelection();
              }
            );
          }
        };
        card._refreshPreview = refreshPreview;

        const buildOptionCol = (sideKey, optObj, cssClass) => {
          const isClientChosen =
            (sideKey === "a" && lockedPick === "option_a") ||
            (sideKey === "b" && lockedPick === "option_b");
          const box = document.createElement("div");
          box.className =
            `fork-option-box ${cssClass}` +
            (previewSides[fork.slot] === sideKey ? " is-previewing" : "") +
            (isClientChosen ? " is-client-chosen" : "");
          box.dataset.side = sideKey;
          box.style.cursor = "pointer";

          const top = document.createElement("div");
          top.className = "fork-option-top";
          const labelSpan = document.createElement("span");
          labelSpan.textContent = optObj.label;
          const costSpan = document.createElement("span");
          costSpan.className = "fork-option-cost";
          costSpan.dataset.role = sideKey === "a" ? "cost-a" : "cost-b";
          top.append(labelSpan, costSpan);

          const effortRow = document.createElement("div");
          effortRow.className = "fork-option-effort";

          const hoursLabel = document.createElement("label");
          hoursLabel.className = "fork-hours-label";
          hoursLabel.appendChild(document.createTextNode("Hrs"));
          const hoursInput = document.createElement("input");
          hoursInput.type = "number";
          hoursInput.min = "0";
          hoursInput.step = "0.5";
          hoursInput.className = "input input-hours";
          hoursInput.value = optObj.hours;
          hoursInput.readOnly = isLocked;
          if (isLocked) {
            hoursInput.setAttribute("aria-readonly", "true");
          }
          hoursInput.addEventListener("click", (e) => e.stopPropagation());
          hoursInput.addEventListener("input", () => {
            if (isLocked) return;
            optObj.hours = Math.max(0, Number(hoursInput.value) || 0);
            recalculateForkTotals();
            refreshPreview();
            saveDraft();
          });
          hoursLabel.appendChild(hoursInput);
          effortRow.appendChild(hoursLabel);

          if (isClientChosen) {
            const chosenTag = document.createElement("span");
            chosenTag.className = "fork-chosen-tag";
            chosenTag.textContent = "Chosen";
            effortRow.appendChild(chosenTag);
          }

          box.append(top, effortRow);
          box.addEventListener("click", () => {
            previewSides[fork.slot] = sideKey;
            updatePreviewSelection();
          });
          return box;
        };

        const colA = buildOptionCol("a", fork.option_a, "is-option-a");
        const colB = buildOptionCol("b", fork.option_b, "is-option-b");
        grid.append(colA, colB);

        const updatePreviewSelection = () => {
          colA.classList.toggle("is-previewing", previewSides[fork.slot] === "a");
          colB.classList.toggle("is-previewing", previewSides[fork.slot] === "b");
          refreshPreview();
        };

        refreshPreview();
        card.append(grid, previewContainer);
        els.forksList.appendChild(card);
      });
    }

    const remainingItems = analysis.remaining_unresolved_items || [];
    const consensusMissing = analysis.unstated_consensus_missing || [];
    const hasStep2Unresolved =
      lastExtraction &&
      lastExtraction.extraction &&
      ((lastExtraction.extraction.unclear || []).length > 0 ||
        (lastExtraction.extraction.missing || []).length > 0);

    if (remainingItems.length > 0) {
      const summaryItems = remainingItems
        .map((item) => `${item.topic} (${item.source === "missing" ? "Missing" : "Unclear"})`)
        .join(", ");
      els.forksMissingNote.textContent =
        `Kept as Missing / To Confirm (not turned into forks): ${summaryItems}.`;
      els.forksMissingNote.hidden = false;
    } else if (!hasStep2Unresolved && consensusMissing.length > 0) {
      const labels = consensusMissing.map((item) => item.slot_label).join(", ");
      els.forksMissingNote.textContent =
        `Kept as Missing (unstated in client message, not treated as forks or confirmed): ${labels}.`;
      els.forksMissingNote.hidden = false;
    } else {
      els.forksMissingNote.hidden = true;
    }

    recalculateForkTotals();
  }

  function formatForkErrorMessage(rawMessage) {
    if (!rawMessage || /validationerror|traceback|json_invalid|input_value/i.test(rawMessage)) {
      return "Scope fork comparison could not finish right now. Please click Retry Forks.";
    }
    return rawMessage;
  }

  async function runForkAnalysis(extractionPayload, options = {}) {
    if (!extractionPayload || !extractionPayload.extraction) return;
    const bypassCache = Boolean(options && options.bypassCache);
    els.forksErrorBox.hidden = true;
    els.forksEmpty.hidden = false;
    els.forksEmpty.textContent = "Comparing Lean, Typical, and Thorough builders for scope forks...";
    els.forksPanelContent.hidden = true;

    try {
      const response = await fetch("/api/forks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sanitized_text: extractionPayload.sanitized_text || els.clientMessage.value.trim(),
          confirmed: extractionPayload.extraction.confirmed || [],
          unclear: extractionPayload.extraction.unclear || [],
          missing: extractionPayload.extraction.missing || [],
          hourly_rate: getHourlyRate(),
          bypass_cache: bypassCache,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }
      renderForks(data);
      saveDraft();
    } catch (err) {
      els.forksEmpty.hidden = true;
      els.forksErrorText.textContent = formatForkErrorMessage(err.message);
      els.forksErrorBox.hidden = false;
      els.forksPanelContent.hidden = true;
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
      stopShareLockPolling();
      shareSlug = null;
      lockedShareData = null;
      Object.keys(previewSides).forEach((key) => {
        delete previewSides[key];
      });
      updateShareButtonState();
      els.briefTitle.value = data.project_title || "Client Project Brief";
      els.briefContent.value = toPlainBriefText(data.brief_markdown || "");
      renderExtraction(data);
      updateShareButtonState();
      activateTab("breakdown");
      saveDraft();

      const maskNote =
        data.guard && (data.guard.emails_masked || data.guard.phones_masked)
          ? ` Masked ${data.guard.emails_masked} email(s) & ${data.guard.phones_masked} phone(s).`
          : "";
      setStatus(`Brief ready.${maskNote}`);

      runForkAnalysis(data);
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
      updateShareButtonState();
      saveDraft();
      setStatus("Brief updated.");
    } catch (err) {
      setStatus(`Unable to refine brief: ${err.message}`, "alert");
    } finally {
      setBusy(false);
    }
  }

  function stopShareLockPolling() {
    if (sharePollTimer) {
      clearInterval(sharePollTimer);
      sharePollTimer = null;
    }
  }

  function startShareLockPolling() {
    if (!shareSlug || (lockedShareData && lockedShareData.locked_at)) {
      stopShareLockPolling();
      return;
    }
    if (sharePollTimer) return;
    sharePollTimer = setInterval(() => {
      if (document.visibilityState === "hidden") return;
      syncShareStatus();
    }, 4000);
  }

  async function syncShareStatus() {
    if (!shareSlug) return;
    try {
      const response = await fetch(`/api/share/${encodeURIComponent(shareSlug)}`);
      if (!response.ok) return;
      const data = await response.json();
      const prevLockedAt = lockedShareData ? lockedShareData.locked_at : null;
      const changed =
        prevLockedAt !== data.locked_at ||
        JSON.stringify(lockedShareData ? lockedShareData.locked_choices : null) !==
          JSON.stringify(data.locked_choices);

      lockedShareData = data;
      if (data.locked_at) {
        stopShareLockPolling();
      }
      if (changed) {
        if (lastExtraction) {
          renderExtraction(lastExtraction);
        }
        if (forkAnalysis) {
          renderForks(forkAnalysis);
        }
        updateShareButtonState();
        saveDraft();
        if (!prevLockedAt && data.locked_at) {
          setStatus(`Client locked choices (${data.locked_at}).`, "accent");
        }
      }
    } catch {
      // Ignore transient network errors during background sync.
    }
  }

  async function handleShareClientLink() {
    if (isClientLocked()) {
      updateShareButtonState();
      setStatus(
        "Client choices are already locked for this brief. Click Clear or Generate Brief for a new request.",
        "accent"
      );
      return;
    }
    if (!lastExtraction && !els.briefContent.value.trim()) {
      setStatus("Generate a brief before sharing a client link.", "alert");
      return;
    }

    els.shareClientLinkBtn.disabled = true;
    try {
      const response = await fetch("/api/share", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          slug: shareSlug,
          project_title: els.briefTitle.value.trim() || "Client Project Brief",
          summary_text:
            (lastExtraction && lastExtraction.sanitized_text) ||
            els.clientMessage.value.trim(),
          confirmed:
            (lastExtraction &&
              lastExtraction.extraction &&
              lastExtraction.extraction.confirmed) ||
            [],
          forks: (forkAnalysis && forkAnalysis.forks) || [],
          hourly_rate: getHourlyRate(),
          domain: (forkAnalysis && forkAnalysis.domain) || "digital_web",
          brief_draft: els.briefContent.value.trim(),
        }),
      });
      const data = await response.json();
      if (response.status === 409 && data.share) {
        lockedShareData = data.share;
        stopShareLockPolling();
        if (lastExtraction) renderExtraction(lastExtraction);
        if (forkAnalysis) renderForks(forkAnalysis);
        updateShareButtonState();
        saveDraft();
        setStatus(data.error || "Client choices are already locked for this brief.", "accent");
        return;
      }
      if (!response.ok) {
        throw new Error(data.error || `Share failed (${response.status})`);
      }

      shareSlug = data.slug;
      lockedShareData = data;
      saveDraft();
      startShareLockPolling();

      try {
        await navigator.clipboard.writeText(data.share_url);
        const existingTimer = copyTimers.get(els.shareClientLinkBtn);
        if (existingTimer) clearTimeout(existingTimer);
        els.shareClientLinkBtn.textContent = "Link Copied!";
        els.shareClientLinkBtn.classList.add("is-copied");
        const timer = setTimeout(() => {
          copyTimers.delete(els.shareClientLinkBtn);
          updateShareButtonState();
        }, 1800);
        copyTimers.set(els.shareClientLinkBtn, timer);
      } catch {
        setStatus(`Client link ready: ${data.share_url}`, "accent");
      }
    } catch (err) {
      setStatus(`Unable to create share link: ${err.message}`, "alert");
    } finally {
      updateShareButtonState();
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
    stopShareLockPolling();
    shareSlug = null;
    lockedShareData = null;
    renderExtraction(null);
    renderForks(null);
    updateShareButtonState();
    activateTab("draft");
    updateCharCounter();
    localStorage.removeItem(STORAGE_KEY);
    setStatus("Cleared workspace.");
  });

  els.hourlyRateInput.addEventListener("input", () => {
    if (isClientLocked()) return;
    recalculateForkTotals();
    saveDraft();
  });

  els.refreshForksBtn.addEventListener("click", () => {
    if (lastExtraction) {
      runForkAnalysis(lastExtraction, { bypassCache: true });
    }
  });

  els.retryForksBtn.addEventListener("click", () => {
    if (lastExtraction) {
      runForkAnalysis(lastExtraction, { bypassCache: true });
    }
  });

  els.appendForksBtn.addEventListener("click", () => {
    if (!forkAnalysis || !Array.isArray(forkAnalysis.forks)) return;
    const included = forkAnalysis.forks.filter((f) => f.included !== false);
    const marker = "KEY SCOPE FORKS (TO BE DECIDED)";
    const base = els.briefContent.value.split(`\n\n${marker}`)[0].trim();

    if (included.length === 0) {
      els.briefContent.value = base;
    } else {
      const forkLines = [marker];
      included.forEach((f) => {
        forkLines.push(
          `• #${f.rank} ${f.slot_label}: Option A (${f.option_a.label}, ${formatHours(f.option_a.hours)} / ${formatCurrency(f.option_a.cost)}) vs. Option B (${f.option_b.label}, ${formatHours(f.option_b.hours)} / ${formatCurrency(f.option_b.cost)}) — Swing +${formatHours(f.hours_swing)} (+${formatCurrency(f.cost_swing)})`
        );
      });
      els.briefContent.value = base ? `${base}\n\n${forkLines.join("\n")}` : forkLines.join("\n");
    }
    updateShareButtonState();
    saveDraft();
    activateTab("draft");
    setStatus("Updated Brief Draft with included forks.");
  });

  els.tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      activateTab(tab.dataset.tab);
      if (tab.dataset.tab === "forks" && shareSlug) {
        syncShareStatus();
      }
    });
  });

  async function handleSignOut() {
    if (!els.signOutBtn) return;
    els.signOutBtn.disabled = true;
    els.signOutBtn.textContent = "Signing out...";
    try {
      stopShareLockPolling();
      const response = await fetch("/api/auth/logout", { method: "POST" });
      const data = await response.json();
      localStorage.removeItem(STORAGE_KEY);
      window.location.assign((data && data.redirect_url) || "/login");
    } catch {
      els.signOutBtn.disabled = false;
      els.signOutBtn.textContent = "Sign Out";
      setStatus("Unable to sign out right now. Please try again.", "alert");
    }
  }

  if (els.signOutBtn) {
    els.signOutBtn.addEventListener("click", handleSignOut);
  }

  els.generateBtn.addEventListener("click", handleGenerate);
  els.refineBtn.addEventListener("click", handleRefine);
  els.shareClientLinkBtn.addEventListener("click", handleShareClientLink);
  els.copyBriefBtn.addEventListener("click", handleCopyBrief);
  els.copyQuestionsBtn.addEventListener("click", handleCopyQuestions);

  els.clientMessage.addEventListener("input", () => {
    updateCharCounter();
    saveDraft();
  });
  els.briefTitle.addEventListener("input", saveDraft);
  els.briefContent.addEventListener("input", () => {
    updateShareButtonState();
    saveDraft();
  });

  loadDraft();
  updateCharCounter();
})();
