/* ============================================================================
   WATER & IRRIGATION Page
   Strictly follows farmer requirements:
   - Clear text recommendation + large SPEAKER BUTTON.
   - NO decorative water droplet/bucket/watering instruction images.
   - NO "Did you do this?" Yes/No completion prompts or questionnaires.
   - Expandable "Why are we recommending this?" backed by actual data only.
   - Never invents exact water quantities.
   ============================================================================ */

window.Pages = window.Pages || {};

window.Pages.renderIrrigation = function (state) {
  const { dashboard, irrigationHistory, lang } = state;
  const field = dashboard.field;
  const latest = dashboard.latest_prediction;
  const guidance = dashboard.guidance;
  const weather = dashboard.weather;

  if (!latest || !guidance) {
    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">${window.t("waterTitle", lang)}</h1>
          <p class="page-subtitle">${window.escapeHtml(field.crop_name)} · ${window.escapeHtml(field.field_name)}</p>
        </div>
      </div>
      <section class="card empty-state">
        <h2>${window.t("noReportTitle", lang)}</h2>
        <p>${window.t("noReportBody", lang)}</p>
        <button type="button" class="btn btn-primary" id="run-prediction-btn">${window.t("checkNowBtn", lang)}</button>
      </section>
    `;
  }

  const tier = guidance.stress_tier;
  const irrigText = window.t("irrig_" + guidance.irrigation_code, lang);
  const actionText = window.t("action_" + guidance.action_code, lang);
  const reasonsList = (guidance.reason_codes || []).map((c) => window.t("reason_" + c, lang));

  const weatherNote = weather && weather.available && weather.advice_code
    ? window.t("advice_" + weather.advice_code, lang)
    : window.t("weatherUnavailable", lang);

  const fullSpeech = `${irrigText} ${actionText} ${reasonsList.join(" ")}`;

  const records = (irrigationHistory && irrigationHistory.records) || [];
  const lastIrrigHtml = records.length
    ? `
      <div class="timeline-list">
        ${records
          .slice(0, 5)
          .map(
            (rec) => `
            <div class="timeline-item">
              <div class="timeline-top">
                <strong>${window.formatDateTime(rec.irrigated_at)}</strong>
                ${rec.irrigation_method ? `<span class="meta-chip">${window.escapeHtml(rec.irrigation_method)}</span>` : ""}
              </div>
              ${rec.water_amount != null ? `<p class="advice-text" style="margin:4px 0 0">${rec.water_amount} ${window.escapeHtml(rec.water_unit || "")}</p>` : ""}
              ${rec.notes ? `<p class="last-updated" style="margin:4px 0 0">${window.escapeHtml(rec.notes)}</p>` : ""}
            </div>
          `
          )
          .join("")}
      </div>
    `
    : `<p class="advice-text">${window.t("noIrrigationRecords", lang)}</p>`;

  return `
    <div class="page-header">
      <div>
        <h1 class="page-title">${window.t("waterTitle", lang)}</h1>
        <p class="page-subtitle">${window.escapeHtml(field.crop_name)} · ${window.escapeHtml(field.field_name)}</p>
      </div>
    </div>

    <section class="card advice-card tier-${tier}">
      <div class="card-header">
        <h2 class="card-title">${window.t("isWaterNeeded", lang)}</h2>
        ${window.renderStatusPill(tier, lang)}
      </div>

      <p class="advice-heading">${window.escapeHtml(irrigText)}</p>

      <div class="advice-action-box">
        <strong>${window.t("nextStepLabel", lang)}:</strong> ${window.escapeHtml(actionText)}
      </div>

      <button type="button" class="speaker-btn" data-speak="${window.escapeAttr(fullSpeech)}">
        ${window.VoiceAssistant.speakerIconSvg}
        <span class="speak-label">${window.t("listenBtn", lang)}</span>
      </button>

      <details class="farmer-details" open>
        <summary>${window.t("whyWaterTitle", lang)}</summary>
        <ul class="reason-list">
          ${reasonsList.map((r) => `<li>${window.escapeHtml(r)}</li>`).join("")}
          ${field.growth_stage ? `<li>${window.t("growthStageLabel", lang)}: ${window.escapeHtml(field.growth_stage)}</li>` : ""}
          ${field.irrigation_method ? `<li>${window.t("irrigationMethodLabel", lang)}: ${window.escapeHtml(field.irrigation_method)}</li>` : ""}
        </ul>
      </details>

      <div class="last-updated">${window.t("lastUpdated", lang)}: ${window.formatDateTime(latest.predicted_at)}</div>
    </section>

    <section class="card">
      <div class="card-header">
        <h2 class="card-title">${window.t("weatherConsideration", lang)}</h2>
      </div>
      <p class="advice-text">${window.escapeHtml(weatherNote)}</p>
      ${weather && weather.available ? `
        <button type="button" class="speaker-btn" data-speak="${window.escapeAttr(weatherNote)}">
          ${window.VoiceAssistant.speakerIconSvg}
          <span class="speak-label">${window.t("listenBtn", lang)}</span>
        </button>
      ` : ""}
    </section>

    <section class="card">
      <div class="card-header">
        <h2 class="card-title">${window.t("lastWatered", lang)}</h2>
      </div>
      ${lastIrrigHtml}
    </section>
  `;
};
