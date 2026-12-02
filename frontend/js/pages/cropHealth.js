/* ============================================================================
   CROP HEALTH Page
   Simple WHAT / WHY / ACTION explanation, visual status indicator (icon+text+color),
   speaker button, and previous assessments. Zero ML terminology or raw probabilities.
   ============================================================================ */

window.Pages = window.Pages || {};

window.Pages.renderCropHealth = function (state) {
  const { dashboard, history, lang } = state;
  const field = dashboard.field;
  const latest = dashboard.latest_prediction;
  const guidance = dashboard.guidance;

  if (!latest || !guidance) {
    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">${window.t("healthTitle", lang)}</h1>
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
  const whatText = window.t("what_" + guidance.what_code, lang);
  const reasonsList = (guidance.reason_codes || []).map((c) => window.t("reason_" + c, lang));
  const actionText = window.t("action_" + guidance.action_code, lang);
  const speech = `${whatText} ${reasonsList.join(" ")} ${actionText}`;

  const prevItems = (history && history.predictions ? history.predictions.slice(1, 8) : []);
  const prevHtml = prevItems.length
    ? `
      <div class="timeline-list">
        ${prevItems
          .map((item) => {
            const tCode = item.predicted_stress === 0 ? "normal" : item.predicted_stress === 2 ? "high_concern" : "attention";
            return `
              <div class="timeline-item tier-${tCode}">
                <div class="timeline-top">
                  ${window.renderStatusPill(tCode, lang)}
                  <span class="last-updated" style="margin:0">${window.formatDateTime(item.predicted_at)}</span>
                </div>
                <p class="advice-text" style="margin:0">${window.escapeHtml(item.recommendation_what)}</p>
              </div>
            `;
          })
          .join("")}
      </div>
    `
    : `<p class="advice-text">${window.t("noHistoryBody", lang)}</p>`;

  return `
    <div class="page-header">
      <div>
        <h1 class="page-title">${window.t("healthTitle", lang)}</h1>
        <p class="page-subtitle">${window.escapeHtml(field.crop_name)} · ${window.escapeHtml(field.field_name)}</p>
      </div>
      <button type="button" class="btn btn-primary" id="run-prediction-btn">${window.t("checkNowBtn", lang)}</button>
    </div>

    <section class="card advice-card tier-${tier}">
      <div class="card-header">
        <h2 class="card-title">${window.t("whatTitle", lang)}</h2>
        ${window.renderStatusPill(tier, lang)}
      </div>
      <p class="advice-heading">${window.escapeHtml(whatText)}</p>

      <h3 class="card-title" style="margin-top:18px;font-size:1.1rem">${window.t("whyTitle", lang)}</h3>
      <ul class="reason-list">
        ${reasonsList.map((r) => `<li>${window.escapeHtml(r)}</li>`).join("")}
      </ul>

      <div class="advice-action-box">
        <strong>${window.t("actionTitle", lang)}:</strong> ${window.escapeHtml(actionText)}
      </div>

      <button type="button" class="speaker-btn" data-speak="${window.escapeAttr(speech)}">
        ${window.VoiceAssistant.speakerIconSvg}
        <span class="speak-label">${window.t("listenBtn", lang)}</span>
      </button>
      <div class="last-updated">${window.t("lastUpdated", lang)}: ${window.formatDateTime(latest.predicted_at)}</div>
    </section>

    <section class="card">
      <div class="card-header">
        <h2 class="card-title">${window.t("previousReports", lang)}</h2>
      </div>
      ${prevHtml}
    </section>
  `;
};
