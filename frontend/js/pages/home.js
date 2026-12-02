/* ============================================================================
   HOME / TODAY Page — "My Farm Today"
   Understandable within 5 seconds:
   1. Prominent Voice Assistant button
   2. Field / Crop summary
   3. Today's Main Advice card (WHAT + WHY + ACTION + Speaker button)
   4. Crop Condition + Water & Irrigation Summary + Weather Summary
   5. Last Updated timestamp
   ============================================================================ */

window.Pages = window.Pages || {};

window.Pages.renderHome = function (state) {
  const { dashboard, lang } = state;
  const field = dashboard.field;
  const latest = dashboard.latest_prediction;
  const guidance = dashboard.guidance;
  const weather = dashboard.weather;

  const tier = guidance ? guidance.stress_tier : "normal";
  const whatText = guidance ? window.t("what_" + guidance.what_code, lang) : "";
  const actionText = guidance ? window.t("action_" + guidance.action_code, lang) : "";
  const irrigText = guidance ? window.t("irrig_" + guidance.irrigation_code, lang) : "";
  const reasonsList = guidance
    ? (guidance.reason_codes || []).map((c) => window.t("reason_" + c, lang))
    : [];

  // Build concise, natural voice script for the entire Home screen
  const voiceParts = [];
  if (field) {
    voiceParts.push(`${field.crop_name}, ${field.field_name}.`);
  }
  if (guidance) {
    voiceParts.push(whatText, irrigText, actionText);
  } else {
    voiceParts.push(window.t("noReportTitle", lang));
  }
  if (weather && weather.available && weather.advice_code) {
    voiceParts.push(window.t("advice_" + weather.advice_code, lang));
  }
  const fullVoiceScript = voiceParts.join(" ");

  const metaChips = [];
  if (field.growth_stage) metaChips.push(field.growth_stage);
  if (field.area) metaChips.push(`${field.area} ${field.area_unit || "acres"}`);
  if (field.location_name) metaChips.push(field.location_name);
  if (field.soil_type) metaChips.push(field.soil_type);

  const weatherCardHtml = weather && weather.available
    ? `
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">${window.t("weatherSummary", lang)}</h2>
          <button type="button" class="btn btn-secondary" onclick="window.navigateTo('weather')">${window.t("navWeather", lang)}</button>
        </div>
        <p class="advice-heading" style="margin-top:0">${weather.temperature_c != null ? Math.round(weather.temperature_c) + "°C" : "--"} · ${window.escapeHtml(weather.condition_text || "")}</p>
        <p class="advice-text">${window.escapeHtml(window.t("advice_" + (weather.advice_code || "no_rain_expected"), lang))}</p>
        <div class="meta-strip">
          ${weather.rain_probability_pct != null ? `<span class="meta-chip">${window.t("rainChance", lang)}: ${Math.round(weather.rain_probability_pct)}%</span>` : ""}
          ${weather.humidity_pct != null ? `<span class="meta-chip">${window.t("humidity", lang)}: ${Math.round(weather.humidity_pct)}%</span>` : ""}
        </div>
        ${weather.fetched_at ? `<div class="last-updated">${window.t("lastUpdated", lang)}: ${window.formatDateTime(weather.fetched_at)}</div>` : ""}
      </div>
    `
    : `
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">${window.t("weatherSummary", lang)}</h2>
        </div>
        <p class="advice-text">${window.t("weatherUnavailable", lang)}</p>
      </div>
    `;

  const mainAdviceHtml = latest && guidance
    ? `
      <section class="card advice-card tier-${tier}">
        <div class="card-header">
          <h2 class="card-title">${window.t("todaysAdvice", lang)}</h2>
          ${window.renderStatusPill(tier, lang)}
        </div>
        <p class="advice-heading">${window.escapeHtml(whatText)}</p>
        <p class="advice-text">${window.escapeHtml(reasonsList.join(" "))}</p>
        <div class="advice-action-box">
          <strong>${window.t("nextStepLabel", lang)}:</strong> ${window.escapeHtml(actionText)}
        </div>
        <div class="btn-row">
          <button type="button" class="speaker-btn" data-speak="${window.escapeAttr(whatText + " " + reasonsList.join(" ") + " " + actionText)}">
            ${window.VoiceAssistant.speakerIconSvg}
            <span class="speak-label">${window.t("listenBtn", lang)}</span>
          </button>
          <button type="button" class="btn btn-primary" id="run-prediction-btn">
            ${window.t("checkNowBtn", lang)}
          </button>
        </div>
        <div class="last-updated">${window.t("lastUpdated", lang)}: ${window.formatDateTime(latest.predicted_at)}</div>
      </section>

      <div class="summary-grid">
        <section class="card">
          <div class="card-header">
            <h2 class="card-title">${window.t("cropCondition", lang)}</h2>
            ${window.renderStatusPill(tier, lang)}
          </div>
          <p class="advice-text">${window.escapeHtml(whatText)}</p>
          <button type="button" class="btn btn-secondary" onclick="window.navigateTo('health')">
            ${window.t("navHealth", lang)}
          </button>
        </section>

        <section class="card">
          <div class="card-header">
            <h2 class="card-title">${window.t("waterSummary", lang)}</h2>
          </div>
          <p class="advice-text">${window.escapeHtml(irrigText)}</p>
          <div class="btn-row">
            <button type="button" class="speaker-btn" data-speak="${window.escapeAttr(irrigText)}">
              ${window.VoiceAssistant.speakerIconSvg}
              <span class="speak-label">${window.t("listenBtn", lang)}</span>
            </button>
            <button type="button" class="btn btn-secondary" onclick="window.navigateTo('irrigation')">
              ${window.t("navWater", lang)}
            </button>
          </div>
        </section>
      </div>
    `
    : `
      <section class="card empty-state">
        <h2>${window.t("noReportTitle", lang)}</h2>
        <p>${window.t("noReportBody", lang)}</p>
        <div class="btn-row" style="justify-content:center">
          <button type="button" class="btn btn-primary" id="run-prediction-btn">
            ${window.t("checkNowBtn", lang)}
          </button>
          ${!dashboard.ready_for_prediction ? `<button type="button" class="btn btn-secondary" id="edit-field-home-btn">${window.t("editFieldBtn", lang)}</button>` : ""}
        </div>
      </section>
    `;

  return `
    <div class="page-header">
      <div>
        <h1 class="page-title">${window.t("homeTitle", lang)}</h1>
        <p class="page-subtitle"><strong>${window.escapeHtml(field.crop_name)}</strong> · ${window.escapeHtml(field.field_name)}</p>
        ${metaChips.length ? `<div class="meta-strip">${metaChips.map((c) => `<span class="meta-chip">${window.escapeHtml(c)}</span>`).join("")}</div>` : ""}
      </div>
    </div>

    <button type="button" class="voice-hero-btn" data-speak="${window.escapeAttr(fullVoiceScript)}">
      ${window.VoiceAssistant.speakerIconSvg}
      <span class="speak-label">${window.t("listenAll", lang)}</span>
    </button>

    ${mainAdviceHtml}
    ${weatherCardHtml}
  `;
};
