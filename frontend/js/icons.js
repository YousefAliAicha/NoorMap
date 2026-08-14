/* Symbolic map icons for hazards and weather (inline SVG). */
window.NoormapIcons = (function () {
  const SVGS = {
    fire: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2s3 3.2 3 6.2c0 1.5-.6 2.8-1.5 3.7.9-.2 2.2-1.2 2.8-2.6.4 3.4-1.6 6.7-4.3 8.2-2.7-1.5-4.7-4.8-4.3-8.2.6 1.4 1.9 2.4 2.8 2.6C9.6 11 9 9.7 9 8.2 9 5.2 12 2 12 2z"/></svg>`,
    quake: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M2 12h3l2-5 3 10 2-8 2 6 2-3h6"/></svg>`,
    flood: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M4 16c1.5 0 1.5-1 3-1s1.5 1 3 1 1.5-1 3-1 1.5 1 3 1 1.5-1 3-1v2c-1.5 0-1.5 1-3 1s-1.5-1-3-1-1.5 1-3 1-1.5-1-3-1-1.5 1-3 1v-2zm8-3.5c-2.2-2.4-6-4.2-6-7A3 3 0 0 1 12 3a3 3 0 0 1 6 2.5c0 2.8-3.8 4.6-6 7z"/></svg>`,
    rain: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7.5 4a5 5 0 0 1 9.7 1.5A4 4 0 0 1 18 13H7a4 4 0 0 1-.5-8z"/><path fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" d="M8 16v3M12 15v4M16 16v3"/></svg>`,
    storm: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7.5 3a5 5 0 0 1 9.7 1.5A4 4 0 0 1 18 12H7a4 4 0 0 1-.5-8z"/><path fill="currentColor" d="M13 12 9 18h3l-1 4 5-7h-3l2-3z"/></svg>`,
    sun: `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4" fill="currentColor"/><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.6 4.6l1.8 1.8M17.6 17.6l1.8 1.8M4.6 19.4l1.8-1.8M17.6 6.4l1.8-1.8"/></svg>`,
    cloud: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M7.5 6a5 5 0 0 1 9.7 1.5A4 4 0 0 1 18 15H7a4 4 0 0 1-.5-8z"/></svg>`,
    wind: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M3 8h11a3 3 0 1 0-3-3M3 12h14a3 3 0 1 1-3 3M3 16h8a2.5 2.5 0 1 1-2.5 2.5"/></svg>`,
    heat: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M10 14.5V6a2 2 0 1 1 4 0v8.5a3.5 3.5 0 1 1-4 0z"/><path fill="none" stroke="currentColor" stroke-width="1.6" d="M12 8v5"/></svg>`,
    dust: `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="6" cy="10" r="1.4" fill="currentColor"/><circle cx="11" cy="7" r="1.2" fill="currentColor"/><circle cx="16" cy="9" r="1.5" fill="currentColor"/><circle cx="9" cy="14" r="1.3" fill="currentColor"/><circle cx="15" cy="15" r="1.1" fill="currentColor"/><circle cx="19" cy="13" r="1.2" fill="currentColor"/></svg>`,
    air: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M4 8h10a3 3 0 0 0 0-6M4 12h13a3 3 0 0 1 0 6M4 16h8a2.5 2.5 0 0 1 0 5"/></svg>`,
    event: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 3 3 21h18L12 3zm0 6.5 4.5 9h-9L12 9.5z"/><circle cx="12" cy="16" r="1.2" fill="currentColor"/></svg>`,
    smoke: `<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M8 18c0-2 1.5-3 1.5-5S8 10 8 8s2-3 4-3 4 1 4 3-1.5 3-1.5 5S16 16 16 18c0 2-1.8 3-4 3s-4-1-4-3z" opacity=".85"/></svg>`,
    report: `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="3" fill="currentColor"/></svg>`,
  };

  const COLORS = {
    fire: "#d4533b",
    fire_risk: "#c45a2a",
    quake: "#7b5ea7",
    flood: "#3b7dd4",
    flood_risk: "#3b7dd4",
    rain: "#4a8fb8",
    storm: "#5b6f9a",
    sun: "#d4a03b",
    cloud: "#8aa0ab",
    wind: "#6b9e6e",
    wind_risk: "#6b9e6e",
    heat: "#d4a03b",
    heat_risk: "#d4a03b",
    dust: "#b08968",
    dust_risk: "#b08968",
    air: "#8b7ec8",
    air_risk: "#8b7ec8",
    event: "#5b8fa8",
    smoke: "#9a7b6a",
    report: "#3b82f6",
  };

  function weatherKind(code, precip, temp) {
    const c = Number(code);
    const t = temp != null && !Number.isNaN(Number(temp)) ? Number(temp) : null;
    const p = precip != null && !Number.isNaN(Number(precip)) ? Number(precip) : 0;

    const storming = Number.isFinite(c) && [95, 96, 99].includes(c);
    const raining =
      p > 0.4 ||
      (Number.isFinite(c) &&
        ((c >= 51 && c <= 67) || (c >= 80 && c <= 82) || storming));

    if (storming) return "storm";
    if (raining) return "rain";

    // Heat / sun beat "partly cloudy" — 37°C with code 1–2 should not look gloomy
    if (t != null && t >= 36) return "heat";
    if (t != null && t >= 32) return "sun";

    if (Number.isFinite(c)) {
      if (c === 0 || c === 1) return "sun";
      if (c === 2) return t != null && t >= 26 ? "sun" : "cloud";
      if (c === 3) return "cloud";
      if (c >= 45 && c <= 48) return "cloud";
      if (c >= 71 && c <= 77) return "cloud";
    }

    if (t != null && t >= 28) return "sun";
    return "sun";
  }

  function kindForHazard(hazardType, props) {
    const t = (hazardType || "").toLowerCase();
    if (t.includes("fire")) return "fire";
    if (t.includes("quake") || t.includes("earth")) return "quake";
    if (t.includes("flood")) return "flood";
    if (t.includes("wind")) return "wind";
    if (t.includes("heat")) return "heat";
    if (t.includes("dust")) return "dust";
    if (t.includes("air")) return "air";
    if (t.includes("rain") || t.includes("storm")) return "storm";
    const title = `${props && props.title ? props.title : ""} ${props && props.title_ar ? props.title_ar : ""}`.toLowerCase();
    if (title.includes("flood") || title.includes("فيض")) return "flood";
    if (title.includes("storm") || title.includes("عاص")) return "storm";
    if (title.includes("drought") || title.includes("جفاف")) return "sun";
    return "event";
  }

  function markerHtml(kind, size) {
    const k = SVGS[kind] ? kind : "event";
    const color = COLORS[k] || COLORS.event;
    return `<div class="sym-marker sym-${k}" style="--sym-size:${size}px;color:${color}">${SVGS[k]}</div>`;
  }

  function leafletIcon(kind, size) {
    const s = Math.max(18, Math.round(size));
    return L.divIcon({
      className: "sym-icon",
      html: markerHtml(kind, s),
      iconSize: [s, s],
      iconAnchor: [s / 2, s / 2],
      popupAnchor: [0, -s / 2],
    });
  }

  function swatch(kind) {
    const k = SVGS[kind] ? kind : "event";
    const color = COLORS[k] || COLORS.event;
    return `<span class="legend-glyph" style="--glyph:${color}">${SVGS[k]}</span>`;
  }

  function paintLegend(root) {
    const host = root || document;
    host.querySelectorAll("[data-legend]").forEach((el) => {
      const kind = el.getAttribute("data-legend");
      if (!kind || !SVGS[kind]) return;
      el.classList.add("legend-glyph");
      el.style.setProperty("--glyph", COLORS[kind] || COLORS.event);
      el.innerHTML = SVGS[kind];
      el.setAttribute("aria-hidden", "true");
    });
  }

  return {
    SVGS,
    COLORS,
    weatherKind,
    kindForHazard,
    markerHtml,
    leafletIcon,
    swatch,
    paintLegend,
  };
})();
