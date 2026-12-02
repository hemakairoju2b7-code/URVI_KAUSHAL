/* ============================================================================
   ANALYSIS Page — Crop & Database Information
   Displays:
   1. Selected Crop & Field Profile from MySQL
   2. Stored Soil & Environmental Readings from MySQL
   3. Database Overview (live MySQL table counts & crop category distribution)
   4. All Fields Currently Stored in the Database
   ============================================================================ */

window.Pages = window.Pages || {};

window.Pages.renderAnalysis = function (state) {
  const { analysis, dashboard, lang } = state;
  const field = (analysis && analysis.field) || (dashboard && dashboard.field);
  const overview = (analysis && analysis.database_overview) || {
    database_name: "crop_stress_db",
    table_counts: {},
    fields_by_category: [],
  };
  const allFields = (analysis && analysis.all_fields) || state.fields || [];
  const counts = overview.table_counts || {};

  if (!field) {
    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">${window.t("analysisTitle", lang)}</h1>
          <p class="page-subtitle">${window.t("analysisSubtitle", lang)}</p>
        </div>
      </div>
      <section class="card empty-state">
        <h2>${window.t("noFieldsTitle", lang)}</h2>
        <p>${window.t("noFieldsBody", lang)}</p>
      </section>
    `;
  }

  const fmtVal = (v, unit) => {
    if (v === null || v === undefined || v === "") return "—";
    return unit ? `${v} ${unit}` : String(v);
  };

  const cropDetails = [
    { label: window.t("cropNameLabel", lang), value: field.crop_name },
    { label: window.t("plantCategoryLabel", lang), value: (field.plant_category || "—").toUpperCase() },
    { label: window.t("fieldNameLabel", lang), value: field.field_name },
    { label: window.t("locationLabel", lang), value: field.location_name || "—" },
    { label: window.t("areaLabel", lang), value: field.area != null ? `${field.area} ${field.area_unit || "acres"}` : "—" },
    { label: window.t("growthStageLabel", lang), value: field.growth_stage || "—" },
    { label: window.t("irrigationMethodLabel", lang), value: field.irrigation_method || "—" },
    { label: window.t("soilTypeLabel", lang), value: field.soil_type || "—" },
    {
      label: window.t("moistureLimitsLabel", lang),
      value:
        field.moisture_limit_dry != null && field.moisture_limit_wet != null
          ? `${field.moisture_limit_dry}% – ${field.moisture_limit_wet}%`
          : "—",
    },
  ];

  const soilReadings = [
    { label: "Soil Moisture", value: fmtVal(field.soil_moisture_pct, "%") },
    { label: "Air Temperature", value: fmtVal(field.air_temp_c, "°C") },
    { label: "Soil Temperature", value: fmtVal(field.soil_temp_c, "°C") },
    { label: "Soil pH", value: fmtVal(field.soil_ph, "") },
    { label: "Moisture Regime", value: fmtVal(field.moisture_regime, "") },
    { label: "Thermal Regime", value: fmtVal(field.thermal_regime, "") },
    { label: "Nutrient Balance", value: fmtVal(field.nutrient_balance, "") },
    { label: "Nitrogen", value: fmtVal(field.nitrogen_ppm, "ppm") },
    { label: "Phosphorus", value: fmtVal(field.phosphorus_ppm, "ppm") },
    { label: "Potassium", value: fmtVal(field.potassium_ppm, "ppm") },
    { label: "Organic Matter", value: fmtVal(field.organic_matter_pct, "%") },
    { label: "Salinity (EC)", value: fmtVal(field.salinity_ec, "dS/m") },
    { label: "Bulk Density", value: fmtVal(field.bulk_density, "g/cm³") },
    { label: "CEC", value: fmtVal(field.cation_exchange_capacity, "") },
    { label: "Buffering Capacity", value: fmtVal(field.buffering_capacity, "") },
    { label: "Sunlight (PAR)", value: fmtVal(field.light_intensity_par, "") },
  ];

  const categoryChips = (overview.fields_by_category || [])
    .map(
      (c) =>
        `<span class="meta-chip">${window.escapeHtml(String(c.plant_category || "").toUpperCase())}: ${c.field_count}</span>`
    )
    .join("");

  const fieldsTableRows = allFields
    .map(
      (f) => `
      <tr class="${f.field_id === field.field_id ? "active-row" : ""}">
        <td><strong>${window.escapeHtml(f.field_name)}</strong></td>
        <td>${window.escapeHtml(f.crop_name)}</td>
        <td>${window.escapeHtml(f.plant_category || "—")}</td>
        <td>${window.escapeHtml(f.soil_type || "—")}</td>
        <td>${f.soil_moisture_pct != null ? f.soil_moisture_pct + "%" : "—"}</td>
        <td>${window.escapeHtml(f.location_name || "—")}</td>
        <td>${window.escapeHtml(f.latest_stress_label || "No report yet")}</td>
      </tr>
    `
    )
    .join("");

  return `
    <div class="page-header">
      <div>
        <h1 class="page-title">${window.t("analysisTitle", lang)}</h1>
        <p class="page-subtitle">${window.t("analysisSubtitle", lang)}</p>
      </div>
    </div>

    <!-- Database Overview KPI Strip -->
    <section class="analysis-kpi-grid" aria-label="Database Summary">
      <div class="analysis-kpi kpi-olive">
        <div class="kpi-label">${window.t("dbFieldsCount", lang)}</div>
        <div class="kpi-value">${counts.fields != null ? counts.fields : allFields.length}</div>
      </div>
      <div class="analysis-kpi kpi-green">
        <div class="kpi-label">${window.t("dbCropsCount", lang)}</div>
        <div class="kpi-value">${counts.crops != null ? counts.crops : "—"}</div>
      </div>
      <div class="analysis-kpi kpi-amber">
        <div class="kpi-label">${window.t("dbReportsCount", lang)}</div>
        <div class="kpi-value">${counts.predictions != null ? counts.predictions : "—"}</div>
      </div>
      <div class="analysis-kpi kpi-burgundy">
        <div class="kpi-label">${window.t("dbIrrigationCount", lang)}</div>
        <div class="kpi-value">${counts.irrigation_records != null ? counts.irrigation_records : "—"}</div>
      </div>
    </section>

    <!-- Selected Crop & Field Profile -->
    <section class="card">
      <div class="card-header">
        <h2 class="card-title">${window.t("cropProfileTitle", lang)}</h2>
        <span class="meta-chip">MySQL: ${window.escapeHtml(overview.database_name || "crop_stress_db")}</span>
      </div>
      <div class="reading-grid">
        ${cropDetails
          .map(
            (item) => `
            <div class="reading-tile">
              <div class="reading-label">${window.escapeHtml(item.label)}</div>
              <div class="reading-value">${window.escapeHtml(item.value)}</div>
            </div>
          `
          )
          .join("")}
      </div>
    </section>

    <!-- Stored Soil & Environmental Readings -->
    <section class="card">
      <div class="card-header">
        <h2 class="card-title">${window.t("soilReadingsTitle", lang)}</h2>
      </div>
      <div class="reading-grid">
        ${soilReadings
          .map(
            (r) => `
            <div class="reading-tile">
              <div class="reading-label">${window.escapeHtml(r.label)}</div>
              <div class="reading-value">${window.escapeHtml(r.value)}</div>
            </div>
          `
          )
          .join("")}
      </div>
    </section>

    <!-- All Records in Database -->
    <section class="card analysis-db-card">
      <div class="card-header">
        <h2 class="card-title">${window.t("databaseRecordsTitle", lang)}</h2>
        ${categoryChips ? `<div class="meta-strip" style="margin:0">${categoryChips}</div>` : ""}
      </div>
      <div class="db-table-wrap">
        <table class="db-table">
          <thead>
            <tr>
              <th>Field</th>
              <th>Crop</th>
              <th>Category</th>
              <th>Soil</th>
              <th>Moisture</th>
              <th>Location</th>
              <th>Latest Status</th>
            </tr>
          </thead>
          <tbody>
            ${fieldsTableRows}
          </tbody>
        </table>
      </div>
    </section>
  `;
};