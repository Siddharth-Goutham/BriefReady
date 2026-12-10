(() => {
  function formatInr(val) {
    return `₹${Math.round(Number(val || 0)).toLocaleString("en-IN")}`;
  }

  function extractContextParams(context) {
    const title = (context && context.projectTitle) || "Client Project";
    const confirmed = Array.isArray(context && context.confirmed) ? context.confirmed : [];
    const corpus = `${title} ${(context && context.summaryText) || ""} ${confirmed
      .map((c) => `${c.topic || ""} ${c.summary || ""} ${c.quote || ""}`)
      .join(" ")}`;

    const weightMatch = corpus.match(/\b\d+(?:\.\d+)?\s*(?:kg|g|gms|grams)\b/i);
    const timeMatch = corpus.match(/\b\d{1,2}(?::\d{2})?\s*(?:AM|PM)\s*IST\b/i);
    const quoteMatch = corpus.match(/['"]([^'"]{3,36})['"]/);

    return {
      title,
      weight: weightMatch ? weightMatch[0] : "2 kg",
      timeIst: timeMatch ? timeMatch[0] : "6:00 PM IST",
      inscription: quoteMatch ? quoteMatch[1] : "Happy Celebration",
    };
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function buildOptionPillToggle(fork, activeSide, onSelectSide) {
    const bar = el("div", "preview-switch-bar");
    const title = el("span", "preview-label-tag", "Live Option Preview");

    const btns = el("div", "preview-switch-btns");
    const btnA = el("button", `preview-switch-btn${activeSide === "a" ? " is-active" : ""}`, "Option A");
    btnA.type = "button";
    btnA.addEventListener("click", () => onSelectSide && onSelectSide("a"));

    const btnB = el("button", `preview-switch-btn${activeSide === "b" ? " is-active" : ""}`, "Option B");
    btnB.type = "button";
    btnB.addEventListener("click", () => onSelectSide && onSelectSide("b"));

    btns.append(btnA, btnB);
    bar.append(title, btns);
    return bar;
  }

  function buildActionButton(label, feedbackText) {
    const row = el("div", "preview-action-row");
    const btn = el("button", "preview-sim-btn", label);
    btn.type = "button";
    const status = el("span", "preview-sim-feedback", "");
    btn.addEventListener("click", () => {
      status.textContent = feedbackText;
    });
    row.append(btn, status);
    return row;
  }

  function renderProductOrderingPreview(body, opt, params) {
    const amount = formatInr(opt.cost);
    if (opt.option === "full_checkout") {
      body.appendChild(el("div", "preview-widget-title", `Online Checkout · ${params.title}`));
      const cartLine = el("div", "preview-kv-row");
      cartLine.append(
        el("span", "", `${params.weight} Custom Order`),
        el("strong", "", amount)
      );
      const payChips = el("div", "preview-chip-row");
      ["UPI / GPay", "Card", "NetBanking"].forEach((method, idx) => {
        const chip = el("button", `preview-chip${idx === 0 ? " is-selected" : ""}`, method);
        chip.type = "button";
        chip.addEventListener("click", () => {
          payChips.querySelectorAll(".preview-chip").forEach((c) => c.classList.remove("is-selected"));
          chip.classList.add("is-selected");
        });
        payChips.appendChild(chip);
      });
      body.append(
        cartLine,
        payChips,
        buildActionButton(`Pay ${amount} Now`, "Preview: Opens instant UPI/card gateway")
      );
    } else if (opt.option === "enquiry_form") {
      const advance = formatInr(Math.round(Number(opt.cost || 0) * 0.5));
      body.appendChild(el("div", "preview-widget-title", "WhatsApp Order + 50% UPI Advance"));
      const row = el("div", "preview-kv-row");
      row.append(el("span", "", "Advance to confirm slot"), el("strong", "", advance));
      body.append(
        row,
        buildActionButton("Send Order on WhatsApp", `Preview: Shares UPI QR for ${advance}`)
      );
    } else {
      body.appendChild(el("div", "preview-widget-title", "Pay on Bakery Counter Pickup"));
      body.appendChild(el("div", "preview-muted-copy", `Cash or UPI scan at ${params.timeIst} pickup.`));
    }
  }

  function renderProductDietaryPreview(body, opt, params) {
    body.appendChild(el("div", "preview-widget-title", `Cake & Add-On Builder (${params.weight})`));
    const chips = el("div", "preview-chip-row");
    const items =
      opt.option === "custom_dashboard"
        ? ["Main Cake", "+12 Matching Cupcakes", "Eggless 500g Batch", "Gluten-Free"]
        : opt.option === "basic_cms"
          ? ["Main Cake", "Eggless / Gluten-Free Option"]
          : ["Standard Recipe Only"];

    items.forEach((label, idx) => {
      const chip = el("button", `preview-chip${idx === 0 || opt.option !== "static_code" ? " is-selected" : ""}`, label);
      chip.type = "button";
      chip.addEventListener("click", () => chip.classList.toggle("is-selected"));
      chips.appendChild(chip);
    });
    body.append(
      chips,
      el("div", "preview-muted-copy", `Estimated prep impact: ${opt.hours}h (${formatInr(opt.cost)})`)
    );
  }

  function renderProductPortionPreview(body, opt, params) {
    const tierCount =
      opt.option === "large_10_plus" ? 3 : opt.option === "one_pager" ? 1 : 2;
    body.appendChild(el("div", "preview-widget-title", opt.label));
    const stack = el("div", "preview-tier-stack");
    for (let i = 0; i < tierCount; i += 1) {
      const tier = el("div", `preview-tier-bar tier-${i + 1}`);
      tier.textContent =
        i === 0 ? `${params.inscription}` : `Tier ${i + 1}`;
      stack.appendChild(tier);
    }
    body.append(stack);
  }

  function renderProductPickupPreview(body, opt, params) {
    body.appendChild(el("div", "preview-widget-title", "Fulfillment & Timing (IST)"));
    const chips = el("div", "preview-chip-row");
    const modes =
      opt.option === "none"
        ? ["Bakery Counter Pickup"]
        : opt.option === "request_callback"
          ? [`Pickup @ ${params.timeIst}`, "Local Two-Wheeler Courier"]
          : [`Chilled Van @ ${params.timeIst}`, "Venue Setup Included"];
    modes.forEach((mode, idx) => {
      const chip = el("button", `preview-chip${idx === 0 ? " is-selected" : ""}`, mode);
      chip.type = "button";
      chip.addEventListener("click", () => {
        chips.querySelectorAll(".preview-chip").forEach((c) => c.classList.remove("is-selected"));
        chip.classList.add("is-selected");
      });
      chips.appendChild(chip);
    });
    body.append(chips);
  }

  function renderWebOrderingPreview(body, opt, params) {
    if (opt.option === "full_checkout") {
      body.appendChild(el("div", "preview-widget-title", `Online Payment Flow · ${params.title}`));
      const chips = el("div", "preview-chip-row");
      ["Service Cart", "UPI / Cards", "Auto Invoice"].forEach((item) => {
        chips.appendChild(el("span", "preview-chip is-selected", item));
      });
      body.append(chips, buildActionButton("Preview Checkout", "Preview: Collects full fee online"));
    } else if (opt.option === "enquiry_form") {
      body.appendChild(el("div", "preview-widget-title", "Consultation Enquiry Form"));
      const formGrid = el("div", "preview-mini-inputs");
      formGrid.append(
        el("span", "preview-fake-input", "Client Name & +91 Phone"),
        el("span", "preview-fake-input", "Service Needed + Message")
      );
      body.append(formGrid, buildActionButton("Submit Enquiry", "Preview: Emails lead & sends alert"));
    } else {
      body.appendChild(el("div", "preview-widget-title", "Static Contact Info"));
      body.appendChild(el("div", "preview-muted-copy", "Displays phone/email link only (no form)."));
    }
  }

  function renderWebPagesPreview(body, opt) {
    body.appendChild(el("div", "preview-widget-title", opt.label));
    const chips = el("div", "preview-chip-row");
    const pages =
      opt.option === "one_pager"
        ? ["Single Landing Page"]
        : opt.option === "small_3_5"
          ? ["Home", "Services (3)", "Contact"]
          : opt.option === "medium_6_10"
            ? ["Home", "Services (3)", "About", "Blog", "FAQ", "Contact"]
            : ["Home", "Services", "Catalog (10+)", "Blog", "Resources", "Contact"];
    pages.forEach((pg) => chips.appendChild(el("span", "preview-chip is-selected", pg)));
    body.append(chips);
  }

  function renderWebAccountsPreview(body, opt) {
    body.appendChild(el("div", "preview-widget-title", opt.label));
    if (opt.option === "member_portal") {
      const form = el("div", "preview-mini-inputs");
      form.append(
        el("span", "preview-fake-input", "Email / Phone OTP Login"),
        el("span", "preview-fake-input", "Saved Documents & History")
      );
      body.append(form);
    } else if (opt.option === "guest_checkout") {
      body.appendChild(el("div", "preview-muted-copy", "Private status link sent via email/SMS—no password required."));
    } else {
      body.appendChild(el("div", "preview-muted-copy", "Public pages only—zero login friction."));
    }
  }

  function renderWebAdminPreview(body, opt) {
    body.appendChild(el("div", "preview-widget-title", opt.label));
    const chips = el("div", "preview-chip-row");
    const caps =
      opt.option === "custom_dashboard"
        ? ["Admin Dashboard", "Role Controls", "Order & Lead Table"]
        : opt.option === "basic_cms"
          ? ["Edit Headings", "Publish Posts", "Swap Images"]
          : ["Developer-Edited Code"];
    caps.forEach((c) => chips.appendChild(el("span", "preview-chip is-selected", c)));
    body.append(chips);
  }

  function renderWebBookingPreview(body, opt, params) {
    body.appendChild(el("div", "preview-widget-title", opt.label));
    const chips = el("div", "preview-chip-row");
    if (opt.option === "live_calendar") {
      ["10:30 AM IST", "12:00 PM IST", "4:30 PM IST"].forEach((slot, idx) => {
        const chip = el("button", `preview-chip${idx === 0 ? " is-selected" : ""}`, slot);
        chip.type = "button";
        chip.addEventListener("click", () => {
          chips.querySelectorAll(".preview-chip").forEach((c) => c.classList.remove("is-selected"));
          chip.classList.add("is-selected");
        });
        chips.appendChild(chip);
      });
      body.append(chips);
    } else if (opt.option === "request_callback") {
      body.append(el("div", "preview-muted-copy", `Simple preferred time dropdown (e.g., ${params.timeIst}).`));
    } else {
      body.append(el("div", "preview-muted-copy", "No date/time booking widget included."));
    }
  }

  function renderGenericPreview(body, fork, opt, domain, params) {
    body.appendChild(el("div", "preview-widget-title", `${fork.slot_label}: ${opt.label}`));
    if (fork.slot === "languages") {
      const chips = el("div", "preview-chip-row");
      const langs =
        opt.option === "multi_region"
          ? ["English", "हिन्दी", "Regional"]
          : opt.option === "bilingual"
            ? ["English", "हिन्दी"]
            : ["English"];
      langs.forEach((l, i) => {
        const chip = el("button", `preview-chip${i === 0 ? " is-selected" : ""}`, l);
        chip.type = "button";
        chip.addEventListener("click", () => {
          chips.querySelectorAll(".preview-chip").forEach((c) => c.classList.remove("is-selected"));
          chip.classList.add("is-selected");
        });
        chips.appendChild(chip);
      });
      body.append(chips);
      return;
    }

    if (domain === "product_order" && fork.slot === "content_owner") {
      body.appendChild(
        el("div", "preview-muted-copy", `Inscription preview: "${params.inscription}" (${opt.label})`)
      );
      return;
    }

    body.appendChild(
      el("div", "preview-muted-copy", `Scope choice: ${opt.label} · ${opt.hours}h (${formatInr(opt.cost)})`)
    );
  }

  function renderPreview(containerEl, fork, activeSide, context, onSelectSide) {
    if (!containerEl || !fork) return;
    containerEl.innerHTML = "";

    const side = activeSide === "b" ? "b" : "a";
    const opt = side === "b" ? fork.option_b : fork.option_a;
    const domain = (context && context.domain) || "digital_web";
    const params = extractContextParams(context);

    const card = el("div", `preview-widget is-side-${side}`);
    card.appendChild(buildOptionPillToggle(fork, side, onSelectSide));

    const body = el("div", "preview-widget-body");

    if (domain === "product_order") {
      if (fork.slot === "ordering_payment") {
        renderProductOrderingPreview(body, opt, params);
      } else if (fork.slot === "admin_editing") {
        renderProductDietaryPreview(body, opt, params);
      } else if (fork.slot === "page_count") {
        renderProductPortionPreview(body, opt, params);
      } else if (fork.slot === "booking_scheduling") {
        renderProductPickupPreview(body, opt, params);
      } else {
        renderGenericPreview(body, fork, opt, domain, params);
      }
    } else {
      if (fork.slot === "ordering_payment") {
        renderWebOrderingPreview(body, opt, params);
      } else if (fork.slot === "page_count") {
        renderWebPagesPreview(body, opt);
      } else if (fork.slot === "user_accounts") {
        renderWebAccountsPreview(body, opt);
      } else if (fork.slot === "admin_editing") {
        renderWebAdminPreview(body, opt);
      } else if (fork.slot === "booking_scheduling") {
        renderWebBookingPreview(body, opt, params);
      } else {
        renderGenericPreview(body, fork, opt, domain, params);
      }
    }

    card.appendChild(body);
    containerEl.appendChild(card);
  }

  window.BriefReadyPreviews = {
    renderPreview,
    formatInr,
  };
})();
