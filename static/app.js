(() => {
  const I18N = window.I18N;
  const SPEC_LABELS_ZH = window.SPEC_LABELS_ZH || {};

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
      ["machineseeker", "Machineseeker"],
      ["machinio", "Machinio"],
      ["exapro", "Exapro"],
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
      { en: "Gallus EM 410", zh: "Gallus EM 410", comp: "Gallus EM 410", req: "" },
      { en: "Gallus ECS 340", zh: "Gallus ECS 340", comp: "Gallus ECS 340", req: "" },
    ],
  };

  const state = {
    lang: "en",
    searchType: "parts",
    results: [],
    lastResponse: null,
    savedItems: [],
    viewMode: "cards",
    activeModalItem: null,
    recentSearches: [],
    loadingTimer: null,
    loadingMode: "live",
  };

  const $ = (id) => document.getElementById(id);
  const el = {
    tabSearch: $("tab-search"),
    tabSaved: $("tab-saved"),
    savedCountBadge: $("saved-count-badge"),
    btnLang: $("btn-lang"),
    btnTextSize: $("btn-text-size"),
    viewSearch: $("view-search"),
    viewSaved: $("view-saved"),
    typeParts: $("type-parts"),
    typeMachines: $("type-machines"),
    labelWhat: $("label-what"),
    form: $("search-form"),
    inputComponent: $("input-component"),
    inputRequirements: $("input-requirements"),
    reqPreviewChips: $("req-preview-chips"),
    selectRegion: $("select-region"),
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
    modalBtnSave: $("modal-btn-save"),
    modalBtnCopy: $("modal-btn-copy"),
    modalBtnTranslate: $("modal-btn-translate"),
    modalBtnOpen: $("modal-btn-open"),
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

  function translateUrl(url) {
    return `https://translate.google.com/translate?sl=auto&tl=zh-CN&u=${encodeURIComponent(url)}`;
  }

  let toastTimeout = null;
  function showToast(message) {
    el.toast.textContent = message;
    el.toast.classList.remove("hidden");
    clearTimeout(toastTimeout);
    toastTimeout = setTimeout(() => el.toast.classList.add("hidden"), 3200);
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
    applySearchType(false);
    updateRequirementChips();
    renderRecentSearches();
    renderResultsMeta();
    renderResults();
    renderSavedList();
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
    const isSearch = tab === "search";
    el.tabSearch.classList.toggle("active", isSearch);
    el.tabSaved.classList.toggle("active", !isSearch);
    el.viewSearch.classList.toggle("hidden", !isSearch);
    el.viewSaved.classList.toggle("hidden", isSearch);
    if (!isSearch) renderSavedList();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // ==================== RECENT SEARCHES ====================
  function loadRecentSearches() {
    try {
      const stored = JSON.parse(localStorage.getItem("cf_recent_searches_v2") || "[]");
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
            r.searchType === entry.searchType
          )
      ),
    ].slice(0, 6);
    localStorage.setItem("cf_recent_searches_v2", JSON.stringify(state.recentSearches));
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
        const req = item.requirements ? " · " + escapeHtml(item.requirements.slice(0, 24)) : "";
        return `<button type="button" class="recent-chip" data-recent-idx="${idx}">${icon} ${escapeHtml(item.component)}${req}</button>`;
      })
      .join("");
  }

  // ==================== API ====================
  function persistSavedLocally() {
    try {
      localStorage.setItem("cf_saved_backup", JSON.stringify(state.savedItems));
    } catch {
      /* ignore storage quota errors */
    }
  }

  function loadSavedLocally() {
    try {
      const raw = JSON.parse(localStorage.getItem("cf_saved_backup") || "[]");
      return Array.isArray(raw) ? raw : [];
    } catch {
      return [];
    }
  }

  async function loadSavedFromServer() {
    const localBackup = loadSavedLocally();
    try {
      const resp = await fetch("/api/saved");
      if (!resp.ok) throw new Error();
      const data = await resp.json();
      const serverItems = data.items || [];
      if (serverItems.length) {
        state.savedItems = serverItems;
        persistSavedLocally();
      } else if (localBackup.length) {
        // Restore local backup if cloud free-tier container restarted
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

  async function toggleSaveItem(item) {
    const existing = state.savedItems.find((s) => s.id === item.id || (item.url && s.url === item.url));
    if (existing) {
      await fetch(`/api/saved/${encodeURIComponent(existing.id)}`, { method: "DELETE" }).catch(() => {});
      state.savedItems = state.savedItems.filter((s) => s.id !== existing.id);
      persistSavedLocally();
      showToast(t("toastRemoved"));
    } else {
      const payload = {
        id: item.id,
        search_type: item.search_type || state.searchType,
        title: item.title || "",
        supplier: item.supplier || "",
        domain: item.domain || "",
        url: item.url || "",
        description: item.description || "",
        price: item.price || "",
        price_note: item.price_note || "",
        availability: item.availability || "",
        specs: item.specs || {},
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
        /* fallback to local backup */
      }
      state.savedItems = [savedRecord, ...state.savedItems.filter((s) => s.id !== savedRecord.id)];
      persistSavedLocally();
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
    persistSavedLocally();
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

  async function copyText(text, successKey) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(t(successKey));
    } catch {
      // Fallback for phones / non-HTTPS pages where the Clipboard API is unavailable
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      const ok = document.execCommand && document.execCommand("copy");
      area.remove();
      showToast(ok ? t(successKey) : t("toastCopyFail"));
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

  // ==================== SEARCH FLOW ====================
  function setLoading(isLoading, mode) {
    el.btnSubmit.disabled = isLoading;
    el.btnDemoQuick.disabled = isLoading;
    el.loadingPanel.classList.toggle("hidden", !isLoading);
    clearInterval(state.loadingTimer);
    if (!isLoading) return;

    const stages =
      mode === "demo"
        ? [["loadingDemo", "loadingDemoSub"]]
        : [
            ["loading1", "loading1Sub"],
            ["loading2", "loading2Sub"],
            ["loading3", "loading3Sub"],
          ];
    let step = 0;
    const show = () => {
      el.loadingHeadline.textContent = t(stages[step][0]);
      el.loadingSubtext.textContent = t(stages[step][1]);
    };
    show();
    if (stages.length > 1) {
      state.loadingTimer = setInterval(() => {
        step = Math.min(step + 1, stages.length - 1);
        show();
      }, 2500);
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
    saveRecentSearch({ component, requirements, searchType: state.searchType });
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
          region: el.selectRegion.value,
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
    el.resultsMetaText.textContent = `${t(modeKey)} · ${t("finishedIn", { s: data.elapsed_seconds })}`;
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
              <a href="${escapeHtml(safeUrl(item.url))}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">${escapeHtml(t("openWebsite"))}</a>
              ${
                state.lang === "zh" && item.url
                  ? `<a href="${escapeHtml(translateUrl(item.url))}" target="_blank" rel="noopener noreferrer" class="btn btn-secondary">${escapeHtml(t("openTranslated"))}</a>`
                  : ""
              }
              <button type="button" class="btn btn-secondary" data-open-modal="${id}">${escapeHtml(t("viewDetails"))}</button>
              <button type="button" class="btn ${saved ? "btn-saved" : "btn-secondary"}" data-toggle-save="${id}">${escapeHtml(t(saved ? "saved" : "save"))}</button>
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
                  ${item.is_sample ? `<span class="sample-pill">${escapeHtml(t("sampleBadge"))}</span>` : ""}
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
              <a href="${escapeHtml(safeUrl(item.url))}" target="_blank" rel="noopener noreferrer" class="btn btn-primary">${escapeHtml(t("openWebsite"))}</a>
              <button type="button" class="btn btn-danger" data-remove-saved="${id}">${escapeHtml(t("remove"))}</button>
            </div>
          </article>`;
      })
      .join("");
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
  el.btnGoSearch.addEventListener("click", () => switchTab("search"));
  el.btnLang.addEventListener("click", () => setLanguage(state.lang === "zh" ? "en" : "zh"));
  el.btnTextSize.addEventListener("click", () => {
    const next = !document.body.classList.contains("large-text");
    document.body.classList.toggle("large-text", next);
    localStorage.setItem("cf_large_text", next ? "1" : "0");
    updateTextSizeButton();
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

  document.addEventListener("click", (e) => {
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
    }
  });

  el.modalClose.addEventListener("click", closeModal);
  el.modal.addEventListener("click", (e) => {
    if (e.target === el.modal) closeModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !el.modal.classList.contains("hidden")) closeModal();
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

  // ==================== INIT ====================
  const storedLang = localStorage.getItem("cf_lang");
  state.lang = storedLang || ((navigator.language || "").toLowerCase().startsWith("zh") ? "zh" : "en");
  state.searchType = localStorage.getItem("cf_search_type") === "machines" ? "machines" : "parts";
  document.body.classList.toggle("large-text", localStorage.getItem("cf_large_text") === "1");
  applySearchType(true);
  applyLanguage();
  loadRecentSearches();
  loadSavedFromServer();
})();
