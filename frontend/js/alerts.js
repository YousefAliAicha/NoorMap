/* Alerts panel rendering */
window.NoormapAlerts = (function () {
  function typeLabel(type, t) {
    const key = `type_${type}`;
    const val = t(key);
    return val === key ? type : val;
  }

  function relativeTime(iso, t, isArabic) {
    if (!iso) return "";
    const then = new Date(iso).getTime();
    if (Number.isNaN(then)) return "";
    const mins = Math.round((Date.now() - then) / 60000);
    if (mins < 1) return t("just_now");
    if (mins < 60) return t("ago_m").replace("{n}", String(mins));
    const hours = Math.round(mins / 60);
    if (hours < 48) return t("ago_h").replace("{n}", String(hours));
    const days = Math.round(hours / 24);
    return t("ago_d").replace("{n}", String(days));
  }

  function render(alerts, { t, lang, pickText, isArabic, onFocus, onOpen }) {
    const list = document.getElementById("alerts-list");
    const count = document.getElementById("alert-count");
    if (!list) return;
    count.textContent = String(alerts.length);
    if (!alerts.length) {
      list.innerHTML = `<div class="alert-empty">${t("no_alerts")}</div>`;
      return;
    }
    const pick =
      pickText ||
      ((ar, arSy, en) => (lang === "en" ? en || ar : lang === "ar-sy" ? arSy || ar || en : ar || en));
    list.innerHTML = "";
    alerts.forEach((alert) => {
      const el = document.createElement("article");
      el.className = `alert-item icon-first severity-${alert.severity || "info"}`;
      el.setAttribute("role", "button");
      el.tabIndex = 0;
      const title = pick(alert.title_ar, alert.title_ar, alert.title);
      const place = pick(
        alert.label_ar || alert.region_ar,
        alert.label_ar || alert.region_ar,
        alert.label || alert.region
      );
      const tip = pick(alert.tip_ar, alert.tip_ar_sy, alert.tip_en);
      const when = relativeTime((alert.props && alert.props.occurred_at) || alert.issued_at, t, isArabic);
      const Icons = window.NoormapIcons;
      const iconKind = Icons ? Icons.kindForHazard(alert.type, alert) : "event";
      const color = Icons && Icons.COLORS[iconKind] ? Icons.COLORS[iconKind] : "#c4a35a";
      const svg = Icons && Icons.SVGS[iconKind] ? Icons.SVGS[iconKind] : "";
      el.innerHTML = `
        <div class="alert-icon-wrap">
          <div class="alert-icon" style="--glyph:${color}">${svg}</div>
          <div class="alert-kind">${typeLabel(alert.type, t)}</div>
          <div class="alert-sev">${t("severity_" + (alert.severity || "info"))}</div>
        </div>
        <div class="alert-body">
          <div class="alert-title">${title || ""}</div>
          ${place ? `<div class="alert-place">${place}</div>` : ""}
          ${when ? `<div class="alert-type">${when}</div>` : ""}
          ${tip ? `<div class="alert-tip">${tip}</div>` : ""}
        </div>
      `;
      const activate = () => {
        if (onOpen) onOpen(alert);
        if (alert.lat != null && alert.lon != null && onFocus) {
          onFocus(alert.lat, alert.lon, alert);
        }
      };
      el.addEventListener("click", activate);
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activate();
        }
      });
      list.appendChild(el);
    });
  }

  function renderHistory(items, { t, lang, pickText, onFocus }) {
    const list = document.getElementById("history-list");
    const count = document.getElementById("history-count");
    if (!list) return;
    count.textContent = String(items.length);
    if (!items.length) {
      list.innerHTML = `<div class="alert-empty">${t("history_empty")}</div>`;
      return;
    }
    const pick =
      pickText ||
      ((ar, arSy, en) => (lang === "en" ? en || ar : lang === "ar-sy" ? arSy || ar || en : ar || en));
    list.innerHTML = "";
    items.slice(0, 40).forEach((item) => {
      const el = document.createElement("article");
      el.className = `history-item severity-${item.severity || "info"}`;
      el.setAttribute("role", "button");
      el.tabIndex = 0;
      const title = pick(item.title_ar, item.title_ar, item.title);
      const place = pick(item.region_ar, item.region_ar, item.region);
      const when = relativeTime(item.last_seen, t);
      el.innerHTML = `
        <div class="alert-type">${typeLabel(item.type, t)} · ${t("severity_" + (item.severity || "info"))}${when ? " · " + t("history_seen") + " " + when : ""}</div>
        <div class="alert-title">${title || ""}</div>
        ${place ? `<div class="alert-place">${place}</div>` : ""}
      `;
      const activate = () => {
        if (item.lat != null && item.lon != null && onFocus) {
          onFocus(item.lat, item.lon, item);
        }
      };
      el.addEventListener("click", activate);
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activate();
        }
      });
      list.appendChild(el);
    });
  }

  return { render, renderHistory };
})();
