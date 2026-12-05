/* ============================================================================
   ANALYSIS Page — Crop & Database Information
   Displays:
   1. Database Overview (live MySQL table counts & crop category distribution)
   2. Selected Crop & Field Profile from MySQL
   3. Stored Soil & Environmental Readings from MySQL
   4. All Fields in Database with live Priority Risk Rank & Crop Stress Risk
      fetched directly from POST /rank-fields
   ============================================================================ */

window.Pages = window.Pages || {};

(function () {
  const REQUIRED_MODEL_FEATURES = [
    "soil_type",
    "bulk_density",
    "organic_matter_pct",
    "cation_exchange_capacity",
    "salinity_ec",
    "buffering_capacity",
    "soil_ph",
    "soil_moisture_pct",
    "soil_temp_c",
    "air_temp_c",
    "light_intensity_par",
    "moisture_regime",
    "thermal_regime",
    "nitrogen_ppm",
    "phosphorus_ppm",
    "potassium_ppm",
    "nutrient_balance",
    "plant_category",
    "moisture_limit_dry",
    "moisture_limit_wet",
    "ph_stress_flag",
  ];

  const NUMERIC_FEATURES = new Set([
    "bulk_density",
    "organic_matter_pct",
    "cation_exchange_capacity",
    "salinity_ec",
    "buffering_capacity",
    "soil_ph",
    "soil_moisture_pct",
    "soil_temp_c",
    "air_temp_c",
    "light_intensity_par",
    "nitrogen_ppm",
    "phosphorus_ppm",
    "potassium_ppm",
    "moisture_limit_dry",
    "moisture_limit_wet",
  ]);

  function isFieldCompleteForRanking(field) {
    for (const key of REQUIRED_MODEL_FEATURES) {
      const val = field[key];
      if (val === null || val === undefined || val === "") return false;
    }
    if (Number(field.moisture_limit_dry) <= 0) return false;
    return true;
  }

  function buildRankPayloadItem(field) {
    const item = { location_id: String(field.field_id) };
    for (const key of REQUIRED_MODEL_FEATURES) {
      if (key === "ph_stress_flag") {
        item[key] = parseInt(field[key], 10);
      } else if (NUMERIC_FEATURES.has(key)) {
        item[key] = Number(field[key]);
      } else {
        item[key] = String(field[key]);
      }
    }
    return item;
  }

  function formatStressRisk(rankItem) {
    const stress = Number(rankItem.predicted_stress);
    const score = rankItem.risk_score != null ? ` (${Math.round(Number(rankItem.risk_score))}%)` : "";
    if (stress === 0) return `Normal${score}`;
    if (stress === 2) return `High Concern${score}`;
    return `Attention${score}`;
  }

  function formatPriorityRank(rankItem) {
    const rankNum = rankItem.irrigation_rank != null ? `#${rankItem.irrigation_rank}` : "—";
    const cat = rankItem.priority_category ? ` · ${rankItem.priority_category}` : "";
    return `${rankNum}${cat}`;
  }

  function applyRankingsToTable(rankedMap, allFields) {
    const tbody = document.getElementById("analysis-fields-tbody");
    if (!tbody) return;

    // Sort rows so ranked fields appear in #1, #2, #3... order and incomplete fields at the bottom
    const rows = Array.from(tbody.querySelectorAll("tr[data-field-id]"));
    rows.sort((a, b) => {
      const ra = rankedMap[a.dataset.fieldId];
      const rb = rankedMap[b.dataset.fieldId];
      const rankA = ra && ra.irrigation_rank != null ? ra.irrigation_rank : 999999;
      const rankB = rb && rb.irrigation_rank != null ? rb.irrigation_rank : 999999;
      return rankA - rankB;
    });

    rows.forEach((tr) => {
      const fid = tr.dataset.fieldId;
      const rankCell = tr.querySelector(".col-priority-rank");
      const stressCell = tr.querySelector(".col-stress-risk");
      const item = rankedMap[fid];

      if (item) {
        if (rankCell) rankCell.innerHTML = `<strong>${window.escapeHtml(formatPriorityRank(item))}</strong>`;
        if (stressCell) {
          const tier = Number(item.predicted_stress) === 0 ? "normal" : Number(item.predicted_stress) === 2 ? "high_concern" : "attention";
          stressCell.innerHTML = `<span class="status-pill tier-${tier}" style="padding:4px 10px;font-size:0.86rem">${window.escapeHtml(formatStressRisk(item))}</span>`;
        }
      } else {
        const fieldObj = allFields.find((f) => String(f.field_id) === fid);
        const msg = fieldObj && !isFieldCompleteForRanking(fieldObj) ? "Missing inputs" : "Unavailable";
        if (rankCell) rankCell.textContent = msg;
        if (stressCell) stressCell.textContent = msg;
      }
      tbody.appendChild(tr);
    });
  }

  async function fetchAndRenderRankings(allFields) {
    const completeFields = allFields.filter(isFieldCompleteForRanking);
    if (!completeFields.length) {
      applyRankingsToTable({}, allFields);
      return;
    }

    const cacheKey = completeFields
      .map((f) => `${f.field_id}:${f.updated_at || ""}:${f.soil_moisture_pct}`)
      .join("|");

    if (window.AppState && window.AppState._rankCache && window.AppState._rankCache.key === cacheKey) {
      applyRankingsToTable(window.AppState._rankCache.map, allFields);
      return;
    }

    try {
      const resp = await fetch("https://urvi-kaushal-api.onrender.com/rank-fields", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fields: completeFields.map(buildRankPayloadItem) }),
      });

      if (!resp.ok) {
        applyRankingsToTable({}, allFields);
        return;
      }

      const data = await resp.json();
      console.log("RANKING API RESPONSE:", data);
      console.log("FIELDS SENT:", completeFields.map(buildRankPayloadItem));

      const rankedList = (data && data.fields) || [];
      const rankedMap = {};
      rankedList.forEach((item) => {
        rankedMap[String(item.location_id)] = item;
      });

      if (window.AppState) {
        window.AppState._rankCache = { key: cacheKey, map: rankedMap };
      }
      applyRankingsToTable(rankedMap, allFields);
    } catch (_) {
      applyRankingsToTable({}, allFields);
    }
  }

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
        <tr data-field-id="${f.field_id}" class="${f.field_id === field.field_id ? "active-row" : ""}">
          <td><strong>${window.escapeHtml(f.field_name)}</strong></td>
          <td>${window.escapeHtml(f.crop_name)}</td>
          <td>${window.escapeHtml(f.plant_category || "—")}</td>
          <td>${window.escapeHtml(f.soil_type || "—")}</td>
          <td>${f.soil_moisture_pct != null ? f.soil_moisture_pct + "%" : "—"}</td>
          <td>${window.escapeHtml(f.location_name || "—")}</td>
          <td class="col-priority-rank">${isFieldCompleteForRanking(f) ? "Ranking..." : "Missing inputs"}</td>
          <td class="col-stress-risk">${isFieldCompleteForRanking(f) ? "Calculating..." : "Missing inputs"}</td>
        </tr>
      `
      )
      .join("");

    // Populate Priority Risk Rank and Crop Stress Risk from POST /rank-fields right after DOM mount
    setTimeout(() => fetchAndRenderRankings(allFields), 0);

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

      <!-- All Records in Database (Ranked via /rank-fields) -->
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
                <th>Priority Risk Rank</th>
                <th>Crop Stress Risk</th>
              </tr>
            </thead>
            <tbody id="analysis-fields-tbody">
              ${fieldsTableRows}
            </tbody>
          </table>
        </div>
      </section>
    `;
  };
})();
