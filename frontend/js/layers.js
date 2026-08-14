/* Leaflet layer helpers */
window.NoormapLayers = (function () {
  const Icons = window.NoormapIcons;

  function arabic(lang) {
    return window.NoormapI18n && window.NoormapI18n.isArabic
      ? window.NoormapI18n.isArabic(lang)
      : lang === "ar" || lang === "ar-sy";
  }

  function t(key) {
    return window.NoormapI18n ? window.NoormapI18n.t(key) : key;
  }

  function severityRadius(severity, base) {
    const map = { info: 1, watch: 1.2, warning: 1.45, critical: 1.75 };
    return base * (map[severity] || 1);
  }

  function popupHtml(props, lang, formatters) {
    const title = arabic(lang) ? props.title_ar || props.title : props.title;
    const when = props.occurred_at
      ? new Date(props.occurred_at).toLocaleString(arabic(lang) ? "ar" : "en")
      : "";
    const extra = props.props || {};
    const bits = [];
    const fmt = formatters || {};
    if (extra.magnitude != null) bits.push(`M${extra.magnitude}`);
    if (extra.frp != null) bits.push(`FRP ${extra.frp}`);
    if (extra.temperature_c != null) {
      bits.push(fmt.formatTemp ? fmt.formatTemp(extra.temperature_c) : `${extra.temperature_c}°C`);
    }
    if (extra.precip_mm != null) bits.push(`${extra.precip_mm} mm`);
    if (extra.score != null) bits.push(`score ${extra.score}`);
    return `<div class="popup-title">${title || props.hazard_type}</div>
      <div class="popup-meta">${props.source || ""}${when ? " · " + when : ""}</div>
      ${bits.length ? `<div class="popup-meta">${bits.join(" · ")}</div>` : ""}`;
  }

  function addClusteredHazards(map, geojson, kind, lang, formatters) {
    const group = L.layerGroup().addTo(map);
    const features = (geojson && geojson.features) || [];

    function paint() {
      group.clearLayers();
      const zoom = map.getZoom();
      const clusterZoom = kind === "fire" ? 9 : 8;

      if (zoom >= clusterZoom || features.length < 12) {
        features.forEach((feature) => {
          const coords = (feature.geometry && feature.geometry.coordinates) || [];
          if (coords.length < 2) return;
          const props = feature.properties || {};
          const sev = props.severity || "info";
          const iconKind = Icons.kindForHazard(kind === "event" ? props.hazard_type || kind : kind, props);
          const size = severityRadius(sev, kind === "quake" ? 28 : kind === "fire" ? 22 : 26);
          const marker = L.marker([coords[1], coords[0]], {
            icon: Icons.leafletIcon(iconKind, size),
            keyboard: true,
          });
          marker.bindPopup(popupHtml(props, lang, formatters));
          marker.addTo(group);
        });
        return;
      }

      const cell = zoom >= 7 ? 0.35 : zoom >= 5 ? 0.7 : 1.1;
      const buckets = new Map();
      features.forEach((f) => {
        const coords = (f.geometry && f.geometry.coordinates) || [];
        if (coords.length < 2) return;
        const key = `${Math.round(coords[0] / cell)}_${Math.round(coords[1] / cell)}`;
        if (!buckets.has(key)) buckets.set(key, []);
        buckets.get(key).push(f);
      });

      buckets.forEach((list) => {
        let sx = 0;
        let sy = 0;
        list.forEach((f) => {
          const c = f.geometry.coordinates;
          sx += c[0];
          sy += c[1];
        });
        const lon = sx / list.length;
        const lat = sy / list.length;
        const n = list.length;
        if (n === 1) {
          const props = list[0].properties || {};
          const iconKind = Icons.kindForHazard(kind === "event" ? props.hazard_type || kind : kind, props);
          const marker = L.marker([lat, lon], {
            icon: Icons.leafletIcon(iconKind, 24),
          }).bindPopup(popupHtml(props, lang, formatters));
          marker.addTo(group);
          return;
        }
        const size = Math.min(46, 26 + Math.sqrt(n) * 4);
        const icon = L.divIcon({
          className: "sym-icon",
          html: `<div class="sym-cluster sym-${kind}" style="--sym-size:${size}px"><span>${n}</span></div>`,
          iconSize: [size, size],
          iconAnchor: [size / 2, size / 2],
        });
        L.marker([lat, lon], { icon })
          .bindPopup(
            `<div class="popup-title">${n} ${kind}</div>
             <div class="popup-meta">${t("zoom_details")}</div>`
          )
          .addTo(group);
      });
    }

    paint();
    map.on("zoomend", paint);
    group._noormapRebuild = paint;
    group.on("remove", () => map.off("zoomend", paint));
    return group;
  }

  function addHazardLayer(map, geojson, kind, lang, formatters) {
    if (kind === "fire" || kind === "quake" || kind === "event") {
      return addClusteredHazards(map, geojson, kind, lang, formatters);
    }
    return L.geoJSON(geojson, {
      pointToLayer(feature, latlng) {
        const props = feature.properties || {};
        const sev = props.severity || "info";
        const iconKind = Icons.kindForHazard(kind, props);
        return L.marker(latlng, { icon: Icons.leafletIcon(iconKind, severityRadius(sev, 24)) });
      },
      onEachFeature(feature, layer) {
        layer.bindPopup(popupHtml(feature.properties || {}, lang, formatters));
      },
    }).addTo(map);
  }

  function thinRiskFeatures(geojson) {
    const rank = { info: 0, watch: 1, warning: 2, critical: 3 };
    const features = (geojson && geojson.features) || [];
    const best = new Map();
    features.forEach((f) => {
      const props = f.properties || {};
      const sev = props.severity || "info";
      if ((rank[sev] || 0) < 2) return;
      const coords = (f.geometry && f.geometry.coordinates) || [];
      if (coords.length < 2) return;
      const key = `${Math.round(coords[0] / 0.75)}_${Math.round(coords[1] / 0.75)}_${props.hazard_type}`;
      const prev = best.get(key);
      if (!prev || (rank[sev] || 0) > (rank[(prev.properties || {}).severity] || 0)) {
        best.set(key, f);
      }
    });
    return { type: "FeatureCollection", features: Array.from(best.values()) };
  }

  function addRiskLayer(map, geojson, lang, formatters) {
    const thinned = thinRiskFeatures(geojson);
    return L.geoJSON(thinned, {
      pointToLayer(feature, latlng) {
        const props = feature.properties || {};
        const type = props.hazard_type || "fire_risk";
        const sev = props.severity || "info";
        const iconKind = Icons.kindForHazard(type, props);
        return L.marker(latlng, { icon: Icons.leafletIcon(iconKind, severityRadius(sev, 26)) });
      },
      onEachFeature(feature, layer) {
        layer.bindPopup(popupHtml(feature.properties || {}, lang, formatters));
      },
    }).addTo(map);
  }

  function addWeatherLayer(map, weather, formatters) {
    const group = L.layerGroup().addTo(map);
    const fmt = formatters || {};
    (weather.cells || []).forEach((cell) => {
      const cur = cell.current || {};
      const temp = cur.temperature_c;
      if (temp == null) return;
      const kind = Icons.weatherKind(cur.weather_code, cur.precipitation_mm, temp);
      const marker = L.marker([cell.lat, cell.lon], {
        icon: Icons.leafletIcon(kind, 26),
        keyboard: true,
      });
      const tempLabel = fmt.formatTemp ? fmt.formatTemp(temp) : `${temp}°C`;
      const windLabel = fmt.formatWind ? fmt.formatWind(cur.wind_kmh) : `${cur.wind_kmh ?? "—"} km/h`;
      const humLabel = fmt.formatHumidity ? fmt.formatHumidity(cur.humidity) : `${cur.humidity ?? "—"}%`;
      marker.bindPopup(
        `<div class="popup-title">${tempLabel}</div>
         <div class="popup-meta">RH ${humLabel} · Wind ${windLabel}</div>`
      );
      marker.addTo(group);
    });
    return group;
  }

  function addReportsLayer(map, reports, lang) {
    const group = L.layerGroup().addTo(map);
    (reports || []).forEach((r) => {
      if (r.lat == null || r.lon == null) return;
      const kind = r.kind === "smoke" || r.kind === "fire" ? "smoke" : "report";
      const marker = L.marker([r.lat, r.lon], { icon: Icons.leafletIcon(kind, 24) });
      const title = t("citizen_report");
      marker.bindPopup(
        `<div class="popup-title">${title}: ${r.kind || ""}</div>
         <div class="popup-meta">${r.note || ""}</div>
         <div class="popup-meta">${r.status || "pending"}</div>`
      );
      marker.addTo(group);
    });
    return group;
  }

  function addBoundary(map, boundary) {
    return L.geoJSON(boundary, {
      style: {
        color: "#c4a35a",
        weight: 2,
        fillColor: "#c4a35a",
        fillOpacity: 0.05,
      },
    }).addTo(map);
  }

  function addRegionsLayer(map, regions, lang, onSelect) {
    const group = L.layerGroup().addTo(map);
    const feats = regions.features || [];
    const hasPolygons = feats.some(
      (f) => f.geometry && (f.geometry.type === "Polygon" || f.geometry.type === "MultiPolygon")
    );

    if (hasPolygons) {
      const layer = L.geoJSON(regions, {
        style: () => ({
          color: "#c4a35a",
          weight: 1.25,
          fillColor: "#c4a35a",
          fillOpacity: 0.06,
        }),
        onEachFeature(feature, lyr) {
          const props = feature.properties || {};
          const name = arabic(lang) ? props.name_ar || props.name : props.name;
          lyr.bindTooltip(name || "", {
            sticky: true,
            direction: "center",
            className: "region-tooltip",
          });
          const select = (e) => {
            if (e && e.originalEvent) L.DomEvent.stopPropagation(e);
            if (onSelect) onSelect(props.id, props);
          };
          lyr.on("click", select);
          lyr.on("mouseover", () => {
            lyr.setStyle({ fillOpacity: 0.16, weight: 2 });
          });
          lyr.on("mouseout", () => {
            if (lyr.feature && (lyr.feature.properties || {}).id === (window.__noormapActiveRegion || null)) {
              lyr.setStyle({ fillOpacity: 0.22, weight: 2.5, color: "#e2c57a" });
            } else {
              lyr.setStyle({ fillOpacity: 0.06, weight: 1.25, color: "#c4a35a" });
            }
          });
          lyr.on("add", () => {
            const el = lyr.getElement && lyr.getElement();
            if (!el) return;
            el.setAttribute("tabindex", "0");
            el.setAttribute("role", "button");
            el.setAttribute("aria-label", name || props.id || "region");
            el.addEventListener("keydown", (ev) => {
              if (ev.key === "Enter" || ev.key === " ") {
                ev.preventDefault();
                select();
              }
            });
          });
        },
      });
      layer.addTo(group);
      group._polygonLayer = layer;
      return group;
    }

    feats.forEach((f) => {
      const props = f.properties || {};
      const coords = (f.geometry && f.geometry.coordinates) || [];
      if (coords.length < 2) return;
      const name = arabic(lang) ? props.name_ar || props.name : props.name;
      const icon = L.divIcon({
        className: `region-label`,
        html: `<span role="button" tabindex="0">${name || ""}</span>`,
        iconSize: [130, 28],
        iconAnchor: [65, 14],
      });
      const marker = L.marker([coords[1], coords[0]], {
        icon,
        interactive: true,
        keyboard: true,
        zIndexOffset: 500,
      });
      marker.on("add", () => {
        const el = marker.getElement();
        if (el) el.setAttribute("data-region-id", props.id || "");
      });
      marker.on("click", (e) => {
        L.DomEvent.stopPropagation(e);
        if (onSelect) onSelect(props.id, props);
      });
      marker.addTo(group);
    });
    return group;
  }

  return {
    addHazardLayer,
    addRiskLayer,
    addWeatherLayer,
    addReportsLayer,
    addBoundary,
    addRegionsLayer,
  };
})();
