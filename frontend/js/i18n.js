/* Bilingual + dialect strings for Noormap UI
 * Locales: ar (فصحى / MSA), ar-sy (شامي), en
 */
window.NoormapI18n = (function () {
  const strings = {
    ar: {
      alerts: "التنبيهات",
      weather: "الطقس",
      layers: "الطبقات",
      brief: "الملخص",
      sources: "تحديث المصادر",
      legend: "معنى الرموز",
      legend_note: "كل رمز = نوع",
      temp: "الحرارة",
      wind: "الرياح",
      humidity: "الرطوبة",
      layer_fires: "حريق",
      layer_quakes: "زلزال",
      layer_events: "أحداث",
      layer_risk: "المخاطر",
      layer_weather: "الطقس",
      layer_boundary: "الحدود",
      layer_regions: "المحافظات",
      attribution: "المصادر: NASA · USGS · EMSC · Open-Meteo/CAMS · OpenStreetMap",
      no_alerts: "لا توجد تنبيهات الآن.",
      loading: "جاري التحديث…",
      firms_missing: "طبقة الحرائق تحتاج مفتاح FIRMS.",
      refreshed: "آخر تحديث",
      located_local: "تم تحديد موقعك",
      located_outside: "موقعك خارج المنطقة — نعرض الخريطة كاملة",
      locate_denied: "تعذّر الوصول إلى الموقع",
      type_fire: "حريق",
      type_quake: "زلزال",
      type_event: "حدث",
      type_heat: "حرارة",
      type_flood: "فيضان",
      type_wind: "رياح",
      type_fire_risk: "خطر حريق",
      type_air: "هواء",
      type_dust: "غبار",
      clear_region: "عرض البلد كاملاً",
      timeline: "المدى الزمني",
      src_air_quality: "الهواء",
      severity_critical: "حرج",
      severity_warning: "تحذير",
      severity_watch: "مراقبة",
      severity_info: "معلومة",
      status_ok: "لا خطر",
      more_tools: "المزيد",
      empty_fires: "لا حرائق حالياً",
      empty_quakes: "لا زلازل مسجّلة في الأيام السبعة الماضية",
      empty_events: "لا أحداث مفتوحة",
      tip: "إرشاد",
      border: "قرب الحدود",
      src_weather: "الطقس",
      src_fires: "الحرائق",
      src_earthquakes: "الزلازل",
      src_events: "الأحداث",
      src_risk: "المخاطر",
      waiting: "بانتظار أول تحديث",
      skip_map: "تخطي إلى الخريطة",
      share: "مشاركة الرابط",
      share_ok: "تم نسخ الرابط",
      share_fail: "تعذّر نسخ الرابط",
      print_brief: "طباعة الملخص",
      history: "سجل 7 أيام",
      history_empty: "لا سجل تنبيهات خلال الأيام السبعة الماضية.",
      history_seen: "ظهر",
      offline_stale: "عرض بيانات محفوظة (بدون اتصال أو تأخير شبكة)",
      offline_down: "أنت غير متصل — يتم عرض آخر بيانات محفوظة إن وُجدت",
      honesty_title: "حدود البيانات",
      honesty_summary: "ماذا نستطيع / لا نستطيع الادعاء",
      honesty_1: "نعرض رصد حرائق وأحداث وزلازل من مصادر مفتوحة، مع توقعات طقس ومؤشرات مخاطر تقريبية.",
      honesty_2: "لا نتنبأ بالزلازل علمياً — أي إشارة زلزال هي رصد بعد الحدوث أو قرب الحدود.",
      honesty_3: "طبقة «المخاطر» إرشادية وليست إنذاراً رسمياً من جهة حكومية.",
      honesty_4: "التأخير أو الفجوات في الأقمار/المصادر ممكنة؛ راجع دائماً القنوات الرسمية للطوارئ.",
      prefs: "الإعدادات",
      temp_unit: "وحدة الحرارة",
      arabic_numerals: "أرقام عربية (٠١٢)",
      alert_sound: "صوت للتنبيه الحرج",
      layer_reports: "بلاغات",
      source_health: "صحة المصادر",
      type_rain: "مطر",
      type_sun: "شمس",
      type_cloud: "غيم",
      report_title: "بلاغ مواطن",
      report_help: "اضغط «تحديد على الخريطة» ثم انقر مكان الدخان/الحدث.",
      report_pick: "تحديد على الخريطة",
      report_kind: "النوع",
      report_smoke: "دخان / حريق",
      report_flood: "فيضان",
      report_other: "أخرى",
      report_note: "ملاحظة",
      report_submit: "إرسال البلاغ",
      report_tap_map: "انقر على الخريطة لتحديد موقع البلاغ",
      report_cancelled: "تم إلغاء وضع البلاغ",
      report_point_set: "تم تحديد الموقع — أكمل البلاغ من اللوحة",
      report_need_point: "حدد نقطة على الخريطة أولاً",
      report_saved: "تم حفظ البلاغ محلياً",
      danger_q: "هل يوجد خطر الآن؟",
      danger_green: "أخضر — الوضع آمن",
      danger_yellow: "أصفر — راقب الوضع",
      danger_red: "أحمر — خطر",
      dock_alerts: "تنبيهات",
      dock_speak: "اقرأ",
      dock_report: "بلّغ",
      speak_unavailable: "القراءة الصوتية غير متاحة على هذا الجهاز",
      speak_no_ar_voice: "لا يوجد صوت عربي مثبت — ثبّت حزمة لغة عربية من إعدادات النظام",
      tips_title: "كيف يبدو؟",
      tips_help: "رسوم توضيحية بسيطة — ليست بديلاً عن الجهات الرسمية.",
      tip_smoke_cap: "دخان متصاعد = ابتعد وأبلِغ",
      tip_flood_cap: "ماء على الطريق = لا تعبر",
      just_now: "الآن",
      ago_m: "قبل {n} د",
      ago_h: "قبل {n} س",
      ago_d: "قبل {n} ي",
      zoom_details: "قرّب الخريطة للتفاصيل",
      your_location: "موقعك",
      citizen_report: "بلاغ مواطن",
      lang_next: "شامي",
      lang_mode: "الفصحى",
    },
    "ar-sy": {
      legend: "شو تعني الرموز؟",
      no_alerts: "ما في تنبيهات هلق.",
      loading: "عم نحدّث…",
      located_local: "لقينا موقعك",
      located_outside: "موقعك برا المنطقة — عم نعرض الخريطة كاملة",
      locate_denied: "ما قدرنا نوصل للموقع",
      type_heat: "حر",
      clear_region: "رجّع البلد كامل",
      timeline: "كم ساعة لورا؟",
      empty_fires: "ما في حرائق هلق",
      empty_quakes: "ما في زلازل بهالأيام",
      empty_events: "ما في أحداث مفتوحة",
      danger_q: "هل في خطر هلق؟",
      danger_green: "أخضر — وضع تمام",
      danger_yellow: "أصفر — خلّيك منتبه",
      danger_red: "أحمر — في خطر",
      speak_unavailable: "القراءة الصوتية مش متاحة بهالجهاز",
      tips_title: "شو تشوف؟",
      tips_help: "صور توضيحية بسيطة — مش بديل عن الجهات الرسمية.",
      tip_smoke_cap: "دخان يطلع = ابتعد وبلّغ",
      tip_flood_cap: "ميّ على الطريق = لا تعبر",
      just_now: "هلق",
      zoom_details: "قرّب للخريطة للتفاصيل",
      lang_next: "EN",
      lang_mode: "شامي",
    },
    en: {
      alerts: "Alerts",
      weather: "Weather",
      layers: "Layers",
      brief: "Daily brief",
      sources: "Source updates",
      legend: "Map symbols",
      legend_note: "Each symbol = event type",
      temp: "Temp",
      wind: "Wind",
      humidity: "Humidity",
      layer_fires: "Fire",
      layer_quakes: "Quake",
      layer_events: "Events",
      layer_risk: "Risk",
      layer_weather: "Weather",
      layer_boundary: "Boundary",
      layer_regions: "Regions",
      attribution: "Sources: NASA · USGS · EMSC · Open-Meteo/CAMS · OpenStreetMap",
      no_alerts: "No active alerts in the monitored region right now.",
      loading: "Refreshing data…",
      firms_missing: "Fire layer needs a free FIRMS MAP_KEY in settings.",
      refreshed: "Last refresh",
      located_local: "Location found — focused on your area",
      located_outside: "You are outside the monitored area — showing national map",
      locate_denied: "Location unavailable — showing national map",
      type_fire: "Fire",
      type_quake: "Quake",
      type_event: "Event",
      type_heat: "Heat",
      type_flood: "Flood",
      type_wind: "Wind",
      type_fire_risk: "Fire risk",
      type_air: "Air",
      type_dust: "Dust",
      clear_region: "Show full country",
      timeline: "Time range",
      src_air_quality: "Air quality",
      severity_critical: "Critical",
      severity_warning: "Warning",
      severity_watch: "Watch",
      severity_info: "Info",
      status_ok: "All clear",
      more_tools: "More tools",
      empty_fires: "No fire detections right now",
      empty_quakes: "No quakes recorded in the last 7 days",
      empty_events: "No open EONET events in the region",
      tip: "Guidance",
      border: "Near border",
      src_weather: "Weather",
      src_fires: "Fires",
      src_earthquakes: "Earthquakes",
      src_events: "Events",
      src_risk: "Risk",
      waiting: "Waiting for first update",
      skip_map: "Skip to map",
      share: "Share link",
      share_ok: "Link copied",
      share_fail: "Could not copy link",
      print_brief: "Print brief",
      history: "7-day history",
      history_empty: "No alert history in the last 7 days.",
      history_seen: "Seen",
      offline_stale: "Showing saved data (offline or slow network)",
      offline_down: "You are offline — showing last saved data when available",
      honesty_title: "Data limits",
      honesty_summary: "What we can and cannot claim",
      honesty_1: "We show open-source fire, event, and quake detections plus weather forecasts and heuristic risk cues.",
      honesty_2: "We do not scientifically predict earthquakes — quake items are detections after the fact (or near the border).",
      honesty_3: "The Risk layer is guidance only, not an official government warning.",
      honesty_4: "Satellite/source gaps and delays are possible; always follow official emergency channels.",
      prefs: "Settings",
      temp_unit: "Temperature unit",
      arabic_numerals: "Arabic-Indic digits (٠١٢)",
      alert_sound: "Sound for critical alerts",
      layer_reports: "Reports",
      source_health: "Source health",
      type_rain: "Rain",
      type_sun: "Sunny",
      type_cloud: "Cloudy",
      report_title: "Citizen report",
      report_help: "Tap “Pick on map”, then click the smoke/event location.",
      report_pick: "Pick on map",
      report_kind: "Type",
      report_smoke: "Smoke / fire",
      report_flood: "Flood",
      report_other: "Other",
      report_note: "Note",
      report_submit: "Submit report",
      report_tap_map: "Tap the map to place your report",
      report_cancelled: "Report mode cancelled",
      report_point_set: "Point set — finish the report in the panel",
      report_need_point: "Pick a map point first",
      report_saved: "Report saved locally",
      danger_q: "Danger now?",
      danger_green: "Green — all clear",
      danger_yellow: "Yellow — stay alert",
      danger_red: "Red — danger",
      dock_alerts: "Alerts",
      dock_speak: "Listen",
      dock_report: "Report",
      speak_unavailable: "Voice readout is not available on this device",
      speak_no_ar_voice: "No Arabic voice installed — add an Arabic language pack in system settings",
      tips_title: "What does it look like?",
      tips_help: "Simple illustrations — not a substitute for official channels.",
      tip_smoke_cap: "Rising smoke = stay back and report",
      tip_flood_cap: "Water on the road = do not cross",
      just_now: "just now",
      ago_m: "{n}m ago",
      ago_h: "{n}h ago",
      ago_d: "{n}d ago",
      zoom_details: "Zoom in for details",
      your_location: "Your location",
      citizen_report: "Citizen report",
      lang_next: "فصحى",
      lang_mode: "EN",
    },
  };

  const ORDER = ["ar", "ar-sy", "en"];
  let lang = "ar";

  function normalize(next) {
    if (next === "en") return "en";
    if (next === "ar-sy" || next === "sy" || next === "dialect") return "ar-sy";
    return "ar";
  }

  function isArabic(code) {
    const l = code == null ? lang : normalize(code);
    return l === "ar" || l === "ar-sy";
  }

  function isDialect(code) {
    return normalize(code == null ? lang : code) === "ar-sy";
  }

  function t(key) {
    const pack = strings[lang] || {};
    if (pack[key] != null) return pack[key];
    if (lang === "ar-sy" && strings.ar[key] != null) return strings.ar[key];
    return strings.en[key] || key;
  }

  function pickText(ar, arSy, en) {
    if (lang === "en") return en != null ? en : ar != null ? ar : "";
    if (lang === "ar-sy") return arSy != null ? arSy : ar != null ? ar : en != null ? en : "";
    return ar != null ? ar : en != null ? en : "";
  }

  function cycleLang() {
    const i = ORDER.indexOf(lang);
    return ORDER[(i + 1) % ORDER.length];
  }

  function updateToggle() {
    const toggle = document.getElementById("lang-toggle");
    if (!toggle) return;
    toggle.textContent = t("lang_next");
    toggle.setAttribute("aria-label", `${t("lang_mode")} → ${t("lang_next")}`);
    toggle.title = `${t("lang_mode")} → ${t("lang_next")}`;
  }

  function setLang(next) {
    lang = normalize(next);
    document.documentElement.lang = isArabic() ? "ar" : "en";
    document.documentElement.dataset.locale = lang;
    document.documentElement.dir = isArabic() ? "rtl" : "ltr";
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      el.textContent = t(key);
    });
    document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      const key = el.getAttribute("data-i18n-aria");
      el.setAttribute("aria-label", t(key));
    });
    document.querySelectorAll("[data-i18n-option]").forEach((el) => {
      const key = el.getAttribute("data-i18n-option");
      el.textContent = t(key);
    });
    if (window.NoormapIcons && window.NoormapIcons.paintLegend) {
      window.NoormapIcons.paintLegend();
    }
    updateToggle();
    return lang;
  }

  function getLang() {
    return lang;
  }

  return {
    t,
    setLang,
    getLang,
    isArabic,
    isDialect,
    pickText,
    cycleLang,
    strings,
  };
})();
