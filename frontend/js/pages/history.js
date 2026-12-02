/* ============================================================================
   MY FARM & CROP HISTORY Page
   Displays field details, data-backed crop progress trend (Improving / Stable /
   Needs Attention / More Reports Needed), timeline of previous reports,
   recorded irrigation history, and optional Edit/Add field buttons.
   ============================================================================ */

window.Pages = window.Pages || {};

window.Pages.renderHistory = function (state) {
  const { dashboard, history, irrigationHistory, lang } = state;
  const field = dashboard.field;
  const predictions = (history && history.predictions) || [];
  const trendObj = (history && history.trend) || dashboard.trend || { trend: "insufficient_data" };
  const irrigRecords = (irrigationHistory && irrigationHistory.records) || [];

  const trendKey = trendObj.trend || "insufficient_data";
  const trendPillTier =
    trendKey === "improving"
      ? "normal"
      : trendKey === "needs_attention"
      ? "high_concern"
      : "attention";

  const reportsHtml = predictions.length
    ? `
      <div class="timeline-list">
        ${predictions
          .map((item) => {
            const tier = item.predicted_stress === 0 ? "normal" : item.predicted_stress === 2 ? "high_concern" : "attention";
            return `
              <div class="timeline-item tier-${tier}">
                <div class="timeline-top">
                  ${window.renderStatusPill(tier, lang)}
                  <span class="last-updated" style="margin:0">${window.formatDateTime(item.predicted_at)}</span>
                </div>
                <p class="advice-text" style="margin:4px 0"><strong>${window.escapeHtml(item.recommendation_what)}</strong></p>
                <p class="last-updated" style="margin:4px 0 0">${window.escapeHtml(item.irrigation_advice)}</p>
              </div>
            `;
          })
          .join("")}
      </div>
    `
    : `<p class="advice-text">${window.t("noHistoryBody", lang)}</p>`;

  const irrigHtml = irrigRecords.length
    ? `
      <div class="timeline-list">
        ${irrigRecords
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
        <h1 class="page-title">${window.t("historyTitle", lang)}</h1>
        <p class="page-subtitle">${window.escapeHtml(field.crop_name)} · ${window.escapeHtml(field.field_name)}</p>
      </div>
      <div class="btn-row">
        <button type="button" class="btn btn-secondary" id="edit-field-btn">${window.t("editFieldBtn", lang)}</button>
        <button type="button" class="btn btn-primary" id="add-field-btn">${window.t("addAnotherFieldBtn", lang)}</button>
      </div>
    </div>

    <section class="card">
      <div class="card-header">
        <h2 class="card-title">${window.t("cropProgress", lang)}</h2>
        <span class="status-pill tier-${trendPillTier}">${window.t("trend_" + trendKey, lang)}</span>
      </div>
      <p class="advice-text">${window.t("trendMsg_" + trendKey, lang)}</p>
      <div class="meta-strip">
        ${field.location_name ? `<span class="meta-chip">${window.escapeHtml(field.location_name)}</span>` : ""}
        ${field.area ? `<span class="meta-chip">${field.area} ${window.escapeHtml(field.area_unit || "acres")}</span>` : ""}
        ${field.soil_type ? `<span class="meta-chip">${window.escapeHtml(field.soil_type)}</span>` : ""}
        ${field.irrigation_method ? `<span class="meta-chip">${window.escapeHtml(field.irrigation_method)}</span>` : ""}
      </div>
    </section>

    <section class="card">
      <div class="card-header">
        <h2 class="card-title">${window.t("previousReports", lang)}</h2>
      </div>
      ${reportsHtml}
    </section>

    <section class="card">
      <div class="card-header">
        <h2 class="card-title">${window.t("lastWatered", lang)}</h2>
      </div>
      ${irrigHtml}
    </section>
  `;
};
