(() => {
  const bootstrapEl = document.getElementById("share-bootstrap-data");
  if (!bootstrapEl) return;

  let shareData;
  try {
    shareData = JSON.parse(bootstrapEl.textContent || "{}");
  } catch {
    return;
  }

  const els = {
    forksList: document.getElementById("client-forks-list"),
    totalDisplay: document.getElementById("client-total-display"),
    lockedBanner: document.getElementById("client-locked-banner"),
    lockPill: document.getElementById("share-lock-pill"),
    noteInput: document.getElementById("client-note-input"),
    confirmBtn: document.getElementById("confirm-lock-btn"),
    statusMsg: document.getElementById("client-status-msg"),
  };

  const forks = Array.isArray(shareData.forks) ? shareData.forks : [];
  const rate = Number(shareData.hourly_rate) || 1000;
  let isLocked = Boolean(shareData.locked_at);

  const selectedChoices = {};
  forks.forEach((fork) => {
    const existing = shareData.locked_choices && shareData.locked_choices[fork.slot];
    selectedChoices[fork.slot] = existing === "option_b" ? "option_b" : "option_a";
  });

  function formatHours(val) {
    const rounded = Math.round(Number(val || 0) * 10) / 10;
    return Number.isInteger(rounded) ? `${rounded}h` : `${rounded.toFixed(1)}h`;
  }

  function formatInr(val) {
    return window.BriefReadyPreviews
      ? window.BriefReadyPreviews.formatInr(val)
      : `₹${Math.round(Number(val || 0)).toLocaleString("en-IN")}`;
  }

  function updateTotals() {
    let totalHours = 0;
    let totalCost = 0;
    forks.forEach((fork) => {
      const pick = selectedChoices[fork.slot] || "option_a";
      const opt = fork[pick] || fork.option_a;
      const hrs = Number(opt.hours) || 0;
      totalHours += hrs;
      totalCost += Math.round(hrs * rate * 100) / 100;
    });
    els.totalDisplay.textContent = `${formatHours(totalHours)} · ${formatInr(totalCost)}`;
  }

  function renderForkCards() {
    els.forksList.innerHTML = "";
    if (forks.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-tab-note";
      empty.textContent = "No open scope forks on this brief—confirmed items are ready to proceed.";
      els.forksList.appendChild(empty);
      updateTotals();
      return;
    }

    const previewContext = {
      domain: shareData.domain || "digital_web",
      projectTitle: shareData.project_title,
      summaryText: shareData.summary_text,
      confirmed: shareData.confirmed || [],
    };

    forks.forEach((fork) => {
      const card = document.createElement("div");
      card.className = "card share-fork-card";

      const head = document.createElement("div");
      head.className = "fork-card-head";

      const titleGroup = document.createElement("div");
      titleGroup.className = "fork-title-group";
      const rank = document.createElement("span");
      rank.className = "fork-rank-badge";
      rank.textContent = `#${fork.rank}`;
      const label = document.createElement("span");
      label.textContent = fork.title || fork.slot_label || "Scope Option";
      titleGroup.append(rank, label);

      const swing = document.createElement("span");
      swing.className = "summary-pill is-blue";
      swing.textContent = `Diff: +${formatHours(fork.hours_swing)} (${formatInr(fork.cost_swing)})`;

      head.append(titleGroup, swing);
      card.appendChild(head);

      if (fork.decision_question) {
        const q = document.createElement("p");
        q.className = "fork-decision-question";
        q.textContent = fork.decision_question;
        card.appendChild(q);
      }

      const grid = document.createElement("div");
      grid.className = "share-tap-grid";

      const previewContainer = document.createElement("div");
      previewContainer.className = "fork-preview-slot";

      const buildTapButton = (sideKey, titleText, optObj, variantClass) => {
        const isChosen = selectedChoices[fork.slot] === sideKey;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `share-tap-option ${variantClass}${isChosen ? " is-selected" : ""}`;
        btn.disabled = isLocked;

        const top = document.createElement("div");
        top.className = "share-tap-top";
        const nameSpan = document.createElement("span");
        nameSpan.textContent = titleText;
        const priceSpan = document.createElement("strong");
        priceSpan.textContent = `${formatHours(optObj.hours)} · ${formatInr(Number(optObj.hours) * rate)}`;
        top.append(nameSpan, priceSpan);

        const desc = document.createElement("div");
        desc.className = "share-tap-label";
        desc.textContent = optObj.label;

        btn.append(top, desc);
        if (optObj.description && String(optObj.description).trim()) {
          const customDesc = document.createElement("div");
          customDesc.className = "share-tap-desc";
          customDesc.textContent = String(optObj.description).trim();
          btn.appendChild(customDesc);
        }
        btn.addEventListener("click", () => {
          if (isLocked) return;
          selectedChoices[fork.slot] = sideKey;
          renderForkCards();
        });
        return btn;
      };

      const btnA = buildTapButton("option_a", "Option A", fork.option_a, "is-option-a");
      const btnB = buildTapButton("option_b", "Option B", fork.option_b, "is-option-b");
      grid.append(btnA, btnB);
      card.appendChild(grid);

      const activeSide = selectedChoices[fork.slot] === "option_b" ? "b" : "a";
      if (window.BriefReadyPreviews) {
        window.BriefReadyPreviews.renderPreview(
          previewContainer,
          fork,
          activeSide,
          previewContext,
          (newSide) => {
            if (isLocked) return;
            selectedChoices[fork.slot] = newSide === "b" ? "option_b" : "option_a";
            renderForkCards();
          }
        );
      }
      card.appendChild(previewContainer);
      els.forksList.appendChild(card);
    });

    updateTotals();
  }

  async function handleConfirmLock() {
    if (isLocked) return;
    els.confirmBtn.disabled = true;
    els.confirmBtn.textContent = "Locking...";
    els.statusMsg.hidden = true;

    try {
      const response = await fetch(`/api/share/${encodeURIComponent(shareData.slug)}/lock`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          choices: selectedChoices,
          client_note: els.noteInput.value.trim(),
        }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Request failed (${response.status})`);
      }

      isLocked = true;
      shareData = data;
      els.noteInput.disabled = true;
      els.confirmBtn.disabled = true;
      els.confirmBtn.textContent = "Choices Locked";

      els.lockPill.className = "summary-pill is-confirmed";
      els.lockPill.textContent = "Confirmed & Locked";
      els.lockedBanner.hidden = false;
      els.lockedBanner.textContent = `Locked on ${data.locked_at}`;

      els.statusMsg.hidden = false;
      els.statusMsg.className = "status-banner";
      els.statusMsg.textContent =
        `Thank you! Your choices (${formatHours(data.locked_total_hours)} · ${formatInr(data.locked_total_cost)}) are locked and synced.`;

      renderForkCards();
    } catch (err) {
      els.confirmBtn.disabled = false;
      els.confirmBtn.textContent = "Confirm & Lock Choices";
      els.statusMsg.hidden = false;
      els.statusMsg.className = "status-banner is-alert";
      els.statusMsg.textContent = `Could not lock choices: ${err.message}`;
    }
  }

  if (els.confirmBtn) {
    els.confirmBtn.addEventListener("click", handleConfirmLock);
  }

  renderForkCards();
})();
