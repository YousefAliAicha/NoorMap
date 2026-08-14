/* Map controller */
window.NoormapMap = (function () {
  let map;
  let layers = {
    boundary: null,
    regions: null,
    fires: null,
    quakes: null,
    events: null,
    risk: null,
    weather: null,
    reports: null,
  };
  let visibility = {
    boundary: true,
    regions: true,
    fires: true,
    quakes: true,
    events: true,
    risk: false,
    weather: false,
    reports: true,
  };
  let highlightLayer = null;
  let userMarker = null;
  let regionIndex = {};
  let activeRegionId = null;

  function init(center, bbox) {
    map = L.map("map", {
      zoomControl: true,
      attributionControl: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map);

    if (bbox && bbox.length === 4) {
      const bounds = L.latLngBounds(
        [bbox[1], bbox[0]],
        [bbox[3], bbox[2]]
      );
      map.fitBounds(bounds, { padding: [24, 24] });
    } else {
      map.setView([center[1], center[0]], 6);
    }

    return map;
  }

  function clearLayer(key) {
    if (layers[key]) {
      map.removeLayer(layers[key]);
      layers[key] = null;
    }
  }

  function setLayer(key, layer) {
    clearLayer(key);
    layers[key] = layer;
    if (!visibility[key] && layer) {
      map.removeLayer(layer);
    }
  }

  function setVisibility(key, visible) {
    visibility[key] = visible;
    const layer = layers[key];
    if (!layer) return;
    if (visible) {
      if (!map.hasLayer(layer)) layer.addTo(map);
    } else if (map.hasLayer(layer)) {
      map.removeLayer(layer);
    }
  }

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function flyDuration(seconds) {
    return prefersReducedMotion() ? 0 : seconds;
  }

  function focus(lat, lon, zoom) {
    if (!map || lat == null || lon == null) return;
    map.flyTo([lat, lon], zoom || Math.max(map.getZoom(), 9), { duration: flyDuration(0.75) });
  }

  function setRegionIndex(features) {
    regionIndex = {};
    (features || []).forEach((f) => {
      const props = f.properties || {};
      const geom = f.geometry || {};
      let lon = props.center_lon;
      let lat = props.center_lat;
      const coords = geom.coordinates || [];
      if (geom.type === "Point" && coords.length >= 2) {
        lon = coords[0];
        lat = coords[1];
      } else if ((geom.type === "Polygon" || geom.type === "MultiPolygon") && !lon) {
        // Approximate centroid from first ring
        const ring = geom.type === "Polygon" ? coords[0] : (coords[0] && coords[0][0]) || [];
        if (ring.length) {
          let sx = 0;
          let sy = 0;
          ring.forEach((p) => {
            sx += p[0];
            sy += p[1];
          });
          lon = sx / ring.length;
          lat = sy / ring.length;
        }
      }
      if (!props.id || lon == null || lat == null) return;
      regionIndex[props.id] = {
        id: props.id,
        name: props.name,
        name_ar: props.name_ar,
        lon,
        lat,
        radius_km: props.radius_km || 40,
        feature: f,
      };
    });
  }

  function clearHighlight() {
    if (highlightLayer) {
      map.removeLayer(highlightLayer);
      highlightLayer = null;
    }
    window.__noormapActiveRegion = null;
    const regionsLayer = layers.regions;
    if (regionsLayer && regionsLayer._polygonLayer) {
      regionsLayer._polygonLayer.eachLayer((lyr) => {
        regionsLayer._polygonLayer.resetStyle(lyr);
      });
    }
    document.querySelectorAll(".region-label.is-active").forEach((el) => {
      el.classList.remove("is-active");
    });
    activeRegionId = null;
  }

  function highlightRegion(regionId, lang, opts) {
    const region = regionIndex[regionId];
    if (!region || !map) return;
    clearHighlight();
    activeRegionId = regionId;
    window.__noormapActiveRegion = regionId;

    const label = (lang === "ar" || lang === "ar-sy") ? region.name_ar || region.name : region.name;
    const openPopup = !opts || opts.openPopup !== false;

    if (region.feature && region.feature.geometry && region.feature.geometry.type !== "Point") {
      highlightLayer = L.geoJSON(region.feature, {
        style: {
          color: "#e2c57a",
          weight: 2.5,
          fillColor: "#c4a35a",
          fillOpacity: 0.22,
        },
      }).addTo(map);
      if (openPopup) {
        highlightLayer.bindPopup(`<div class="popup-title">${label}</div>`).openPopup();
      }
      if (!opts || opts.fly !== false) {
        try {
          map.flyToBounds(highlightLayer.getBounds(), {
            padding: [28, 28],
            duration: flyDuration(0.75),
            maxZoom: 10,
          });
        } catch (_) {
          map.flyTo([region.lat, region.lon], 9, { duration: flyDuration(0.75) });
        }
      }
    } else {
      const meters = (region.radius_km || 40) * 1000;
      highlightLayer = L.circle([region.lat, region.lon], {
        radius: meters,
        color: "#c4a35a",
        weight: 2,
        fillColor: "#c4a35a",
        fillOpacity: 0.18,
      }).addTo(map);
      if (openPopup) {
        highlightLayer.bindPopup(`<div class="popup-title">${label}</div>`).openPopup();
      }
      if (!opts || opts.fly !== false) {
        const zoom = region.radius_km > 70 ? 8 : region.radius_km > 40 ? 9 : 10;
        map.flyTo([region.lat, region.lon], zoom, { duration: flyDuration(0.75) });
      }
    }

    setTimeout(() => {
      document.querySelectorAll(`.region-label[data-region-id="${regionId}"]`).forEach((el) => {
        el.classList.add("is-active");
      });
    }, 50);
  }

  function showUserLocation(lat, lon, accuracy) {
    if (!map) return;
    if (userMarker) map.removeLayer(userMarker);
    const icon = L.divIcon({
      className: "",
      html: '<div class="user-location-dot"></div>',
      iconSize: [14, 14],
      iconAnchor: [7, 7],
    });
    userMarker = L.marker([lat, lon], { icon, zIndexOffset: 1000 }).addTo(map);
    const acc = accuracy ? `±${Math.round(accuracy)}m` : "";
    const loc =
      window.NoormapI18n && window.NoormapI18n.t
        ? window.NoormapI18n.t("your_location")
        : document.documentElement.lang === "ar"
          ? "موقعك"
          : "Your location";
    userMarker.bindPopup(
      `<div class="popup-title">${loc}</div>
       <div class="popup-meta">${acc}</div>`
    );
  }

  function pointInBBox(lon, lat, bbox) {
    if (!bbox || bbox.length !== 4) return false;
    return lon >= bbox[0] && lon <= bbox[2] && lat >= bbox[1] && lat <= bbox[3];
  }

  function getMap() {
    return map;
  }

  function getActiveRegionId() {
    return activeRegionId;
  }

  return {
    init,
    setLayer,
    clearLayer,
    setVisibility,
    focus,
    getMap,
    setRegionIndex,
    highlightRegion,
    clearHighlight,
    showUserLocation,
    pointInBBox,
    getActiveRegionId,
  };
})();
