(() => {
  const I18N = window.I18N;
  const SPEC_LABELS_ZH = window.SPEC_LABELS_ZH || {};

  const COUNTRIES = ["global", "cn", "eu", "jp", "us", "vn", "tw"];

  const SOURCES = {
    parts: [
      ["all", null],
      ["mcmaster", "McMaster-Carr"],
      ["misumi", "MISUMI"],
      ["rs", "RS Components"],
      ["digikey", "DigiKey"],
      ["mouser", "Mouser"],
      ["grainger", "Grainger"],
      ["festo", "Festo"],
      ["skf", "SKF"],
      ["1688", "1688.com (阿里巴巴)"],
      ["made_in_china", "Made-in-China.com"],
    ],
    machines: [
      ["all", null],
      ["machineseeker", "Machineseeker / Maschinensucher"],
      ["machinio", "Machinio"],
      ["exapro", "Exapro"],
      ["presscity", "PressCity"],
      ["machinepoint", "MachinePoint"],
      ["surplusrecord", "Surplus Record"],
      ["gallus", "Gallus (pre-owned)"],
      ["1688", "1688.com (阿里巴巴)"],
      ["made_in_china", "Made-in-China.com"],
      ["alibaba", "Alibaba.com"],
    ],
  };

  const EXAMPLES = {
    parts: [
      { en: "6204 Ball Bearing", zh: "6204 轴承", comp: "6204 Ball Bearing", req: "20mm bore, stainless steel, sealed" },
      { en: "NEMA 23 Stepper Motor", zh: "NEMA 23 步进电机", comp: "NEMA 23 Stepper Motor", req: "24V, 2.8 Nm, 8mm shaft" },
      { en: "M12 Proximity Sensor", zh: "M12 接近开关", comp: "M12 Inductive Proximity Sensor", req: "24V DC, IP67" },
      { en: "Pneumatic Cylinder", zh: "气缸", comp: "Pneumatic Air Cylinder", req: "40mm bore, 100mm stroke" },
    ],
    machines: [
      { en: "Gallus EM 280", zh: "Gallus EM 280", comp: "Gallus EM 280", req: "" },
      { en: "Gallus EM 280 · 8 colours, UV", zh: "Gallus EM 280 · 8色, UV", comp: "Gallus EM 280", req: { en: "8 colours, UV", zh: "8色, UV" } },
      { en: "Gallus EM 280 (China 二手)", zh: "Gallus EM 280 (中国货源)", comp: "Gallus EM 280", req: "", country: "cn" },
      { en: "Gallus EM 410", zh: "Gallus EM 410", comp: "Gallus EM 410", req: "" },
      { en: "Gallus ECS 340", zh: "Gallus ECS 340", comp: "Gallus ECS 340", req: "" },
    ],
  };

  const state = {
    lang: "en",
    searchType: "parts",
    country: "global",
    capabilities: { serper_search: false, smtp_email: false, global_proxy: false, country_proxies: [] },
    results: [],
    lastResponse: null,
    savedItems: [],
    inquiries: [],
    viewMode: "cards",
    activeModalItem: null,
    activeAgentItem: null,
    activeAgentContacts: null,
    activeAgentLinks: null,
    recentSearches: [],
    loadingTimer: null,
  };

  const $ = (id) => document.getElementById(id);
  const el = {
    tabSearch: $("tab-search"),
    tabSaved: $("tab-saved"),
    tabInquiries: $("tab-inquiries"),
    savedCountBadge: $("saved-count-badge"),
    inqCountBadge: $("inq-count-badge"),
    btnLang: $("btn-lang"),
    btnTextSize: $("btn-text-size"),

    viewSearch: $("view-search"),
    viewSaved: $("view-saved"),
    viewInquiries: $("view-inquiries"),

    typeParts: $("type-parts"),
    typeMachines: $("type-machines"),
    labelWhat: $("label-what"),
    form: $("search-form"),
    inputComponent: $("input-component"),
    inputRequirements: $("input-requirements"),
    reqPreviewChips: $("req-preview-chips"),
    countryPills: $("country-pills"),
    capabilityBadges: $("capability-badges"),
    selectSupplier: $("select-supplier"),
    selectCount: $("select-count"),
    selectMode: $("select-mode"),
    btnSubmit: $("btn-submit"),
    btnDemoQuick: $("btn-demo-quick"),
    btnClear: $("btn-clear"),
    examplesList: $("examples-list"),
    recentBar: $("recent-searches-bar"),
    recentList: $("recent-searches-list"),

    loadingPanel: $("loading-panel"),
    loadingHeadline: $("loading-headline"),
    loadingSubtext: $("loading-subtext"),
    noticeBanner: $("notice-banner"),

    resultsSection: $("results-section"),
    directJumpBar: $("direct-jump-bar"),
    directJumpLinks: $("direct-jump-links"),
    resultsCountText: $("results-count-text"),
    resultsMetaText: $("results-meta-text"),
    inputFilter: $("input-filter-results"),
    selectSort: $("select-sort"),
    btnViewCards: $("btn-view-cards"),
    btnViewTable: $("btn-view-table"),
    btnExportResults: $("btn-export-results"),
    resultsCards: $("results-cards"),
    resultsTableWrap: $("results-table-wrap"),
    welcomeState: $("welcome-state"),

    savedEmpty: $("saved-empty"),
    savedList: $("saved-list"),
    btnGoSearch: $("btn-go-search"),
    btnCopySheets: $("btn-copy-sheets"),
    btnDownloadSavedCsv: $("btn-download-saved-csv"),

    inqEmpty: $("inq-empty"),
    inqList: $("inq-list"),
    btnInqGoSearch: $("btn-inq-go-search"),
    btnCopyInqSheets: $("btn-copy-inq-sheets"),

    modal: $("detail-modal"),
    modalClose: $("modal-close"),
    modalSupplier: $("modal-supplier"),
    modalSample: $("modal-sample"),
    modalTitle: $("modal-title"),
    modalPrice: $("modal-price"),
    modalAvailability: $("modal-availability"),
    modalDescription: $("modal-description"),
    modalReqsBlock: $("modal-reqs-block"),
    modalReqsList: $("modal-reqs-list"),
    modalSpecsTbody: $("modal-specs-tbody"),
    modalBtnAsk: $("modal-btn-ask"),
    modalBtnSave: $("modal-btn-save"),
    modalBtnCopy: $("modal-btn-copy"),
    modalBtnTranslate: $("modal-btn-translate"),
    modalBtnOpen: $("modal-btn-open"),

    agentModal: $("agent-modal"),
    agentClose: $("agent-modal-close"),
    agentItemSupplier: $("agent-item-supplier"),
    agentItemTitle: $("agent-item-title"),
    agentScanningBar: $("agent-scanning-bar"),
    agentContactsChips: $("agent-contacts-chips"),
    agentContactsHint: $("agent-contacts-hint"),
    agentToEmail: $("agent-to-email"),
    agentLang: $("agent-lang"),
    agentBuyerName: $("agent-buyer-name"),
    agentBuyerContact: $("agent-buyer-contact"),
    agentBuyerCountry: $("agent-buyer-country"),
    agentCustomNote: $("agent-custom-note"),
    agentBtnRegenerate: $("agent-btn-regenerate"),
    agentSubject: $("agent-subject"),
    agentMessage: $("agent-message"),
    agentBtnCopyOpen: $("agent-btn-copy-open"),
    agentBtnWhatsApp: $("agent-btn-whatsapp"),
    agentBtnMailApp: $("agent-btn-mailapp"),
    agentBtnAutoEmail: $("agent-btn-autoemail"),

    toast: $("toast"),
  };

  // ==================== HELPERS ====================
  function t(key, vars = {}) {
    const dict = I18N[state.lang] || I18N.en;
    let text = dict[key] ?? I18N.en[key] ?? key;
    for (const [k, v] of Object.entries(vars)) text = text.replace(`{${k}}`, v);
    return text;
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(url) {
    return /^https?:\/\//i.test(url || "") ? url : "#";
  }

  function specLabel(label) {
    return state.lang === "zh" && SPEC_LABELS_ZH[label] ? SPEC_LABELS_ZH[label] : label;
  }

  function priceText(item) {
    if (item.price) return item.price;
    if (item.price_note === "on_request") return t("priceOnRequest");
    return t("checkWebsite");
  }

  function availabilityText(item) {
    const code = item.availability || item.scrape_status || "";
    const key = `avail_${code}`;
    return I18N.en[key] ? t(key) : code;
  }

  function openBtnLabel(item) {
    return t((item.search_type || state.searchType) === "machines" ? "openWebsite" : "openPartPage");
  }

  function hasExtractedContacts(item) {
    const c = item.contacts || {};
    return Boolean((c.emails && c.emails.length) || (c.phones && c.phones.length) || c.whatsapp || c.wechat);
  }

  function translateUrl(url) {
    return `https://translate.google.com/translate?sl=auto&tl=zh-CN&u=${encodeURIComponent(url)}`;
  }

  let toastTimeout = null;
  function showToast(message) {
    el.toast.textContent = message;
    el.toast.classList.remove("hidden");
    clearTimeout(toastTimeout);
    toastTimeout = setTimeout(() => el.toast.classList.add("hidden"), 3400);
  }

  function isItemSaved(item) {
    return state.savedItems.some((s) => s.id === item.id || (item.url && s.url === item.url));
  }

  function parseReqs(raw) {
    return String(raw || "")
      .split(/[,;，；、\n]+/)
      .map((s) => s.trim())
      .filter(Boolean);
  }

  function findItemAnywhere(id) {
    return state.results.find((r) => r.id === id) || state.savedItems.find((s) => s.id === id) || null;
  }

  // ==================== COUNTRY SELECTOR & CAPABILITIES ====================
  function renderCountryPills() {
    el.countryPills.innerHTML = COUNTRIES.map((code) => {
      const active = state.country === code;
      return `<button type="button" class="country-pill ${active ? "active" : ""}" data-country="${code}" role="radio" aria-checked="${active}">${escapeHtml(
        t(`country_${code}`)
      )}</button>`;
    }).join("");
    renderCapabilityBadges();
  }

  function setCountry(code) {
    if (!COUNTRIES.includes(code)) return;
    state.country = code;
    localStorage.setItem("cf_country", code);
    renderCountryPills();
  }

  function renderCapabilityBadges() {
    const badges = [];
    const proxyForSelected =
      state.capabilities.global_proxy || (state.capabilities.country_proxies || []).includes(state.country);
    if (proxyForSelected) {
      badges.push(`<span class="req-pill-ok">✓ ${escapeHtml(t("proxyActiveBadge"))}</span>`);
    }
    if (state.capabilities.serper_search) {
      badges.push(`<span class="req-pill-ok">✓ ${escapeHtml(t("serperActiveBadge"))}</span>`);
    }
    el.capabilityBadges.innerHTML = badges.join("");
  }

  async function loadCapabilities() {
    try {
      const resp = await fetch("/api/capabilities");
      if (resp.ok) {
        state.capabilities = await resp.json();
        renderCapabilityBadges();
      }
    } catch {
      /* ignore */
    }
  }

  // ==================== LANGUAGE & PREFERENCES ====================
  function applyLanguage() {
    document.documentElement.lang = state.lang === "zh" ? "zh-CN" : "en";
    document.title = t("appTitle");
    document.querySelectorAll("[data-i18n]").forEach((node) => {
      node.textContent = t(node.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
      node.placeholder = t(node.dataset.i18nPlaceholder);
    });
    el.btnLang.textContent = t("langSwitch");
    updateTextSizeButton();
    renderCountryPills();
    applySearchType(false);
    updateRequirementChips();
    renderRecentSearches();
    renderResultsMeta();
    renderResults();
    renderSavedList();
    renderInquiriesList();
    if (state.activeModalItem) openModal(state.activeModalItem);
  }

  function setLanguage(lang) {
    state.lang = lang === "zh" ? "zh" : "en";
    localStorage.setItem("cf_lang", state.lang);
    applyLanguage();
  }

  function updateTextSizeButton() {
    const large = document.body.classList.contains("large-text");
    el.btnTextSize.textContent = large ? t("textNormal") : t("textLarger");
    el.btnTextSize.title = t("textSizeTitle");
    el.btnTextSize.classList.toggle("active", large);
  }

  // ==================== SEARCH TYPE (PARTS / USED MACHINES) ====================
  function applySearchType(resetSupplier = true) {
    const isMachines = state.searchType === "machines";
    el.typeParts.classList.toggle("active", !isMachines);
    el.typeMachines.classList.toggle("active", isMachines);
    el.typeParts.setAttribute("aria-selected", String(!isMachines));
    el.typeMachines.setAttribute("aria-selected", String(isMachines));

    el.labelWhat.textContent = t(isMachines ? "labelWhatMachines" : "labelWhatParts");
    el.inputComponent.placeholder = t(isMachines ? "placeholderMachines" : "placeholderParts");
    el.inputRequirements.placeholder = t(isMachines ? "reqPlaceholderMachines" : "reqPlaceholderParts");

    const previous = resetSupplier ? "all" : el.selectSupplier.value || "all";
    el.selectSupplier.innerHTML = SOURCES[state.searchType]
      .map(([value, label]) => `<option value="${value}">${escapeHtml(label || t("srcAll"))}</option>`)
      .join("");
    el.selectSupplier.value = SOURCES[state.searchType].some(([v]) => v === previous) ? previous : "all";

    el.examplesList.innerHTML = EXAMPLES[state.searchType]
      .map(
        (ex, idx) =>
          `<button type="button" class="example-chip" data-example-idx="${idx}">${escapeHtml(state.lang === "zh" ? ex.zh : ex.en)}</button>`
      )
      .join("");
  }

  function setSearchType(type) {
    if (state.searchType === type) return;
    state.searchType = type === "machines" ? "machines" : "parts";
    localStorage.setItem("cf_search_type", state.searchType);
    el.inputComponent.value = "";
    el.inputRequirements.value = "";
    updateRequirementChips();
    applySearchType(true);
    el.inputComponent.focus();
  }

  function updateRequirementChips() {
    const items = parseReqs(el.inputRequirements.value);
    el.reqPreviewChips.innerHTML = items
      .map((req) => `<span class="req-preview-chip">${escapeHtml(t("mustCheck"))} ${escapeHtml(req)}</span>`)
      .join("");
  }

  // ==================== NAVIGATION ====================
  function switchTab(tab) {
    el.tabSearch.classList.toggle("active", tab === "search");
    el.tabSaved.classList.toggle("active", tab === "saved");
    el.tabInquiries.classList.toggle("active", tab === "inquiries");
    el.viewSearch.classList.toggle("hidden", tab !== "search");
    el.viewSaved.classList.toggle("hidden", tab !== "saved");
    el.viewInquiries.classList.toggle("hidden", tab !== "inquiries");
    if (tab === "saved") renderSavedList();
    if (tab === "inquiries") renderInquiriesList();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // ==================== RECENT SEARCHES ====================
  function loadRecentSearches() {
    try {
      const stored = JSON.parse(localStorage.getItem("cf_recent_searches_v3") || "[]");
      state.recentSearches = Array.isArray(stored) ? stored.slice(0, 6) : [];
    } catch {
      state.recentSearches = [];
    }
    renderRecentSearches();
  }

  function saveRecentSearch(entry) {
    state.recentSearches = [
      entry,
      ...state.recentSearches.filter(
        (r) =>
          !(
            r.component.toLowerCase() === entry.component.toLowerCase() &&
            r.requirements === entry.requirements &&
            r.searchType === entry.searchType &&
            r.country === entry.country
          )
      ),
    ].slice(0, 6);
    localStorage.setItem("cf_recent_searches_v3", JSON.stringify(state.recentSearches));
    renderRecentSearches();
  }

  function renderRecentSearches() {
    if (!state.recentSearches.length) {
      el.recentBar.classList.add("hidden");
      return;
    }
    el.recentBar.classList.remove("hidden");
    el.recentList.innerHTML = state.recentSearches
      .map((item, idx) => {
        const icon = item.searchType === "machines" ? "🏭" : "🔩";
        const cLabel = item.country && item.country !== "global" ? ` [${item.country.toUpperCase()}]` : "";
        const req = item.requirements ? " · " + escapeHtml(item.requirements.slice(0, 20)) : "";
        return `<button type="button" class="recent-chip" data-recent-idx="${idx}">${icon} ${escapeHtml(item.component)}${escapeHtml(cLabel)}${req}</button>`;
      })
      .join("");
  }

  // ==================== SAVED LIST & INQUIRIES PERSISTENCE ====================
  function persistLocal(key, data) {
    try {
      localStorage.setItem(key, JSON.stringify(data));
    } catch {
      /* ignore */
    }
  }

  function readLocal(key) {
    try {
      const raw = JSON.parse(localStorage.getItem(key) || "[]");
      return Array.isArray(raw) ? raw : [];
    } catch {
      return [];
    }
  }

  async function loadSavedFromServer() {
    const localBackup = readLocal("cf_saved_backup");
    try {
      const resp = await fetch("/api/saved");
      if (!resp.ok) throw new Error();
      const data = await resp.json();
      const serverItems = data.items || [];
      if (serverItems.length) {
        state.savedItems = serverItems;
        persistLocal("cf_saved_backup", state.savedItems);
      } else if (localBackup.length) {
        state.savedItems = localBackup;
        for (const item of localBackup.slice().reverse()) {
          fetch("/api/saved", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(item),
          }).catch(() => {});
        }
      }
    } catch {
      state.savedItems = localBackup;
    }
    renderResults();
    renderSavedList();
  }

  async function loadInquiriesFromServer() {
    const localBackup = readLocal("cf_inquiries_backup");
    try {
      const resp = await fetch("/api/inquiries");
      if (!resp.ok) throw new Error();
      const data = await resp.json();
      const serverItems = data.items || [];
      if (serverItems.length) {
        state.inquiries = serverItems;
        persistLocal("cf_inquiries_backup", state.inquiries);
      } else if (localBackup.length) {
        state.inquiries = localBackup;
        for (const inq of localBackup.slice().reverse()) {
          fetch("/api/inquiry/send", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ...inq, send_via_smtp: false }),
          }).catch(() => {});
        }
      }
    } catch {
      state.inquiries = localBackup;
    }
    renderInquiriesList();
  }

  async function toggleSaveItem(item) {
    const existing = state.savedItems.find((s) => s.id === item.id || (item.url && s.url === item.url));
    if (existing) {
      await fetch(`/api/saved/${encodeURIComponent(existing.id)}`, { method: "DELETE" }).catch(() => {});
      state.savedItems = state.savedItems.filter((s) => s.id !== existing.id);
      persistLocal("cf_saved_backup", state.savedItems);
      showToast(t("toastRemoved"));
    } else {
      const payload = {
        id: item.id,
        search_type: item.search_type || state.searchType,
        country: item.country || state.country,
        title: item.title || "",
        supplier: item.supplier || "",
        domain: item.domain || "",
        url: item.url || "",
        description: item.description || "",
        price: item.price || "",
        price_note: item.price_note || "",
        availability: item.availability || "",
        specs: item.specs || {},
        contacts: item.contacts || {},
        matched_requirements: item.matched_requirements || [],
        unconfirmed_requirements: item.unconfirmed_requirements || [],
        match_score: item.match_score || 0,
        is_sample: Boolean(item.is_sample),
        note: "",
        search_query: (state.lastResponse && state.lastResponse.query) || "",
      };
      let savedRecord = { ...payload, saved_at: new Date().toISOString().slice(0, 16).replace("T", " ") };
      try {
        const resp = await fetch("/api/saved", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (resp.ok) {
          const data = await resp.json();
          savedRecord = data.item;
        }
      } catch {
        /* fallback */
      }
      state.savedItems = [savedRecord, ...state.savedItems.filter((s) => s.id !== savedRecord.id)];
      persistLocal("cf_saved_backup", state.savedItems);
      showToast(t("toastSaved"));
    }
    renderResults();
    renderSavedList();
    refreshModalSaveButton();
  }

  async function updateSavedNote(itemId, note) {
    await fetch(`/api/saved/${encodeURIComponent(itemId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ note }),
    }).catch(() => {});
    const target = state.savedItems.find((s) => s.id === itemId);
    if (target) target.note = note;
    persistLocal("cf_saved_backup", state.savedItems);
    showToast(t("toastNoteSaved"));
  }

  async function exportCsv(items) {
    try {
      const resp = await fetch("/api/export-csv", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items, lang: state.lang }),
      });
      if (!resp.ok) throw new Error();
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "component-finder.csv";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      showToast(t("toastCsvDone"));
    } catch {
      showToast(t("toastCsvFail"));
    }
  }

  async function copyText(text, successKey = "toastCopied") {
    try {
      await navigator.clipboard.writeText(text);
      if (successKey) showToast(t(successKey));
      return true;
    } catch {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      const ok = Boolean(document.execCommand && document.execCommand("copy"));
      area.remove();
      if (successKey) showToast(ok ? t(successKey) : t("toastCopyFail"));
      return ok;
    }
  }

  function copyForGoogleSheets(items) {
    if (!items.length) {
      showToast(t("toastNothing"));
      return;
    }
    const header = [t("thItem"), t("thWebsite"), t("thPrice"), t("thMatch"), t("thDetails"), t("saveNote"), "URL"];
    const rows = items.map((item) =>
      [
        item.title,
        item.supplier || item.domain,
        priceText(item),
        `${item.match_score || 0}%`,
        Object.entries(item.specs || {})
          .map(([k, v]) => `${specLabel(k)}: ${v}`)
          .join(" | "),
        item.note || "",
        item.url || "",
      ]
        .map((cell) => String(cell ?? "").replace(/\t|\r?\n/g, " "))
        .join("\t")
    );
    copyText([header.join("\t"), ...rows].join("\n"), "toastCopiedSheets");
  }

  function copyInquiriesForSheets() {
    if (!state.inquiries.length) {
      showToast(t("toastNothing"));
      return;
    }
    const header = ["Machine / Item", "Seller", "Status", "Quoted Price", "Channel", "Notes", "Date", "URL"];
    const rows = state.inquiries.map((inq) =>
      [
        inq.title,
        inq.supplier || inq.to_email || "",
        t(`inqStatus_${inq.status || "sent"}`),
        inq.quoted_price || "",
        t(`inqChannel_${inq.channel || "portal_copy"}`),
        inq.note || "",
        inq.created_at || "",
        inq.url || "",
      ]
        .map((c) => String(c ?? "").replace(/\t|\r?\n/g, " "))
        .join("\t")
    );
    copyText([header.join("\t"), ...rows].join("\n"), "toastCopiedSheets");
  }

  // ==================== SEARCH FLOW ====================
  function setLoading(isLoading, mode) {
    el.btnSubmit.disabled = isLoading;
    el.btnDemoQuick.disabled = isLoading;
    el.loadingPanel.classList.toggle("hidden", !isLoading);
    clearInterval(state.loadingTimer);
    if (!isLoading) return;

    const countryName = t(`country_${state.country}`);
    const stages =
      mode === "demo"
        ? [[t("loadingDemo"), t("loadingDemoSub")]]
        : [
            [t("loading1", { country: countryName }), t("loading1Sub")],
            [t("loading2"), t("loading2Sub")],
            [t("loading3"), t("loading3Sub")],
          ];
    let step = 0;
    const show = () => {
      el.loadingHeadline.textContent = stages[step][0];
      el.loadingSubtext.textContent = stages[step][1];
    };
    show();
    if (stages.length > 1) {
      state.loadingTimer = setInterval(() => {
        step = Math.min(step + 1, stages.length - 1);
        show();
      }, 2400);
    }
  }

  async function runSearch(modeOverride = null) {
    const component = el.inputComponent.value.trim();
    const requirements = el.inputRequirements.value.trim();
    if (!component) {
      showToast(t("toastTypeFirst"));
      el.inputComponent.focus();
      return;
    }

    const mode = modeOverride || el.selectMode.value;
    saveRecentSearch({ component, requirements, searchType: state.searchType, country: state.country });
    el.inputComponent.blur();
    el.inputRequirements.blur();
    el.welcomeState.classList.add("hidden");
    el.noticeBanner.classList.add("hidden");
    setLoading(true, mode);
    el.loadingPanel.scrollIntoView({ behavior: "smooth", block: "center" });

    try {
      const resp = await fetch("/api/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          component,
          requirements,
          max_results: Number(el.selectCount.value) || 8,
          supplier_filter: el.selectSupplier.value,
          mode,
          search_type: state.searchType,
          country: state.country,
        }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      state.lastResponse = data;
      state.results = data.results || [];
      el.inputFilter.value = "";
      el.resultsSection.classList.remove("hidden");
      renderResultsMeta();
      renderResults();
      el.resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      el.noticeBanner.textContent = t("searchFailed", { msg: err.message });
      el.noticeBanner.classList.remove("hidden");
    } finally {
      setLoading(false, mode);
    }
  }

  function renderResultsMeta() {
    const data = state.lastResponse;
    if (!data) return;
    if (data.notice_code) {
      el.noticeBanner.textContent = t(`notice_${data.notice_code}`);
      el.noticeBanner.classList.remove("hidden");
    } else {
      el.noticeBanner.classList.add("hidden");
    }
    const modeKey =
      data.mode_used === "live" ? "modeUsedLive" : data.mode_used === "demo_fallback" ? "modeUsedFallback" : "modeUsedDemo";
    const countryTag = data.country ? t(`country_${data.country}`) : "";
    el.resultsMetaText.textContent = `${countryTag} · ${t(modeKey)} · ${t("finishedIn", { s: data.elapsed_seconds })}`;

    const jumpLinks = data.direct_marketplace_links || [];
    if (jumpLinks.length) {
      el.directJumpBar.classList.remove("hidden");
      el.directJumpLinks.innerHTML = jumpLinks
        .map(
          (lnk) =>
            `<a href="${escapeHtml(safeUrl(lnk.url))}" target="_blank" rel="noopener noreferrer" class="jump-link-chip">${escapeHtml(
              lnk.name
            )} ↗</a>`
        )
        .join("");
    } else {
      el.directJumpBar.classList.add("hidden");
    }
  }

  // ==================== RENDER RESULTS ====================
  function getFilteredAndSortedResults() {
    const term = el.inputFilter.value.trim().toLowerCase();
    let list = state.results.slice();
    if (term) {
      list = list.filter((item) =>
        [item.title, item.supplier, item.domain, item.description, item.price, ...Object.entries(item.specs || {}).flat()]
          .join(" ")
          .toLowerCase()
          .includes(term)
      );
    }
    const sortBy = el.selectSort.value;
    if (sortBy === "supplier") list.sort((a, b) => (a.supplier || "").localeCompare(b.supplier || ""));
    else if (sortBy === "specs") list.sort((a, b) => Object.keys(b.specs || {}).length - Object.keys(a.specs || {}).length);
    else list.sort((a, b) => (b.rank_score ?? b.match_score ?? 0) - (a.rank_score ?? a.match_score ?? 0));
    return list;
  }

  function renderResults() {
    if (el.resultsSection.classList.contains("hidden")) return;
    const items = getFilteredAndSortedResults();
    el.resultsCountText.textContent = t("resultsCount", { n: items.length });
    const cards = state.viewMode === "cards";
    el.resultsCards.classList.toggle("hidden", !cards);
    el.resultsTableWrap.classList.toggle("hidden", cards);
    cards ? renderCardsView(items) : renderTableView(items);
  }

  function reqChips(item, short = true) {
    const ok = (item.matched_requirements || []).map((r) => `<span class="req-pill-ok">✓ ${escapeHtml(r)}</span>`);
    const check = (item.unconfirmed_requirements || []).map(
      (r) => `<span class="req-pill-check">? ${escapeHtml(t(short ? "checkReq" : "notConfirmed"))} ${escapeHtml(r)}</span>`
    );
    return [...ok, ...check].join("");
  }

  function specsGrid(item, limit = 6) {
    const entries = Object.entries(item.specs || {}).slice(0, limit);
    if (!entries.length) return `<div class="specs-mini-grid"><span class="muted">${escapeHtml(t("noSpecs"))}</span></div>`;
    return `<div class="specs-mini-grid">${entries
      .map(
        ([k, v]) =>
          `<div class="spec-cell"><span class="spec-key">${escapeHtml(specLabel(k))}</span><span class="spec-val">${escapeHtml(v)}</span></div>`
      )
      .join("")}</div>`;
  }

  function renderCardsView(items) {
    if (!items.length) {
      el.resultsCards.innerHTML = `<div class="card empty-saved"><h3>—</h3></div>`;
      return;
    }
    el.resultsCards.innerHTML = items
      .map((item) => {
        const saved = isItemSaved(item);
        const hasReqs = (item.matched_requirements || []).length + (item.unconfirmed_requirements || []).length > 0;
        const matchClass = (item.match_score || 0) >= 70 ? "match-high" : "match-mid";
        const id = escapeHtml(item.id);
        return `
          <article class="card result-card">
            <div class="result-card-top">
              <div class="result-head">
                <div class="supplier-row">
                  <span class="supplier-pill">${escapeHtml(item.supplier || item.domain)}</span>
                  ${item.is_sample ? `<span class="sample-pill">${escapeHtml(t("sampleBadge"))}</span>` : ""}
                  ${hasExtractedContacts(item) ? `<span class="contact-pill">${escapeHtml(t("contactFoundBadge"))}</span>` : ""}
                  <span class="domain-label">${escapeHtml(item.domain)}</span>
                </div>
                <h3 class="result-title" data-open-modal="${id}">${escapeHtml(item.title)}</h3>
              </div>
              <div class="price-box">
                <span class="price-text">${escapeHtml(priceText(item))}</span>
                ${hasReqs ? `<span class="match-badge ${matchClass}">${escapeHtml(t("matchPct", { n: item.match_score }))}</span>` : ""}
              </div>
            </div>
            <p class="result-desc">${escapeHtml(item.description || t("noDesc"))}</p>
            ${hasReqs ? `<div class="chip-row">${reqChips(item)}</div>` : ""}
            ${specsGrid(item)}
            <div class="card-actions">
              <a href="${escapeHtml(safeUrl(item.url))}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">${escapeHtml(openBtnLabel(item))}</a>
              <button type="button" class="btn btn-accent" data-ask-price="${id}">${escapeHtml(t("askPriceBtn"))}</button>
              <button type="button" class="btn btn-secondary" data-open-modal="${id}">${escapeHtml(t("viewDetails"))}</button>
              <button type="button" class="btn ${saved ? "btn-saved" : "btn-secondary"}" data-toggle-save="${id}">${escapeHtml(t(saved ? "saved" : "save"))}</button>
              ${
                state.lang === "zh" && item.url
                  ? `<a href="${escapeHtml(translateUrl(item.url))}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary">${escapeHtml(t("openTranslated"))}</a>`
                  : ""
              }
            </div>
          </article>`;
      })
      .join("");
  }

  function renderTableView(items) {
    if (!items.length) {
      el.resultsTableWrap.innerHTML = `<div class="empty-saved"><h3>—</h3></div>`;
      return;
    }
    const rows = items
      .map((item) => {
        const saved = isItemSaved(item);
        const id = escapeHtml(item.id);
        const topSpecs = Object.entries(item.specs || {})
          .slice(0, 4)
          .map(([k, v]) => `<strong>${escapeHtml(specLabel(k))}:</strong> ${escapeHtml(v)}`)
          .join("<br/>");
        return `
          <tr>
            <td>
              <strong class="result-title" data-open-modal="${id}">${escapeHtml(item.title)}</strong>
              ${item.is_sample ? ` <span class="sample-pill">${escapeHtml(t("sampleBadge"))}</span>` : ""}
              <div class="domain-label">${escapeHtml(item.domain)}</div>
            </td>
            <td><strong>${escapeHtml(priceText(item))}</strong></td>
            <td><span class="match-badge ${(item.match_score || 0) >= 70 ? "match-high" : "match-mid"}">${item.match_score}%</span></td>
            <td>${topSpecs || `<span class="muted">${escapeHtml(t("checkWebsite"))}</span>`}</td>
            <td class="nowrap">
              <button type="button" class="btn btn-accent" data-ask-price="${id}">${escapeHtml(t("askPriceBtn"))}</button>
              <button type="button" class="btn ${saved ? "btn-saved" : "btn-secondary"}" data-toggle-save="${id}">${escapeHtml(t(saved ? "saved" : "save"))}</button>
              <a href="${escapeHtml(safeUrl(item.url))}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">↗</a>
            </td>
          </tr>`;
      })
      .join("");
    el.resultsTableWrap.innerHTML = `
      <table class="compare-table">
        <thead><tr>
          <th>${escapeHtml(t("thItem"))}</th><th>${escapeHtml(t("thPrice"))}</th><th>${escapeHtml(t("thMatch"))}</th>
          <th>${escapeHtml(t("thDetails"))}</th><th>${escapeHtml(t("thActions"))}</th>
        </tr></thead>
        <tbody>${rows}</tbody>
      </table>`;
  }

  // ==================== SAVED LIST ====================
  function renderSavedList() {
    el.savedCountBadge.textContent = String(state.savedItems.length);
    if (!state.savedItems.length) {
      el.savedEmpty.classList.remove("hidden");
      el.savedList.innerHTML = "";
      return;
    }
    el.savedEmpty.classList.add("hidden");
    el.savedList.innerHTML = state.savedItems
      .map((item) => {
        const id = escapeHtml(item.id);
        const typeLabel = t(item.search_type === "machines" ? "typeLabelMachines" : "typeLabelParts");
        return `
          <article class="card saved-item">
            <div class="result-card-top">
              <div class="result-head">
                <div class="supplier-row">
                  <span class="type-pill">${escapeHtml(typeLabel)}</span>
                  <span class="supplier-pill">${escapeHtml(item.supplier || item.domain)}</span>
                  <span class="domain-label">${escapeHtml(t("savedAt", { d: item.saved_at || "" }))}</span>
                </div>
                <h3 class="result-title" data-open-saved-modal="${id}">${escapeHtml(item.title)}</h3>
              </div>
              <div class="price-box"><span class="price-text">${escapeHtml(priceText(item))}</span></div>
            </div>
            ${specsGrid(item)}
            <div class="note-row">
              <input type="text" class="note-input" data-note-input="${id}" value="${escapeHtml(item.note || "")}" placeholder="${escapeHtml(t("notePlaceholder"))}" />
              <button type="button" class="btn btn-secondary" data-save-note="${id}">${escapeHtml(t("saveNote"))}</button>
            </div>
            <div class="card-actions">
              <a href="${escapeHtml(safeUrl(item.url))}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">${escapeHtml(openBtnLabel(item))}</a>
              <button type="button" class="btn btn-accent" data-ask-price="${id}">${escapeHtml(t("askPriceBtn"))}</button>
              <button type="button" class="btn btn-danger" data-remove-saved="${id}">${escapeHtml(t("remove"))}</button>
            </div>
          </article>`;
      })
      .join("");
  }

  // ==================== INQUIRIES TRACKER ====================
  function renderInquiriesList() {
    el.inqCountBadge.textContent = String(state.inquiries.length);
    if (!state.inquiries.length) {
      el.inqEmpty.classList.remove("hidden");
      el.inqList.innerHTML = "";
      return;
    }
    el.inqEmpty.classList.add("hidden");
    const statuses = ["sent", "quoted", "negotiating", "closed"];
    el.inqList.innerHTML = state.inquiries
      .map((inq) => {
        const id = escapeHtml(inq.id);
        const curStatus = inq.status || "sent";
        const statusOpts = statuses
          .map((st) => `<option value="${st}" ${st === curStatus ? "selected" : ""}>${escapeHtml(t(`inqStatus_${st}`))}</option>`)
          .join("");
        return `
          <article class="card saved-item">
            <div class="result-card-top">
              <div class="result-head">
                <div class="supplier-row">
                  <span class="supplier-pill">${escapeHtml(inq.supplier || inq.to_email || "Seller")}</span>
                  <span class="contact-pill">${escapeHtml(t(`inqChannel_${inq.channel || "portal_copy"}`))}</span>
                  <span class="domain-label">${escapeHtml(inq.created_at || "")}</span>
                </div>
                <h3 class="result-title">${escapeHtml(inq.title)}</h3>
              </div>
              <div>
                <select class="select-input inq-status-select" data-inq-status="${id}">${statusOpts}</select>
              </div>
            </div>

            <div class="note-row">
              <input type="text" class="note-input" data-inq-quote="${id}" value="${escapeHtml(inq.quoted_price || "")}" placeholder="${escapeHtml(
          t("inqQuotedPlaceholder")
        )}" />
              <input type="text" class="note-input" data-inq-note="${id}" value="${escapeHtml(inq.note || "")}" placeholder="${escapeHtml(
          t("inqNotePlaceholder")
        )}" />
              <button type="button" class="btn btn-secondary" data-save-inq="${id}">${escapeHtml(t("inqSaveUpdate"))}</button>
            </div>

            <details>
              <summary class="muted" style="cursor:pointer;font-weight:600;">${escapeHtml(t("inqViewMsg"))}</summary>
              <div class="inq-msg-preview" style="margin-top:8px;">${escapeHtml(inq.message || "")}</div>
            </details>

            <div class="card-actions">
              <a href="${escapeHtml(safeUrl(inq.url))}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">${escapeHtml(t("openWebsite"))}</a>
              <button type="button" class="btn btn-danger" data-delete-inq="${id}">${escapeHtml(t("remove"))}</button>
            </div>
          </article>`;
      })
      .join("");
  }

  async function updateInquiryRecord(id, fields) {
    await fetch(`/api/inquiries/${encodeURIComponent(id)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(fields),
    }).catch(() => {});
    const target = state.inquiries.find((i) => i.id === id);
    if (target) Object.assign(target, fields);
    persistLocal("cf_inquiries_backup", state.inquiries);
    showToast(t("toastNoteSaved"));
    renderInquiriesList();
  }

  async function deleteInquiryRecord(id) {
    await fetch(`/api/inquiries/${encodeURIComponent(id)}`, { method: "DELETE" }).catch(() => {});
    state.inquiries = state.inquiries.filter((i) => i.id !== id);
    persistLocal("cf_inquiries_backup", state.inquiries);
    renderInquiriesList();
    showToast(t("toastRemoved"));
  }

  // ==================== ASK PRICE AGENT MODAL ====================
  function getSelectedTopics() {
    return Array.from(el.agentModal.querySelectorAll(".topic-checks input:checked")).map((cb) => cb.value);
  }

  function loadBuyerProfile() {
    try {
      const prof = JSON.parse(localStorage.getItem("cf_buyer_profile") || "{}");
      el.agentBuyerName.value = prof.name || "";
      el.agentBuyerContact.value = prof.contact || "";
      el.agentBuyerCountry.value = prof.country || "";
    } catch {
      /* ignore */
    }
  }

  function saveBuyerProfile() {
    persistLocal("cf_buyer_profile", {
      name: el.agentBuyerName.value.trim(),
      contact: el.agentBuyerContact.value.trim(),
      country: el.agentBuyerCountry.value.trim(),
    });
  }

  function renderDetectedContacts(contacts) {
    const chips = [];
    (contacts.emails || []).forEach((em) => chips.push(`<span class="req-pill-ok">✉ ${escapeHtml(em)}</span>`));
    (contacts.phones || []).forEach((ph) => chips.push(`<span class="contact-pill">📞 ${escapeHtml(ph)}</span>`));
    if (contacts.whatsapp) chips.push(`<span class="req-pill-ok">🟢 WhatsApp: +${escapeHtml(contacts.whatsapp)}</span>`);
    if (contacts.wechat) chips.push(`<span class="req-pill-ok">💬 WeChat: ${escapeHtml(contacts.wechat)}</span>`);
    el.agentContactsChips.innerHTML = chips.join("");

    if ((contacts.emails || []).length && !el.agentToEmail.value) {
      el.agentToEmail.value = contacts.emails[0];
    }

    if (contacts.is_portal && !(contacts.emails || []).length) {
      el.agentContactsHint.textContent = t("agentPortalHint");
    } else if (!(contacts.emails || []).length) {
      el.agentContactsHint.textContent = t("agentNoDirectEmail");
    } else {
      el.agentContactsHint.textContent = "";
    }

    el.agentBtnWhatsApp.classList.toggle("hidden", !contacts.whatsapp);
    const showAutoEmail = Boolean(state.capabilities.smtp_email || el.agentToEmail.value.trim());
    el.agentBtnAutoEmail.classList.toggle("hidden", !showAutoEmail);
  }

  async function refreshAgentDraft(scanContacts = false) {
    const item = state.activeAgentItem;
    if (!item) return;
    saveBuyerProfile();
    if (scanContacts) el.agentScanningBar.classList.remove("hidden");

    try {
      const resp = await fetch("/api/inquiry/prepare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: item.title || "",
          url: item.url || "",
          supplier: item.supplier || item.domain || "",
          search_type: item.search_type || state.searchType,
          country: item.country || state.country,
          specs: item.specs || {},
          contacts: state.activeAgentContacts || item.contacts || {},
          is_sample: Boolean(item.is_sample),
          inquiry_lang: el.agentLang.value,
          topics: getSelectedTopics(),
          custom_note: el.agentCustomNote.value.trim(),
          buyer_name: el.agentBuyerName.value.trim(),
          buyer_contact: el.agentBuyerContact.value.trim(),
          buyer_country: el.agentBuyerCountry.value.trim(),
          scan_contacts: scanContacts,
        }),
      });
      if (!resp.ok) throw new Error();
      const data = await resp.json();
      state.activeAgentContacts = data.contacts || {};
      item.contacts = state.activeAgentContacts;
      state.activeAgentLinks = data.links || {};
      el.agentSubject.value = data.draft.subject || "";
      el.agentMessage.value = data.draft.message || "";
      renderDetectedContacts(state.activeAgentContacts);
    } catch {
      /* keep current draft */
    } finally {
      el.agentScanningBar.classList.add("hidden");
    }
  }

  function openAskPriceModal(item) {
    if (!item) return;
    closeModal();
    state.activeAgentItem = item;
    state.activeAgentContacts = item.contacts || {};
    el.agentItemSupplier.textContent = item.supplier || item.domain || "Seller";
    el.agentItemTitle.textContent = item.title || "";
    el.agentToEmail.value = ((item.contacts && item.contacts.emails) || [])[0] || "";
    el.agentCustomNote.value = "";
    el.agentLang.value = "auto";
    loadBuyerProfile();
    renderDetectedContacts(state.activeAgentContacts);

    el.agentModal.classList.remove("hidden");
    document.body.classList.add("modal-open");
    refreshAgentDraft(true);
  }

  function closeAgentModal() {
    el.agentModal.classList.add("hidden");
    document.body.classList.remove("modal-open");
    state.activeAgentItem = null;
  }

  async function logOrSendInquiry(channel, sendViaSmtp = false) {
    const item = state.activeAgentItem;
    if (!item) return null;
    saveBuyerProfile();

    const payload = {
      item_id: item.id || "",
      title: item.title || "",
      supplier: item.supplier || item.domain || "",
      url: item.url || "",
      to_email: el.agentToEmail.value.trim(),
      channel,
      subject: el.agentSubject.value.trim(),
      message: el.agentMessage.value.trim(),
      reply_to: el.agentBuyerContact.value.trim(),
      send_via_smtp: sendViaSmtp,
      status: "sent",
    };

    try {
      const resp = await fetch("/api/inquiry/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      if (sendViaSmtp && data.status === "smtp_failed") {
        return { smtpFailed: true, detail: data.detail };
      }
      if (data.item) {
        state.inquiries = [data.item, ...state.inquiries.filter((i) => i.id !== data.item.id)];
        persistLocal("cf_inquiries_backup", state.inquiries);
        renderInquiriesList();
      }
      return data;
    } catch {
      const fallback = {
        ...payload,
        id: `inq-${Date.now()}`,
        created_at: new Date().toISOString().slice(0, 16).replace("T", " "),
      };
      state.inquiries.unshift(fallback);
      persistLocal("cf_inquiries_backup", state.inquiries);
      renderInquiriesList();
      return { item: fallback };
    }
  }

  // ==================== DETAIL MODAL ====================
  function openModal(item) {
    if (!item) return;
    state.activeModalItem = item;
    el.modalSupplier.textContent = item.supplier || item.domain || "";
    el.modalSample.classList.toggle("hidden", !item.is_sample);
    el.modalTitle.textContent = item.title || "";
    el.modalPrice.textContent = priceText(item);
    el.modalAvailability.textContent = availabilityText(item);
    el.modalDescription.textContent = item.description || t("noDesc");
    el.modalBtnOpen.href = safeUrl(item.url);
    el.modalBtnOpen.textContent = openBtnLabel(item);
    el.modalBtnTranslate.classList.toggle("hidden", !(state.lang === "zh" && item.url));
    if (item.url) el.modalBtnTranslate.href = translateUrl(item.url);

    const hasReqs = (item.matched_requirements || []).length + (item.unconfirmed_requirements || []).length > 0;
    el.modalReqsBlock.classList.toggle("hidden", !hasReqs);
    el.modalReqsList.innerHTML = hasReqs ? reqChips(item, false) : "";

    const specs = Object.entries(item.specs || {});
    el.modalSpecsTbody.innerHTML = specs.length
      ? specs.map(([k, v]) => `<tr><td>${escapeHtml(specLabel(k))}</td><td>${escapeHtml(v)}</td></tr>`).join("")
      : `<tr><td colspan="2" class="muted">${escapeHtml(t("noSpecs"))}</td></tr>`;

    refreshModalSaveButton();
    el.modal.classList.remove("hidden");
    document.body.classList.add("modal-open");
  }

  function refreshModalSaveButton() {
    if (!state.activeModalItem) return;
    const saved = isItemSaved(state.activeModalItem);
    el.modalBtnSave.textContent = t(saved ? "saved" : "save");
    el.modalBtnSave.className = `btn ${saved ? "btn-saved" : "btn-secondary"}`;
  }

  function closeModal() {
    el.modal.classList.add("hidden");
    document.body.classList.remove("modal-open");
    state.activeModalItem = null;
  }

  // ==================== EVENTS ====================
  el.tabSearch.addEventListener("click", () => switchTab("search"));
  el.tabSaved.addEventListener("click", () => switchTab("saved"));
  el.tabInquiries.addEventListener("click", () => switchTab("inquiries"));
  el.btnGoSearch.addEventListener("click", () => switchTab("search"));
  el.btnInqGoSearch.addEventListener("click", () => switchTab("search"));
  el.btnLang.addEventListener("click", () => setLanguage(state.lang === "zh" ? "en" : "zh"));
  el.btnTextSize.addEventListener("click", () => {
    const next = !document.body.classList.contains("large-text");
    document.body.classList.toggle("large-text", next);
    localStorage.setItem("cf_large_text", next ? "1" : "0");
    updateTextSizeButton();
  });

  el.countryPills.addEventListener("click", (e) => {
    const pill = e.target.closest("[data-country]");
    if (pill) setCountry(pill.dataset.country);
  });

  el.typeParts.addEventListener("click", () => setSearchType("parts"));
  el.typeMachines.addEventListener("click", () => setSearchType("machines"));
  el.inputRequirements.addEventListener("input", updateRequirementChips);
  el.form.addEventListener("submit", (e) => {
    e.preventDefault();
    runSearch();
  });

  el.btnDemoQuick.addEventListener("click", () => {
    if (!el.inputComponent.value.trim()) {
      const ex = EXAMPLES[state.searchType][state.searchType === "machines" ? 1 : 0];
      el.inputComponent.value = ex.comp;
      el.inputRequirements.value = typeof ex.req === "object" ? ex.req[state.lang] : ex.req;
      updateRequirementChips();
    }
    runSearch("demo");
  });

  el.btnClear.addEventListener("click", () => {
    el.inputComponent.value = "";
    el.inputRequirements.value = "";
    updateRequirementChips();
    el.inputComponent.focus();
  });

  el.examplesList.addEventListener("click", (e) => {
    const chip = e.target.closest("[data-example-idx]");
    if (!chip) return;
    const ex = EXAMPLES[state.searchType][Number(chip.dataset.exampleIdx)];
    el.inputComponent.value = ex.comp;
    el.inputRequirements.value = typeof ex.req === "object" ? ex.req[state.lang] : ex.req;
    if (ex.country) setCountry(ex.country);
    updateRequirementChips();
  });

  el.recentList.addEventListener("click", (e) => {
    const chip = e.target.closest("[data-recent-idx]");
    if (!chip) return;
    const item = state.recentSearches[Number(chip.dataset.recentIdx)];
    if (!item) return;
    if (item.searchType !== state.searchType) {
      state.searchType = item.searchType === "machines" ? "machines" : "parts";
      localStorage.setItem("cf_search_type", state.searchType);
      applySearchType(true);
    }
    if (item.country) setCountry(item.country);
    el.inputComponent.value = item.component;
    el.inputRequirements.value = item.requirements;
    updateRequirementChips();
    runSearch();
  });

  el.inputFilter.addEventListener("input", renderResults);
  el.selectSort.addEventListener("change", renderResults);
  el.btnViewCards.addEventListener("click", () => {
    state.viewMode = "cards";
    el.btnViewCards.classList.add("active");
    el.btnViewTable.classList.remove("active");
    renderResults();
  });
  el.btnViewTable.addEventListener("click", () => {
    state.viewMode = "table";
    el.btnViewTable.classList.add("active");
    el.btnViewCards.classList.remove("active");
    renderResults();
  });

  el.btnExportResults.addEventListener("click", () => exportCsv(getFilteredAndSortedResults()));
  el.btnDownloadSavedCsv.addEventListener("click", () => exportCsv(state.savedItems));
  el.btnCopySheets.addEventListener("click", () => copyForGoogleSheets(state.savedItems));
  el.btnCopyInqSheets.addEventListener("click", copyInquiriesForSheets);

  document.addEventListener("click", (e) => {
    const askBtn = e.target.closest("[data-ask-price]");
    if (askBtn) {
      const item = findItemAnywhere(askBtn.dataset.askPrice);
      if (item) openAskPriceModal(item);
      return;
    }

    const openBtn = e.target.closest("[data-open-modal]");
    if (openBtn) return openModal(state.results.find((r) => r.id === openBtn.dataset.openModal));

    const openSaved = e.target.closest("[data-open-saved-modal]");
    if (openSaved) return openModal(state.savedItems.find((r) => r.id === openSaved.dataset.openSavedModal));

    const saveBtn = e.target.closest("[data-toggle-save]");
    if (saveBtn) {
      const item = state.results.find((r) => r.id === saveBtn.dataset.toggleSave);
      if (item) toggleSaveItem(item);
      return;
    }

    const noteBtn = e.target.closest("[data-save-note]");
    if (noteBtn) {
      const id = noteBtn.dataset.saveNote;
      const input = document.querySelector(`[data-note-input="${CSS.escape(id)}"]`);
      if (input) updateSavedNote(id, input.value);
      return;
    }

    const removeBtn = e.target.closest("[data-remove-saved]");
    if (removeBtn) {
      const item = state.savedItems.find((s) => s.id === removeBtn.dataset.removeSaved);
      if (item) toggleSaveItem(item);
      return;
    }

    const saveInqBtn = e.target.closest("[data-save-inq]");
    if (saveInqBtn) {
      const id = saveInqBtn.dataset.saveInq;
      const qInput = document.querySelector(`[data-inq-quote="${CSS.escape(id)}"]`);
      const nInput = document.querySelector(`[data-inq-note="${CSS.escape(id)}"]`);
      const sSelect = document.querySelector(`[data-inq-status="${CSS.escape(id)}"]`);
      const quoted = qInput ? qInput.value.trim() : "";
      const nextStatus = quoted && sSelect && sSelect.value === "sent" ? "quoted" : sSelect ? sSelect.value : "sent";
      updateInquiryRecord(id, {
        quoted_price: quoted,
        note: nInput ? nInput.value.trim() : "",
        status: nextStatus,
      });
      return;
    }

    const delInqBtn = e.target.closest("[data-delete-inq]");
    if (delInqBtn) {
      deleteInquiryRecord(delInqBtn.dataset.deleteInq);
    }
  });

  document.addEventListener("change", (e) => {
    const stSelect = e.target.closest("[data-inq-status]");
    if (stSelect) {
      updateInquiryRecord(stSelect.dataset.inqStatus, { status: stSelect.value });
    }
  });

  // Detail modal events
  el.modalClose.addEventListener("click", closeModal);
  el.modal.addEventListener("click", (e) => {
    if (e.target === el.modal) closeModal();
  });
  el.modalBtnAsk.addEventListener("click", () => {
    if (state.activeModalItem) openAskPriceModal(state.activeModalItem);
  });
  el.modalBtnSave.addEventListener("click", () => {
    if (state.activeModalItem) toggleSaveItem(state.activeModalItem);
  });
  el.modalBtnCopy.addEventListener("click", () => {
    const item = state.activeModalItem;
    if (!item) return;
    const lines = [
      item.title,
      `${t("thWebsite")}: ${item.supplier || item.domain}`,
      `${t("thPrice")}: ${priceText(item)}`,
      `URL: ${item.url}`,
      "",
      ...Object.entries(item.specs || {}).map(([k, v]) => `${specLabel(k)}: ${v}`),
    ];
    copyText(lines.join("\n"), "toastCopied");
  });

  // Ask Price Agent modal events
  el.agentClose.addEventListener("click", closeAgentModal);
  el.agentModal.addEventListener("click", (e) => {
    if (e.target === el.agentModal) closeAgentModal();
  });
  el.agentToEmail.addEventListener("input", () => {
    el.agentBtnAutoEmail.classList.toggle("hidden", !(state.capabilities.smtp_email || el.agentToEmail.value.trim()));
  });
  el.agentLang.addEventListener("change", () => refreshAgentDraft(false));
  el.agentModal.querySelectorAll(".topic-checks input").forEach((cb) => {
    cb.addEventListener("change", () => refreshAgentDraft(false));
  });
  el.agentBtnRegenerate.addEventListener("click", () => refreshAgentDraft(false));

  el.agentBtnCopyOpen.addEventListener("click", async () => {
    const item = state.activeAgentItem;
    if (!item) return;
    await copyText(el.agentMessage.value, null);
    await logOrSendInquiry("portal_copy", false);
    const targetUrl = (state.activeAgentContacts && state.activeAgentContacts.contact_url) || item.url;
    if (targetUrl) window.open(safeUrl(targetUrl), "_blank", "noopener");
    showToast(t("agentLoggedToast"));
    closeAgentModal();
  });

  el.agentBtnWhatsApp.addEventListener("click", async () => {
    const wa = (state.activeAgentContacts && state.activeAgentContacts.whatsapp) || "";
    if (!wa) return;
    await logOrSendInquiry("whatsapp", false);
    const waUrl = `https://wa.me/${encodeURIComponent(wa.replace(/\D/g, ""))}?text=${encodeURIComponent(el.agentMessage.value)}`;
    window.open(waUrl, "_blank", "noopener");
    closeAgentModal();
  });

  el.agentBtnMailApp.addEventListener("click", async () => {
    const to = el.agentToEmail.value.trim();
    await logOrSendInquiry("mailto", false);
    const mailto = `mailto:${encodeURIComponent(to)}?subject=${encodeURIComponent(el.agentSubject.value)}&body=${encodeURIComponent(
      el.agentMessage.value
    )}`;
    window.location.href = mailto;
    closeAgentModal();
  });

  el.agentBtnAutoEmail.addEventListener("click", async () => {
    const to = el.agentToEmail.value.trim();
    if (!to || !to.includes("@")) {
      el.agentToEmail.focus();
      showToast(t("agentEmailPlaceholder"));
      return;
    }
    el.agentBtnAutoEmail.disabled = true;
    const res = await logOrSendInquiry("smtp", true);
    el.agentBtnAutoEmail.disabled = false;
    if (res && res.smtpFailed) {
      showToast(t("agentSmtpNotSet"));
      const mailto = `mailto:${encodeURIComponent(to)}?subject=${encodeURIComponent(el.agentSubject.value)}&body=${encodeURIComponent(
        el.agentMessage.value
      )}`;
      window.location.href = mailto;
      await logOrSendInquiry("mailto", false);
      closeAgentModal();
      return;
    }
    showToast(t("agentEmailSentOk"));
    closeAgentModal();
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!el.agentModal.classList.contains("hidden")) closeAgentModal();
      else if (!el.modal.classList.contains("hidden")) closeModal();
    }
  });

  // ==================== INIT ====================
  const storedLang = localStorage.getItem("cf_lang");
  state.lang = storedLang || ((navigator.language || "").toLowerCase().startsWith("zh") ? "zh" : "en");
  state.searchType = localStorage.getItem("cf_search_type") === "machines" ? "machines" : "parts";
  state.country = COUNTRIES.includes(localStorage.getItem("cf_country")) ? localStorage.getItem("cf_country") : "global";
  document.body.classList.toggle("large-text", localStorage.getItem("cf_large_text") === "1");
  applySearchType(true);
  applyLanguage();
  loadCapabilities();
  loadRecentSearches();
  loadSavedFromServer();
  loadInquiriesFromServer();
})();
