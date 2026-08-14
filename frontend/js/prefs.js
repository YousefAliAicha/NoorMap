/* User prefs: units + numerals + alert sound */
window.NoormapPrefs = (function () {
  const KEY = "noormap_prefs_v1";
  const WESTERN = "0123456789";
  const ARABIC = "٠١٢٣٤٥٦٧٨٩";

  const defaults = {
    tempUnit: "C", // default Celsius
    arabicNumerals: false,
    alertSound: true,
  };

  function load() {
    try {
      const raw = localStorage.getItem(KEY);
      if (!raw) return { ...defaults };
      return { ...defaults, ...JSON.parse(raw) };
    } catch (_) {
      return { ...defaults };
    }
  }

  let state = load();

  function save() {
    try {
      localStorage.setItem(KEY, JSON.stringify(state));
    } catch (_) {
      /* ignore quota */
    }
  }

  function get() {
    return { ...state };
  }

  function set(partial) {
    state = { ...state, ...partial };
    save();
    return get();
  }

  function toArabicDigits(str) {
    return String(str).replace(/[0-9]/g, (d) => ARABIC[WESTERN.indexOf(d)]);
  }

  function formatNumber(value, digits) {
    if (value == null || Number.isNaN(Number(value))) return "—";
    const n = Number(value);
    const fixed = digits != null ? n.toFixed(digits) : String(Math.round(n));
    return state.arabicNumerals ? toArabicDigits(fixed) : fixed;
  }

  function formatTemp(celsius) {
    if (celsius == null || Number.isNaN(Number(celsius))) return "—";
    const c = Number(celsius);
    if (state.tempUnit === "F") {
      const f = (c * 9) / 5 + 32;
      return `${formatNumber(f, 0)}°F`;
    }
    return `${formatNumber(c, 0)}°C`;
  }

  function formatWind(kmh) {
    if (kmh == null || Number.isNaN(Number(kmh))) return "—";
    return `${formatNumber(kmh, 0)} km/h`;
  }

  function formatHumidity(h) {
    if (h == null || Number.isNaN(Number(h))) return "—";
    return `${formatNumber(h, 0)}%`;
  }

  function formatMm(mm) {
    if (mm == null || Number.isNaN(Number(mm))) return "";
    return `${formatNumber(mm, 0)}mm`;
  }

  return {
    get,
    set,
    formatNumber,
    formatTemp,
    formatWind,
    formatHumidity,
    formatMm,
    toArabicDigits,
  };
})();
