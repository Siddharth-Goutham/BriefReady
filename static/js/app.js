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
    forksLoadingSkeleton: document.getElementById("forks-loading-skeleton"),
    forksLoadingText: document.getElementById("forks-loading-text"),
    forksErrorBox: document.getElementById("forks-error-box"),
    forksErrorText: document.getElementById("forks-error-text"),
    retryForksBtn: document.getElementById("retry-forks-btn"),
    forksPanelContent: document.getElementById("forks-panel-content"),
    forksStaleBanner: document.getElementById("forks-stale-banner"),
    rerunStaleForksBtn: document.getElementById("rerun-stale-forks-btn"),
    forksTabStaleDot: document.getElementById("forks-tab-stale-dot"),
    hourlyRateInput: document.getElementById("hourly-rate-input"),
    forksList: document.getElementById("forks-list"),
    forksMissingNote: document.getElementById("forks-missing-note"),
    refreshForksBtn: document.getElementById("refresh-forks-btn"),
    appendForksBtn: document.getElementById("append-forks-btn"),
    addForkBtn: document.getElementById("add-fork-btn"),
    templateSelectorRow: document.getElementById("template-selector-row"),
    templateStudioBadge: document.getElementById("template-studio-badge"),
    templateHintBar: document.getElementById("template-hint-bar"),
    templateChips: Array.from(document.querySelectorAll(".template-chip")),
    studioBrandWrap: document.getElementById("studio-brand-wrap"),
    studioBrandBtn: document.getElementById("studio-brand-btn"),
    studioBrandBtnLabel: document.getElementById("studio-brand-btn-label"),
    studioBrandPopover: document.getElementById("studio-brand-popover"),
    studioBrandCloseBtn: document.getElementById("studio-brand-close-btn"),
    studioBrandCancelBtn: document.getElementById("studio-brand-cancel-btn"),
    studioCompanyInput: document.getElementById("studio-company-input"),
    saveCompanyBtn: document.getElementById("save-company-btn"),
    shareClientLinkBtn: document.getElementById("share-client-link-btn"),
    tabs: Array.from(document.querySelectorAll(".scope-tab")),
    tabPanelsWrap: document.getElementById("tab-panels"),
    tabPanels: Array.from(document.querySelectorAll(".tab-panel")),
    briefLoadingPanel: document.getElementById("brief-loading-panel"),
    briefLoadingText: document.getElementById("brief-loading-text"),
    generateBtn: document.getElementById("generate-btn"),
    generateBtnLabel: document.getElementById("generate-btn-label"),
    refineBtn: document.getElementById("refine-btn"),
    refineBtnLabel: document.getElementById("refine-btn-label"),
    loadSampleBtn: document.getElementById("load-sample-btn"),
    loadBakerySampleBtn: document.getElementById("load-bakery-sample-btn"),
    exportPdfBtn: document.getElementById("export-pdf-btn"),
    whatsappSummaryBtn: document.getElementById("whatsapp-summary-btn"),
    statusBanner: document.getElementById("status-banner"),
    signOutBtn: document.getElementById("sign-out-btn"),
    workspaceDrawerBtn: document.getElementById("workspace-drawer-btn"),
    workspaceCountBadge: document.getElementById("workspace-count-badge"),
    workspaceDrawerBackdrop: document.getElementById("workspace-drawer-backdrop"),
    workspaceDrawer: document.getElementById("workspace-drawer"),
    closeDrawerBtn: document.getElementById("close-drawer-btn"),
    drawerCancelBtn: document.getElementById("drawer-cancel-btn"),
    newClientBriefBtn: document.getElementById("new-client-brief-btn"),
    manageClientsList: document.getElementById("manage-clients-list"),
    drawerSyncLabel: document.getElementById("drawer-sync-label"),
    markDoneBtn: document.getElementById("mark-done-btn"),
    confirmDoneModal: document.getElementById("confirm-done-modal"),
    confirmDoneCancelBtn: document.getElementById("confirm-done-cancel-btn"),
    confirmDoneSubmitBtn: document.getElementById("confirm-done-submit-btn"),
    confirmDeleteForkModal: document.getElementById("confirm-delete-fork-modal"),
    confirmDeleteForkTarget: document.getElementById("confirm-delete-fork-target"),
    confirmDeleteForkMessage: document.getElementById("confirm-delete-fork-message"),
    confirmDeleteForkCancelBtn: document.getElementById("confirm-delete-fork-cancel-btn"),
    confirmDeleteForkSubmitBtn: document.getElementById("confirm-delete-fork-submit-btn"),
    pricingBtn: document.getElementById("pricing-btn"),
    drawerQuotaBar: document.getElementById("drawer-quota-bar"),
    drawerQuotaText: document.getElementById("drawer-quota-text"),
    drawerUpgradeBtn: document.getElementById("drawer-upgrade-btn"),
    pricingModal: document.getElementById("pricing-modal"),
    pricingCloseBtn: document.getElementById("pricing-close-btn"),
    pricingQuotaSubtitle: document.getElementById("pricing-quota-subtitle"),
    pricingAlertBanner: document.getElementById("pricing-alert-banner"),
    pricingTierCards: Array.from(document.querySelectorAll(".pricing-tier-card")),
    pricingTierBtns: Array.from(document.querySelectorAll(".pricing-tier-btn")),
    resetStarterBtn: document.getElementById("reset-starter-btn"),
    simulatedCheckoutBox: document.getElementById("simulated-checkout-box"),
    simulatedOrderId: document.getElementById("simulated-order-id"),
    simulatedCheckoutSummary: document.getElementById("simulated-checkout-summary"),
    simulatedCheckoutCancelBtn: document.getElementById("simulated-checkout-cancel-btn"),
    simulatedCheckoutConfirmBtn: document.getElementById("simulated-checkout-confirm-btn"),
    profileBtn: document.getElementById("profile-btn"),
    profileModal: document.getElementById("profile-modal"),
    profileCloseBtn: document.getElementById("profile-close-btn"),
    profileEmailValue: document.getElementById("profile-email-value"),
    profilePlanBadge: document.getElementById("profile-plan-badge"),
    profileFeedbackBanner: document.getElementById("profile-feedback-banner"),
    profileDetailsForm: document.getElementById("profile-details-form"),
    profileDisplayNameInput: document.getElementById("profile-display-name-input"),
    profileCompanyGroup: document.getElementById("profile-company-group"),
    profileCompanyInput: document.getElementById("profile-company-input"),
    saveProfileBtn: document.getElementById("save-profile-btn"),
    profileDemoPwNote: document.getElementById("profile-demo-pw-note"),
    profilePasswordForm: document.getElementById("profile-password-form"),
    profileCurrentPassword: document.getElementById("profile-current-password"),
    profileNewPassword: document.getElementById("profile-new-password"),
    profileConfirmPassword: document.getElementById("profile-confirm-password"),
    changePasswordBtn: document.getElementById("change-password-btn"),
    demoBootstrapEl: document.getElementById("demo-bootstrap-data"),
  };

  const maxChars = Number(els.clientMessage.dataset.maxChars) || 8000;
  const DEFAULT_MESSAGE_PLACEHOLDER =
    (els.clientMessage && els.clientMessage.getAttribute("placeholder")) || "";
  let lastExtraction = null;
  let forkAnalysis = null;
  let shareSlug = null;
  let lockedShareData = null;
  const previewSides = {};
  const editingForkSlots = new Set();
  let sharePollTimer = null;
  let checkedDeliverables = {};
  let sourceVisible = true;
  let workspaceBriefs = [];
  let activeBriefKey = null;
  let activeBriefStatus = null;
  let billingStatus = null;
  let profileStatus = null;
  let drawerOpen = false;
  let drawerCloseTimer = null;
  let confirmDoneOpen = false;
  let confirmDeleteForkOpen = false;
  let deleteForkInFlight = false;
  let pendingDeleteFork = null;
  let briefLoading = false;
  let refineLoading = false;
  let forksLoading = false;
  let forksRequestSeq = 0;
  let pricingModalOpen = false;
  let profileModalOpen = false;
  let studioBrandOpen = false;
  let pendingOrder = null;
  let razorpayScriptPromise = null;
  let persistTimer = null;
  let forksPersistTimer = null;
  let domainTemplates = [];
  let selectedTemplateId = null;
  let selectedTemplateDomain = null;
  const copyTimers = new WeakMap();

  function canEditForks() {
    const tier = (billingStatus && billingStatus.plan_tier) || "starter";
    return tier === "pro" || tier === "studio";
  }

  function isStudioPlan() {
    return Boolean(billingStatus && billingStatus.plan_tier === "studio");
  }

  function renderTemplateSelectorUI() {
    const studioUnlocked = isStudioPlan();
    if (els.templateSelectorRow) {
      els.templateSelectorRow.hidden = !studioUnlocked;
    }
    if (els.templateStudioBadge) {
      els.templateStudioBadge.textContent = "Studio";
      els.templateStudioBadge.classList.toggle("is-unlocked", studioUnlocked);
    }
    if (!studioUnlocked) {
      selectedTemplateId = null;
      selectedTemplateDomain = null;
      if (els.clientMessage && DEFAULT_MESSAGE_PLACEHOLDER) {
        els.clientMessage.placeholder = DEFAULT_MESSAGE_PLACEHOLDER;
      }
    }
    els.templateChips.forEach((chip) => {
      const tmplId = chip.dataset.templateId;
      const isSelected = Boolean(studioUnlocked && tmplId === selectedTemplateId);
      chip.classList.toggle("is-selected", isSelected);
      chip.setAttribute("aria-pressed", String(isSelected));
    });
    if (!studioUnlocked && els.templateHintBar) {
      els.templateHintBar.textContent = "";
      els.templateHintBar.hidden = true;
    }
  }

  function applyDomainTemplate(templateId) {
    if (!isStudioPlan() || briefLoading) {
      return;
    }
    const tmpl = domainTemplates.find((t) => t.id === templateId);
    if (!tmpl) return;

    const prevTemplateId = selectedTemplateId;
    selectedTemplateId = tmpl.id;
    selectedTemplateDomain = tmpl.domain || "digital_web";
    if (els.hourlyRateInput && tmpl.default_hourly_rate) {
      els.hourlyRateInput.value = tmpl.default_hourly_rate;
    }
    if (els.clientMessage && tmpl.placeholder) {
      els.clientMessage.placeholder = tmpl.placeholder;
    }
    if (els.templateHintBar) {
      els.templateHintBar.innerHTML = "";
      const nameEl = document.createElement("strong");
      nameEl.className = "template-hint-title";
      nameEl.textContent = tmpl.label;

      const formattedRate = `₹${Number(tmpl.default_hourly_rate || 1000).toLocaleString("en-IN")}/hr`;
      const summaryText = (tmpl.helper_text || "").trim();
      const suffix = summaryText
        ? ` · Default rate ${formattedRate} — ${summaryText}`
        : ` · Default rate ${formattedRate}`;

      els.templateHintBar.append(nameEl, document.createTextNode(suffix));
      els.templateHintBar.hidden = false;
    }
    renderTemplateSelectorUI();
    saveDraft();
    setStatus(`Applied ${tmpl.label} template.`, "accent");
    if (lastExtraction && !isBriefImmutable() && prevTemplateId !== tmpl.id) {
      runForkAnalysis(lastExtraction);
    } else if (forkAnalysis) {
      forkAnalysis.domain = selectedTemplateDomain;
      recalculateForkTotals();
      if (canEditForks() && activeBriefKey && !isBriefImmutable()) {
        scheduleForksServerSync();
      } else {
        scheduleServerSync();
      }
      saveDraft();
    }
  }

  function isClientLocked() {
    return Boolean(lockedShareData && lockedShareData.locked_at);
  }

  function isBriefDone() {
    return activeBriefStatus === "done";
  }

  function isBriefImmutable() {
    return isClientLocked() || isBriefDone();
  }

  function updateActiveBriefStatusUI() {
    if (els.markDoneBtn) {
      const hasBriefContent = Boolean(
        activeBriefKey ||
          lastExtraction ||
          (els.briefContent && els.briefContent.value.trim())
      );
      if (isBriefDone()) {
        els.markDoneBtn.disabled = true;
        els.markDoneBtn.classList.add("is-done");
        els.markDoneBtn.textContent = "Done";
        els.markDoneBtn.title = "This brief has been marked as Done.";
      } else {
        els.markDoneBtn.classList.remove("is-done");
        els.markDoneBtn.removeAttribute("title");
        els.markDoneBtn.textContent = "Mark as Done";
        els.markDoneBtn.disabled = !hasBriefContent;
      }
    }
  }

  function applyWorkspaceLockReadOnlyState() {
    const locked = isBriefImmutable();
    if (els.clientMessage) {
      els.clientMessage.readOnly = locked;
    }
    if (els.briefTitle) {
      els.briefTitle.readOnly = locked;
    }
    if (els.briefContent) {
      els.briefContent.readOnly = locked;
    }
    if (els.refineInstruction) {
      els.refineInstruction.readOnly = locked;
    }
    if (els.generateBtn) {
      els.generateBtn.disabled = locked;
    }
    if (els.refineBtn) {
      els.refineBtn.disabled = locked;
    }
    if (els.loadSampleBtn) {
      els.loadSampleBtn.disabled = locked;
    }
    if (els.loadBakerySampleBtn) {
      els.loadBakerySampleBtn.disabled = locked;
    }
  }

  function updateExportButtonsState() {
    const hasExportableBrief = Boolean(
      activeBriefKey ||
        lastExtraction ||
        (els.briefContent && els.briefContent.value.trim())
    );
    if (els.exportPdfBtn) {
      els.exportPdfBtn.disabled = !hasExportableBrief;
    }
    if (els.whatsappSummaryBtn) {
      els.whatsappSummaryBtn.disabled = !hasExportableBrief;
    }
  }

  function updateShareButtonState() {
    const hasShareableBrief = Boolean(
      lastExtraction || (els.briefContent && els.briefContent.value.trim())
    );

    updateActiveBriefStatusUI();
    updateExportButtonsState();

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

    if (isBriefDone() && !isClientLocked()) {
      const existingTimer = copyTimers.get(els.shareClientLinkBtn);
      if (existingTimer) {
        clearTimeout(existingTimer);
        copyTimers.delete(els.shareClientLinkBtn);
      }
      els.shareClientLinkBtn.disabled = true;
      els.shareClientLinkBtn.classList.remove("is-copied");
      els.shareClientLinkBtn.textContent = "Share Client Link";
      updateActiveBriefStatusUI();
      return;
    }

    els.shareClientLinkBtn.disabled = false;
    if (!copyTimers.has(els.shareClientLinkBtn)) {
      els.shareClientLinkBtn.classList.remove("is-copied");
      els.shareClientLinkBtn.textContent = "Share Client Link";
    }
    updateActiveBriefStatusUI();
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
      if (saved.activeBriefKey) activeBriefKey = saved.activeBriefKey;
      if (saved.activeBriefStatus) activeBriefStatus = saved.activeBriefStatus;
      if (saved.extractionPayload) {
        renderExtraction(saved.extractionPayload);
      }
      if (saved.forkAnalysis) {
        renderForks(saved.forkAnalysis);
      }
      applyWorkspaceLockReadOnlyState();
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
        activeBriefKey,
        activeBriefStatus,
      })
    );
  }

  function setStatus(message, tone = "default", actionLink = null) {
    els.statusBanner.textContent = message;
    if (actionLink && actionLink.href && actionLink.label) {
      const link = document.createElement("a");
      link.className = "status-action-link";
      link.href = actionLink.href;
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = actionLink.label;
      els.statusBanner.appendChild(link);
    }
    els.statusBanner.classList.remove("is-accent", "is-alert");
    if (tone === "accent") els.statusBanner.classList.add("is-accent");
    if (tone === "alert") els.statusBanner.classList.add("is-alert");
  }

  function setBusy(busy) {
    if (busy) {
      els.generateBtn.disabled = true;
      els.refineBtn.disabled = true;
      els.templateChips.forEach((chip) => {
        chip.disabled = true;
      });
    } else {
      els.templateChips.forEach((chip) => {
        chip.disabled = false;
      });
      applyWorkspaceLockReadOnlyState();
    }
  }

  function setBriefLoading(loading, message = "Extracting scope & grounding quotes...") {
    briefLoading = Boolean(loading);
    if (els.generateBtn) {
      els.generateBtn.classList.toggle("is-loading", briefLoading);
      els.generateBtn.setAttribute("aria-busy", String(briefLoading));
    }
    if (els.generateBtnLabel) {
      els.generateBtnLabel.textContent = briefLoading ? "Generating..." : "Generate Brief";
    }
    if (els.briefLoadingText) {
      els.briefLoadingText.textContent = message;
    }
    if (els.briefLoadingPanel) {
      els.briefLoadingPanel.hidden = !briefLoading;
      els.briefLoadingPanel.setAttribute("aria-busy", String(briefLoading));
    }
    if (els.tabPanelsWrap) {
      els.tabPanelsWrap.hidden = briefLoading;
    }
    setBusy(briefLoading);
  }

  function setRefineLoading(loading) {
    refineLoading = Boolean(loading);
    if (els.refineBtn) {
      els.refineBtn.classList.toggle("is-loading", refineLoading);
      els.refineBtn.setAttribute("aria-busy", String(refineLoading));
      els.refineBtn.disabled = refineLoading || isBriefImmutable();
    }
    if (els.refineBtnLabel) {
      els.refineBtnLabel.textContent = refineLoading ? "Refining..." : "Refine";
    }
    if (els.refineInstruction) {
      els.refineInstruction.readOnly = refineLoading || isBriefImmutable();
    }
    if (els.generateBtn) {
      els.generateBtn.disabled = refineLoading || briefLoading || isBriefImmutable();
    }
  }

  function setForksLoading(
    loading,
    message = "Comparing Lean, Typical, and Thorough builders for scope forks..."
  ) {
    forksLoading = Boolean(loading);
    if (forksLoading && confirmDeleteForkOpen) {
      deleteForkInFlight = false;
      closeConfirmDeleteForkModal({ restoreFocus: false });
    }
    if (els.forksLoadingText) {
      els.forksLoadingText.textContent = message;
    }
    if (els.forksLoadingSkeleton) {
      els.forksLoadingSkeleton.hidden = !forksLoading;
      els.forksLoadingSkeleton.setAttribute("aria-busy", String(forksLoading));
    }
    if (els.refreshForksBtn) {
      els.refreshForksBtn.classList.toggle("is-loading", forksLoading);
      els.refreshForksBtn.setAttribute("aria-busy", String(forksLoading));
      const refreshLabel =
        typeof els.refreshForksBtn.querySelector === "function"
          ? els.refreshForksBtn.querySelector(".btn-label")
          : null;
      if (refreshLabel) {
        refreshLabel.textContent = forksLoading ? "Re-running..." : "Re-run";
      }
    }
    if (forksLoading) {
      els.forksErrorBox.hidden = true;
      els.forksEmpty.hidden = true;
      els.forksPanelContent.hidden = true;
      if (els.refreshForksBtn) els.refreshForksBtn.disabled = true;
      if (els.addForkBtn) els.addForkBtn.disabled = true;
      if (els.appendForksBtn) els.appendForksBtn.disabled = true;
      if (els.retryForksBtn) els.retryForksBtn.disabled = true;
      if (els.hourlyRateInput) els.hourlyRateInput.readOnly = true;
      if (els.forksList && typeof els.forksList.querySelectorAll === "function") {
        els.forksList
          .querySelectorAll(".btn-edit-fork, .btn-delete-fork")
          .forEach((btn) => {
            btn.disabled = true;
          });
      }
    } else {
      const locked = isBriefImmutable();
      if (els.refreshForksBtn) els.refreshForksBtn.disabled = locked;
      if (els.addForkBtn) els.addForkBtn.disabled = locked;
      if (els.appendForksBtn) els.appendForksBtn.disabled = locked;
      if (els.retryForksBtn) els.retryForksBtn.disabled = false;
      if (els.hourlyRateInput) els.hourlyRateInput.readOnly = locked;
    }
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
    } else if (variant === "confirmed" && item.source === "refinement") {
      appendPill(head, "Confirmed via Refine", "is-blue");
      if (item.quote && item.quote_verified) {
        appendPill(head, "Quote grounded", "is-confirmed");
      }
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

    if (item.refinement_note) {
      const refNote = document.createElement("p");
      refNote.className = "extraction-item-refinement";
      refNote.textContent = `Refinement override: ${item.refinement_note}`;
      card.appendChild(refNote);
    }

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
    heading.textContent = `${title} (${validItems.length})`;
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
      (item) => item && (item.quote_verified !== false || item.source === "refinement")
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
        scheduleServerSync();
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
    renderSection("Missing", missing, "missing");

    els.gateSummary.innerHTML = "";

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
      const hrs = lockedShareData.locked_total_hours;
      const hrsText = hrs !== undefined && hrs !== null ? `${formatHours(hrs)} · ` : "";
      appendPill(
        els.gateSummary,
        `Client Locked · ${hrsText}${formatCurrency(lockedShareData.locked_total_cost)}`,
        "is-confirmed"
      );
    }

    const sourceForHighlight = payload.sanitized_text || els.clientMessage.value.trim();
    renderHighlightedSource(sourceForHighlight, confirmed, unclear);
    renderDeliverables(confirmed);
    renderQuestions(unclear, missing);

    els.checklistEmpty.hidden = !(els.deliverablesBox.hidden && els.questionsBox.hidden);

    els.extractionResults.hidden = els.gateSummary.children.length === 0;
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
        const metricsAEl = card.querySelector("[data-role='metrics-a']");
        const metricsBEl = card.querySelector("[data-role='metrics-b']");
        if (metricsAEl) {
          metricsAEl.textContent = `${formatHours(hoursA)} · ${formatCurrency(fork.option_a.cost)}`;
        }
        if (metricsBEl) {
          metricsBEl.textContent = `${formatHours(hoursB)} · ${formatCurrency(fork.option_b.cost)}`;
        }
        if (typeof card._refreshPreview === "function") {
          card._refreshPreview();
        }
      }
    });
  }

  async function persistForksToServer() {
    if (isBriefImmutable() || !forkAnalysis || !canEditForks()) return null;
    if (!activeBriefKey) {
      return persistCurrentBriefToServer();
    }
    try {
      const response = await fetch(`/api/briefs/${encodeURIComponent(activeBriefKey)}/forks`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          forks: forkAnalysis.forks || [],
          hourly_rate: getHourlyRate(),
          domain: forkAnalysis.domain || selectedTemplateDomain || "digital_web",
        }),
      });
      const data = await response.json();
      if (response.status === 403) {
        if (data.billing) {
          billingStatus = data.billing;
          renderBillingUI();
        }
        openPricingModal(
          data.error || "Upgrade to Pro (₹199/mo) to edit or add custom forks inline."
        );
        return null;
      }
      if (response.status === 409) {
        setStatus(
          data.error || "Client choices are already locked — fork edits could not be saved.",
          "alert"
        );
        syncShareStatus();
        refreshWorkspaceBriefs();
        return null;
      }
      if (!response.ok) return null;
      if (data.brief && data.brief.share_data) {
        lockedShareData = data.brief.share_data;
      }
      if (data.brief && Array.isArray(data.briefs)) {
        workspaceBriefs = data.briefs;
        renderManageClients();
      }
      if (data.billing) {
        billingStatus = data.billing;
        renderBillingUI();
      }
      return data.brief || null;
    } catch {
      return null;
    }
  }

  function openConfirmDeleteForkModal(fork, triggerEl) {
    if (!fork || forksLoading || briefLoading) return;
    if (isBriefImmutable()) {
      editingForkSlots.clear();
      if (forkAnalysis) renderForks(forkAnalysis);
      applyWorkspaceLockReadOnlyState();
      setStatus(
        isBriefDone()
          ? "This brief is marked as Done (read-only) — forks cannot be deleted."
          : "Client choices are already locked — forks cannot be deleted.",
        "alert"
      );
      return;
    }
    if (!canEditForks()) {
      const msg = "Upgrade to Pro (₹199/mo) to edit or delete scope forks.";
      setStatus(msg, "alert");
      openPricingModal(msg);
      return;
    }
    if (!els.confirmDeleteForkModal) return;

    const forkTitle = (fork.title || fork.slot_label || "Scope Fork").trim();
    const optALabel = (fork.option_a && fork.option_a.label) || "Option A";
    const optBLabel = (fork.option_b && fork.option_b.label) || "Option B";
    pendingDeleteFork = {
      slot: fork.slot,
      title: forkTitle,
      optionALabel: optALabel,
      optionBLabel: optBLabel,
      triggerEl: triggerEl || null,
    };

    if (els.confirmDeleteForkTarget) {
      els.confirmDeleteForkTarget.innerHTML = "";
      const titleLine = document.createElement("strong");
      titleLine.textContent = forkTitle;
      const optionsLine = document.createElement("span");
      optionsLine.className = "confirm-modal-target-sub";
      optionsLine.textContent = `Option A: ${optALabel}  ·  Option B: ${optBLabel}`;
      els.confirmDeleteForkTarget.append(titleLine, optionsLine);
    }

    if (els.confirmDeleteForkMessage) {
      els.confirmDeleteForkMessage.textContent = shareSlug
        ? "Deleting this fork removes it from your workspace and updates the shared client link immediately."
        : "Deleting this fork removes it from your workspace and updates the shared client link if already sent.";
    }

    deleteForkInFlight = false;
    if (els.confirmDeleteForkCancelBtn) {
      els.confirmDeleteForkCancelBtn.disabled = false;
    }
    if (els.confirmDeleteForkSubmitBtn) {
      els.confirmDeleteForkSubmitBtn.disabled = false;
      els.confirmDeleteForkSubmitBtn.textContent = "Delete Fork";
    }

    confirmDeleteForkOpen = true;
    els.confirmDeleteForkModal.hidden = false;
    if (els.confirmDeleteForkCancelBtn) {
      els.confirmDeleteForkCancelBtn.focus();
    } else if (els.confirmDeleteForkSubmitBtn) {
      els.confirmDeleteForkSubmitBtn.focus();
    }
  }

  function closeConfirmDeleteForkModal(options = { restoreFocus: true }) {
    if (deleteForkInFlight) return;
    if (!els.confirmDeleteForkModal) return;
    const triggerEl = pendingDeleteFork ? pendingDeleteFork.triggerEl : null;
    confirmDeleteForkOpen = false;
    els.confirmDeleteForkModal.hidden = true;
    pendingDeleteFork = null;
    if (options && options.restoreFocus !== false) {
      if (triggerEl && document.contains(triggerEl)) {
        triggerEl.focus();
      } else if (els.addForkBtn && !els.addForkBtn.disabled) {
        els.addForkBtn.focus();
      }
    }
  }

  async function confirmDeleteFork() {
    if (!pendingDeleteFork || deleteForkInFlight) return;
    if (isBriefImmutable()) {
      deleteForkInFlight = false;
      closeConfirmDeleteForkModal({ restoreFocus: false });
      editingForkSlots.clear();
      if (forkAnalysis) renderForks(forkAnalysis);
      applyWorkspaceLockReadOnlyState();
      setStatus(
        isBriefDone()
          ? "This brief is marked as Done (read-only) — forks cannot be deleted."
          : "Client choices are already locked — forks cannot be deleted.",
        "alert"
      );
      return;
    }
    if (!forkAnalysis || !Array.isArray(forkAnalysis.forks)) {
      closeConfirmDeleteForkModal({ restoreFocus: false });
      return;
    }

    const targetSlot = pendingDeleteFork.slot;
    const deletedTitle = pendingDeleteFork.title;
    const targetIndex = forkAnalysis.forks.findIndex((item) => item && item.slot === targetSlot);
    if (targetIndex === -1) {
      closeConfirmDeleteForkModal({ restoreFocus: false });
      return;
    }

    if (forksPersistTimer) {
      clearTimeout(forksPersistTimer);
      forksPersistTimer = null;
    }
    if (persistTimer) {
      clearTimeout(persistTimer);
      persistTimer = null;
    }

    const nextForks = forkAnalysis.forks
      .filter((_, idx) => idx !== targetIndex)
      .map((item, idx) => ({ ...item, rank: idx + 1 }));

    deleteForkInFlight = true;
    if (els.confirmDeleteForkSubmitBtn) {
      els.confirmDeleteForkSubmitBtn.disabled = true;
      els.confirmDeleteForkSubmitBtn.textContent = "Deleting...";
    }
    if (els.confirmDeleteForkCancelBtn) {
      els.confirmDeleteForkCancelBtn.disabled = true;
    }

    try {
      if (activeBriefKey) {
        const response = await fetch(
          `/api/briefs/${encodeURIComponent(activeBriefKey)}/forks`,
          {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              forks: nextForks,
              hourly_rate: getHourlyRate(),
              domain: forkAnalysis.domain || selectedTemplateDomain || "digital_web",
            }),
          }
        );
        const data = await response.json().catch(() => ({}));

        if (response.status === 403) {
          if (data.billing) {
            billingStatus = data.billing;
            renderBillingUI();
          }
          deleteForkInFlight = false;
          closeConfirmDeleteForkModal({ restoreFocus: true });
          const msg = data.error || "Upgrade to Pro (₹199/mo) to delete scope forks.";
          setStatus(msg, "alert");
          openPricingModal(msg);
          return;
        }
        if (response.status === 409) {
          deleteForkInFlight = false;
          closeConfirmDeleteForkModal({ restoreFocus: false });
          editingForkSlots.clear();
          await syncShareStatus();
          await refreshWorkspaceBriefs();
          setStatus(
            data.error || "Client choices are already locked — forks cannot be deleted.",
            "alert"
          );
          return;
        }
        if (!response.ok) {
          throw new Error(data.error || `Delete failed (${response.status})`);
        }

        if (data.brief && data.brief.fork_analysis) {
          forkAnalysis = data.brief.fork_analysis;
        } else {
          forkAnalysis.forks = nextForks;
        }
        if (data.brief && data.brief.share_data) {
          lockedShareData = data.brief.share_data;
        }
        if (Array.isArray(data.briefs)) {
          workspaceBriefs = data.briefs;
          renderManageClients();
        }
        if (data.billing) {
          billingStatus = data.billing;
          renderBillingUI();
        }
      } else {
        forkAnalysis.forks = nextForks;
      }

      editingForkSlots.delete(targetSlot);
      delete previewSides[targetSlot];
      renderForks(forkAnalysis);
      updateShareButtonState();
      saveDraft();
      if (!activeBriefKey) {
        await persistCurrentBriefToServer();
      }

      deleteForkInFlight = false;
      closeConfirmDeleteForkModal({ restoreFocus: false });
      const firstEditBtn = els.forksList && els.forksList.querySelector(".btn-edit-fork");
      if (firstEditBtn) {
        firstEditBtn.focus();
      } else if (els.addForkBtn && !els.addForkBtn.disabled) {
        els.addForkBtn.focus();
      }
      setStatus(
        shareSlug
          ? `Deleted "${deletedTitle}" and synced the shared client link.`
          : `Deleted "${deletedTitle}".`,
        "accent"
      );
    } catch (err) {
      deleteForkInFlight = false;
      closeConfirmDeleteForkModal({ restoreFocus: true });
      setStatus(`Unable to delete fork: ${err.message}`, "alert");
    } finally {
      deleteForkInFlight = false;
      if (els.confirmDeleteForkCancelBtn) {
        els.confirmDeleteForkCancelBtn.disabled = false;
      }
      if (els.confirmDeleteForkSubmitBtn) {
        els.confirmDeleteForkSubmitBtn.disabled = false;
        els.confirmDeleteForkSubmitBtn.textContent = "Delete Fork";
      }
    }
  }

  function scheduleForksServerSync() {
    if (isBriefImmutable() || !canEditForks()) return;
    if (forksPersistTimer) clearTimeout(forksPersistTimer);
    forksPersistTimer = setTimeout(() => {
      forksPersistTimer = null;
      persistForksToServer();
    }, 450);
  }

  function handleAddFork() {
    if (isBriefImmutable() || forksLoading || briefLoading) return;
    if (!canEditForks()) {
      const msg = "Upgrade to Pro (₹199/mo) to add or edit custom forks inline.";
      setStatus(msg, "alert");
      openPricingModal(msg);
      return;
    }
    if (!forkAnalysis) {
      forkAnalysis = {
        domain: selectedTemplateDomain || "digital_web",
        hourly_rate: getHourlyRate(),
        forks: [],
        unstated_consensus_missing: [],
        remaining_unresolved_items: [],
        filtered_noise_slots: [],
        fallback_mode: "none",
      };
    }
    if (!Array.isArray(forkAnalysis.forks)) {
      forkAnalysis.forks = [];
    }
    const idx = forkAnalysis.forks.length + 1;
    const rate = getHourlyRate();
    const slot = `custom_fork_${Date.now().toString(36)}_${idx}`;
    forkAnalysis.forks.push({
      rank: idx,
      slot,
      slot_label: `Custom Scope Option ${idx}`,
      title: `Custom Scope Option ${idx}`,
      included: true,
      option_a: {
        option: "option_a",
        label: "Lean Option A",
        description: "",
        hours: 2,
        cost: Math.round(2 * rate * 100) / 100,
        builders: [],
      },
      option_b: {
        option: "option_b",
        label: "Expanded Option B",
        description: "",
        hours: 5,
        cost: Math.round(5 * rate * 100) / 100,
        builders: [],
      },
      hours_swing: 3,
      cost_swing: Math.round(3 * rate * 100) / 100,
    });
    editingForkSlots.add(slot);
    renderForks(forkAnalysis);
    saveDraft();
    persistForksToServer();
    setStatus("Added custom fork card.", "accent");
    const lastCard = els.forksList.lastElementChild;
    const titleField = lastCard && lastCard.querySelector(".fork-title-input");
    if (titleField) {
      titleField.focus();
      titleField.select();
    }
  }

  function renderForks(analysis) {
    const isLocked = isBriefImmutable();
    const proUnlocked = canEditForks();
    els.hourlyRateInput.readOnly = isLocked;
    if (isLocked) {
      els.hourlyRateInput.setAttribute("aria-readonly", "true");
    } else {
      els.hourlyRateInput.removeAttribute("aria-readonly");
    }
    els.refreshForksBtn.disabled = isLocked;
    if (els.addForkBtn) {
      els.addForkBtn.disabled = isLocked;
    }

    els.forksErrorBox.hidden = true;
    if (!analysis) {
      forkAnalysis = null;
      els.forksEmpty.hidden = false;
      els.forksEmpty.textContent =
        "Generate a brief to compare Lean, Typical, and Thorough builders and rank top scope forks.";
      els.forksPanelContent.hidden = true;
      els.forksList.innerHTML = "";
      els.forksMissingNote.hidden = true;
      if (els.forksStaleBanner) els.forksStaleBanner.hidden = true;
      if (els.forksTabStaleDot) els.forksTabStaleDot.hidden = true;
      return;
    }

    forkAnalysis = analysis;
    const forksAreStale = Boolean(!isLocked && analysis.is_stale);
    if (els.forksStaleBanner) {
      els.forksStaleBanner.hidden = !forksAreStale;
    }
    if (els.forksTabStaleDot) {
      els.forksTabStaleDot.hidden = !forksAreStale;
    }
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
      noneMsg.textContent = "All builders aligned across the 10 slots—no major scope forks detected. Use + Add Fork to create one manually.";
      els.forksList.appendChild(noneMsg);
    } else {
      forks.forEach((fork, forkIndex) => {
        const lockedPick =
          lockedShareData && lockedShareData.locked_choices
            ? lockedShareData.locked_choices[fork.slot]
            : null;
        if (!previewSides[fork.slot]) {
          previewSides[fork.slot] = lockedPick === "option_b" ? "b" : "a";
        } else if (lockedPick) {
          previewSides[fork.slot] = lockedPick === "option_b" ? "b" : "a";
        }

        const isEditing = !isLocked && proUnlocked && editingForkSlots.has(fork.slot);

        const card = document.createElement("div");
        card.className =
          "fork-card" +
          (fork.included === false ? " is-excluded" : "") +
          (isEditing ? " is-editing" : "");

        const head = document.createElement("div");
        head.className = "fork-card-head";

        const titleGroup = document.createElement("div");
        titleGroup.className = "fork-title-group";
        const currentTitle = fork.title || fork.slot_label || `Scope Fork ${forkIndex + 1}`;
        if (isEditing) {
          const titleInput = document.createElement("input");
          titleInput.type = "text";
          titleInput.className = "input fork-title-input";
          titleInput.value = currentTitle;
          titleInput.setAttribute("aria-label", `Fork title: ${currentTitle}`);
          titleInput.addEventListener("click", (e) => e.stopPropagation());
          titleInput.addEventListener("input", () => {
            fork.title = titleInput.value;
            fork.slot_label = titleInput.value;
            refreshPreview();
            saveDraft();
            scheduleForksServerSync();
          });
          titleInput.addEventListener("change", () => {
            fork.title = titleInput.value.trim() || `Scope Fork ${forkIndex + 1}`;
            fork.slot_label = fork.title;
            titleInput.value = fork.title;
            refreshPreview();
            saveDraft();
            persistForksToServer();
          });
          titleGroup.appendChild(titleInput);
        } else {
          const titleText = document.createElement("span");
          titleText.className = "fork-title-text";
          titleText.textContent = currentTitle;
          titleGroup.appendChild(titleText);
        }
        head.appendChild(titleGroup);

        const previewContainer = document.createElement("div");
        previewContainer.className = "fork-preview-slot";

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
            scheduleForksServerSync();
          });
          includeLabel.append(includeBox, document.createTextNode("Include"));
          controls.appendChild(includeLabel);

          if (isEditing) {
            const deleteBtn = document.createElement("button");
            deleteBtn.type = "button";
            deleteBtn.className = "btn btn-subtle btn-compact btn-delete-fork";
            deleteBtn.textContent = "Delete";
            deleteBtn.addEventListener("click", (e) => {
              e.stopPropagation();
              openConfirmDeleteForkModal(fork, deleteBtn);
            });
            controls.appendChild(deleteBtn);

            const doneBtn = document.createElement("button");
            doneBtn.type = "button";
            doneBtn.className = "btn btn-primary btn-compact btn-done-fork";
            doneBtn.textContent = "Done";
            doneBtn.addEventListener("click", (e) => {
              e.stopPropagation();
              fork.title = (fork.title || fork.slot_label || "").trim() || `Scope Fork ${forkIndex + 1}`;
              fork.slot_label = fork.title;
              fork.option_a.label = (fork.option_a.label || "").trim() || "Lean Option A";
              fork.option_b.label = (fork.option_b.label || "").trim() || "Expanded Option B";
              fork.option_a.description = (fork.option_a.description || "").trim();
              fork.option_b.description = (fork.option_b.description || "").trim();
              editingForkSlots.delete(fork.slot);
              renderForks(forkAnalysis);
              saveDraft();
              persistForksToServer();
            });
            controls.appendChild(doneBtn);
          } else {
            const editBtn = document.createElement("button");
            editBtn.type = "button";
            editBtn.className = "btn btn-subtle btn-compact btn-edit-fork";
            editBtn.textContent = "Edit";
            editBtn.addEventListener("click", (e) => {
              e.stopPropagation();
              if (!proUnlocked) {
                const msg = "Upgrade to Pro (₹199/mo) to edit or customize scope forks inline.";
                setStatus(msg, "alert");
                openPricingModal(msg);
                return;
              }
              editingForkSlots.add(fork.slot);
              renderForks(forkAnalysis);
              const targetCard = els.forksList.children[forkIndex];
              const targetInput = targetCard && targetCard.querySelector(".fork-title-input");
              if (targetInput) {
                targetInput.focus();
              }
            });
            controls.appendChild(editBtn);
          }

          head.appendChild(controls);
        }

        card.appendChild(head);

        const grid = document.createElement("div");
        grid.className = "fork-options-grid";

        const refreshPreview = () => {
          if (window.BriefReadyPreviews) {
            const renderFn =
              window.BriefReadyPreviews.renderCompactPreview ||
              window.BriefReadyPreviews.renderPreview;
            renderFn(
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
          const isClientNotChosen = Boolean(lockedPick && !isClientChosen);
          const box = document.createElement("div");
          box.className =
            `fork-option-box ${cssClass}` +
            (previewSides[fork.slot] === sideKey ? " is-previewing" : "") +
            (isClientChosen ? " is-client-chosen" : "") +
            (isClientNotChosen ? " is-client-not-chosen" : "");
          box.dataset.side = sideKey;
          box.style.cursor = isEditing ? "default" : "pointer";

          if (isEditing) {
            const top = document.createElement("div");
            top.className = "fork-option-top";
            const labelInput = document.createElement("input");
            labelInput.type = "text";
            labelInput.className = "input fork-option-label-input";
            labelInput.value = optObj.label || "";
            labelInput.placeholder = sideKey === "a" ? "Option A label" : "Option B label";
            labelInput.addEventListener("click", (e) => e.stopPropagation());
            labelInput.addEventListener("input", () => {
              optObj.label = labelInput.value;
              refreshPreview();
              saveDraft();
              scheduleForksServerSync();
            });
            labelInput.addEventListener("change", () => {
              optObj.label = labelInput.value.trim() || (sideKey === "a" ? "Lean Option A" : "Expanded Option B");
              labelInput.value = optObj.label;
              refreshPreview();
              saveDraft();
              persistForksToServer();
            });
            const costSpan = document.createElement("span");
            costSpan.className = "fork-option-cost";
            costSpan.dataset.role = sideKey === "a" ? "cost-a" : "cost-b";
            top.append(labelInput, costSpan);

            const descInput = document.createElement("input");
            descInput.type = "text";
            descInput.className = "input fork-option-desc-input";
            descInput.value = optObj.description || "";
            descInput.placeholder = "Description / preview note (shown on share & exports)...";
            descInput.addEventListener("click", (e) => e.stopPropagation());
            descInput.addEventListener("input", () => {
              optObj.description = descInput.value;
              refreshPreview();
              saveDraft();
              scheduleForksServerSync();
            });
            descInput.addEventListener("change", () => {
              optObj.description = descInput.value.trim();
              descInput.value = optObj.description;
              refreshPreview();
              saveDraft();
              persistForksToServer();
            });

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
            hoursInput.addEventListener("click", (e) => e.stopPropagation());
            hoursInput.addEventListener("input", () => {
              optObj.hours = Math.max(0, Number(hoursInput.value) || 0);
              recalculateForkTotals();
              saveDraft();
              scheduleForksServerSync();
            });
            hoursInput.addEventListener("change", () => {
              persistForksToServer();
            });
            hoursLabel.appendChild(hoursInput);
            effortRow.appendChild(hoursLabel);
            box.append(top, descInput, effortRow);
          } else {
            const top = document.createElement("div");
            top.className = "fork-option-top";

            const labelText = document.createElement("span");
            labelText.className = "fork-option-label-text";
            labelText.textContent = optObj.label || (sideKey === "a" ? "Option A" : "Option B");

            const metricsSpan = document.createElement("span");
            metricsSpan.className = "fork-option-cost";
            metricsSpan.dataset.role = sideKey === "a" ? "metrics-a" : "metrics-b";
            const hrs = Math.max(0, Number(optObj.hours) || 0);
            const rate = getHourlyRate();
            const cost = Math.round(hrs * rate * 100) / 100;
            metricsSpan.textContent = `${formatHours(hrs)} · ${formatCurrency(cost)}`;

            top.append(labelText, metricsSpan);
            box.appendChild(top);

            if ((optObj.description || "").trim()) {
              const descP = document.createElement("p");
              descP.className = "fork-option-desc-text";
              descP.textContent = optObj.description.trim();
              box.appendChild(descP);
            }

            if (isClientChosen || isClientNotChosen) {
              const statusRow = document.createElement("div");
              statusRow.className = "fork-option-effort";
              const tag = document.createElement("span");
              tag.className = isClientChosen ? "fork-chosen-tag" : "fork-not-chosen-tag";
              tag.textContent = isClientChosen ? "Chosen" : "Not chosen";
              statusRow.appendChild(tag);
              box.appendChild(statusRow);
            }

            box.addEventListener("click", () => {
              previewSides[fork.slot] = sideKey;
              updatePreviewSelection();
            });
          }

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
    const requestId = ++forksRequestSeq;
    setForksLoading(
      true,
      bypassCache
        ? "Re-running Lean, Typical, and Thorough scope builders..."
        : "Comparing Lean, Typical, and Thorough builders for scope forks..."
    );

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
          template_id: isStudioPlan() ? selectedTemplateId : null,
          refinement_revision: (extractionPayload && extractionPayload.refinement_revision) || 0,
          bypass_cache: bypassCache,
        }),
      });
      const data = await response.json();
      if (requestId !== forksRequestSeq) return;
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }
      data.is_stale = false;
      setForksLoading(false);
      renderForks(data);
      saveDraft();
      await persistCurrentBriefToServer();
      if (bypassCache) {
        setStatus("Scope forks updated.", "accent");
      }
    } catch (err) {
      if (requestId !== forksRequestSeq) return;
      const friendlyMsg = formatForkErrorMessage(err.message);
      setForksLoading(false);
      els.forksEmpty.hidden = true;
      els.forksErrorText.textContent = friendlyMsg;
      els.forksErrorBox.hidden = false;
      els.forksPanelContent.hidden = true;
      setStatus(`Unable to generate scope forks: ${friendlyMsg}`, "alert");
    }
  }

  async function handleGenerate() {
    if (briefLoading) return;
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

    if (!activeBriefKey && billingStatus && billingStatus.quota_exceeded) {
      const msg =
        "Starter plan limit reached (3/3 briefs used this month). Upgrade to Pro (₹199/mo) for unlimited briefs.";
      setStatus(msg, "alert");
      openPricingModal(msg);
      return;
    }

    setBriefLoading(true, "Extracting scope & grounding quotes...");
    setStatus("Extracting scope & grounding quotes...", "accent");

    try {
      const response = await fetch("/api/extract", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message,
          brief_key: activeBriefKey,
          template_id: isStudioPlan() ? selectedTemplateId : null,
        }),
      });
      const data = await response.json();
      if (response.status === 402 || data.code === "QUOTA_EXCEEDED") {
        if (data.billing) {
          billingStatus = data.billing;
          renderBillingUI();
        }
        const quotaMsg =
          data.error ||
          "Starter plan limit reached (3/3 briefs used this month). Upgrade to Pro (₹199/mo).";
        setStatus(quotaMsg, "alert");
        openPricingModal(quotaMsg);
        return;
      }
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }

      checkedDeliverables = {};
      stopShareLockPolling();
      shareSlug = null;
      lockedShareData = null;
      activeBriefStatus = "draft";
      Object.keys(previewSides).forEach((key) => {
        delete previewSides[key];
      });
      setBriefLoading(false);
      applyWorkspaceLockReadOnlyState();
      updateShareButtonState();
      els.briefTitle.value = data.project_title || "Client Project Brief";
      els.briefContent.value = toPlainBriefText(data.brief_markdown || "");
      renderExtraction(data);
      updateShareButtonState();
      activateTab("breakdown");
      saveDraft();
      await persistCurrentBriefToServer();

      const maskNote =
        data.guard && (data.guard.emails_masked || data.guard.phones_masked)
          ? ` Masked ${data.guard.emails_masked} email(s) & ${data.guard.phones_masked} phone(s).`
          : "";
      setStatus(`Brief ready.${maskNote}`);

      runForkAnalysis(data);
    } catch (err) {
      setStatus(`Unable to extract brief: ${err.message}`, "alert");
    } finally {
      if (briefLoading) {
        setBriefLoading(false);
      }
    }
  }

  async function handleRefine() {
    if (refineLoading || briefLoading || isBriefImmutable()) return;
    const instruction = els.refineInstruction.value.trim();
    const currentBrief = els.briefContent.value.trim();
    if (!currentBrief && !(lastExtraction && lastExtraction.extraction)) {
      setStatus("Generate or paste a brief draft before refining.", "alert");
      return;
    }
    if (!instruction) {
      setStatus("Enter a refinement note (e.g., 'Shorten timeline to 2 weeks').", "alert");
      els.refineInstruction.focus();
      return;
    }

    if (persistTimer) {
      clearTimeout(persistTimer);
      persistTimer = null;
    }
    if (forksPersistTimer) {
      clearTimeout(forksPersistTimer);
      forksPersistTimer = null;
    }

    setRefineLoading(true);
    setStatus("Refining scope & updating items...", "accent");

    try {
      const response = await fetch("/api/brief", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: instruction,
          parent_content: currentBrief,
          branch_label: "Client Scope Refinement",
          brief_key: activeBriefKey,
          project_title: els.briefTitle.value.trim() || "Client Project Brief",
          sanitized_text:
            (lastExtraction && lastExtraction.sanitized_text) ||
            els.clientMessage.value.trim(),
          extraction: lastExtraction ? lastExtraction.extraction : null,
          refinement_revision: (lastExtraction && lastExtraction.refinement_revision) || 0,
          template_id: isStudioPlan() ? selectedTemplateId : null,
          hourly_rate: getHourlyRate(),
        }),
      });
      const data = await response.json();
      if (response.status === 409 || data.code === "BRIEF_IMMUTABLE") {
        await syncShareStatus();
        await refreshWorkspaceBriefs();
        throw new Error(data.error || "Cannot refine a locked or completed brief.");
      }
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }

      els.briefContent.value = toPlainBriefText(data.content || data.brief_markdown || "");
      els.refineInstruction.value = "";
      if (data.extraction_payload) {
        renderExtraction(data.extraction_payload);
      }
      if (forkAnalysis) {
        forkAnalysis = { ...forkAnalysis, is_stale: true };
        renderForks(forkAnalysis);
      }
      if (data.brief && data.brief.brief_key) {
        activeBriefKey = data.brief.brief_key;
        activeBriefStatus = data.brief.status || activeBriefStatus;
        if (Array.isArray(data.briefs)) {
          workspaceBriefs = data.briefs;
          renderManageClients();
        }
        updateShareButtonState();
        saveDraft();
      } else {
        updateShareButtonState();
        saveDraft();
        await persistCurrentBriefToServer();
      }
      setStatus(
        data.extraction_payload
          ? "Brief & scope items updated."
          : "Brief updated.",
        "accent"
      );
    } catch (err) {
      setStatus(`Unable to refine brief: ${err.message}`, "alert");
    } finally {
      setRefineLoading(false);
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
        if (confirmDeleteForkOpen) {
          deleteForkInFlight = false;
          closeConfirmDeleteForkModal({ restoreFocus: false });
        }
      }
      if (changed) {
        if (lastExtraction) {
          renderExtraction(lastExtraction);
        }
        if (forkAnalysis) {
          renderForks(forkAnalysis);
        }
        applyWorkspaceLockReadOnlyState();
        updateShareButtonState();
        saveDraft();
        refreshWorkspaceBriefs();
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
        "Client choices are already locked for this brief. Open Workspace → + New Client Brief to start a new request.",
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
          brief_key: activeBriefKey,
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
          domain: (forkAnalysis && forkAnalysis.domain) || selectedTemplateDomain || "digital_web",
          brief_draft: els.briefContent.value.trim(),
        }),
      });
      const data = await response.json();
      if (response.status === 409 && data.share) {
        lockedShareData = data.share;
        stopShareLockPolling();
        if (lastExtraction) renderExtraction(lastExtraction);
        if (forkAnalysis) renderForks(forkAnalysis);
        applyWorkspaceLockReadOnlyState();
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
      if (activeBriefStatus !== "done") {
        activeBriefStatus = "sent";
      }
      if (data.brief && data.brief.brief_key) {
        activeBriefKey = data.brief.brief_key;
        activeBriefStatus = data.brief.status || activeBriefStatus;
      }
      saveDraft();
      startShareLockPolling();
      refreshWorkspaceBriefs();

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

  function hasPaidExportPlan() {
    const tier = (billingStatus && billingStatus.plan_tier) || "starter";
    return tier === "pro" || tier === "studio";
  }

  function parseFilenameFromHeader(disposition) {
    if (!disposition) return "briefready-scope-agreement.pdf";
    const match = disposition.match(/filename="?([^"]+)"?/i);
    return match && match[1] ? match[1] : "briefready-scope-agreement.pdf";
  }

  async function ensureBriefSavedForExport() {
    if (activeBriefKey) return activeBriefKey;
    const saved = await persistCurrentBriefToServer();
    if (saved && saved.brief_key) {
      return saved.brief_key;
    }
    return activeBriefKey;
  }

  async function handleExportPdf() {
    if (!hasPaidExportPlan()) {
      openPricingModal(
        "Export PDF unlocks on Pro (₹199/mo). Upgrade below to download Branded PDF Scope Agreements."
      );
      return;
    }
    if (!els.exportPdfBtn) return;
    els.exportPdfBtn.disabled = true;
    const prevText = els.exportPdfBtn.textContent;
    els.exportPdfBtn.textContent = "Exporting...";

    try {
      const briefKey = await ensureBriefSavedForExport();
      if (!briefKey) {
        throw new Error("Generate or enter a brief before exporting PDF.");
      }
      const response = await fetch(
        `/api/briefs/${encodeURIComponent(briefKey)}/export/pdf`
      );
      if (response.status === 403) {
        const errData = await response.json().catch(() => ({}));
        if (errData.billing) {
          billingStatus = errData.billing;
          renderBillingUI();
        }
        openPricingModal(
          errData.error || "Upgrade to Pro (₹199/mo) to export Branded PDFs."
        );
        return;
      }
      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.error || `PDF export failed (${response.status})`);
      }

      const blob = await response.blob();
      const filename = parseFilenameFromHeader(
        response.headers.get("Content-Disposition")
      );
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setStatus(`Downloaded Branded PDF Scope Agreement (${filename}).`, "accent");
    } catch (err) {
      setStatus(`Unable to export PDF: ${err.message}`, "alert");
    } finally {
      els.exportPdfBtn.textContent = prevText;
      updateExportButtonsState();
    }
  }

  async function handleWhatsappSummary() {
    if (!hasPaidExportPlan()) {
      openPricingModal(
        "WhatsApp Summary unlocks on Pro (₹199/mo). Upgrade below to copy formatted WhatsApp summaries."
      );
      return;
    }
    if (!els.whatsappSummaryBtn) return;
    els.whatsappSummaryBtn.disabled = true;

    try {
      const briefKey = await ensureBriefSavedForExport();
      if (!briefKey) {
        throw new Error("Generate or enter a brief before exporting a WhatsApp summary.");
      }
      const response = await fetch(
        `/api/briefs/${encodeURIComponent(briefKey)}/export/whatsapp`
      );
      const data = await response.json();
      if (response.status === 403) {
        if (data.billing) {
          billingStatus = data.billing;
          renderBillingUI();
        }
        openPricingModal(
          data.error || "Upgrade to Pro (₹199/mo) to export WhatsApp summaries."
        );
        return;
      }
      if (!response.ok) {
        throw new Error(data.error || `WhatsApp summary failed (${response.status})`);
      }

      await copyWithFeedback(
        els.whatsappSummaryBtn,
        "WhatsApp Summary",
        data.summary || ""
      );
      setStatus(
        "WhatsApp summary copied!",
        "accent",
        data.wa_me_url
          ? { href: data.wa_me_url, label: "Open in WhatsApp" }
          : null
      );
    } catch (err) {
      setStatus(`Unable to build WhatsApp summary: ${err.message}`, "alert");
    } finally {
      updateExportButtonsState();
    }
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

  function resetWorkspaceForNewBrief(statusMessage = "Cleared workspace.") {
    if (persistTimer) {
      clearTimeout(persistTimer);
      persistTimer = null;
    }
    if (forksPersistTimer) {
      clearTimeout(forksPersistTimer);
      forksPersistTimer = null;
    }
    selectedTemplateId = null;
    selectedTemplateDomain = null;
    if (els.clientMessage && DEFAULT_MESSAGE_PLACEHOLDER) {
      els.clientMessage.placeholder = DEFAULT_MESSAGE_PLACEHOLDER;
    }
    els.clientMessage.value = "";
    els.briefTitle.value = "";
    els.briefContent.value = "";
    els.refineInstruction.value = "";
    checkedDeliverables = {};
    stopShareLockPolling();
    shareSlug = null;
    lockedShareData = null;
    activeBriefKey = null;
    activeBriefStatus = null;
    Object.keys(previewSides).forEach((key) => {
      delete previewSides[key];
    });
    editingForkSlots.clear();
    forksRequestSeq += 1;
    setForksLoading(false);
    if (confirmDeleteForkOpen) {
      deleteForkInFlight = false;
      closeConfirmDeleteForkModal({ restoreFocus: false });
    }
    renderExtraction(null);
    renderForks(null);
    renderTemplateSelectorUI();
    applyWorkspaceLockReadOnlyState();
    updateShareButtonState();
    renderManageClients();
    activateTab("draft");
    updateCharCounter();
    localStorage.removeItem(STORAGE_KEY);
    setStatus(statusMessage);
  }

  els.hourlyRateInput.addEventListener("input", () => {
    if (isBriefImmutable()) return;
    recalculateForkTotals();
    saveDraft();
    if (canEditForks() && activeBriefKey) {
      scheduleForksServerSync();
    } else {
      scheduleServerSync();
    }
  });

  if (els.addForkBtn) {
    els.addForkBtn.addEventListener("click", handleAddFork);
  }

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

  if (els.rerunStaleForksBtn) {
    els.rerunStaleForksBtn.addEventListener("click", () => {
      if (lastExtraction && !isBriefImmutable()) {
        runForkAnalysis(lastExtraction, { bypassCache: true });
      }
    });
  }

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
        const forkTitle = f.title || f.slot_label || f.slot || "Scope Option";
        forkLines.push(
          `• #${f.rank} ${forkTitle}: Option A (${f.option_a.label}, ${formatHours(f.option_a.hours)} / ${formatCurrency(f.option_a.cost)}) vs. Option B (${f.option_b.label}, ${formatHours(f.option_b.hours)} / ${formatCurrency(f.option_b.cost)}) — Swing +${formatHours(f.hours_swing)} (+${formatCurrency(f.cost_swing)})`
        );
      });
      els.briefContent.value = base ? `${base}\n\n${forkLines.join("\n")}` : forkLines.join("\n");
    }
    updateShareButtonState();
    saveDraft();
    scheduleServerSync();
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

  function getBriefStatusMeta(status) {
    if (status === "done") {
      return { text: "Done", modifier: "is-confirmed" };
    }
    if (status === "locked") {
      return { text: "Client Locked", modifier: "is-confirmed" };
    }
    if (status === "sent") {
      return { text: "Sent to Client", modifier: "is-amber" };
    }
    return { text: "Draft", modifier: "is-peach" };
  }

  function formatBriefPricingSummary(brief) {
    const summary = brief && brief.pricing_summary;
    if (!summary) {
      return "Scope draft";
    }
    const minH = formatHours(summary.min_hours);
    const maxH = formatHours(summary.max_hours);
    const minC = formatCurrency(summary.min_cost);
    const maxC = formatCurrency(summary.max_cost);
    if (summary.mode === "locked" || (minH === maxH && minC === maxC)) {
      return `${minH} · ${minC}`;
    }
    return `${minH}–${maxH} · ${minC}–${maxC}`;
  }

  function renderManageClients() {
    if (els.workspaceCountBadge) {
      els.workspaceCountBadge.textContent = String(workspaceBriefs.length);
    }
    if (!els.manageClientsList) return;
    els.manageClientsList.innerHTML = "";

    if (workspaceBriefs.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-tab-note";
      empty.textContent =
        "No client briefs yet — paste a client message or click + New Client Brief to start";
      els.manageClientsList.appendChild(empty);
      return;
    }

    workspaceBriefs.forEach((brief) => {
      const card = document.createElement("div");
      card.className =
        "client-drawer-card" + (brief.brief_key === activeBriefKey ? " is-active" : "");
      card.setAttribute("role", "button");
      card.setAttribute("tabindex", "0");
      card.dataset.briefKey = brief.brief_key;

      const topRow = document.createElement("div");
      topRow.className = "client-drawer-card-top";

      const title = document.createElement("span");
      title.className = "client-drawer-title";
      title.textContent = brief.project_title || "Untitled Client Brief";
      topRow.appendChild(title);

      const meta = getBriefStatusMeta(brief.status);
      appendPill(topRow, meta.text, meta.modifier);
      card.appendChild(topRow);

      const metaRow = document.createElement("div");
      metaRow.className = "client-drawer-meta";

      const priceSpan = document.createElement("span");
      priceSpan.className = "client-drawer-price";
      priceSpan.textContent = formatBriefPricingSummary(brief);
      metaRow.appendChild(priceSpan);

      card.appendChild(metaRow);

      const selectHandler = () => loadBriefIntoWorkspace(brief);
      card.addEventListener("click", selectHandler);
      card.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          selectHandler();
        }
      });

      els.manageClientsList.appendChild(card);
    });
  }

  function loadBriefIntoWorkspace(brief) {
    if (!brief) return;
    if (persistTimer) {
      clearTimeout(persistTimer);
      persistTimer = null;
    }
    if (forksPersistTimer) {
      clearTimeout(forksPersistTimer);
      forksPersistTimer = null;
    }
    stopShareLockPolling();
    Object.keys(previewSides).forEach((key) => {
      delete previewSides[key];
    });
    editingForkSlots.clear();
    forksRequestSeq += 1;
    setForksLoading(false);
    if (confirmDeleteForkOpen) {
      deleteForkInFlight = false;
      closeConfirmDeleteForkModal({ restoreFocus: false });
    }

    activeBriefKey = brief.brief_key;
    activeBriefStatus = brief.status || "draft";
    checkedDeliverables =
      brief.checked_deliverables && typeof brief.checked_deliverables === "object"
        ? { ...brief.checked_deliverables }
        : {};
    els.clientMessage.value = brief.client_message || "";
    els.briefTitle.value = brief.project_title || "";
    els.briefContent.value = brief.brief_draft || "";
    els.refineInstruction.value = "";
    shareSlug = brief.share_slug || null;
    lockedShareData = brief.share_data || null;
    if (brief.hourly_rate) {
      els.hourlyRateInput.value = brief.hourly_rate;
    }

    renderExtraction(brief.extraction_payload || null);
    renderForks(brief.fork_analysis || null);
    applyWorkspaceLockReadOnlyState();
    updateCharCounter();
    updateShareButtonState();
    renderManageClients();
    saveDraft();
    closeDrawer();

    if (shareSlug && !(lockedShareData && lockedShareData.locked_at) && !isBriefDone()) {
      startShareLockPolling();
    }

    if (isBriefDone()) {
      setStatus(`Loaded "${brief.project_title}" (Done — read-only).`, "accent");
    } else if (isClientLocked()) {
      const hrs = formatHours(lockedShareData.locked_total_hours);
      const cost = formatCurrency(lockedShareData.locked_total_cost);
      setStatus(
        `Loaded "${brief.project_title}" (Client Locked · ${hrs} · ${cost} — read-only).`,
        "accent"
      );
    } else {
      const meta = getBriefStatusMeta(brief.status);
      setStatus(`Loaded "${brief.project_title}" (${meta.text}).`, "accent");
    }
  }

  async function refreshWorkspaceBriefs() {
    try {
      if (els.drawerSyncLabel) {
        els.drawerSyncLabel.textContent = "Syncing...";
      }
      const response = await fetch("/api/workspace/briefs");
      if (!response.ok) return;
      const data = await response.json();
      if (Array.isArray(data.briefs)) {
        workspaceBriefs = data.briefs;
        if (activeBriefKey) {
          const updated = workspaceBriefs.find((b) => b.brief_key === activeBriefKey);
          if (updated) {
            const prevStatus = activeBriefStatus;
            activeBriefStatus = updated.status || activeBriefStatus;
            const prevLockedAt = lockedShareData ? lockedShareData.locked_at : null;
            if (updated.share_data) {
              lockedShareData = updated.share_data;
            }
            if (
              prevStatus !== activeBriefStatus ||
              (!prevLockedAt && updated.share_data && updated.share_data.locked_at)
            ) {
              if (lastExtraction) renderExtraction(lastExtraction);
              if (forkAnalysis) renderForks(forkAnalysis);
              applyWorkspaceLockReadOnlyState();
              updateShareButtonState();
              saveDraft();
            }
          }
        }
        renderManageClients();
      }
      if (data.billing) {
        billingStatus = data.billing;
        renderBillingUI();
      }
    } catch {
      // Ignore transient network errors when syncing drawer list.
    } finally {
      if (els.drawerSyncLabel) {
        els.drawerSyncLabel.textContent = "Live status";
      }
    }
  }

  async function persistCurrentBriefToServer() {
    if (isBriefImmutable()) return null;
    const hasContent = Boolean(
      lastExtraction || els.briefContent.value.trim() || els.clientMessage.value.trim()
    );
    if (!hasContent) return null;

    try {
      const response = await fetch("/api/workspace/briefs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          brief_key: activeBriefKey,
          project_title: els.briefTitle.value.trim() || "Client Project Brief",
          client_message: els.clientMessage.value,
          brief_draft: els.briefContent.value,
          extraction_payload: lastExtraction,
          fork_analysis: forkAnalysis,
          hourly_rate: getHourlyRate(),
          domain: (forkAnalysis && forkAnalysis.domain) || selectedTemplateDomain || "digital_web",
          share_slug: shareSlug,
          checked_deliverables: checkedDeliverables,
        }),
      });
      const data = await response.json();
      if (response.status === 402 || data.code === "QUOTA_EXCEEDED") {
        if (data.billing) {
          billingStatus = data.billing;
          renderBillingUI();
        }
        const quotaMsg =
          data.error ||
          "Starter plan limit reached (3/3 briefs used this month). Upgrade to Pro (₹199/mo).";
        setStatus(quotaMsg, "alert");
        openPricingModal(quotaMsg);
        return null;
      }
      if (!response.ok) return null;
      if (data.brief && data.brief.brief_key) {
        activeBriefKey = data.brief.brief_key;
        activeBriefStatus = data.brief.status || activeBriefStatus;
        updateActiveBriefStatusUI();
        saveDraft();
      }
      if (Array.isArray(data.briefs)) {
        workspaceBriefs = data.briefs;
        renderManageClients();
      }
      if (data.billing) {
        billingStatus = data.billing;
        renderBillingUI();
      }
      return data.brief || null;
    } catch {
      // Ignore transient sync errors; localStorage still retains draft.
      return null;
    }
  }

  function scheduleServerSync() {
    if (isBriefImmutable()) return;
    if (!activeBriefKey && !lastExtraction && !els.briefContent.value.trim()) return;
    if (persistTimer) clearTimeout(persistTimer);
    persistTimer = setTimeout(() => {
      persistTimer = null;
      persistCurrentBriefToServer();
    }, 650);
  }

  function openConfirmDoneModal() {
    if (!els.confirmDoneModal || isBriefDone()) return;
    confirmDoneOpen = true;
    els.confirmDoneModal.hidden = false;
    if (els.confirmDoneSubmitBtn) {
      els.confirmDoneSubmitBtn.disabled = false;
      els.confirmDoneSubmitBtn.textContent = "Yes, Mark as Done";
    }
    if (els.confirmDoneCancelBtn) {
      els.confirmDoneCancelBtn.focus();
    }
  }

  function closeConfirmDoneModal() {
    if (!els.confirmDoneModal) return;
    confirmDoneOpen = false;
    els.confirmDoneModal.hidden = true;
    if (els.markDoneBtn && !els.markDoneBtn.disabled) {
      els.markDoneBtn.focus();
    }
  }

  async function confirmMarkAsDone() {
    if (isBriefDone()) {
      closeConfirmDoneModal();
      return;
    }
    if (els.confirmDoneSubmitBtn) {
      els.confirmDoneSubmitBtn.disabled = true;
      els.confirmDoneSubmitBtn.textContent = "Marking Done...";
    }

    try {
      if (!activeBriefKey) {
        await persistCurrentBriefToServer();
      }
      if (!activeBriefKey) {
        throw new Error("Generate or enter a brief before marking it as Done.");
      }

      const response = await fetch(
        `/api/workspace/briefs/${encodeURIComponent(activeBriefKey)}/complete`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
        }
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }

      stopShareLockPolling();
      if (persistTimer) {
        clearTimeout(persistTimer);
        persistTimer = null;
      }
      if (forksPersistTimer) {
        clearTimeout(forksPersistTimer);
        forksPersistTimer = null;
      }
      editingForkSlots.clear();
      activeBriefStatus = "done";
      if (Array.isArray(data.briefs)) {
        workspaceBriefs = data.briefs;
      }
      if (data.billing) {
        billingStatus = data.billing;
        renderBillingUI();
      }
      if (forkAnalysis) {
        renderForks(forkAnalysis);
      }
      applyWorkspaceLockReadOnlyState();
      updateShareButtonState();
      renderManageClients();
      saveDraft();
      closeConfirmDoneModal();
      const title = els.briefTitle.value.trim() || "Client Brief";
      setStatus(`Marked "${title}" as Done.`, "accent");
    } catch (err) {
      closeConfirmDoneModal();
      setStatus(`Unable to mark brief as done: ${err.message}`, "alert");
    }
  }

  function openDrawer() {
    if (!els.workspaceDrawer || !els.workspaceDrawerBackdrop) return;
    if (drawerCloseTimer) {
      clearTimeout(drawerCloseTimer);
      drawerCloseTimer = null;
    }
    drawerOpen = true;
    els.workspaceDrawerBackdrop.hidden = false;
    requestAnimationFrame(() => {
      if (els.workspaceDrawerBackdrop) {
        els.workspaceDrawerBackdrop.classList.add("is-visible");
      }
      if (els.workspaceDrawer) {
        els.workspaceDrawer.classList.add("is-open");
      }
    });
    els.workspaceDrawer.setAttribute("aria-hidden", "false");
    if (els.workspaceDrawerBtn) {
      els.workspaceDrawerBtn.setAttribute("aria-expanded", "true");
    }
    renderManageClients();
    refreshWorkspaceBriefs();
    if (els.newClientBriefBtn) {
      els.newClientBriefBtn.focus();
    } else {
      els.workspaceDrawer.focus();
    }
  }

  function closeDrawer() {
    if (!els.workspaceDrawer || !els.workspaceDrawerBackdrop) return;
    drawerOpen = false;
    els.workspaceDrawer.classList.remove("is-open");
    els.workspaceDrawerBackdrop.classList.remove("is-visible");
    els.workspaceDrawer.setAttribute("aria-hidden", "true");
    if (els.workspaceDrawerBtn) {
      els.workspaceDrawerBtn.setAttribute("aria-expanded", "false");
      if (els.workspaceDrawer.contains(document.activeElement)) {
        els.workspaceDrawerBtn.focus();
      }
    }
    drawerCloseTimer = setTimeout(() => {
      if (!drawerOpen && els.workspaceDrawerBackdrop) {
        els.workspaceDrawerBackdrop.hidden = true;
      }
      drawerCloseTimer = null;
    }, 240);
  }

  function formatQuotaText(billing) {
    if (!billing) return "Starter · 0/3 briefs used";
    if (billing.monthly_limit !== null && billing.monthly_limit !== undefined) {
      return `${billing.plan_name} · ${billing.monthly_used}/${billing.monthly_limit} briefs used`;
    }
    return `${billing.plan_name} · Unlimited (${billing.monthly_used} this month)`;
  }

  function renderBillingUI() {
    const billing = billingStatus;
    const quotaText = formatQuotaText(billing);
    const exceeded = Boolean(billing && billing.quota_exceeded);
    const tier = (billing && billing.plan_tier) || "starter";

    if (els.drawerQuotaBar && els.drawerQuotaText) {
      els.drawerQuotaText.textContent = quotaText;
      els.drawerQuotaBar.classList.toggle("is-exceeded", exceeded);
      if (els.drawerUpgradeBtn) {
        els.drawerUpgradeBtn.hidden = !exceeded;
      }
    }

    if (els.pricingQuotaSubtitle) {
      els.pricingQuotaSubtitle.textContent = quotaText;
    }

    els.pricingTierCards.forEach((card) => {
      card.classList.toggle("is-current", card.dataset.tier === tier);
    });

    els.pricingTierBtns.forEach((btn) => {
      const btnTier = btn.dataset.upgradeTier;
      if (btnTier === tier) {
        btn.disabled = true;
        btn.textContent = "Current Plan";
      } else if (btnTier === "starter") {
        btn.disabled = false;
        btn.textContent = "Switch to Starter (₹0)";
      } else if (btnTier === "pro") {
        btn.disabled = false;
        btn.textContent = tier === "studio" ? "Switch to Pro (₹199/mo)" : "Upgrade to Pro (₹199/mo)";
      } else if (btnTier === "studio") {
        btn.disabled = false;
        btn.textContent = "Upgrade to Studio (₹499/mo)";
      }
    });

    if (els.resetStarterBtn) {
      els.resetStarterBtn.hidden = tier === "starter";
      els.resetStarterBtn.disabled = false;
      els.resetStarterBtn.textContent = "Reset to Starter (₹0)";
    }

    if (els.studioBrandWrap) {
      els.studioBrandWrap.hidden = tier !== "studio";
    }
    if (tier !== "studio" && studioBrandOpen) {
      closeStudioBrandPopover();
    }
    if (els.studioBrandBtnLabel) {
      const savedName = ((billing && billing.company_name) || "").trim();
      els.studioBrandBtnLabel.textContent = savedName
        ? `Studio Brand: ${savedName}`
        : "Studio Brand";
    }
    if (
      els.studioCompanyInput &&
      document.activeElement !== els.studioCompanyInput
    ) {
      els.studioCompanyInput.value = (billing && billing.company_name) || "";
    }
    if (profileStatus && billing) {
      profileStatus.plan_tier = billing.plan_tier;
      profileStatus.plan_name = billing.plan_name;
      profileStatus.company_name = billing.company_name || "";
    }
    renderProfileUI();
    renderTemplateSelectorUI();
    if (forkAnalysis && editingForkSlots.size === 0) {
      renderForks(forkAnalysis);
    }
  }

  function showProfileFeedback(message, isAlert = false) {
    if (!els.profileFeedbackBanner) return;
    if (!message) {
      els.profileFeedbackBanner.textContent = "";
      els.profileFeedbackBanner.hidden = true;
      els.profileFeedbackBanner.classList.remove("is-alert", "is-accent");
      return;
    }
    els.profileFeedbackBanner.textContent = message;
    els.profileFeedbackBanner.classList.toggle("is-alert", isAlert);
    els.profileFeedbackBanner.classList.toggle("is-accent", !isAlert);
    els.profileFeedbackBanner.hidden = false;
  }

  function renderProfileUI() {
    const tier =
      (billingStatus && billingStatus.plan_tier) ||
      (profileStatus && profileStatus.plan_tier) ||
      "starter";
    const planName =
      (billingStatus && billingStatus.plan_name) ||
      (profileStatus && profileStatus.plan_name) ||
      "Starter";
    const companyName =
      (billingStatus && billingStatus.company_name) ||
      (profileStatus && profileStatus.company_name) ||
      "";
    const email = (profileStatus && profileStatus.email) || "";
    const isDemo = Boolean(profileStatus && profileStatus.is_demo);

    if (els.profileEmailValue) {
      els.profileEmailValue.textContent = email;
    }
    if (els.profilePlanBadge) {
      els.profilePlanBadge.textContent = planName;
    }
    if (
      els.profileDisplayNameInput &&
      document.activeElement !== els.profileDisplayNameInput
    ) {
      els.profileDisplayNameInput.value = (profileStatus && profileStatus.display_name) || "";
    }
    if (els.profileCompanyGroup) {
      els.profileCompanyGroup.hidden = tier !== "studio";
    }
    if (
      els.profileCompanyInput &&
      document.activeElement !== els.profileCompanyInput
    ) {
      els.profileCompanyInput.value = companyName;
    }
    if (els.profileDemoPwNote) {
      els.profileDemoPwNote.hidden = !isDemo;
    }
    if (els.profilePasswordForm) {
      els.profilePasswordForm.hidden = isDemo;
    }
  }

  async function openProfileModal() {
    if (!els.profileModal) return;
    profileModalOpen = true;
    showProfileFeedback("");
    renderProfileUI();
    els.profileModal.hidden = false;
    if (els.profileDisplayNameInput) {
      els.profileDisplayNameInput.focus();
    } else if (els.profileCloseBtn) {
      els.profileCloseBtn.focus();
    }
    try {
      const response = await fetch("/api/profile");
      if (response.ok) {
        const data = await response.json();
        profileStatus = data;
        renderProfileUI();
      }
    } catch {
      // Keep bootstrap snapshot on transient failure.
    }
  }

  function closeProfileModal() {
    if (!els.profileModal) return;
    profileModalOpen = false;
    showProfileFeedback("");
    if (els.profileCurrentPassword) els.profileCurrentPassword.value = "";
    if (els.profileNewPassword) els.profileNewPassword.value = "";
    if (els.profileConfirmPassword) els.profileConfirmPassword.value = "";
    els.profileModal.hidden = true;
  }

  async function handleSaveProfile(event) {
    if (event) event.preventDefault();
    if (!els.saveProfileBtn) return;
    showProfileFeedback("");
    const displayName = els.profileDisplayNameInput
      ? els.profileDisplayNameInput.value.trim()
      : "";
    const payload = { display_name: displayName };
    if (isStudioPlan() && els.profileCompanyInput) {
      payload.company_name = els.profileCompanyInput.value.trim();
    }

    els.saveProfileBtn.disabled = true;
    els.saveProfileBtn.textContent = "Saving...";
    try {
      const response = await fetch("/api/profile", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Unable to save profile (${response.status})`);
      }
      if (data.profile) {
        profileStatus = data.profile;
      }
      if (data.billing) {
        billingStatus = data.billing;
        renderBillingUI();
      } else {
        renderProfileUI();
      }
      showProfileFeedback("Profile updated.", false);
      setStatus("Profile saved.", "accent");
    } catch (err) {
      showProfileFeedback(err.message, true);
    } finally {
      els.saveProfileBtn.disabled = false;
      els.saveProfileBtn.textContent = "Save Profile";
    }
  }

  async function handleChangePassword(event) {
    if (event) event.preventDefault();
    if (!els.changePasswordBtn) return;
    showProfileFeedback("");

    const currentPassword = els.profileCurrentPassword
      ? els.profileCurrentPassword.value
      : "";
    const newPassword = els.profileNewPassword
      ? els.profileNewPassword.value
      : "";
    const confirmPassword = els.profileConfirmPassword
      ? els.profileConfirmPassword.value
      : "";

    if (!currentPassword) {
      showProfileFeedback("Please enter your current password.", true);
      if (els.profileCurrentPassword) els.profileCurrentPassword.focus();
      return;
    }
    if (newPassword.length < 6) {
      showProfileFeedback("New password must be at least 6 characters.", true);
      if (els.profileNewPassword) els.profileNewPassword.focus();
      return;
    }
    if (newPassword !== confirmPassword) {
      showProfileFeedback("New password and confirmation do not match.", true);
      if (els.profileConfirmPassword) els.profileConfirmPassword.focus();
      return;
    }

    els.changePasswordBtn.disabled = true;
    els.changePasswordBtn.textContent = "Updating...";
    try {
      const response = await fetch("/api/auth/change-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Unable to update password (${response.status})`);
      }
      if (els.profileCurrentPassword) els.profileCurrentPassword.value = "";
      if (els.profileNewPassword) els.profileNewPassword.value = "";
      if (els.profileConfirmPassword) els.profileConfirmPassword.value = "";
      showProfileFeedback(data.message || "Password updated successfully.", false);
    } catch (err) {
      showProfileFeedback(err.message, true);
    } finally {
      els.changePasswordBtn.disabled = false;
      els.changePasswordBtn.textContent = "Update Password";
    }
  }

  function openStudioBrandPopover() {
    if (!els.studioBrandPopover || !isStudioPlan()) return;
    studioBrandOpen = true;
    els.studioBrandPopover.hidden = false;
    if (els.studioBrandBtn) {
      els.studioBrandBtn.setAttribute("aria-expanded", "true");
    }
    if (els.studioCompanyInput) {
      els.studioCompanyInput.value = (billingStatus && billingStatus.company_name) || "";
      els.studioCompanyInput.focus();
      els.studioCompanyInput.select();
    }
  }

  function closeStudioBrandPopover() {
    if (!els.studioBrandPopover) return;
    studioBrandOpen = false;
    els.studioBrandPopover.hidden = true;
    if (els.studioBrandBtn) {
      els.studioBrandBtn.setAttribute("aria-expanded", "false");
    }
  }

  async function handleSaveCompanyName() {
    if (!els.studioCompanyInput || !els.saveCompanyBtn) return;
    const companyName = els.studioCompanyInput.value.trim();
    els.saveCompanyBtn.disabled = true;
    els.saveCompanyBtn.textContent = "Saving...";
    try {
      const response = await fetch("/api/billing/company", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ company_name: companyName }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Unable to save studio brand (${response.status})`);
      }
      if (data.billing) {
        billingStatus = data.billing;
        renderBillingUI();
      }
      closeStudioBrandPopover();
      setStatus("Studio brand saved", "accent");
    } catch (err) {
      setStatus(err.message, "alert");
    } finally {
      els.saveCompanyBtn.disabled = false;
      els.saveCompanyBtn.textContent = "Save";
    }
  }

  function openPricingModal(alertMessage = "") {
    if (!els.pricingModal) return;
    pricingModalOpen = true;
    pendingOrder = null;
    if (els.simulatedCheckoutBox) {
      els.simulatedCheckoutBox.hidden = true;
    }
    if (els.pricingAlertBanner) {
      if (alertMessage) {
        els.pricingAlertBanner.textContent = alertMessage;
        els.pricingAlertBanner.hidden = false;
      } else {
        els.pricingAlertBanner.textContent = "";
        els.pricingAlertBanner.hidden = true;
      }
    }
    renderBillingUI();
    els.pricingModal.hidden = false;
    if (els.pricingCloseBtn) {
      els.pricingCloseBtn.focus();
    }
  }

  function closePricingModal() {
    if (!els.pricingModal) return;
    pricingModalOpen = false;
    pendingOrder = null;
    if (els.simulatedCheckoutBox) {
      els.simulatedCheckoutBox.hidden = true;
    }
    els.pricingModal.hidden = true;
  }

  function loadRazorpayCheckoutScript() {
    if (typeof window.Razorpay === "function") {
      return Promise.resolve();
    }
    if (razorpayScriptPromise) return razorpayScriptPromise;
    razorpayScriptPromise = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "https://checkout.razorpay.com/v1/checkout.js";
      script.async = true;
      script.onload = () => resolve();
      script.onerror = () => reject(new Error("Failed to load Razorpay Checkout."));
      document.head.appendChild(script);
    });
    return razorpayScriptPromise;
  }

  async function switchOrResetPlan(targetTier = "starter") {
    if (els.pricingAlertBanner) {
      els.pricingAlertBanner.hidden = true;
    }
    if (els.simulatedCheckoutBox) {
      els.simulatedCheckoutBox.hidden = true;
    }
    pendingOrder = null;
    els.pricingTierBtns.forEach((b) => {
      b.disabled = true;
    });
    if (els.resetStarterBtn) {
      els.resetStarterBtn.disabled = true;
      els.resetStarterBtn.textContent = "Switching...";
    }
    try {
      const response = await fetch("/api/billing/reset-plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ plan_tier: targetTier }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Plan switch failed (${response.status})`);
      }
      editingForkSlots.clear();
      if (data.billing) {
        billingStatus = data.billing;
        renderBillingUI();
      }
      updateExportButtonsState();
      const label = billingStatus ? billingStatus.plan_name : targetTier;
      setStatus(`Switched to ${label} plan (Judge Evaluation Mode).`, "accent");
    } catch (err) {
      renderBillingUI();
      if (els.pricingAlertBanner) {
        els.pricingAlertBanner.textContent = err.message;
        els.pricingAlertBanner.hidden = false;
      }
    }
  }

  async function verifyPlanUpgrade(verifyPayload) {
    const response = await fetch("/api/billing/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(verifyPayload),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || `Upgrade verification failed (${response.status})`);
    }
    if (data.billing) {
      billingStatus = data.billing;
      renderBillingUI();
    }
    closePricingModal();
    setStatus(
      `Upgraded to ${billingStatus ? billingStatus.plan_name : verifyPayload.plan_tier} plan. Unlimited briefs unlocked!`,
      "accent"
    );
  }

  async function startPlanUpgrade(targetTier) {
    if (!targetTier || (targetTier !== "pro" && targetTier !== "studio")) return;
    if (els.pricingAlertBanner) {
      els.pricingAlertBanner.hidden = true;
    }
    els.pricingTierBtns.forEach((b) => {
      b.disabled = true;
    });

    try {
      const response = await fetch("/api/billing/create-order", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ plan_tier: targetTier }),
      });
      const orderData = await response.json();
      if (!response.ok) {
        throw new Error(orderData.error || `Order creation failed (${response.status})`);
      }

      if (orderData.mode === "razorpay" && orderData.key_id) {
        await loadRazorpayCheckoutScript();
        const rzp = new window.Razorpay({
          key: orderData.key_id,
          amount: orderData.amount,
          currency: orderData.currency || "INR",
          name: "BriefReady",
          description: `${orderData.plan_name} Plan (₹${orderData.price_inr}/mo)`,
          order_id: orderData.order_id,
          handler: async (rzpResponse) => {
            try {
              await verifyPlanUpgrade({
                mode: "razorpay",
                plan_tier: targetTier,
                razorpay_order_id: rzpResponse.razorpay_order_id,
                razorpay_payment_id: rzpResponse.razorpay_payment_id,
                razorpay_signature: rzpResponse.razorpay_signature,
              });
            } catch (err) {
              if (els.pricingAlertBanner) {
                els.pricingAlertBanner.textContent = err.message;
                els.pricingAlertBanner.hidden = false;
              }
            }
          },
        });
        rzp.open();
        renderBillingUI();
        return;
      }

      pendingOrder = orderData;
      if (els.simulatedOrderId) {
        els.simulatedOrderId.textContent = orderData.order_id;
      }
      if (els.simulatedCheckoutSummary) {
        els.simulatedCheckoutSummary.textContent = `Judge Evaluation Mode: Simulated test checkout for ${orderData.plan_name} Plan (₹${orderData.price_inr}/mo). No real payment is charged. Confirm below to activate in SQLite.`;
      }
      if (els.simulatedCheckoutBox) {
        els.simulatedCheckoutBox.hidden = false;
      }
      renderBillingUI();
      if (els.simulatedCheckoutConfirmBtn) {
        els.simulatedCheckoutConfirmBtn.focus();
      }
    } catch (err) {
      renderBillingUI();
      if (els.pricingAlertBanner) {
        els.pricingAlertBanner.textContent = err.message;
        els.pricingAlertBanner.hidden = false;
      }
    }
  }

  function initWorkspaceBriefs() {
    if (els.demoBootstrapEl) {
      try {
        const bootstrap = JSON.parse(els.demoBootstrapEl.textContent || "{}");
        if (bootstrap && Array.isArray(bootstrap.briefs)) {
          workspaceBriefs = bootstrap.briefs;
        }
        if (bootstrap && bootstrap.billing) {
          billingStatus = bootstrap.billing;
        }
        if (bootstrap && bootstrap.profile) {
          profileStatus = bootstrap.profile;
        } else if (bootstrap && bootstrap.user_email) {
          profileStatus = {
            email: bootstrap.user_email,
            display_name: "",
            plan_tier: (billingStatus && billingStatus.plan_tier) || "starter",
            plan_name: (billingStatus && billingStatus.plan_name) || "Starter",
            company_name: (billingStatus && billingStatus.company_name) || "",
            is_demo: bootstrap.workspace_token === "demo-workspace-briefready",
          };
        }
        if (bootstrap && Array.isArray(bootstrap.templates)) {
          domainTemplates = bootstrap.templates;
        }
      } catch {
        workspaceBriefs = [];
      }
    }
    if (activeBriefKey) {
      const matched = workspaceBriefs.find((b) => b.brief_key === activeBriefKey);
      if (matched) {
        activeBriefStatus = matched.status || activeBriefStatus;
        if (matched.share_data) {
          lockedShareData = matched.share_data;
        }
        if (matched.extraction_payload) {
          lastExtraction = matched.extraction_payload;
        }
        if (matched.brief_draft) {
          els.briefContent.value = toPlainBriefText(matched.brief_draft);
        }
        if (matched.fork_analysis) {
          forkAnalysis = matched.fork_analysis;
        }
        saveDraft();
        if (lastExtraction) renderExtraction(lastExtraction);
        if (forkAnalysis) renderForks(forkAnalysis);
        applyWorkspaceLockReadOnlyState();
        updateShareButtonState();
      } else {
        resetWorkspaceForNewBrief(
          "Workspace ready — paste a client message to start."
        );
      }
    }
    renderManageClients();
    renderBillingUI();
    updateActiveBriefStatusUI();
  }

  els.templateChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      applyDomainTemplate(chip.dataset.templateId);
    });
  });

  if (els.studioBrandBtn) {
    els.studioBrandBtn.addEventListener("click", (event) => {
      event.stopPropagation();
      if (studioBrandOpen) closeStudioBrandPopover();
      else openStudioBrandPopover();
    });
  }
  if (els.studioBrandCloseBtn) {
    els.studioBrandCloseBtn.addEventListener("click", closeStudioBrandPopover);
  }
  if (els.studioBrandCancelBtn) {
    els.studioBrandCancelBtn.addEventListener("click", closeStudioBrandPopover);
  }
  if (els.studioBrandPopover) {
    els.studioBrandPopover.addEventListener("click", (event) => {
      event.stopPropagation();
    });
  }
  document.addEventListener("click", (event) => {
    if (
      studioBrandOpen &&
      els.studioBrandWrap &&
      !els.studioBrandWrap.contains(event.target)
    ) {
      closeStudioBrandPopover();
    }
  });
  if (els.saveCompanyBtn) {
    els.saveCompanyBtn.addEventListener("click", handleSaveCompanyName);
  }
  if (els.studioCompanyInput) {
    els.studioCompanyInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        handleSaveCompanyName();
      }
    });
  }

  if (els.pricingBtn) {
    els.pricingBtn.addEventListener("click", () => openPricingModal());
  }
  if (els.drawerUpgradeBtn) {
    els.drawerUpgradeBtn.addEventListener("click", () => {
      closeDrawer();
      openPricingModal(
        "Starter plan limit reached (3/3 briefs used this month). Upgrade to Pro (₹199/mo) for unlimited briefs."
      );
    });
  }
  if (els.pricingCloseBtn) {
    els.pricingCloseBtn.addEventListener("click", closePricingModal);
  }
  if (els.pricingModal) {
    els.pricingModal.addEventListener("click", (event) => {
      if (event.target === els.pricingModal) {
        closePricingModal();
      }
    });
  }
    els.pricingTierBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const tier = btn.dataset.upgradeTier;
        const currentTier = (billingStatus && billingStatus.plan_tier) || "starter";
        if (tier === "starter" || (tier === "pro" && currentTier === "studio")) {
          switchOrResetPlan(tier);
        } else if (tier === "pro" || tier === "studio") {
          startPlanUpgrade(tier);
        }
      });
    });
    if (els.resetStarterBtn) {
      els.resetStarterBtn.addEventListener("click", () => switchOrResetPlan("starter"));
    }
  if (els.simulatedCheckoutCancelBtn) {
    els.simulatedCheckoutCancelBtn.addEventListener("click", () => {
      pendingOrder = null;
      if (els.simulatedCheckoutBox) els.simulatedCheckoutBox.hidden = true;
    });
  }
  if (els.simulatedCheckoutConfirmBtn) {
    els.simulatedCheckoutConfirmBtn.addEventListener("click", async () => {
      if (!pendingOrder) return;
      els.simulatedCheckoutConfirmBtn.disabled = true;
      els.simulatedCheckoutConfirmBtn.textContent = "Activating...";
      try {
        await verifyPlanUpgrade({
          mode: "simulated",
          plan_tier: pendingOrder.plan_tier,
          order_id: pendingOrder.order_id,
        });
      } catch (err) {
        if (els.pricingAlertBanner) {
          els.pricingAlertBanner.textContent = err.message;
          els.pricingAlertBanner.hidden = false;
        }
      } finally {
        els.simulatedCheckoutConfirmBtn.disabled = false;
        els.simulatedCheckoutConfirmBtn.textContent = "Confirm Test Upgrade";
      }
    });
  }

  if (els.workspaceDrawerBtn) {
    els.workspaceDrawerBtn.addEventListener("click", () => {
      if (drawerOpen) closeDrawer();
      else openDrawer();
    });
  }
  if (els.closeDrawerBtn) {
    els.closeDrawerBtn.addEventListener("click", closeDrawer);
  }
  if (els.drawerCancelBtn) {
    els.drawerCancelBtn.addEventListener("click", closeDrawer);
  }
  if (els.workspaceDrawerBackdrop) {
    els.workspaceDrawerBackdrop.addEventListener("click", closeDrawer);
  }
  if (els.newClientBriefBtn) {
    els.newClientBriefBtn.addEventListener("click", () => {
      if (billingStatus && billingStatus.quota_exceeded) {
        const msg =
          "Starter plan limit reached (3/3 briefs used this month). Upgrade to Pro (₹199/mo) for unlimited briefs.";
        closeDrawer();
        setStatus(msg, "alert");
        openPricingModal(msg);
        return;
      }
      resetWorkspaceForNewBrief(
        "Ready for a new client brief. All previous briefs remain saved in Workspace."
      );
      closeDrawer();
      if (els.clientMessage) els.clientMessage.focus();
    });
  }
  if (els.markDoneBtn) {
    els.markDoneBtn.addEventListener("click", openConfirmDoneModal);
  }
  if (els.confirmDoneCancelBtn) {
    els.confirmDoneCancelBtn.addEventListener("click", closeConfirmDoneModal);
  }
  if (els.confirmDoneSubmitBtn) {
    els.confirmDoneSubmitBtn.addEventListener("click", confirmMarkAsDone);
  }
  if (els.confirmDoneModal) {
    els.confirmDoneModal.addEventListener("click", (event) => {
      if (event.target === els.confirmDoneModal) {
        closeConfirmDoneModal();
      }
    });
  }
  if (els.confirmDeleteForkCancelBtn) {
    els.confirmDeleteForkCancelBtn.addEventListener("click", () =>
      closeConfirmDeleteForkModal({ restoreFocus: true })
    );
  }
  if (els.confirmDeleteForkSubmitBtn) {
    els.confirmDeleteForkSubmitBtn.addEventListener("click", confirmDeleteFork);
  }
  if (els.confirmDeleteForkModal) {
    els.confirmDeleteForkModal.addEventListener("click", (event) => {
      if (event.target === els.confirmDeleteForkModal) {
        closeConfirmDeleteForkModal({ restoreFocus: true });
      }
    });
  }
  if (els.profileBtn) {
    els.profileBtn.addEventListener("click", openProfileModal);
  }
  if (els.profileCloseBtn) {
    els.profileCloseBtn.addEventListener("click", closeProfileModal);
  }
  if (els.profileModal) {
    els.profileModal.addEventListener("click", (event) => {
      if (event.target === els.profileModal) {
        closeProfileModal();
      }
    });
  }
  if (els.profileDetailsForm) {
    els.profileDetailsForm.addEventListener("submit", handleSaveProfile);
  }
  if (els.profilePasswordForm) {
    els.profilePasswordForm.addEventListener("submit", handleChangePassword);
  }
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (confirmDeleteForkOpen) {
        closeConfirmDeleteForkModal({ restoreFocus: true });
      } else if (profileModalOpen) {
        closeProfileModal();
      } else if (studioBrandOpen) {
        closeStudioBrandPopover();
      } else if (pricingModalOpen) {
        closePricingModal();
      } else if (confirmDoneOpen) {
        closeConfirmDoneModal();
      } else if (drawerOpen) {
        closeDrawer();
      }
    }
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
  if (els.exportPdfBtn) {
    els.exportPdfBtn.addEventListener("click", handleExportPdf);
  }
  if (els.whatsappSummaryBtn) {
    els.whatsappSummaryBtn.addEventListener("click", handleWhatsappSummary);
  }
  els.copyQuestionsBtn.addEventListener("click", handleCopyQuestions);

  els.clientMessage.addEventListener("input", () => {
    updateCharCounter();
    saveDraft();
    scheduleServerSync();
  });
  els.briefTitle.addEventListener("input", () => {
    saveDraft();
    scheduleServerSync();
  });
  els.briefContent.addEventListener("input", () => {
    updateShareButtonState();
    saveDraft();
    scheduleServerSync();
  });

  loadDraft();
  initWorkspaceBriefs();
  updateCharCounter();
})();
