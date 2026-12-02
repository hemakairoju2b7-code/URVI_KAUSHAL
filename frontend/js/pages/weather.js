/* ============================================================================
   WEATHER Page
   Agricultural weather summary, 5-day forecast cards, farming advice from real
   weather data, last updated time, and graceful unavailable state.
   ============================================================================ */

window.Pages = window.Pages || {};

window.Pages.renderWeather = function (state) {
  const { dashboard, lang } = state;
  const field = dashboard.field;
  const weather = dashboard.weather;

  if (!weather || !weather.available) {
    return `
      <div class="page-header">
        <div>
          <h1 class="page-title">${window.t("weatherTitle", lang)}</h1>
          <p class="page-subtitle">${window.escapeHtml(field.location_name || field.field_name)}</p>
        </div>
      </div>
      <section class="card empty-state">
        <h2>${window.t("weatherUnavailable", lang)}</h2>
        <p>${window.escapeHtml((weather && weather.message) || window.t("weatherUnavailable", lang))}</p>
      </section>
    `;
  }

  const adviceText = window.t("advice_" + (weather.advice_code || "no_rain_expected"), lang);
  const forecast = weather.forecast || [];
  const speech = `${weather.location_name || ""}. ${weather.temperature_c != null ? Math.round(weather.temperature_c) + " degrees." : ""} ${weather.condition_text || ""}. ${adviceText}`;

  const forecastHtml = forecast.length
    ? `
      <div class="forecast-grid">
        ${forecast
          .map(
            (day) => `
            <div class="forecast-day">
              <div class="forecast-day-name">${window.formatShortDate(day.date)}</div>
              <div class="forecast-temp">
                ${day.temp_max_c != null ? Math.round(day.temp_max_c) + "°" : "--"}
                / ${day.temp_min_c != null ? Math.round(day.temp_min_c) + "°" : "--"}
              </div>
              <div style="font-weight:600;color:var(--text-secondary)">${window.escapeHtml(day.condition_text || "")}</div>
              ${day.rain_probability_pct != null ? `<div class="last-updated">${window.t("rainChance", lang)}: ${Math.round(day.rain_probability_pct)}%</div>` : ""}
              ${day.expected_rainfall_mm != null && Number(day.expected_rainfall_mm) > 0 ? `<div class="last-updated">${day.expected_rainfall_mm} mm</div>` : ""}
            </div>
          `
          )
          .join("")}
      </div>
    `
    : "";

  return `
    <div class="page-header">
      <div>
        <h1 class="page-title">${window.t("weatherTitle", lang)}</h1>
        <p class="page-subtitle">${window.escapeHtml(weather.location_name || field.location_name || field.field_name)}</p>
      </div>
    </div>

    ${weather.stale && weather.stale_notice ? `<div class="status-banner" style="margin:0">${window.escapeHtml(weather.stale_notice)}</div>` : ""}

    <section class="card advice-card">
      <div class="card-header">
        <h2 class="card-title">${window.t("weatherSummary", lang)}</h2>
        <span class="meta-chip">${window.escapeHtml(weather.condition_text || "")}</span>
      </div>
      <p class="advice-heading">${weather.temperature_c != null ? Math.round(weather.temperature_c) + "°C" : "--"}</p>
      <div class="meta-strip" style="margin-bottom:14px">
        ${weather.rain_probability_pct != null ? `<span class="meta-chip">${window.t("rainChance", lang)}: ${Math.round(weather.rain_probability_pct)}%</span>` : ""}
        ${weather.expected_rainfall_mm != null ? `<span class="meta-chip">${window.t("expectedRain", lang)}: ${weather.expected_rainfall_mm} mm</span>` : ""}
        ${weather.humidity_pct != null ? `<span class="meta-chip">${window.t("humidity", lang)}: ${Math.round(weather.humidity_pct)}%</span>` : ""}
      </div>
      <div class="advice-action-box">${window.escapeHtml(adviceText)}</div>
      <button type="button" class="speaker-btn" data-speak="${window.escapeAttr(speech)}">
        ${window.VoiceAssistant.speakerIconSvg}
        <span class="speak-label">${window.t("listenBtn", lang)}</span>
      </button>
      ${weather.fetched_at ? `<div class="last-updated">${window.t("lastUpdated", lang)}: ${window.formatDateTime(weather.fetched_at)}</div>` : ""}
    </section>

    ${forecast.length ? `
      <section class="card">
        <div class="card-header">
          <h2 class="card-title">${window.t("nextDaysForecast", lang)}</h2>
        </div>
        ${forecastHtml}
      </section>
    ` : ""}
  `;
};
