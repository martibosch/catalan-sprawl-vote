// Interactive Vega-Lite charts and minimal MapLibre 6-cluster map (Catalan UI).
// Generated assets live in the directory named by `data-viz-dir`.
const vizDir = document.currentScript.dataset.vizDir;

const fmt = (value, digits = 1) =>
  value === null || value === undefined || Number.isNaN(Number(value))
    ? "–"
    : Number(value).toFixed(digits).replace(".", ",");
const signed = (value, digits = 1) => {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "–";
  }
  const n = Number(value);
  return (n >= 0 ? "+" : "−") + fmt(Math.abs(n), digits);
};
const fmtInt = (value) =>
  value === null || value === undefined
    ? "–"
    : Number(value).toLocaleString("ca-ES");

// Vega-Lite charts (with Catalan number formatting locale)
const caLocale = {
  decimal: ",",
  thousands: ".",
  grouping: [3],
  currency: ["", " €"],
};
document.querySelectorAll("[data-chart]").forEach((element) => {
  vegaEmbed(element, `${vizDir}charts/${element.dataset.chart}.vl.json`, {
    renderer: "svg",
    formatLocale: caLocale,
    actions: { export: true, source: false, compiled: false, editor: false },
    i18n: {
      SVG_ACTION: "Desa com a SVG",
      PNG_ACTION: "Desa com a PNG",
    },
  }).catch((error) => {
    element.textContent = `No s'ha pogut carregar el gràfic: ${error}`;
  });
});

// Minimal MapLibre 6-cluster GeoJSON map (no PMTiles / no HTTP Range requests)
const mapEl = document.getElementById("map");
if (mapEl) {
  fetch(`${vizDir}map.json`)
    .then((response) => response.json())
    .then((config) => {
      const dataUrl = new URL(vizDir + config.data, location.href).href;
      const morphClusters = Object.fromEntries(
        config.morph_clusters.map((c) => [c.id, c]),
      );
      const [year0, year1] = config.years;
      const legend = document.getElementById("map-legend");
      const caption = document.getElementById("map-caption");

      if (legend) {
        legend.innerHTML =
          `<span class="legend-title">Sis tipus de barri (clústers de morfologia urbana)</span>` +
          config.morph_clusters
            .map((c) => `<span><i style="background:${c.color}"></i>${c.label}</span>`)
            .join("");
      }
      if (caption) {
        caption.innerHTML =
          `Unitats estables (${config.window_label}, mínim 200 electors), retallades a ` +
          `les zones edificades. Passa el cursor o toca qualsevol zona per veure'n ` +
          `els resultats. ${config.attribution}.`;
      }

      const map = new maplibregl.Map({
        container: "map",
        bounds: config.bounds,
        fitBoundsOptions: { padding: 14 },
        minZoom: 5,
        maxZoom: 15,
        cooperativeGestures: true,
        locale: {
          "CooperativeGesturesHandler.WindowsHelpText":
            "Prem Ctrl + roda per fer zoom al mapa",
          "CooperativeGesturesHandler.MacHelpText":
            "Prem ⌘ + roda per fer zoom al mapa",
          "CooperativeGesturesHandler.MobileHelpText":
            "Fes servir dos dits per moure el mapa",
        },
        attributionControl: { compact: true },
        style: {
          version: 8,
          sources: {
            basemap: {
              type: "raster",
              tiles: [config.basemap.tiles],
              tileSize: 256,
              attribution: config.basemap.attribution,
            },
            units: {
              type: "geojson",
              data: dataUrl,
              attribution: config.attribution,
            },
          },
          layers: [
            { id: "basemap", type: "raster", source: "basemap" },
            {
              id: "units-fill",
              type: "fill",
              source: "units",
              paint: {
                "fill-color": [
                  "match",
                  ["get", "morph_cluster"],
                  ...config.morph_clusters.flatMap((c) => [c.id, c.color]),
                  "#cccccc",
                ],
                "fill-opacity": [
                  "match",
                  ["get", "morph_cluster"],
                  "compact_60_70",
                  0.74,
                  0.88,
                ],
              },
            },
            {
              id: "units-line",
              type: "line",
              source: "units",
              paint: {
                "line-color": "#ffffff",
                "line-opacity": [
                  "interpolate",
                  ["linear"],
                  ["zoom"],
                  9,
                  0,
                  10.5,
                  0.5,
                  13,
                  0.8,
                ],
                "line-width": [
                  "interpolate",
                  ["linear"],
                  ["zoom"],
                  9.5,
                  0.3,
                  13,
                  1.1,
                ],
              },
            },
            {
              id: "units-hover",
              type: "line",
              source: "units",
              filter: ["==", ["get", "unit_id"], -1],
              paint: { "line-color": "#191919", "line-width": 2.0 },
            },
          ],
        },
      });
      map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
      map.on("load", () => {
        map
          .getContainer()
          .querySelector(".maplibregl-ctrl-attrib")
          ?.classList.remove("maplibregl-compact-show");
      });

      const popup = new maplibregl.Popup({
        closeButton: false,
        closeOnClick: false,
        maxWidth: "290px",
      });

      function showUnit(event) {
        const p = event.features[0].properties;
        map.setFilter("units-hover", ["==", ["get", "unit_id"], p.unit_id]);
        const mc = morphClusters[p.morph_cluster] || {
          short_label: p.morph_cluster,
          color: "#666666",
        };
        const dr = p.spanish_right_r1 - p.spanish_right_r0;
        const meta = [`${fmtInt(p.electors_t1)} electors`];
        if (p.owner_share !== undefined && p.owner_share !== null) {
          meta.push(`${fmt(p.owner_share, 0)}% propietat`);
        }

        popup
          .setLngLat(event.lngLat)
          .setHTML(
            `<div class="popup-head">` +
              `<strong>${p.mun_name}</strong>` +
              `<span class="popup-badge" style="background:${mc.color}">${mc.short_label}</span>` +
              `</div>` +
              `<div class="popup-meta">${meta.join(" · ")}</div>` +
              `<div class="popup-hero">` +
              `Dreta espanyola (${year0} → ${year1}): <strong>${signed(dr)} punts</strong>` +
              `<span class="popup-sub">${year1}: ${fmt(p.spanish_right_v1)}% vot vàlid · PP ${fmt(p.pp_v1)}% · Vox ${fmt(p.vox_v1)}%</span>` +
              `</div>`,
          )
          .addTo(map);
      }

      map.on("mousemove", "units-fill", (e) => {
        map.getCanvas().style.cursor = "pointer";
        showUnit(e);
      });
      map.on("click", "units-fill", showUnit);
      map.on("mouseleave", "units-fill", () => {
        map.getCanvas().style.cursor = "";
        map.setFilter("units-hover", ["==", ["get", "unit_id"], -1]);
        popup.remove();
      });
    });
}
