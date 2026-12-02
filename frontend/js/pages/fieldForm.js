/* ============================================================================
   Optional Guided "Add My Field" / "Edit Field Details" Modal
   Only opened when the farmer clicks "Add my field" or "Edit Field Details".
   Never forced on startup. Uses visual crop cards and simple selections.
   ============================================================================ */

window.FieldFormModal = (function () {
  function open(mode, existingField, state, onSaved) {
    const overlay = document.getElementById("modal-overlay");
    const container = document.getElementById("modal-content");
    const lang = state.lang || "en";
    const crops = state.crops || [];
    const categories = (state.modelOptions && state.modelOptions.categories) || {
      soil_type: ["Alluvial", "Chalky", "Clayey", "Laterite", "Loamy", "Peaty", "Saline", "Sandy", "Silty"],
      moisture_regime: ["dry", "optimal", "waterlogged"],
      thermal_regime: ["cold", "heat_stress", "optimal"],
      nutrient_balance: ["deficient", "excessive", "optimal"],
      plant_category: ["cereal", "legume", "vegetable"],
    };

    const f = existingField || {};
    let selectedCropName = f.crop_name || (crops[0] ? crops[0].crop_name : "Paddy / Rice");
    let selectedPlantCat = f.plant_category || (crops[0] ? crops[0].plant_category : "cereal");
    let selectedCropId = f.crop_id || (crops[0] ? crops[0].crop_id : null);

    function cropDisplay(c) {
      if (lang === "te" && c.crop_name_te) return c.crop_name_te;
      if (lang === "hi" && c.crop_name_hi) return c.crop_name_hi;
      return c.crop_name;
    }

    container.innerHTML = `
      <div class="card-header" style="margin-bottom:16px">
        <h2 id="modal-title" class="card-title">${mode === "edit" ? window.t("editFieldTitle", lang) : window.t("addFieldTitle", lang)}</h2>
        <button type="button" class="btn btn-secondary" id="modal-close-btn">${window.t("cancelBtn", lang)}</button>
      </div>

      <form id="field-form">
        <label style="font-weight:700;display:block;margin-bottom:6px">${window.t("chooseCrop", lang)}</label>
        <div class="crop-card-grid" id="crop-picker">
          ${crops
            .map(
              (c) => `
              <button type="button" class="crop-pick-btn ${c.crop_name === selectedCropName ? "selected" : ""}"
                data-crop-id="${c.crop_id}" data-crop-name="${window.escapeAttr(c.crop_name)}"
                data-plant-cat="${window.escapeAttr(c.plant_category)}"
                data-dry="${c.default_moisture_dry || ""}" data-wet="${c.default_moisture_wet || ""}">
                ${window.escapeHtml(cropDisplay(c))}
              </button>
            `
            )
            .join("")}
        </div>

        <div class="form-grid">
          <div class="form-field">
            <label for="f-name">${window.t("fieldNameLabel", lang)}</label>
            <input id="f-name" name="field_name" required value="${window.escapeAttr(f.field_name || "")}" placeholder="e.g., North Field" />
          </div>
          <div class="form-field">
            <label for="f-location">${window.t("locationLabel", lang)}</label>
            <input id="f-location" name="location_name" value="${window.escapeAttr(f.location_name || "")}" placeholder="e.g., Warangal, Telangana" />
          </div>
          <div class="form-field">
            <label for="f-area">${window.t("areaLabel", lang)}</label>
            <input id="f-area" name="area" type="number" step="0.1" min="0.1" value="${f.area != null ? f.area : ""}" placeholder="e.g., 2.5" />
          </div>
          <div class="form-field">
            <label for="f-unit">${window.t("areaUnitLabel", lang)}</label>
            <select id="f-unit" name="area_unit">
              ${["acres", "hectares", "guntas"].map((u) => `<option value="${u}" ${(f.area_unit || "acres") === u ? "selected" : ""}>${u}</option>`).join("")}
            </select>
          </div>
          <div class="form-field">
            <label for="f-stage">${window.t("growthStageLabel", lang)}</label>
            <select id="f-stage" name="growth_stage">
              <option value="">--</option>
              ${["Sowing / Seedling", "Growing / Vegetative", "Flowering", "Fruiting / Grain Filling", "Harvest Ready"]
                .map((s) => `<option value="${s}" ${f.growth_stage === s ? "selected" : ""}>${s}</option>`)
                .join("")}
            </select>
          </div>
          <div class="form-field">
            <label for="f-method">${window.t("irrigationMethodLabel", lang)}</label>
            <select id="f-method" name="irrigation_method">
              <option value="">--</option>
              ${["Drip", "Sprinkler", "Flood / Canal", "Rainfed", "Borewell"]
                .map((m) => `<option value="${m}" ${f.irrigation_method === m ? "selected" : ""}>${m}</option>`)
                .join("")}
            </select>
          </div>
        </div>

        <details class="farmer-details" open>
          <summary>${window.t("soilSectionTitle", lang)}</summary>
          <div class="form-grid" style="margin-top:14px">
            <div class="form-field">
              <label for="f-soil-type">Soil Type</label>
              <select id="f-soil-type" name="soil_type">
                ${categories.soil_type.map((s) => `<option value="${s}" ${(f.soil_type || "Loamy") === s ? "selected" : ""}>${s}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label for="f-moisture">Soil Moisture (%)</label>
              <input id="f-moisture" name="soil_moisture_pct" type="number" step="0.1" value="${f.soil_moisture_pct != null ? f.soil_moisture_pct : ""}" placeholder="e.g., 24" />
            </div>
            <div class="form-field">
              <label for="f-air-temp">Air Temperature (°C)</label>
              <input id="f-air-temp" name="air_temp_c" type="number" step="0.1" value="${f.air_temp_c != null ? f.air_temp_c : ""}" placeholder="e.g., 31" />
            </div>
            <div class="form-field">
              <label for="f-soil-temp">Soil Temperature (°C)</label>
              <input id="f-soil-temp" name="soil_temp_c" type="number" step="0.1" value="${f.soil_temp_c != null ? f.soil_temp_c : ""}" placeholder="e.g., 27" />
            </div>
            <div class="form-field">
              <label for="f-mregime">Soil Wetness</label>
              <select id="f-mregime" name="moisture_regime">
                ${categories.moisture_regime.map((v) => `<option value="${v}" ${(f.moisture_regime || "optimal") === v ? "selected" : ""}>${v}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label for="f-tregime">Weather Heat Level</label>
              <select id="f-tregime" name="thermal_regime">
                ${categories.thermal_regime.map((v) => `<option value="${v}" ${(f.thermal_regime || "optimal") === v ? "selected" : ""}>${v}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label for="f-nbal">Soil Nutrients</label>
              <select id="f-nbal" name="nutrient_balance">
                ${categories.nutrient_balance.map((v) => `<option value="${v}" ${(f.nutrient_balance || "optimal") === v ? "selected" : ""}>${v}</option>`).join("")}
              </select>
            </div>
            <div class="form-field">
              <label for="f-ph">Soil pH</label>
              <input id="f-ph" name="soil_ph" type="number" step="0.1" value="${f.soil_ph != null ? f.soil_ph : ""}" placeholder="e.g., 6.8" />
            </div>
            <div class="form-field">
              <label for="f-dry-lim">Dry Moisture Limit (%)</label>
              <input id="f-dry-lim" name="moisture_limit_dry" type="number" step="0.1" value="${f.moisture_limit_dry != null ? f.moisture_limit_dry : ""}" placeholder="e.g., 25" />
            </div>
            <div class="form-field">
              <label for="f-wet-lim">Wet Moisture Limit (%)</label>
              <input id="f-wet-lim" name="moisture_limit_wet" type="number" step="0.1" value="${f.moisture_limit_wet != null ? f.moisture_limit_wet : ""}" placeholder="e.g., 60" />
            </div>
            <div class="form-field">
              <label for="f-n">Nitrogen (ppm)</label>
              <input id="f-n" name="nitrogen_ppm" type="number" step="0.1" value="${f.nitrogen_ppm != null ? f.nitrogen_ppm : ""}" placeholder="e.g., 45" />
            </div>
            <div class="form-field">
              <label for="f-p">Phosphorus (ppm)</label>
              <input id="f-p" name="phosphorus_ppm" type="number" step="0.1" value="${f.phosphorus_ppm != null ? f.phosphorus_ppm : ""}" placeholder="e.g., 25" />
            </div>
            <div class="form-field">
              <label for="f-k">Potassium (ppm)</label>
              <input id="f-k" name="potassium_ppm" type="number" step="0.1" value="${f.potassium_ppm != null ? f.potassium_ppm : ""}" placeholder="e.g., 180" />
            </div>
            <div class="form-field">
              <label for="f-bd">Bulk Density</label>
              <input id="f-bd" name="bulk_density" type="number" step="0.01" value="${f.bulk_density != null ? f.bulk_density : ""}" placeholder="e.g., 1.35" />
            </div>
            <div class="form-field">
              <label for="f-om">Organic Matter (%)</label>
              <input id="f-om" name="organic_matter_pct" type="number" step="0.1" value="${f.organic_matter_pct != null ? f.organic_matter_pct : ""}" placeholder="e.g., 2.5" />
            </div>
            <div class="form-field">
              <label for="f-cec">Soil Holding Capacity (CEC)</label>
              <input id="f-cec" name="cation_exchange_capacity" type="number" step="0.1" value="${f.cation_exchange_capacity != null ? f.cation_exchange_capacity : ""}" placeholder="e.g., 18" />
            </div>
            <div class="form-field">
              <label for="f-ec">Soil Salinity (EC)</label>
              <input id="f-ec" name="salinity_ec" type="number" step="0.01" value="${f.salinity_ec != null ? f.salinity_ec : ""}" placeholder="e.g., 0.8" />
            </div>
            <div class="form-field">
              <label for="f-buf">Buffering Capacity</label>
              <input id="f-buf" name="buffering_capacity" type="number" step="0.1" value="${f.buffering_capacity != null ? f.buffering_capacity : ""}" placeholder="e.g., 1.5" />
            </div>
            <div class="form-field">
              <label for="f-par">Sunlight Level (PAR)</label>
              <input id="f-par" name="light_intensity_par" type="number" step="1" value="${f.light_intensity_par != null ? f.light_intensity_par : ""}" placeholder="e.g., 850" />
            </div>
            <div class="form-field">
              <label for="f-phflag">pH Concern</label>
              <select id="f-phflag" name="ph_stress_flag">
                <option value="0" ${f.ph_stress_flag === 0 || f.ph_stress_flag == null ? "selected" : ""}>Normal (0)</option>
                <option value="1" ${f.ph_stress_flag === 1 ? "selected" : ""}>Outside Range (1)</option>
              </select>
            </div>
          </div>
        </details>

        <div id="form-error" class="status-banner error hidden" style="margin:14px 0 0"></div>

        <div class="btn-row" style="margin-top:18px;justify-content:flex-end">
          <button type="button" class="btn btn-secondary" id="modal-cancel-btn">${window.t("cancelBtn", lang)}</button>
          <button type="submit" class="btn btn-primary" id="modal-save-btn">${window.t("saveFieldBtn", lang)}</button>
        </div>
      </form>
    `;

    overlay.classList.remove("hidden");

    const closeModal = () => overlay.classList.add("hidden");
    document.getElementById("modal-close-btn").onclick = closeModal;
    document.getElementById("modal-cancel-btn").onclick = closeModal;

    container.querySelectorAll(".crop-pick-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        container.querySelectorAll(".crop-pick-btn").forEach((b) => b.classList.remove("selected"));
        btn.classList.add("selected");
        selectedCropName = btn.dataset.cropName;
        selectedPlantCat = btn.dataset.plantCat;
        selectedCropId = btn.dataset.cropId ? Number(btn.dataset.cropId) : null;
        const dryEl = document.getElementById("f-dry-lim");
        const wetEl = document.getElementById("f-wet-lim");
        if (dryEl && !dryEl.value && btn.dataset.dry) dryEl.value = btn.dataset.dry;
        if (wetEl && !wetEl.value && btn.dataset.wet) wetEl.value = btn.dataset.wet;
      });
    });

    document.getElementById("field-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const formData = new FormData(e.target);
      const payload = {
        crop_name: selectedCropName,
        plant_category: selectedPlantCat,
      };
      if (selectedCropId) payload.crop_id = selectedCropId;

      const numFields = new Set([
        "area", "soil_moisture_pct", "air_temp_c", "soil_temp_c", "soil_ph",
        "moisture_limit_dry", "moisture_limit_wet", "nitrogen_ppm", "phosphorus_ppm",
        "potassium_ppm", "bulk_density", "organic_matter_pct", "cation_exchange_capacity",
        "salinity_ec", "buffering_capacity", "light_intensity_par",
      ]);

      for (const [k, v] of formData.entries()) {
        const trimmed = String(v).trim();
        if (trimmed === "") continue;
        if (k === "ph_stress_flag") {
          payload[k] = parseInt(trimmed, 10);
        } else if (numFields.has(k)) {
          payload[k] = parseFloat(trimmed);
        } else {
          payload[k] = trimmed;
        }
      }

      const saveBtn = document.getElementById("modal-save-btn");
      const errBox = document.getElementById("form-error");
      errBox.classList.add("hidden");
      saveBtn.disabled = true;

      try {
        let saved;
        if (mode === "edit" && existingField) {
          saved = await window.FarmAPI.updateField(existingField.field_id, payload);
        } else {
          saved = await window.FarmAPI.createField(payload);
        }
        closeModal();
        if (onSaved) onSaved(saved.field);
      } catch (err) {
        errBox.textContent = err.message || window.t("errBackend", lang);
        errBox.classList.remove("hidden");
      } finally {
        saveBtn.disabled = false;
      }
    });
  }

  return { open };
})();
