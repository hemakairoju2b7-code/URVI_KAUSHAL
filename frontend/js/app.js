/* ============================================================================
   UrviKaushal — Main Application Controller
   - Opens directly to HOME / TODAY (no login, no signup, no onboarding wall).
   - Displays a top hero banner image tailored to the farmer's crop type.
   - Immediately fetches existing fields from MySQL via the FastAPI backend.
   ============================================================================ */

(function () {
  window.AppState = {
    lang: localStorage.getItem("farm_assistant_lang") || "en",
    page: "home",
    fields: [],
    selectedFieldId: null,
    dashboard: null,
    analysis: null,
    history: null,
    irrigationHistory: null,
    crops: [],
    modelOptions: null,
  };

  window.escapeHtml = function (str) {
    if (str == null) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  };

  window.escapeAttr = function (str) {
    return window.escapeHtml(str).replace(/\n/g, " ");
  };

  window.formatDateTime = function (isoStr) {
    if (!isoStr) return "";
    const d = new Date(isoStr);
    if (isNaN(d.getTime())) return String(isoStr);
    return d.toLocaleString(undefined, {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  };

  window.formatShortDate = function (dateStr) {
    if (!dateStr) return "";
    const d = new Date(dateStr + "T00:00:00");
    if (isNaN(d.getTime())) return dateStr;
    return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  };

  window.getCropBannerImage = function (field) {
    const cat = ((field && field.plant_category) || "").toLowerCase().trim();
    if (cat === "legume") return "/static/images/crop_legume.jpg";
    if (cat === "vegetable") return "/static/images/crop_vegetable.jpg";
    return "/static/images/crop_cereal.jpg";
  };

  function renderCropHeroBanner() {
    const banner = document.getElementById("crop-hero-banner");
    if (!banner) return;

    const field = window.AppState.dashboard && window.AppState.dashboard.field;
    if (!field) {
      banner.classList.add("hidden");
      banner.innerHTML = "";
      return;
    }

    const imgUrl = window.getCropBannerImage(field);
    const catLabel = (field.plant_category || "cereal").toUpperCase();
    const subtitleParts = [field.field_name, field.location_name, field.soil_type ? `${field.soil_type} Soil` : null]
      .filter(Boolean)
      .join(" · ");

    banner.style.backgroundImage = `linear-gradient(95deg, rgba(32, 39, 16, 0.86) 0%, rgba(32, 39, 16, 0.56) 52%, rgba(32, 39, 16, 0.22) 100%), url('${imgUrl}')`;
    banner.innerHTML = `
      <div class="crop-hero-content">
        <span class="crop-hero-badge">${window.escapeHtml(catLabel)}</span>
        <div class="crop-hero-title">${window.escapeHtml(field.crop_name)}</div>
        <div class="crop-hero-sub">${window.escapeHtml(subtitleParts)}</div>
      </div>
    `;
    banner.classList.remove("hidden");
  }

  window.renderStatusPill = function (tier, lang) {
    const icons = {
      normal: '<svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><polyline points="4 10 8.5 14.5 16 6"/></svg>',
      attention: '<svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><circle cx="10" cy="10" r="8"/><line x1="10" y1="6" x2="10" y2="10.5"/><circle cx="10" cy="14" r="0.8" fill="currentColor"/></svg>',
      high_concern: '<svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="M10 3L2 17h16L10 3z"/><line x1="10" y1="8.5" x2="10" y2="12"/><circle cx="10" cy="14.8" r="0.8" fill="currentColor"/></svg>',
    };
    return `<span class="status-pill tier-${tier}">${icons[tier] || icons.attention}<span>${window.t("tier_" + tier, lang)}</span></span>`;
  };

  window.showBanner = function (msg, isError) {
    const el = document.getElementById("status-banner");
    if (!msg) {
      el.classList.add("hidden");
      el.textContent = "";
      return;
    }
    el.textContent = msg;
    el.classList.remove("hidden");
    el.classList.toggle("error", Boolean(isError));
  };

  function applyStaticTranslations() {
    document.documentElement.lang = window.AppState.lang;
    document.title = `${window.t("appTitle", window.AppState.lang)} — ${window.t("appSubtitle", window.AppState.lang)}`;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = window.t(el.dataset.i18n, window.AppState.lang);
    });
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.lang === window.AppState.lang);
    });
  }

  function updateFieldSelector() {
    const wrap = document.getElementById("field-selector-wrap");
    const select = document.getElementById("field-select");
    const fields = window.AppState.fields;

    if (fields.length > 1) {
      wrap.classList.remove("hidden");
      select.innerHTML = fields
        .map(
          (f) =>
            `<option value="${f.field_id}" ${f.field_id === window.AppState.selectedFieldId ? "selected" : ""}>${window.escapeHtml(f.field_name)} — ${window.escapeHtml(f.crop_name)}</option>`
        )
        .join("");
    } else {
      wrap.classList.add("hidden");
    }
  }

  function renderEmptyFarmState() {
    const lang = window.AppState.lang;
    return `
      <section class="empty-state" style="margin-top:20px">
        <svg viewBox="0 0 48 48" width="54" height="54" fill="none" stroke="var(--sage)" stroke-width="2.5" aria-hidden="true">
          <path d="M24 40V20"/>
          <path d="M24 23C24 13 14 8 8 10c0 8 5 15 16 13Z"/>
          <path d="M24 20C24 10 34 5 40 7c0 8-5 15-16 13Z"/>
        </svg>
        <h2>${window.t("noFieldsTitle", lang)}</h2>
        <p>${window.t("noFieldsBody", lang)}</p>
        <button type="button" class="btn btn-primary" id="empty-add-field-btn">${window.t("addMyFieldBtn", lang)}</button>
      </section>
    `;
  }

  function bindPageEvents() {
    document.querySelectorAll("[data-speak]").forEach((btn) => {
      btn.addEventListener("click", () => {
        window.VoiceAssistant.speak(btn.dataset.speak, window.AppState.lang, btn);
      });
    });

    const predBtn = document.getElementById("run-prediction-btn");
    if (predBtn) {
      predBtn.addEventListener("click", handleRunPrediction);
    }

    const emptyAddBtn = document.getElementById("empty-add-field-btn");
    if (emptyAddBtn) {
      emptyAddBtn.addEventListener("click", () => openFieldModal("add", null));
    }
    const addBtn = document.getElementById("add-field-btn");
    if (addBtn) {
      addBtn.addEventListener("click", () => openFieldModal("add", null));
    }
    const editBtn = document.getElementById("edit-field-btn") || document.getElementById("edit-field-home-btn");
    if (editBtn && window.AppState.dashboard) {
      editBtn.addEventListener("click", () => openFieldModal("edit", window.AppState.dashboard.field));
    }
  }

  function openFieldModal(mode, fieldObj) {
    window.FieldFormModal.open(mode, fieldObj, window.AppState, async (savedField) => {
      window.AppState.selectedFieldId = savedField.field_id;
      await loadAllData(true);
    });
  }

  async function handleRunPrediction() {
    const fieldId = window.AppState.selectedFieldId;
    if (!fieldId) return;
    const btn = document.getElementById("run-prediction-btn");
    if (btn) {
      btn.disabled = true;
      btn.textContent = window.t("preparingReport");
    }
    window.showBanner("", false);

    try {
      await window.FarmAPI.runPrediction(fieldId, { lang: window.AppState.lang });
      await loadFieldDetails(fieldId);
      renderCurrentPage();
    } catch (err) {
      if (err.status === 422) {
        window.showBanner(window.t("errMissingInputs"), true);
      } else {
        window.showBanner(err.message || window.t("errBackend"), true);
      }
      if (btn) {
        btn.disabled = false;
        btn.textContent = window.t("checkNowBtn");
      }
    }
  }

  function renderCurrentPage() {
    window.VoiceAssistant.stop();
    const root = document.getElementById("page-root");

    document.querySelectorAll("[data-page]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.page === window.AppState.page);
    });

    renderCropHeroBanner();

    if (!window.AppState.fields.length || !window.AppState.dashboard) {
      root.innerHTML = renderEmptyFarmState();
      bindPageEvents();
      return;
    }

    let html = "";
    switch (window.AppState.page) {
      case "health":
        html = window.Pages.renderCropHealth(window.AppState);
        break;
      case "irrigation":
        html = window.Pages.renderIrrigation(window.AppState);
        break;
      case "weather":
        html = window.Pages.renderWeather(window.AppState);
        break;
      case "analysis":
        html = window.Pages.renderAnalysis(window.AppState);
        break;
      case "history":
        html = window.Pages.renderHistory(window.AppState);
        break;
      case "home":
      default:
        html = window.Pages.renderHome(window.AppState);
        break;
    }

    root.innerHTML = html;
    bindPageEvents();
  }

  window.navigateTo = function (pageName) {
    window.AppState.page = pageName;
    renderCurrentPage();
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  async function loadFieldDetails(fieldId) {
    const [dashRes, analysisRes, histRes, irrigRes] = await Promise.all([
      window.FarmAPI.getDashboard(fieldId),
      window.FarmAPI.getAnalysis(fieldId).catch(() => ({ data: null })),
      window.FarmAPI.getPredictions(fieldId),
      window.FarmAPI.getIrrigationHistory(fieldId),
    ]);
    window.AppState.dashboard = dashRes.data;
    window.AppState.analysis = analysisRes.data;
    window.AppState.history = histRes.data;
    window.AppState.irrigationHistory = irrigRes.data;

    if (dashRes.fromCache) {
      window.showBanner(
        `${window.t("cachedNotice")} (${window.t("lastUpdated")}: ${window.formatDateTime(dashRes.savedAt)})`,
        false
      );
    } else {
      window.showBanner("", false);
    }
  }

  async function loadAllData(keepSelected) {
    const root = document.getElementById("page-root");
    root.innerHTML = `<div class="loading-box"><div class="spinner" aria-hidden="true"></div><p>${window.t("loadingFarm")}</p></div>`;

    try {
      const [fieldsRes, cropsRes, optsRes] = await Promise.all([
        window.FarmAPI.getFields(),
        window.FarmAPI.getCrops().catch(() => ({ data: { crops: [] } })),
        window.FarmAPI.getModelOptions().catch(() => ({ data: null })),
      ]);

      window.AppState.fields = fieldsRes.data.fields || [];
      window.AppState.crops = (cropsRes.data && cropsRes.data.crops) || [];
      window.AppState.modelOptions = optsRes.data;

      if (window.AppState.fields.length > 0) {
        const exists = window.AppState.fields.some((f) => f.field_id === window.AppState.selectedFieldId);
        if (!keepSelected || !exists) {
          window.AppState.selectedFieldId = window.AppState.fields[0].field_id;
        }
        updateFieldSelector();
        await loadFieldDetails(window.AppState.selectedFieldId);
      } else {
        window.AppState.selectedFieldId = null;
        window.AppState.dashboard = null;
        window.AppState.analysis = null;
        updateFieldSelector();
        window.showBanner("", false);
      }
      renderCurrentPage();
    } catch (err) {
      window.showBanner(err.message || window.t("errBackend"), true);
      root.innerHTML = `
        <section class="card empty-state">
          <h2>${window.t("errBackend")}</h2>
          <button type="button" class="btn btn-primary" onclick="location.reload()">Try Again</button>
        </section>
      `;
    }
  }

  function init() {
    applyStaticTranslations();

    document.querySelectorAll("[data-page]").forEach((btn) => {
      btn.addEventListener("click", () => window.navigateTo(btn.dataset.page));
    });

    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        window.AppState.lang = btn.dataset.lang;
        localStorage.setItem("farm_assistant_lang", btn.dataset.lang);
        window.FarmAPI.savePreference("language", btn.dataset.lang);
        applyStaticTranslations();
        renderCurrentPage();
      });
    });

    const fieldSelect = document.getElementById("field-select");
    if (fieldSelect) {
      fieldSelect.addEventListener("change", async (e) => {
        window.AppState.selectedFieldId = Number(e.target.value);
        await loadFieldDetails(window.AppState.selectedFieldId);
        renderCurrentPage();
      });
    }

    const refreshBtn = document.getElementById("refresh-btn");
    if (refreshBtn) {
      refreshBtn.addEventListener("click", () => loadAllData(true));
    }

    loadAllData(false);
  }

  document.addEventListener("DOMContentLoaded", init);
})();
