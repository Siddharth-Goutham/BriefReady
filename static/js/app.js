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
    forksTotals: document.getElementById("forks-totals"),
    forksList: document.getElementById("forks-list"),
    forksMissingNote: document.getElementById("forks-missing-note"),
    refreshForksBtn: document.getElementById("refresh-forks-btn"),
    appendForksBtn: document.getElementById("append-forks-btn"),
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
  let forkAnalysis = null;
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
      if (saved.forkAnalysis) {
        renderForks(saved.forkAnalysis);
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
        forkAnalysis,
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
      els.sourceHighlightedText.textContent =
        "Generate a brief to highlight verified Confirmed and Unclear quotes in the original message.";
      return;
    }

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
      els.forksTotals.innerHTML = "";
      return;
    }

    const rate = getHourlyRate();
    forkAnalysis.hourly_rate = rate;

    let totalHoursA = 0;
    let totalHoursB = 0;
    let includedCount = 0;

    forkAnalysis.forks.forEach((fork, idx) => {
      const hoursA = Math.max(0, Number(fork.option_a.hours) || 0);
      const hoursB = Math.max(0, Number(fork.option_b.hours) || 0);
      fork.option_a.hours = hoursA;
      fork.option_b.hours = hoursB;
      fork.option_a.cost = Math.round(hoursA * rate * 100) / 100;
      fork.option_b.cost = Math.round(hoursB * rate * 100) / 100;
      fork.hours_swing = Math.round((hoursB - hoursA) * 100) / 100;
      fork.cost_swing = Math.round((fork.option_b.cost - fork.option_a.cost) * 100) / 100;

      if (fork.included !== false) {
        totalHoursA += hoursA;
        totalHoursB += hoursB;
        includedCount += 1;
      }

      const card = els.forksList.children[idx];
      if (card) {
        card.classList.toggle("is-excluded", fork.included === false);
        const swingPill = card.querySelector("[data-role='swing-pill']");
        const costAEl = card.querySelector("[data-role='cost-a']");
        const costBEl = card.querySelector("[data-role='cost-b']");
        if (swingPill) {
          const sign = fork.hours_swing >= 0 ? "+" : "";
          swingPill.textContent = `${sign}${formatHours(fork.hours_swing)} · ${sign}${formatCurrency(fork.cost_swing)}`;
        }
        if (costAEl) costAEl.textContent = formatCurrency(fork.option_a.cost);
        if (costBEl) costBEl.textContent = formatCurrency(fork.option_b.cost);
      }
    });

    const totalCostA = totalHoursA * rate;
    const totalCostB = totalHoursB * rate;
    const swingHours = totalHoursB - totalHoursA;
    const swingCost = totalCostB - totalCostA;

    els.forksTotals.innerHTML = "";
    appendPill(
      els.forksTotals,
      `Opt A: ${formatHours(totalHoursA)} (${formatCurrency(totalCostA)})`,
      "is-confirmed"
    );
    appendPill(
      els.forksTotals,
      `Opt B: ${formatHours(totalHoursB)} (${formatCurrency(totalCostB)})`,
      "is-amber"
    );
    appendPill(
      els.forksTotals,
      `Swing (${includedCount}): +${formatHours(swingHours)} (+${formatCurrency(swingCost)})`,
      "is-blue"
    );
  }

  function renderForks(analysis) {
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

    const forks = analysis.forks || [];
    if (forks.length === 0) {
      const noneMsg = document.createElement("p");
      noneMsg.className = "empty-tab-note";
      noneMsg.textContent = "All builders aligned across the 10 slots—no major scope forks detected.";
      els.forksList.appendChild(noneMsg);
    } else {
      forks.forEach((fork) => {
        const card = document.createElement("div");
        card.className = "fork-card" + (fork.included === false ? " is-excluded" : "");

        const head = document.createElement("div");
        head.className = "fork-card-head";

        const titleGroup = document.createElement("div");
        titleGroup.className = "fork-title-group";
        const rankBadge = document.createElement("span");
        rankBadge.className = "fork-rank-badge";
        rankBadge.textContent = `#${fork.rank}`;
        const slotTitle = document.createElement("span");
        slotTitle.textContent = fork.slot_label;
        titleGroup.append(rankBadge, slotTitle);

        const controls = document.createElement("div");
        controls.className = "fork-head-controls";

        const swingPill = document.createElement("span");
        swingPill.className = "summary-pill is-blue";
        swingPill.dataset.role = "swing-pill";
        controls.appendChild(swingPill);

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

        head.append(titleGroup, controls);
        card.appendChild(head);

        if (fork.decision_question) {
          const questionLine = document.createElement("p");
          questionLine.className = "fork-decision-question";
          if (fork.matched_source) {
            const sourceTag = document.createElement("span");
            sourceTag.className =
              "question-row-tag" + (fork.matched_source === "missing" ? " is-missing" : "");
            sourceTag.textContent =
              fork.matched_source === "missing" ? "Missing" : "Unclear";
            questionLine.appendChild(sourceTag);
          }
          questionLine.appendChild(document.createTextNode(fork.decision_question));
          card.appendChild(questionLine);
        }

        const grid = document.createElement("div");
        grid.className = "fork-options-grid";

        const buildOptionCol = (sideKey, titleText, optObj, cssClass) => {
          const box = document.createElement("div");
          box.className = `fork-option-box ${cssClass}`;

          const top = document.createElement("div");
          top.className = "fork-option-top";
          const sideSpan = document.createElement("span");
          sideSpan.textContent = titleText;
          const costSpan = document.createElement("span");
          costSpan.dataset.role = sideKey === "a" ? "cost-a" : "cost-b";
          top.append(sideSpan, costSpan);

          const desc = document.createElement("div");
          desc.className = "fork-option-label";
          desc.textContent = optObj.label;

          const effortRow = document.createElement("div");
          effortRow.className = "fork-option-effort";

          const buildersSpan = document.createElement("span");
          buildersSpan.textContent = (optObj.builders || []).join(", ");

          const hoursLabel = document.createElement("label");
          hoursLabel.className = "fork-hours-label";
          hoursLabel.appendChild(document.createTextNode("Hrs"));
          const hoursInput = document.createElement("input");
          hoursInput.type = "number";
          hoursInput.min = "0";
          hoursInput.step = "0.5";
          hoursInput.className = "input input-hours";
          hoursInput.value = optObj.hours;
          hoursInput.addEventListener("input", () => {
            optObj.hours = Math.max(0, Number(hoursInput.value) || 0);
            recalculateForkTotals();
            saveDraft();
          });
          hoursLabel.appendChild(hoursInput);

          effortRow.append(buildersSpan, hoursLabel);
          box.append(top, desc, effortRow);
          return box;
        };

        grid.append(
          buildOptionCol("a", "Option A", fork.option_a, "is-option-a"),
          buildOptionCol("b", "Option B", fork.option_b, "is-option-b")
        );
        card.appendChild(grid);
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

  async function runForkAnalysis(extractionPayload) {
    if (!extractionPayload || !extractionPayload.extraction) return;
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
    renderForks(null);
    activateTab("draft");
    updateCharCounter();
    localStorage.removeItem(STORAGE_KEY);
    setStatus("Cleared workspace.");
  });

  els.hourlyRateInput.addEventListener("input", () => {
    recalculateForkTotals();
    saveDraft();
  });

  els.refreshForksBtn.addEventListener("click", () => {
    if (lastExtraction) {
      runForkAnalysis(lastExtraction);
    }
  });

  els.retryForksBtn.addEventListener("click", () => {
    if (lastExtraction) {
      runForkAnalysis(lastExtraction);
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
    saveDraft();
    activateTab("draft");
    setStatus("Updated Brief Draft with included forks.");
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
