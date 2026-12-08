/* Mississippi Delta Telehealth Planner */

const IV_COLORS = {
  mobile_clinic_van: "#d97706",
  wireline_broadband_subsidy: "#2563eb",
  telehealth_kiosk: "#0d9488",
  cellular_tablet_kit: "#7c3aed",
  unfunded: "#cbd5e1",
};

const state = {
  tracts: [],
  facilities: [],
  closures: [],
  plan: null,
  memoMarkdown: "",
  selectedGeoid: null,
  sessionId: null,
  map: null,
  geoLayer: null,
  closureLayer: null,
  ringLayer: null,
  facilityLayer: null,
};

function fmtUSD(n) {
  return "$" + Number(n || 0).toLocaleString("en-US");
}

function renderMarkdown(md) {
  if (window.marked && typeof window.marked.parse === "function") {
    return window.marked.parse(md || "");
  }
  return `<pre style="white-space:pre-wrap">${(md || "").replace(/</g, "&lt;")}</pre>`;
}

async function init() {
  setupTabs();
  setupControls();
  setupChat();
  initMap();

  try {
    const res = await fetch("/api/bootstrap");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    state.tracts = data.tracts || [];
    state.facilities = data.facilities || [];
    state.closures = data.closures || [];
    state.plan = data.plan;
    state.memoMarkdown = data.memo_markdown || "";

    renderAll();
    if (state.plan.allocations && state.plan.allocations.length > 0) {
      selectTract(state.plan.allocations[0].census_tract_geoid, false);
    }
  } catch (err) {
    console.error("Bootstrap error:", err);
    document.getElementById("live-status-pill").textContent = "⚠ Connecting...";
  }
}

function setupTabs() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-pane").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const pane = document.getElementById(btn.dataset.tab);
      if (pane) pane.classList.add("active");
      if (btn.dataset.tab === "tab-map" && state.map) {
        setTimeout(() => state.map.invalidateSize(), 60);
      }
    });
  });
}

function initMap() {
  if (!window.L) return;
  state.map = L.map("delta-map", { preferCanvas: true }).setView([33.58, -90.62], 8);
  L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    {
      attribution: "Tiles &copy; Esri &middot; US Census",
      maxZoom: 16,
    }
  ).addTo(state.map);
  L.tileLayer(
    "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
    {
      maxZoom: 16,
      pane: "overlayPane",
    }
  ).addTo(state.map);

  state.ringLayer = L.layerGroup().addTo(state.map);
  state.geoLayer = L.layerGroup().addTo(state.map);
  state.facilityLayer = L.layerGroup().addTo(state.map);
  state.closureLayer = L.layerGroup().addTo(state.map);

  document.getElementById("toggle-25km-rings").addEventListener("change", () => {
    renderMapLayers();
  });
}

function renderAll() {
  renderKPIs();
  renderMapLayers();
  renderAllocationTable();
  renderSummaryAndMemo();
}

function renderKPIs() {
  const p = state.plan;
  if (!p) return;
  document.getElementById("kpi-allocated").textContent = `${fmtUSD(p.total_allocated_usd)} / ${fmtUSD(p.budget_usd)}`;
  document.getElementById("kpi-tracts-sub").textContent =
    `${p.funded_tract_count} of ${p.candidate_tract_count} tracts · ${Number(p.safety_guarantees.total_population_reached).toLocaleString()} residents`;

  const cf = p.naive_all_tablets_counterfactual;
  document.getElementById("kpi-waste").textContent = `${fmtUSD(cf.wasted_grant_dollars_usd)} (${cf.wasted_share_pct}%)`;
  document.getElementById("kpi-waste-sub").textContent =
    `Saved across ${cf.tracts_where_tablets_fail} offline tracts`;

  const rural25 = state.tracts.filter((t) => t.rural_urban_context === "Rural" && t.within_25km_closure_zone).length;
  const all25 = state.tracts.filter((t) => t.within_25km_closure_zone).length;
  document.getElementById("kpi-closure-zone").textContent = `${rural25} Rural (${all25} Total)`;
}

function renderMapLayers() {
  if (!state.map) return;
  state.geoLayer.clearLayers();
  state.ringLayer.clearLayers();
  state.facilityLayer.clearLayers();
  state.closureLayer.clearLayers();

  const allocMap = {};
  (state.plan?.allocations || []).forEach((a) => {
    allocMap[a.census_tract_geoid] = a;
  });

  const showRings = document.getElementById("toggle-25km-rings").checked;

  if (showRings) {
    state.closures.forEach((c) => {
      if (!c.latitude || !c.longitude) return;
      const isDeltaHospital = (c.facility_name || "").includes("Hospital");
      L.circle([c.latitude, c.longitude], {
        radius: 25000,
        color: isDeltaHospital ? "#dc2626" : "#f87171",
        weight: isDeltaHospital ? 1.5 : 0.8,
        dashArray: "5,5",
        fillColor: "#fecaca",
        fillOpacity: isDeltaHospital ? 0.12 : 0.04,
        interactive: false,
      }).addTo(state.ringLayer);
    });
  }

  state.tracts.forEach((t) => {
    if (!t.tract_geojson) return;
    const alloc = allocMap[t.census_tract_geoid];
    const iv = alloc ? alloc.intervention : "unfunded";
    const fillColor = IV_COLORS[iv] || IV_COLORS.unfunded;
    const isSelected = state.selectedGeoid === t.census_tract_geoid;
    const isUrban = t.rural_urban_context !== "Rural";

    try {
      const geom = JSON.parse(t.tract_geojson);
      const layer = L.geoJSON(geom, {
        style: {
          color: isSelected ? "#0f172a" : (isUrban ? "#94a3b8" : "#334155"),
          weight: isSelected ? 3 : 1.1,
          fillColor,
          fillOpacity: alloc ? 0.72 : (isUrban ? 0.18 : 0.30),
        },
      });
      layer.bindTooltip(
        `<strong>Tract ${t.census_tract_geoid}</strong> (${t.county_name})<br/>` +
        `Checkup Gap: <strong>${t.predicted_checkup_gap_pct_pts >= 0 ? "+" : ""}${t.predicted_checkup_gap_pct_pts} pts</strong><br/>` +
        `Plan: <strong>${alloc ? alloc.intervention_label : (isUrban ? "Urban Comparator" : "Unfunded")}</strong>`,
        { sticky: true }
      );
      layer.on("click", () => selectTract(t.census_tract_geoid, false));
      layer.addTo(state.geoLayer);
    } catch (_e) {}
  });

  state.facilities.filter((f) => f.is_statutory_safety_net_clinic).forEach((f) => {
    if (!f.latitude || !f.longitude) return;
    L.circleMarker([f.latitude, f.longitude], {
      radius: 4.5,
      color: "#065f46",
      weight: 1,
      fillColor: "#10b981",
      fillOpacity: 0.9,
    })
      .bindPopup(`<strong>${f.facility_name}</strong><br/>${f.facility_type} · ${f.city}, ${f.county_name}`)
      .addTo(state.facilityLayer);
  });

  state.closures.forEach((c) => {
    if (!c.latitude || !c.longitude) return;
    const isHosp = (c.facility_name || "").includes("Hospital");
    L.circleMarker([c.latitude, c.longitude], {
      radius: isHosp ? 8 : 5.5,
      color: "#7f1d1d",
      weight: 2,
      fillColor: "#dc2626",
      fillOpacity: 0.95,
    })
      .bindPopup(`<strong>Closed (${c.closure_year}): ${c.facility_name}</strong><br/>${c.city}, ${c.county_name}`)
      .addTo(state.closureLayer);
  });
}

function selectTract(geoid, panMap = true) {
  state.selectedGeoid = geoid;
  const t = state.tracts.find((x) => x.census_tract_geoid === geoid);
  if (!t) return;

  if (panMap && state.map && t.latitude && t.longitude) {
    state.map.setView([t.latitude, t.longitude], 10);
  }
  renderMapLayers();

  document.querySelectorAll("#alloc-tbody tr").forEach((tr) => {
    tr.classList.toggle("selected", tr.dataset.geoid === geoid);
  });

  const alloc = (state.plan?.allocations || []).find((a) => a.census_tract_geoid === geoid);
  const badge = document.getElementById("insp-badge");
  if (alloc) {
    badge.className = `iv-badge iv-${alloc.intervention}`;
    badge.textContent = `#${alloc.rank} · ${alloc.intervention_label} (${fmtUSD(alloc.cost_usd)})`;
  } else {
    badge.className = "iv-badge iv-unfunded";
    badge.textContent = t.rural_urban_context === "Rural" ? "Unfunded" : "Urban Comparator";
  }

  const attrs = (t.top_attributions || []).slice(0, 3);
  const maxAbs = Math.max(0.25, ...attrs.map((a) => Math.abs(a.attribution)));
  const attrBars = attrs
    .map((a) => {
      const pct = Math.min(100, Math.round((Math.abs(a.attribution) / maxAbs) * 100));
      const pos = a.attribution >= 0;
      const color = pos ? "#dc2626" : "#0d9488";
      return `
        <div class="attr-row">
          <div class="attr-meta">
            <span><strong>${a.label}</strong></span>
            <strong style="color:${color}">${pos ? "+" : ""}${a.attribution.toFixed(2)} pts</strong>
          </div>
          <div class="attr-track">
            <div class="attr-fill" style="width:${pct}%; background:${color};"></div>
          </div>
        </div>
      `;
    })
    .join("");

  const connectivityNote = t.tablet_connectivity_viable && !t.is_double_jeopardy
    ? `<span style="color:var(--ok); font-weight:600;">Connectivity verified — tablets viable</span>`
    : `<span style="color:var(--danger); font-weight:600;">Low connectivity / high isolation — physical care or fiber needed</span>`;

  document.getElementById("insp-body").innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:baseline; margin-bottom:8px;">
      <div>
        <strong style="font-size:15px;">Tract ${t.census_tract_geoid}</strong>
        <span style="color:var(--ink-muted);"> · ${t.county_name}</span>
      </div>
      <div style="font-size:12px; color:var(--ink-muted);">${Number(t.total_population).toLocaleString()} residents</div>
    </div>

    <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:8px; background:#f8fafc; padding:8px 10px; border-radius:7px; margin-bottom:10px; border:1px solid var(--border);">
      <div>
        <div style="font-size:10.5px; color:var(--ink-subtle);">CHECKUP GAP</div>
        <strong style="font-size:15px;">${t.predicted_checkup_gap_pct_pts >= 0 ? "+" : ""}${t.predicted_checkup_gap_pct_pts} pts</strong>
      </div>
      <div>
        <div style="font-size:10.5px; color:var(--ink-subtle);">CHECKUP RATE</div>
        <strong style="font-size:15px;">${t.routine_checkup_pct}%</strong>
      </div>
      <div>
        <div style="font-size:10.5px; color:var(--ink-subtle);">UNSERVED BSLs</div>
        <strong style="font-size:15px;">${(t.unserved_bsl_share * 100).toFixed(1)}%</strong>
      </div>
    </div>

    <div style="margin-bottom:10px;">
      <div style="font-size:11.5px; font-weight:700; margin-bottom:5px;">Top 3 Barrier Drivers</div>
      ${attrBars}
    </div>

    <div style="font-size:12px; border-top:1px solid var(--border); padding-top:8px; display:flex; flex-direction:column; gap:5px;">
      <div><strong>Connectivity:</strong> ${connectivityNote}</div>
      <div><strong>Nearest Closure:</strong> ${t.nearest_closure_km} km — <em>${t.nearest_closure_name}</em> (${t.nearest_closure_year})</div>
      <div><strong>Nearest Clinic:</strong> ${t.nearest_safety_net_km} km — <em>${t.nearest_safety_net_name}</em></div>
      ${alloc ? `<div style="background:#f0f9ff; border-left:3px solid #2563eb; padding:6px 8px; border-radius:4px; margin-top:3px;"><strong>Recommendation:</strong> ${alloc.rationale}</div>` : ""}
    </div>
  `;
}

function renderAllocationTable() {
  const tbody = document.getElementById("alloc-tbody");
  const allocs = state.plan?.allocations || [];
  document.getElementById("alloc-table-title").textContent =
    `Allocation Plan (${allocs.length} Funded Tracts · ${fmtUSD(state.plan?.total_allocated_usd)})`;

  tbody.innerHTML = allocs
    .map((a) => {
      const top1 = a.top_attributions && a.top_attributions[0]
        ? a.top_attributions[0].label
        : "—";
      const sel = state.selectedGeoid === a.census_tract_geoid ? "selected" : "";
      return `
        <tr data-geoid="${a.census_tract_geoid}" class="${sel}">
          <td><strong>#${a.rank}</strong></td>
          <td><code>${a.census_tract_geoid}</code></td>
          <td>${a.county_name.replace(" County", "")}</td>
          <td><strong>${a.predicted_checkup_gap_pct_pts >= 0 ? "+" : ""}${a.predicted_checkup_gap_pct_pts.toFixed(2)}</strong> pts</td>
          <td>${top1}</td>
          <td>${a.unserved_bsl_pct}%</td>
          <td>${a.no_device_pct}%</td>
          <td>${a.nearest_safety_net_km} km / ${a.nearest_closure_km} km</td>
          <td><span class="iv-badge iv-${a.intervention}">${a.intervention_label}</span></td>
          <td><strong>${fmtUSD(a.cost_usd)}</strong></td>
        </tr>
      `;
    })
    .join("");

  tbody.querySelectorAll("tr").forEach((tr) => {
    tr.addEventListener("click", () => selectTract(tr.dataset.geoid, true));
  });
}

function renderSummaryAndMemo() {
  const p = state.plan;
  if (!p) return;
  const cf = p.naive_all_tablets_counterfactual;
  const c = p.counts_by_intervention;
  const sp = p.spend_by_intervention;

  document.getElementById("cf-bad-card").innerHTML = `
    <h3 style="margin:0 0 6px; color:var(--danger);">100% Tablets Proposal</h3>
    <div style="font-size:20px; font-weight:800; color:var(--danger); margin-bottom:6px;">
      ${fmtUSD(cf.wasted_grant_dollars_usd)} Wasted (${cf.wasted_share_pct}%)
    </div>
    <p style="margin:4px 0; color:var(--ink-muted);">
      <strong>${cf.tracts_where_tablets_fail} tracts</strong> lack reliable broadband, leaving
      <strong>${Number(cf.offline_households_stranded).toLocaleString()} households</strong> unable to connect.
    </p>
  `;

  document.getElementById("cf-good-card").innerHTML = `
    <h3 style="margin:0 0 6px; color:var(--ok);">Recommended Allocation Mix</h3>
    <div style="font-size:20px; font-weight:800; color:var(--ok); margin-bottom:8px;">
      ${fmtUSD(p.total_allocated_usd)} across ${p.funded_tract_count} Tracts
    </div>
    <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px; font-size:12.2px;">
      <div><strong>Mobile Vans:</strong> ${c.mobile_clinic_van} (${fmtUSD(sp.mobile_clinic_van)})</div>
      <div><strong>Wireline:</strong> ${c.wireline_broadband_subsidy} (${fmtUSD(sp.wireline_broadband_subsidy)})</div>
      <div><strong>Kiosks:</strong> ${c.telehealth_kiosk} (${fmtUSD(sp.telehealth_kiosk)})</div>
      <div><strong>Tablet Kits:</strong> ${c.cellular_tablet_kit} (${fmtUSD(sp.cellular_tablet_kit)})</div>
    </div>
  `;

  const ctbody = document.getElementById("county-tbody");
  ctbody.innerHTML = (p.by_county || [])
    .map((row) => {
      const iv = row.interventions || {};
      return `
        <tr>
          <td><strong>${row.county_name}</strong></td>
          <td>${row.funded_tracts}</td>
          <td>${iv.mobile_clinic_van || 0}</td>
          <td>${iv.wireline_broadband_subsidy || 0}</td>
          <td>${iv.telehealth_kiosk || 0}</td>
          <td>${iv.cellular_tablet_kit || 0}</td>
          <td><strong>${fmtUSD(row.total_spend_usd)}</strong></td>
        </tr>
      `;
    })
    .join("");

  const eq = p.equity_audit;
  if (eq) {
    const cohorts = [
      eq.funded_priority_tracts,
      eq.all_rural_delta_47,
      eq.urban_hinds_comparator_18,
      eq.all_ms_65,
    ].filter(Boolean);

    document.getElementById("equity-tbody").innerHTML = cohorts
      .map(
        (row) => `
        <tr>
          <td><strong>${row.cohort}</strong></td>
          <td>${row.tracts}</td>
          <td>${Number(row.total_population || 0).toLocaleString()}</td>
          <td>${row.avg_poverty_pct}%</td>
          <td>${row.avg_no_vehicle_pct}%</td>
          <td><strong>${row.avg_unserved_bsl_pct}%</strong></td>
          <td>${row.avg_no_internet_pct}%</td>
        </tr>
      `
      )
      .join("");
  }

  document.getElementById("memo-rendered").innerHTML = renderMarkdown(state.memoMarkdown);
}

function setupControls() {
  const budgetSlider = document.getElementById("ctrl-budget");
  const budgetVal = document.getElementById("budget-val");
  const scopeSel = document.getElementById("ctrl-scope");
  const capSel = document.getElementById("ctrl-tablet-cap");
  const kioskSel = document.getElementById("ctrl-min-kiosk");

  async function recompute() {
    const budget = Number(budgetSlider.value);
    budgetVal.textContent = fmtUSD(budget);
    const scope = scopeSel.value;
    const cap = Number(capSel.value);
    const minKiosk = Number(kioskSel.value);

    const payload = {
      budget_usd: budget,
      include_urban_comparator: scope === "include_urban",
      counties: ["Leflore", "Coahoma", "Bolivar", "Washington", "Sunflower"].includes(scope) ? [scope] : null,
      max_closure_distance_km: scope === "closure_25km" ? 25.0 : null,
      max_tablet_tracts: cap >= 0 ? cap : null,
      min_kiosk_near_fqhc: minKiosk,
    };

    const res = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      const data = await res.json();
      state.plan = data.plan;
      state.memoMarkdown = data.memo_markdown;
      renderAll();
      if (state.selectedGeoid) selectTract(state.selectedGeoid, false);
    }
  }

  budgetSlider.addEventListener("input", () => {
    budgetVal.textContent = fmtUSD(budgetSlider.value);
  });
  budgetSlider.addEventListener("change", recompute);
  scopeSel.addEventListener("change", recompute);
  capSel.addEventListener("change", recompute);
  kioskSel.addEventListener("change", recompute);

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = btn.dataset.preset;
      if (p === "default") {
        budgetSlider.value = 1800000;
        scopeSel.value = "all_rural";
        capSel.value = "-1";
        kioskSel.value = "0";
      } else if (p === "cap15") {
        budgetSlider.value = 1800000;
        scopeSel.value = "all_rural";
        capSel.value = "15";
        kioskSel.value = "3";
      } else if (p === "closure500k") {
        budgetSlider.value = 500000;
        scopeSel.value = "closure_25km";
        capSel.value = "-1";
        kioskSel.value = "1";
      }
      recompute();
    });
  });

  document.getElementById("btn-copy-memo").addEventListener("click", async () => {
    await navigator.clipboard.writeText(state.memoMarkdown || "");
    const btn = document.getElementById("btn-copy-memo");
    btn.textContent = "Copied!";
    setTimeout(() => (btn.textContent = "Copy"), 1800);
  });

  document.getElementById("btn-print-memo").addEventListener("click", () => {
    window.print();
  });
}

function setupChat() {
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const box = document.getElementById("chat-messages");
  const sendBtn = document.getElementById("chat-send");

  async function sendQuestion(q) {
    if (!q.trim()) return;
    const uDiv = document.createElement("div");
    uDiv.className = "msg user";
    uDiv.textContent = q;
    box.appendChild(uDiv);

    const loadingDiv = document.createElement("div");
    loadingDiv.className = "msg agent";
    loadingDiv.innerHTML = `<span style="color:var(--ink-muted)">Thinking...</span>`;
    box.appendChild(loadingDiv);
    box.scrollTop = box.scrollHeight;

    input.value = "";
    sendBtn.disabled = true;

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: q, session_id: state.sessionId }),
      });
      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`HTTP ${res.status}: ${errText.slice(0, 150)}`);
      }
      const data = await res.json();
      if (data.session_id) state.sessionId = data.session_id;

      loadingDiv.innerHTML = renderMarkdown(data.reply || "");
    } catch (err) {
      loadingDiv.innerHTML = `<span style="color:var(--danger)">Error: ${err.message}</span>`;
    } finally {
      sendBtn.disabled = false;
      box.scrollTop = box.scrollHeight;
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    sendQuestion(input.value);
  });

  document.querySelectorAll(".prompt-chip").forEach((chip) => {
    chip.addEventListener("click", () => sendQuestion(chip.dataset.q));
  });
}

document.addEventListener("DOMContentLoaded", init);
