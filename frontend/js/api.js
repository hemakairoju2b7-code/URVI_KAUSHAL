/* ============================================================================
   Backend API Client with timeout handling and offline localStorage caching.
   Never exposes technical errors or stack traces to farmers.
   ============================================================================ */

(function () {
  const CACHE_PREFIX = "urvikaushal_cache_v1_";
  const DEFAULT_TIMEOUT_MS = 25000;

  function saveCache(key, data) {
    try {
      localStorage.setItem(
        CACHE_PREFIX + key,
        JSON.stringify({ savedAt: new Date().toISOString(), data })
      );
    } catch (_) {}
  }

  function loadCache(key) {
    try {
      const raw = localStorage.getItem(CACHE_PREFIX + key);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  async function requestJson(url, options = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), options.timeout || DEFAULT_TIMEOUT_MS);

    try {
      const resp = await fetch(url, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          ...(options.headers || {}),
        },
        signal: controller.signal,
      });

      const payload = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const err = new Error(
          typeof payload.detail === "string"
            ? payload.detail
            : (payload.detail && payload.detail.message) || window.t("errBackend")
        );
        err.status = resp.status;
        err.detail = payload.detail;
        throw err;
      }
      return payload;
    } catch (err) {
      if (err.name === "AbortError" || err instanceof TypeError) {
        const netErr = new Error(window.t("errBackend"));
        netErr.isNetworkError = true;
        throw netErr;
      }
      throw err;
    } finally {
      clearTimeout(timer);
    }
  }

  async function getWithCache(url, cacheKey) {
    try {
      const data = await requestJson(url);
      if (cacheKey) saveCache(cacheKey, data);
      return { data, fromCache: false, savedAt: null };
    } catch (err) {
      const cached = cacheKey ? loadCache(cacheKey) : null;
      if (cached) {
        return { data: cached.data, fromCache: true, savedAt: cached.savedAt };
      }
      throw err;
    }
  }

  window.FarmAPI = {
    getFields: () => getWithCache("/api/fields", "fields"),
    getCrops: () => getWithCache("/api/crops", "crops"),
    getModelOptions: () => getWithCache("/api/model-options", "model_options"),
    getDashboard: (fieldId) => getWithCache(`/api/fields/${fieldId}/dashboard`, `dashboard_${fieldId}`),
    getAnalysis: (fieldId) => getWithCache(`/api/analysis/${fieldId}`, `analysis_${fieldId}`),
    getPredictions: (fieldId) => getWithCache(`/api/fields/${fieldId}/predictions`, `predictions_${fieldId}`),
    getIrrigationHistory: (fieldId) =>
      getWithCache(`/api/fields/${fieldId}/irrigation-history`, `irrigation_${fieldId}`),
    getWeather: (fieldId, refresh = false) =>
      getWithCache(`/api/fields/${fieldId}/weather${refresh ? "?refresh=true" : ""}`, `weather_${fieldId}`),
    createField: (body) =>
      requestJson("/api/fields", { method: "POST", body: JSON.stringify(body) }),
    updateField: (fieldId, body) =>
      requestJson(`/api/fields/${fieldId}`, { method: "PUT", body: JSON.stringify(body) }),
    runPrediction: (fieldId, overrides = {}) =>
      requestJson(`/api/fields/${fieldId}/predict`, { method: "POST", body: JSON.stringify(overrides) }),
    savePreference: (pref_key, pref_value) =>
      requestJson("/api/preferences", { method: "PUT", body: JSON.stringify({ pref_key, pref_value }) }).catch(() => null),
  };
})();
