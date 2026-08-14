/* Noormap frontend app */
(function () {
  const { t, setLang, getLang, isArabic, pickText, cycleLang } = window.NoormapI18n;
  const MapCtl = window.NoormapMap;
  const Layers = window.NoormapLayers;
  const Alerts = window.NoormapAlerts;

  let config = null;
  let lastBrief = null;
  let selectedRegionId = null;
  let alertPopup = null;
  let timelineHours = 48;
  let knownCriticalIds = new Set();
  let reportMode = false;
  const Prefs = window.NoormapPrefs;
  const Icons = window.NoormapIcons;
  let voicesReady = false;

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function warmVoices() {
    if (!window.speechSynthesis) return;
    const mark = () => {
      voicesReady = true;
    };
    window.speechSynthesis.addEventListener("voiceschanged", mark);
    // Trigger load on Chromium / Edge
    window.speechSynthesis.getVoices();
    setTimeout(mark, 400);
  }

  function pickVoice(wantArabic) {
    const voices = window.speechSynthesis.getVoices() || [];
    if (wantArabic) {
      return (
        voices.find((v) => /^ar([-_]|$)/i.test(v.lang)) ||
        voices.find((v) => /arabic|عربي/i.test(v.name)) ||
        null
      );
    }
    return (
      voices.find((v) => /^en([-_]|$)/i.test(v.lang) && /US|GB|United/i.test(v.lang + v.name)) ||
      voices.find((v) => /^en([-_]|$)/i.test(v.lang)) ||
      null
    );
  }

  function localeTag() {
    return isArabic() ? "ar" : "en";
  }

  function setOfflineBanner(msg) {
    const el = document.getElementById("offline-banner");
    if (!el) return;
    if (!msg) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    el.textContent = msg;
  }

  function updateOfflineState() {
    // Only show when the browser itself is offline — not for SW cache quirks
    if (!navigator.onLine) {
      setOfflineBanner(t("offline_down"));
    } else {
      setOfflineBanner(null);
    }
  }

  async function fetchJSON(url) {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) throw new Error(`${url} → ${res.status}`);
    return res.json();
  }

  function buildShareUrl() {
    const url = new URL(window.location.origin + "/");
    if (selectedRegionId) url.searchParams.set("region", selectedRegionId);
    if (timelineHours && timelineHours !== 48) url.searchParams.set("hours", String(timelineHours));
    url.searchParams.set("lang", getLang());
    return url.toString();
  }

  function syncUrlState() {
    const url = new URL(window.location.href);
    const next = new URLSearchParams();
    if (selectedRegionId) next.set("region", selectedRegionId);
    if (timelineHours && timelineHours !== 48) next.set("hours", String(timelineHours));
    if (getLang()) next.set("lang", getLang());
    const qs = next.toString();
    const path = qs ? `${url.pathname}?${qs}` : url.pathname;
    if (`${url.pathname}${url.search}` !== path) {
      history.replaceState(null, "", path);
    }
  }

  function readUrlState() {
    const params = new URLSearchParams(window.location.search);
    const lang = params.get("lang");
    if (lang === "en" || lang === "ar" || lang === "ar-sy" || lang === "sy") setLang(lang);
    const hours = Number(params.get("hours"));
    if ([6, 12, 18, 24, 30, 36, 42, 48].includes(hours)) {
      timelineHours = hours;
      const slider = document.getElementById("timeline-hours");
      const label = document.getElementById("timeline-label");
      if (slider) {
        slider.value = String(hours);
        slider.setAttribute("aria-valuenow", String(hours));
      }
      if (label) label.textContent = `${hours}h`;
    }
    const region = params.get("region");
    if (region) selectedRegionId = region;
  }

  async function copyShareLink() {
    const link = buildShareUrl();
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(link);
      } else {
        const ta = document.createElement("textarea");
        ta.value = link;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
      }
      showBanner(t("share_ok"), 2500);
    } catch (_) {
      showBanner(t("share_fail"), 3500);
    }
  }

  function openPrintBrief() {
    const q = new URLSearchParams();
    q.set("lang", getLang());
    if (selectedRegionId) q.set("region", selectedRegionId);
    window.open(`/print?${q.toString()}`, "_blank", "noopener");
  }

  function regionQuery() {
    const parts = [];
    if (selectedRegionId) parts.push(`region=${encodeURIComponent(selectedRegionId)}`);
    return parts.join("&");
  }

  function withRegion(path) {
    const q = regionQuery();
    if (!q) return path;
    return path.includes("?") ? `${path}&${q}` : `${path}?${q}`;
  }

  function withHazardsQuery() {
    const parts = ["types=fire,quake,event", `hours=${timelineHours}`];
    if (selectedRegionId) parts.push(`region=${encodeURIComponent(selectedRegionId)}`);
    return `/api/hazards?${parts.join("&")}`;
  }

  function showBanner(msg, ms = 4200) {
    const el = document.getElementById("status-banner");
    if (!el) return;
    el.hidden = false;
    el.textContent = msg;
    clearTimeout(showBanner._timer);
    showBanner._timer = setTimeout(() => {
      el.hidden = true;
    }, ms);
  }

  function ensurePanelOpen() {
    const panel = document.getElementById("side-panel");
    const toggle = document.getElementById("panel-toggle");
    if (!panel.classList.contains("open")) {
      panel.classList.add("open");
      toggle.setAttribute("aria-expanded", "true");
    }
  }

  function scrollToAlerts() {
    ensurePanelOpen();
    const section = document.getElementById("alerts-section");
    if (section) section.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function updateClearRegionButton() {
    const btn = document.getElementById("clear-region");
    if (!btn) return;
    btn.hidden = !selectedRegionId;
    btn.textContent = t("clear_region");
  }

  function updateWeatherUI(weather) {
    const summary = weather.summary || {};
    const center = weather.center || {};
    const temp = center.temperature_c ?? summary.temp_avg_c;
    const wind = center.wind_kmh ?? summary.wind_avg_kmh;
    const humidity = center.humidity ?? summary.humidity_avg;
    document.getElementById("wx-temp").textContent = Prefs.formatTemp(temp);
    document.getElementById("wx-wind").textContent = Prefs.formatWind(wind);
    document.getElementById("wx-humidity").textContent = Prefs.formatHumidity(humidity);

    const nowIcon = document.getElementById("wx-now-icon");
    if (nowIcon) {
      const kind = Icons.weatherKind(
        center.weather_code,
        center.precipitation_mm,
        temp
      );
      nowIcon.innerHTML = Icons.markerHtml(kind, 42);
      nowIcon.setAttribute("title", kind);
    }

    const strip = document.getElementById("forecast-strip");
    strip.innerHTML = "";
    const fc = weather.forecast || {};
    const days = fc.time || [];
    days.slice(0, 7).forEach((day, i) => {
      const max = (fc.temp_max || [])[i];
      const precip = (fc.precip_sum || [])[i];
      const code = (fc.weather_code || [])[i];
      const kind = Icons.weatherKind(code, precip, max);
      const el = document.createElement("div");
      el.className = "forecast-day";
      const label = day ? day.slice(5) : `D${i + 1}`;
      el.innerHTML = `${Icons.markerHtml(kind, 18)}<span>${Prefs.get().arabicNumerals ? Prefs.toArabicDigits(label) : label}</span><strong>${Prefs.formatTemp(max)}</strong><span>${Prefs.formatMm(precip)}</span>`;
      strip.appendChild(el);
    });
  }

  function dangerTone(level) {
    if (level === "critical" || level === "warning") return "red";
    if (level === "watch") return "yellow";
    return "green";
  }

  function updateBrief(brief) {
    lastBrief = brief;
    const level = brief.status_level || "ok";
    const tone = dangerTone(level);
    const board = document.getElementById("danger-board");
    if (board) {
      board.dataset.level = level;
      board.dataset.tone = tone;
    }
    const answer = document.getElementById("danger-answer");
    if (answer) {
      answer.textContent =
        tone === "green"
          ? t("danger_green")
          : tone === "yellow"
            ? t("danger_yellow")
            : t("danger_red");
    }
    const detail = document.getElementById("status-text");
    if (detail) {
      detail.textContent = pickText(brief.status_ar, brief.status_ar_sy, brief.status_en);
    }

    const lines = document.getElementById("brief-lines");
    const items = pickText(brief.summary_ar, brief.summary_ar_sy, brief.summary_en) || [];
    const list = Array.isArray(items) ? items : [];
    lines.innerHTML = list.map((line) => `<li>${line}</li>`).join("");

    const empty = brief.empty || {};
    const notes = [];
    if (empty.fires) notes.push(t("empty_fires"));
    if (empty.quakes) notes.push(t("empty_quakes"));
    if (empty.events) notes.push(t("empty_events"));
    document.getElementById("empty-notes").innerHTML = notes
      .map((n) => `<div class="empty-note">${n}</div>`)
      .join("");

    updateSourceTimes(brief.sources || (config && config.last_refresh) || {});
    updateClearRegionButton();
  }

  function speakBrief() {
    if (!lastBrief || !window.speechSynthesis) {
      showBanner(t("speak_unavailable"), 3500);
      return;
    }
    const status = pickText(lastBrief.status_ar, lastBrief.status_ar_sy, lastBrief.status_en);
    const summary = pickText(lastBrief.summary_ar, lastBrief.summary_ar_sy, lastBrief.summary_en) || [];
    const parts = [status, ...(Array.isArray(summary) ? summary : [])].filter(Boolean);
    if (!parts.length) return;

    const wantArabic = isArabic();
    const utter = new SpeechSynthesisUtterance(parts.join(". "));
    utter.lang = wantArabic ? "ar-SA" : "en-US";
    utter.rate = 0.95;
    const voice = pickVoice(wantArabic);
    if (voice) {
      utter.voice = voice;
      utter.lang = voice.lang || utter.lang;
    } else if (wantArabic) {
      showBanner(t("speak_no_ar_voice"), 4500);
    }
    window.speechSynthesis.cancel();
    // Chromium sometimes needs a tick after cancel
    setTimeout(() => window.speechSynthesis.speak(utter), voicesReady ? 40 : 120);
  }

  function playCriticalChime() {
    if (!Prefs.get().alertSound) return;
    if (prefersReducedMotion()) return;
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = 520;
      gain.gain.value = 0.0001;
      osc.connect(gain);
      gain.connect(ctx.destination);
      const now = ctx.currentTime;
      gain.gain.exponentialRampToValueAtTime(0.05, now + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.45);
      osc.start(now);
      osc.stop(now + 0.5);
      setTimeout(() => ctx.close(), 800);
    } catch (_) {
      /* ignore audio failures */
    }
  }

  function updateCriticalBadge(alerts) {
    const critical = (alerts || []).filter((a) => a.severity === "critical");
    const badge = document.getElementById("critical-badge");
    const toggle = document.getElementById("panel-toggle");
    if (badge) {
      badge.hidden = critical.length === 0;
      badge.textContent = String(critical.length);
    }
    if (toggle) toggle.classList.toggle("has-critical", critical.length > 0);

    const ids = new Set(critical.map((a) => a.id || `${a.type}:${a.region_id}`));
    let newcomers = 0;
    ids.forEach((id) => {
      if (!knownCriticalIds.has(id)) newcomers += 1;
    });
    if (knownCriticalIds.size && newcomers) playCriticalChime();
    knownCriticalIds = ids;
  }

  function updateSourceHealth(sourcesPayload) {
    const el = document.getElementById("source-health");
    if (!el) return;
    const sources = (sourcesPayload && sourcesPayload.sources) || {};
    const order = ["weather", "fires", "earthquakes", "events", "air_quality", "risk"];
    el.innerHTML = order
      .map((key) => {
        const s = sources[key] || {};
        const ok = s.ok;
        const cls = ok === true ? "ok" : ok === false ? "bad" : "wait";
        const label = t(`src_${key}`);
        const msg = s.message || t("waiting");
        const count = s.count != null ? ` · ${Prefs.formatNumber(s.count, 0)}` : "";
        return `<div class="health-row ${cls}"><span>${label}</span><strong>${ok === true ? "●" : ok === false ? "●" : "○"} ${msg}${count}</strong></div>`;
      })
      .join("");
  }

  function syncPrefsUI() {
    const p = Prefs.get();
    const unit = document.getElementById("pref-temp-unit");
    const nums = document.getElementById("pref-arabic-nums");
    const sound = document.getElementById("pref-alert-sound");
    if (unit) unit.value = p.tempUnit;
    if (nums) nums.checked = !!p.arabicNumerals;
    if (sound) sound.checked = !!p.alertSound;
  }

  function localReports() {
    try {
      return JSON.parse(localStorage.getItem("noormap_reports_v1") || "[]");
    } catch (_) {
      return [];
    }
  }

  function saveLocalReports(list) {
    try {
      localStorage.setItem("noormap_reports_v1", JSON.stringify(list.slice(0, 100)));
    } catch (_) {
      /* ignore */
    }
  }

  async function submitCitizenReport(lon, lat, kind, note) {
    const report = {
      id: `local-${Date.now()}`,
      kind: kind || "smoke",
      note: note || "",
      lon,
      lat,
      region_id: selectedRegionId || null,
      status: "pending",
      created_at: new Date().toISOString(),
    };
    const local = localReports();
    local.unshift(report);
    saveLocalReports(local);
    try {
      await fetch("/api/reports", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(report),
      });
    } catch (_) {
      /* local copy kept */
    }
    showBanner(t("report_saved"), 3500);
    reportMode = false;
    document.body.classList.remove("report-mode");
    await refreshData();
  }

  function formatSourceTime(iso, lang) {
    if (!iso) return t("waiting");
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return t("waiting");
    return d.toLocaleTimeString(isArabic(lang) ? "ar" : "en", {
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function updateSourceTimes(sources) {
    const el = document.getElementById("source-times");
    if (!el) return;
    const lang = getLang();
    const keys = ["weather", "fires", "earthquakes", "events", "air_quality", "risk"];
    el.innerHTML = keys
      .map((k) => {
        const label = t(`src_${k}`);
        return `<div class="source-row"><span>${label}</span><strong>${formatSourceTime(sources && sources[k], lang)}</strong></div>`;
      })
      .join("");
  }

  function updateRefreshMeta() {
    if (!config) return;
    const lr = config.last_refresh || {};
    const times = Object.values(lr).filter(Boolean).sort().reverse();
    const el = document.getElementById("refresh-meta");
    if (!times.length) {
      el.textContent = t("loading");
      return;
    }
    const d = new Date(times[0]);
    el.textContent = `${t("refreshed")}: ${d.toLocaleString(localeTag())}`;
  }

  function partitionHazards(fc) {
    const out = { fire: [], quake: [], event: [] };
    (fc.features || []).forEach((f) => {
      const type = (f.properties && f.properties.hazard_type) || "";
      if (out[type]) out[type].push(f);
    });
    return {
      fire: { type: "FeatureCollection", features: out.fire },
      quake: { type: "FeatureCollection", features: out.quake },
      event: { type: "FeatureCollection", features: out.event },
    };
  }

  function openAlertOnMap(alert) {
    const map = MapCtl.getMap();
    if (!map || alert.lat == null || alert.lon == null) return;
    const lang = getLang();
    const title = pickText(alert.title_ar, alert.title_ar, alert.title);
    const tip = pickText(alert.tip_ar, alert.tip_ar_sy, alert.tip_en);
    const place = pickText(
      alert.label_ar || alert.region_ar,
      alert.label_ar || alert.region_ar,
      alert.label || alert.region
    );
    if (alertPopup) {
      map.removeLayer(alertPopup);
      alertPopup = null;
    }
    alertPopup = L.popup({ maxWidth: 280, autoPan: true, className: "alert-popup" })
      .setLatLng([alert.lat, alert.lon])
      .setContent(
        `<div class="popup-title">${title || ""}</div>
         ${place ? `<div class="popup-meta">${place}</div>` : ""}
         ${tip ? `<div class="popup-meta">${tip}</div>` : ""}`
      );
    if (alert.region_id) {
      MapCtl.highlightRegion(alert.region_id, lang, { openPopup: false, fly: false });
    }
    MapCtl.focus(alert.lat, alert.lon, 10);
    alertPopup.openOn(map);
  }

  async function selectRegion(regionId) {
    selectedRegionId = regionId || null;
    updateClearRegionButton();
    if (regionId) {
      MapCtl.highlightRegion(regionId, getLang());
      ensurePanelOpen();
    } else {
      MapCtl.clearHighlight();
      if (config && config.bbox) {
        const b = config.bbox;
        MapCtl.getMap().flyToBounds(
          [
            [b[1], b[0]],
            [b[3], b[2]],
          ],
          { padding: [24, 24], duration: prefersReducedMotion() ? 0 : 0.75 }
        );
      }
    }
    await refreshData();
    syncUrlState();
    scrollToAlerts();
  }

  function requestLocalFocus() {
    if (!navigator.geolocation || !config) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = pos.coords.latitude;
        const lon = pos.coords.longitude;
        const acc = pos.coords.accuracy;
        MapCtl.showUserLocation(lat, lon, acc);
        const inside = MapCtl.pointInBBox(lon, lat, config.bbox);
        const near = MapCtl.pointInBBox(lon, lat, config.buffered_bbox);
        if (inside || near) {
          MapCtl.focus(lat, lon, inside ? 11 : 9);
          showBanner(t("located_local"), 3500);
        } else {
          showBanner(t("located_outside"), 4500);
        }
      },
      () => {
        showBanner(t("locate_denied"), 3500);
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 60000 }
    );
  }

  async function refreshData() {
    const lang = getLang();
    const fmt = Prefs;
    try {
      const [hazards, weather, risk, alertsPayload, brief, cfg, regions, historyPayload, sources, reportsApi] =
        await Promise.all([
          fetchJSON(withHazardsQuery()),
          fetchJSON(withRegion("/api/weather")),
          fetchJSON("/api/risk"),
          fetchJSON(withRegion("/api/alerts")),
          fetchJSON(withRegion("/api/brief")),
          fetchJSON("/api/config"),
          fetchJSON("/api/regions"),
          fetchJSON(withRegion("/api/alert-history?days=7")),
          fetchJSON("/api/sources"),
          fetchJSON("/api/reports"),
        ]);
      updateOfflineState();
      config = cfg;
      updateCountryLabel();
      updateRefreshMeta();
      updateWeatherUI(weather);
      updateBrief(brief);
      updateSourceHealth(sources);

      if (!cfg.firms_configured) {
        showBanner(t("firms_missing"), 6000);
      }

      const parts = partitionHazards(hazards);
      MapCtl.setLayer("fires", Layers.addHazardLayer(MapCtl.getMap(), parts.fire, "fire", lang, fmt));
      MapCtl.setLayer("quakes", Layers.addHazardLayer(MapCtl.getMap(), parts.quake, "quake", lang, fmt));
      MapCtl.setLayer("events", Layers.addHazardLayer(MapCtl.getMap(), parts.event, "event", lang, fmt));
      MapCtl.setLayer("risk", Layers.addRiskLayer(MapCtl.getMap(), risk, lang, fmt));
      MapCtl.setLayer("weather", Layers.addWeatherLayer(MapCtl.getMap(), weather, fmt));
      MapCtl.setRegionIndex(regions.features || []);
      MapCtl.setLayer(
        "regions",
        Layers.addRegionsLayer(MapCtl.getMap(), regions, lang, (regionId) => {
          selectRegion(regionId).catch(console.error);
        })
      );
      if (selectedRegionId) {
        MapCtl.highlightRegion(selectedRegionId, lang, { openPopup: false, fly: false });
      }

      const mergedReports = [...(reportsApi.reports || []), ...localReports()];
      const seen = new Set();
      const uniqueReports = mergedReports.filter((r) => {
        const id = r.id || `${r.lon},${r.lat},${r.created_at}`;
        if (seen.has(id)) return false;
        seen.add(id);
        return true;
      });
      MapCtl.setLayer("reports", Layers.addReportsLayer(MapCtl.getMap(), uniqueReports, lang));

      const alerts = alertsPayload.alerts || [];
      updateCriticalBadge(alerts);
      Alerts.render(alerts, {
        t,
        lang,
        pickText,
        isArabic,
        onFocus: (lat, lon, alert) => openAlertOnMap(alert || { lat, lon }),
        onOpen: () => ensurePanelOpen(),
      });
      Alerts.renderHistory(historyPayload.items || [], {
        t,
        lang,
        pickText,
        onFocus: (lat, lon, item) => openAlertOnMap(item || { lat, lon }),
      });
      syncUrlState();
    } catch (err) {
      updateOfflineState();
      throw err;
    }
  }

  function updateCountryLabel() {
    if (!config) return;
    const name = isArabic() ? config.country_ar || config.country : config.country;
    document.getElementById("country-label").textContent = name;
    document.title = `Noormap — ${config.country}`;
  }

  function wireUI() {
    syncPrefsUI();
    document.getElementById("lang-toggle").addEventListener("click", () => {
      setLang(cycleLang());
      updateCountryLabel();
      updateRefreshMeta();
      if (lastBrief) updateBrief(lastBrief);
      syncUrlState();
      refreshData().catch(console.error);
    });

    const panel = document.getElementById("side-panel");
    const toggle = document.getElementById("panel-toggle");
    toggle.addEventListener("click", () => {
      const open = panel.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) setTimeout(scrollToAlerts, 50);
    });

    document.getElementById("clear-region").addEventListener("click", () => {
      selectRegion(null).catch(console.error);
    });

    ["share-btn", "share-link-btn"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("click", () => copyShareLink().catch(console.error));
    });
    ["print-btn", "print-brief-btn"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("click", openPrintBrief);
    });
    ["dock-speak", "speak-brief-btn"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.addEventListener("click", speakBrief);
    });
    const dockAlerts = document.getElementById("dock-alerts");
    if (dockAlerts) {
      dockAlerts.addEventListener("click", () => {
        ensurePanelOpen();
        scrollToAlerts();
      });
    }
    const dockReport = document.getElementById("dock-report");
    if (dockReport) {
      dockReport.addEventListener("click", () => {
        ensurePanelOpen();
        const btn = document.getElementById("report-mode-btn");
        if (btn) btn.click();
        const section = document.getElementById("report-section");
        if (section) section.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }

    const unit = document.getElementById("pref-temp-unit");
    if (unit) {
      unit.addEventListener("change", () => {
        Prefs.set({ tempUnit: unit.value === "F" ? "F" : "C" });
        refreshData().catch(console.error);
      });
    }
    const nums = document.getElementById("pref-arabic-nums");
    if (nums) {
      nums.addEventListener("change", () => {
        Prefs.set({ arabicNumerals: nums.checked });
        refreshData().catch(console.error);
      });
    }
    const sound = document.getElementById("pref-alert-sound");
    if (sound) {
      sound.addEventListener("change", () => {
        Prefs.set({ alertSound: sound.checked });
      });
    }

    const reportBtn = document.getElementById("report-mode-btn");
    if (reportBtn) {
      reportBtn.addEventListener("click", () => {
        reportMode = !reportMode;
        document.body.classList.toggle("report-mode", reportMode);
        showBanner(reportMode ? t("report_tap_map") : t("report_cancelled"), 3500);
      });
    }
    const reportForm = document.getElementById("report-form");
    if (reportForm) {
      reportForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const kind = document.getElementById("report-kind").value;
        const note = document.getElementById("report-note").value.trim();
        const lat = Number(document.getElementById("report-lat").value);
        const lon = Number(document.getElementById("report-lon").value);
        if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
          showBanner(t("report_need_point"), 3500);
          return;
        }
        submitCitizenReport(lon, lat, kind, note).catch(console.error);
      });
    }

    const timeline = document.getElementById("timeline-hours");
    const timelineLabel = document.getElementById("timeline-label");
    const syncTimeline = () => {
      timelineHours = Number(timeline.value) || 48;
      const label = Prefs.get().arabicNumerals
        ? Prefs.toArabicDigits(`${timelineHours}h`)
        : `${timelineHours}h`;
      timelineLabel.textContent = label;
      timeline.setAttribute("aria-valuenow", String(timelineHours));
    };
    syncTimeline();
    timeline.addEventListener("input", syncTimeline);
    timeline.addEventListener("change", () => {
      syncTimeline();
      syncUrlState();
      refreshData().catch(console.error);
    });

    document.querySelectorAll("#layer-toggles input[data-layer]").forEach((input) => {
      input.addEventListener("change", () => {
        MapCtl.setVisibility(input.getAttribute("data-layer"), input.checked);
      });
    });

    window.addEventListener("online", () => {
      updateOfflineState();
      refreshData().catch(console.error);
    });
    window.addEventListener("offline", () => updateOfflineState());
  }

  function registerPWA() {
    if (!("serviceWorker" in navigator)) return;
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      /* ignore offline registration failures */
    });
  }

  async function boot() {
    readUrlState();
    if (!new URLSearchParams(location.search).get("lang")) {
      setLang("ar");
    }
    wireUI();
    warmVoices();
    registerPWA();
    if (window.NoormapIcons && window.NoormapIcons.paintLegend) {
      window.NoormapIcons.paintLegend();
    }
    updateOfflineState();
    showBanner(t("loading"), 2500);

    config = await fetchJSON("/api/config");
    updateCountryLabel();
    MapCtl.init(config.center, config.bbox);

    MapCtl.getMap().on("click", (e) => {
      if (!reportMode) return;
      const { lat, lng } = e.latlng;
      const latEl = document.getElementById("report-lat");
      const lonEl = document.getElementById("report-lon");
      if (latEl) latEl.value = lat.toFixed(5);
      if (lonEl) lonEl.value = lng.toFixed(5);
      const coordLabel = document.getElementById("report-coord-label");
      if (coordLabel) coordLabel.textContent = `${lat.toFixed(4)}, ${lng.toFixed(4)}`;
      ensurePanelOpen();
      const section = document.getElementById("report-section");
      if (section) section.scrollIntoView({ behavior: "smooth", block: "start" });
      showBanner(t("report_point_set"), 2500);
    });

    const boundary = await fetchJSON("/api/boundary");
    MapCtl.setLayer("boundary", Layers.addBoundary(MapCtl.getMap(), boundary));

    await refreshData();
    if (selectedRegionId) {
      MapCtl.highlightRegion(selectedRegionId, getLang());
      updateClearRegionButton();
    }
    requestLocalFocus();
    syncUrlState();

    setInterval(() => {
      refreshData().catch(console.error);
    }, 60 * 1000);

    setInterval(async () => {
      try {
        config = await fetchJSON("/api/config");
        updateRefreshMeta();
        const brief = await fetchJSON(withRegion("/api/brief"));
        updateBrief(brief);
        updateOfflineState();
      } catch (_) {
        updateOfflineState();
      }
    }, 30 * 1000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => boot().catch(console.error));
  } else {
    boot().catch(console.error);
  }
})();
