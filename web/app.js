/* ViperBinder — static atlas app.
   Data is read from ../data/candidates.json and ../data/cross_reactivity.json.
   If window.VB_API is set (see deploy.sh), shortlists are also POSTed to the API. */

(() => {
  "use strict";

  const DATA_URLS = ["../data/candidates.json", "/data/candidates.json"];
  const MATRIX_URLS = ["../data/cross_reactivity.json", "/data/cross_reactivity.json"];
  const API = (window.VB_API || "").replace(/\/$/, "");
  const STORE_KEY = "viperbinder.shortlist.v1";
  const DEFAULT_WEIGHTS = { binding: 0.60, stability: 0.25, coverage: 0.15 };
  const MAX_SHORTLIST = 10;

  const state = {
    data: null,
    matrix: null,
    target: "all",
    weights: { ...DEFAULT_WEIGHTS },
    filters: { binding: null, length: null, cys: null, coverage: null },
    sort: "final",
    shortlist: parseShortlistFromUrl() || loadShortlist(),
    shareId: (() => { try { return localStorage.getItem("viperbinder.share.v1") || null; } catch { return null; } })(),
    detailId: null,
    viewer: null,
    heroViewer: null,
    spin: false,
    surface: false,
    view: "atlas",
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));

  function fmt(x, digits = 2) {
    if (x === null || x === undefined || Number.isNaN(x)) return "n/a";
    return Number(x).toFixed(digits);
  }
  function pct(x) { return `${Math.round((x || 0) * 100)}%`; }

  function confidenceBand(v) {
    if (v >= 0.6) return "high";
    if (v >= 0.3) return "mid";
    return "low";
  }

  function loadShortlist() {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      const ids = raw ? JSON.parse(raw) : [];
      return Array.isArray(ids) ? ids.slice(0, MAX_SHORTLIST) : [];
    } catch { return []; }
  }
  function saveShortlist() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(state.shortlist)); } catch { /* private mode */ }
  }
  function parseShortlistFromUrl() {
    const m = location.hash.match(/ids=([A-Z0-9,\-]+)/i);
    if (!m) return null;
    return m[1].split(",").filter((x) => /^VB-\d{3}$/.test(x)).slice(0, MAX_SHORTLIST);
  }

  // ------------------------------- data loading -------------------------------

  async function fetchFirst(urls) {
    let lastError;
    for (const url of urls) {
      try {
        const res = await fetch(url, { cache: "no-store" });
        if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
        return await res.json();
      } catch (err) { lastError = err; }
    }
    throw lastError || new Error("no data URL");
  }

  async function load() {
    try {
      const [data, matrix] = await Promise.all([fetchFirst(DATA_URLS), fetchFirst(MATRIX_URLS)]);
      state.data = data;
      state.matrix = matrix;
      $("#error-state").hidden = true;
      hydrate();
      renderRoute();
    } catch (err) {
      $("#error-state").hidden = false;
      $("#error-detail").textContent = `Could not read data/candidates.json (${err.message}). Serve the repository root, not just web/.`;
      $("#ledger-sub").textContent = "Data unavailable.";
      console.error(err);
    }
  }

  function hydrate() {
    const { counts, species, targets } = state.data;
    $("#stat-species").textContent = species.length;
    $("#stat-targets").textContent = targets.length;
    $("#stat-candidates").textContent = state.data.candidates.length;
    $("#stat-columns").textContent = state.matrix.columns.length;
    $("#provenance-counts").textContent =
      `${counts.designs_folded} designs folded, ${counts.passed_hard_filters} passed the hard filters, ` +
      `${counts.exported} exported. Generated ${state.data.generated_utc.replace("T", " ").replace("Z", " UTC")}.`;
    renderTargetIndex();
    renderFilterSummary();
    renderShortlistCount();
    renderHeroStructure();
  }

  // -------------------------------- target index ------------------------------

  function renderTargetIndex() {
    const { species, targets } = state.data;
    const counts = {};
    for (const c of state.data.candidates) counts[c.target_id] = (counts[c.target_id] || 0) + 1;
    const host = $("#target-index");
    host.innerHTML = species.map((sp) => {
      const rows = targets.filter((t) => t.species_id === sp.id).map((t) => `
        <label class="target-option">
          <input type="radio" name="target" value="${esc(t.id)}" ${state.target === t.id ? "checked" : ""}>
          <span class="t-count">${counts[t.id] || 0}</span>
          <span class="t-name">${esc(t.short_name)}</span>
          <span class="t-meta">
            <span>${esc(t.toxin_family.split(" (")[0])}</span>
            <span>${esc((t.structure.source === "AlphaFold") ? "AF model" : (t.structure.pdb_id || t.structure.source))}</span>
            <span>${t.hotspots.length} hotspots</span>
          </span>
        </label>`).join("");
      return `<div class="species-group">
        <p class="species-name">${esc(sp.common_name)} <span>${esc(sp.scientific_name)}</span></p>
        ${rows}
      </div>`;
    }).join("");
    $$('#target-index input[name="target"]').forEach((el) => {
      el.addEventListener("change", () => {
        state.target = el.value;
        renderLedger();
        renderTargetNote();
      });
    });
  }

  function renderTargetNote() {
    const note = $("#target-note");
    if (state.target === "all") {
      note.textContent = "All five toxins. Choose one to read its structure source, hotspots and rationale.";
      return;
    }
    const t = state.data.targets.find((x) => x.id === state.target);
    if (!t) return;
    const src = t.structure.source === "AlphaFold"
      ? `AlphaFold DB ${t.structure.afdb_id} (predicted; mean pLDDT ${t.structure.mean_plddt})`
      : `RCSB ${t.structure.pdb_id}, ${t.structure.method.toLowerCase()}` +
        (t.structure.resolution_a ? `, ${t.structure.resolution_a} Å` : "");
    note.innerHTML = `<strong>${esc(t.name)}</strong> · ${esc(t.species_name)}. ${esc(src)}. ` +
      `Hotspots: ${t.hotspots.map((h) => `${esc(h.resname)}${h.resseq}`).join(", ")}. ` +
      `<a href="#/methods">Rationale</a>`;
  }

  // --------------------------------- ledger -----------------------------------

  function weightedScore(c) {
    const w = state.weights;
    const sum = w.binding + w.stability + w.coverage || 1;
    return (w.binding * c.component_scores.binding +
      w.stability * c.component_scores.stability +
      w.coverage * c.component_scores.coverage) / sum;
  }

  function visibleCandidates() {
    const f = state.filters;
    let rows = state.data.candidates.filter((c) => {
      if (state.target !== "all" && c.target_id !== state.target) return false;
      if (f.binding !== null && c.component_scores.binding < f.binding) return false;
      if (f.length !== null && c.length > f.length) return false;
      if (f.cys !== null && c.metrics.cysteines > f.cys) return false;
      if (f.coverage !== null && c.component_scores.coverage < f.coverage) return false;
      return true;
    });
    const key = state.sort;
    const get = {
      final: (c) => weightedScore(c),
      binding: (c) => c.component_scores.binding,
      stability: (c) => c.component_scores.stability,
      coverage: (c) => c.component_scores.coverage,
      plddt: (c) => c.metrics.plddt ?? -1,
      area: (c) => c.metrics.interface_area ?? -1,
      length: (c) => c.length,
    }[key] || ((c) => weightedScore(c));
    rows = rows.sort((a, b) => get(b) - get(a) || a.rank - b.rank);
    return rows;
  }

  function renderLedger() {
    const rows = visibleCandidates();
    const body = $("#candidate-rows");
    const table = $("#candidate-table");
    const empty = $("#empty-state");
    const wrap = $("#table-wrap");
    $("#ledger-sub").textContent = state.target === "all"
      ? `${rows.length} of ${state.data.candidates.length} candidates across all toxins`
      : `${rows.length} candidates for ${state.data.targets.find((t) => t.id === state.target)?.short_name || "this toxin"}`;
    if (!rows.length) {
      body.innerHTML = "";
      table.hidden = true;
      wrap.hidden = true;
      empty.hidden = false;
      return;
    }
    table.hidden = false;
    wrap.hidden = false;
    empty.hidden = true;
    body.innerHTML = rows.map((c, idx) => {
      const band = confidenceBand(c.interface_confidence);
      const confWidth = Math.max(3, Math.round(c.interface_confidence * 100));
      const inList = state.shortlist.includes(c.id);
      return `<tr data-id="${esc(c.id)}">
        <td class="col-rank">${idx + 1}</td>
        <td class="col-id"><a class="row-link" href="#/candidate/${esc(c.id)}">${esc(c.id)}</a></td>
        <td class="col-toxin">${esc(c.target_short_name)}<small>${esc(c.species_common_name)} · ${esc(c.scaffold)}</small></td>
        <td class="col-num" data-label="Interface">${fmt(c.component_scores.binding)}</td>
        <td class="col-num" data-label="Stability">${fmt(c.component_scores.stability)}</td>
        <td class="col-num" data-label="Coverage">${pct(c.component_scores.coverage)}</td>
        <td class="col-num" data-label="Final">${fmt(weightedScore(c))}</td>
        <td class="col-num" data-label="Length">${c.length}</td>
        <td class="col-num" data-label="Confidence">
          <span class="conf-cell"><span class="conf-bar ${band}"><span style="width:${confWidth}%"></span></span>${fmt(c.interface_confidence)}</span>
        </td>
        <td class="col-act">
          <button type="button" class="row-add" data-add="${esc(c.id)}" aria-pressed="${inList}" aria-label="${inList ? "Remove" : "Add"} ${esc(c.id)} ${inList ? "from" : "to"} shortlist">${inList ? "−" : "+"}</button>
        </td>
      </tr>`;
    }).join("");
    $$("#candidate-rows tr").forEach((tr) => {
      tr.addEventListener("click", (ev) => {
        if (ev.target.closest("[data-add]")) return;
        location.hash = `#/candidate/${tr.dataset.id}`;
      });
    });
    $$("[data-add]").forEach((btn) => {
      btn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        toggleShortlist(btn.dataset.add);
      });
    });
  }

  function renderFilterSummary() {
    const c = state.data.counts;
    const rows = [
      ["pLDDT", `≥ ${state.data.thresholds.plddt_min}`, `${c.exported}/${c.exported} exported pass`],
      ["Interface confidence", `≥ ${state.data.thresholds.interface_confidence_min} (strict)`, `${c.strict_interface_confidence_pass}/${c.exported} pass; low-confidence kept and flagged`],
      ["Interface area", `≥ ${state.data.thresholds.interface_area_min} Å² (PRD floor ${state.data.thresholds.interface_area_prd})`, `${c.strict_interface_area_500_pass}/${c.exported} pass at 500 Å²`],
      ["Cysteines", `≤ ${state.data.thresholds.cysteines_max}`, "applied"],
      ["Net charge", `${state.data.thresholds.net_charge_min} to ${state.data.thresholds.net_charge_max}`, "applied"],
      ["Homopolymer repeat", `≤ ${state.data.thresholds.repeat_max}`, "applied"],
    ];
    const host = $("#methods-filters");
    if (!host) return;
    host.innerHTML = rows.map(([a, b, status]) => `<tr><td>${esc(a)}</td><td>${esc(b)}</td><td>${esc(status)}</td></tr>`).join("");
    const note = $("#methods-filter-note");
    if (note) {
      note.textContent = `${c.strict_interface_confidence_pass} of ${c.exported} exported candidates pass the strict 0.60 interface-confidence floor; ` +
        `${c.strict_interface_area_500_pass} pass the 500 Å² area floor. Coverage is relative to the measured cognate score ` +
        `(at least 40% of it, with a 0.08 floor); the absolute 0.60 coverage count is ${c.strict_absolute_coverage_pass}. ` +
        `Low-confidence candidates are kept and flagged as starting points, not presented as validated binders.`;
    }
  }

  // --------------------------------- detail -----------------------------------

  function findCandidate(id) {
    return state.data.candidates.find((c) => c.id === id);
  }

  function renderDetail(id) {
    const c = findCandidate(id);
    if (!c) { location.hash = "#/atlas"; return; }
    state.detailId = id;
    $("#detail-title").textContent = c.id;
    $("#detail-kicker").textContent = `${c.target_name} · ${c.species_name}`;
    $("#metric-target").textContent = c.target_short_name;
    $("#detail-method").innerHTML =
      `Designed on the <strong>${esc(c.scaffold)}</strong> scaffold (${esc(c.scaffold_pdb || "")}) by hotspot-guided docking and ProteinMPNN. ` +
      `Folded with Boltz-2 in single-sequence mode; the complex shown is the model prediction, not the docked pose. ` +
      `Design ${esc(c.design_id)}. Seed and pose are recorded in <code>data/candidates.json</code>.`;
    $("#sequence-count").textContent = `${c.length} aa`;

    const m = c.metrics;
    const metrics = [
      ["pLDDT", fmt(m.plddt, 1), "binder confidence"],
      ["ipTM", fmt(m.iptm), "interface TM"],
      ["ipSAE", fmt(m.ipsae), "PAE interface"],
      ["Interface area", fmt(m.interface_area, 0), "Å² buried"],
      ["Net charge", fmt(m.net_charge, 1), "pH 7.4"],
      ["Cysteines", m.cysteines, "free thiols"],
      ["ESM-2 likelihood", fmt(m.esm2_likelihood, 2), "mean log-prob"],
      ["Contacts", m.interface_contacts ?? "n/a", "heavy atoms < 4.5 Å"],
    ];
    $("#metric-grid").innerHTML = metrics.map(([label, value, note]) =>
      `<div class="metric"><dt>${esc(label)}</dt><dd>${esc(value)} <small>${esc(note)}</small></dd></div>`).join("");

    $("#score-strip").innerHTML = `
      <div class="score"><div class="score-label">Interface</div><div class="score-value">${fmt(c.component_scores.binding)}</div></div>
      <div class="score"><div class="score-label">Stability</div><div class="score-value">${fmt(c.component_scores.stability)}</div></div>
      <div class="score"><div class="score-label">Coverage</div><div class="score-value">${pct(c.component_scores.coverage)}</div></div>
      <div class="score final"><div class="score-label">Final score</div><div class="score-value">${fmt(weightedScore(c))}</div></div>`;

    const warn = c.warnings && c.warnings.length
      ? `<span style="color:var(--rust)">Below the strict floor: ${esc(c.warnings.join("; "))}.</span> `
      : "";
    $("#metric-note").innerHTML = warn +
      "Confidence is max(ipTM, ipSAE) from Boltz-2. ipSAE uses a 10 Å PAE cutoff and is near zero when the " +
      "cross-chain PAE is high, even if ipTM is moderate; both are shown. Interface area is buried surface on " +
      "the predicted complex. ESM-2 likelihood is a single-pass pseudo-likelihood; it is a stability proxy, not an assay.";

    $("#sequence").innerHTML = c.sequence.split("").map((aa, i) => {
      const pos = i + 1;
      if ((c.interface_positions || []).includes(pos)) return `<span class="iface">${esc(aa)}</span>`;
      return esc(aa);
    }).join("");

    renderHeatmap(c);
    setShortlistButton();
    initViewer(c);
    $("#detail-print").onclick = () => location.hash = `#/report/${c.id}`;
    $("#add-shortlist").onclick = () => toggleShortlist(c.id);
  }

  function renderHeatmap(c) {
    const cols = state.matrix.columns;
    const head = cols.map((col) => `<th scope="col">${esc(col.label)}</th>`).join("");
    const cells = cols.map((col) => {
      const v = c.cross_reactivity[col.id] ?? 0;
      const level = v >= 0.9 ? 6 : v >= 0.75 ? 5 : v >= 0.6 ? 4 : v >= 0.45 ? 3 : v >= 0.3 ? 2 : v >= 0.15 ? 1 : 0;
      return `<td class="heat-${level} ${col.id === c.target_id ? "cognate" : ""}" title="${esc(col.label)}: ${fmt(v)}">${fmt(v)}</td>`;
    }).join("");
    $("#heatmap").innerHTML = `
      <thead><tr><th scope="col" class="row-head">Toxin</th>${head}</tr></thead>
      <tbody><tr><td class="row-head">${esc(c.id)} <small>(${esc(c.scaffold)})</small></td>${cells}</tr></tbody>`;
    $("#heatmap-note").textContent =
      "Cognate column (outlined) is the measured Boltz-2 interface confidence. Other columns are a homologue superposition and contact-transfer estimate, not independent folding runs. Values below 0.60 are not evidence of binding.";
  }

  // -------------------------------- 3D viewer ---------------------------------

  function structureUrl(c) {
    if (c.structure_path) return `../${c.structure_path.replace(/^\/+/, "")}`;
    return `../structures/candidates/${c.id}.pdb`;
  }

  async function initViewer(c) {
    const host = $("#structure-viewer");
    if (!host || !window.$3Dmol) {
      if (host) host.innerHTML = `<p style="padding:18px;font-family:var(--mono);font-size:11px;color:var(--ink-faint)">The 3D viewer could not load. The structure is available at ${esc(c.structure_path)}.</p>`;
      return;
    }
    host.innerHTML = "";
    try {
      const res = await fetch(structureUrl(c));
      if (!res.ok) throw new Error(res.statusText);
      const pdb = await res.text();
      const viewer = $3Dmol.createViewer(host, { backgroundColor: "#E8DECB", backgroundAlpha: 1, antialias: true });
      viewer.addModel(pdb, "pdb");
      applyStructureStyle(viewer);
      viewer.zoomTo();
      viewer.render();
      state.viewer = viewer;
      $$(".chip[data-style]").forEach((chip) => {
        chip.onclick = () => {
          state.surface = chip.dataset.style === "surface";
          $$(".chip[data-style]").forEach((x) => x.setAttribute("aria-pressed", String(x === chip)));
          applyStructureStyle(viewer);
          viewer.render();
        };
      });
      const spinBtn = $("#spin-toggle");
      spinBtn.onclick = () => {
        state.spin = !state.spin;
        spinBtn.setAttribute("aria-pressed", String(state.spin));
        viewer.spin(state.spin ? "y" : false);
      };
    } catch (err) {
      host.innerHTML = `<p style="padding:18px;font-family:var(--mono);font-size:11px;color:var(--ink-faint)">Structure file not available (${esc(err.message)}).</p>`;
    }
  }

  function applyStructureStyle(viewer) {
    viewer.setStyle({}, {});
    viewer.setStyle({ chain: "A" }, { cartoon: { color: "#6C8A5A", opacity: 0.92 } });
    viewer.setStyle({ chain: "B" }, { cartoon: { color: "#B5452A", opacity: 0.95 } });
    if (state.surface) {
      viewer.addSurface($3Dmol.SurfaceType.VDW, { opacity: 0.55, color: "#D9A441" }, { chain: "A" });
      viewer.addSurface($3Dmol.SurfaceType.VDW, { opacity: 0.45, color: "#6C8A5A" }, { chain: "B" });
    }
    viewer.render();
  }

  async function renderHeroStructure() {
    const host = $("#hero-structure");
    if (!host || !window.$3Dmol || !state.data.candidates.length) return;
    const top = [...state.data.candidates].sort((a, b) => weightedScore(b) - weightedScore(a))[0];
    try {
      const res = await fetch(structureUrl(top));
      const pdb = await res.text();
      const viewer = $3Dmol.createViewer(host, { backgroundColor: "#E8DECB", backgroundAlpha: 1, antialias: true });
      viewer.addModel(pdb, "pdb");
      viewer.setStyle({ chain: "A" }, { cartoon: { color: "#6C8A5A", opacity: 0.9 } });
      viewer.setStyle({ chain: "B" }, { cartoon: { color: "#B5452A", opacity: 0.96 } });
      viewer.zoomTo();
      viewer.render();
      viewer.spin("y");
      state.heroViewer = viewer;
    } catch { /* the plate is decorative; the detail view reports real errors */ }
  }

  // -------------------------------- shortlist ---------------------------------

  async function toggleShortlist(id) {
    const idx = state.shortlist.indexOf(id);
    if (idx >= 0) state.shortlist.splice(idx, 1);
    else if (state.shortlist.length >= MAX_SHORTLIST) {
      flashStatus(`Shortlist is full (${MAX_SHORTLIST}). Remove one first.`);
      return;
    } else state.shortlist.push(id);
    saveShortlist();
    if (!state.shortlist.length) {
      state.shareId = null;
      try { localStorage.removeItem("viperbinder.share.v1"); } catch { /* private mode */ }
    } else {
      await syncShortlistToApi();
    }
    renderShortlistCount();
    setShortlistButton();
    if (state.view === "atlas") renderLedger();
    if (state.view === "shortlist") renderShortlist();
  }

  function renderShortlistCount() {
    $("#shortlist-count").textContent = state.shortlist.length;
  }

  function setShortlistButton() {
    const btn = $("#add-shortlist");
    if (!btn || !state.detailId) return;
    const has = state.shortlist.includes(state.detailId);
    btn.textContent = has ? "Remove from shortlist" : "Add to shortlist";
    btn.setAttribute("aria-pressed", String(has));
    btn.classList.toggle("button-quiet", has);
  }

  async function syncShortlistToApi() {
    if (!API) return null;
    try {
      const res = await fetch(`${API}/shortlist`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ candidate_ids: state.shortlist }),
      });
      if (!res.ok) throw new Error(res.statusText);
      const body = await res.json();
      state.shareId = body.id;
      try { localStorage.setItem("viperbinder.share.v1", body.id); } catch { /* private mode */ }
      return body.id;
    } catch {
      state.shareId = null;
      try { localStorage.removeItem("viperbinder.share.v1"); } catch { /* private mode */ }
      return null; // offline is fine; the URL fragment remains the fallback
    }
  }

  async function loadSharedShortlist(shareId) {
    if (!API) return false;
    try {
      const res = await fetch(`${API}/shortlist/${encodeURIComponent(shareId)}`);
      if (!res.ok) return false;
      const body = await res.json();
      state.shortlist = body.candidate_ids.slice(0, MAX_SHORTLIST);
      state.shareId = body.id;
      saveShortlist();
      renderShortlistCount();
      return true;
    } catch { return false; }
  }

  function renderShortlist() {
    const ids = state.shortlist.filter((id) => findCandidate(id));
    const empty = $("#shortlist-empty");
    const body = $("#shortlist-body");
    if (!ids.length) {
      empty.hidden = false;
      body.hidden = true;
      return;
    }
    empty.hidden = true;
    body.hidden = false;
    const rows = [
      ["Target", (c) => esc(c.target_short_name)],
      ["Species", (c) => esc(c.species_name)],
      ["Scaffold", (c) => esc(c.scaffold)],
      ["Length", (c) => `${c.length} aa`],
      ["pLDDT", (c) => fmt(c.metrics.plddt, 1)],
      ["ipTM", (c) => fmt(c.metrics.iptm)],
      ["ipSAE", (c) => fmt(c.metrics.ipsae)],
      ["Interface area", (c) => `${fmt(c.metrics.interface_area, 0)} Å²`],
      ["Net charge", (c) => fmt(c.metrics.net_charge, 1)],
      ["Cysteines", (c) => c.metrics.cysteines],
      ["Interface", (c) => fmt(c.component_scores.binding)],
      ["Stability", (c) => fmt(c.component_scores.stability)],
      ["Coverage", (c) => pct(c.component_scores.coverage)],
      ["Final score", (c) => fmt(weightedScore(c))],
    ];
    const cands = ids.map(findCandidate);
    $("#compare").innerHTML = `
      <thead><tr><th scope="col">Field</th>${cands.map((c) => `<th scope="col">${esc(c.id)}<br><span style="font-weight:400;text-transform:none">${esc(c.target_short_name)}</span></th>`).join("")}</tr></thead>
      <tbody>
        ${rows.map(([label, fn]) => `<tr><td>${esc(label)}</td>${cands.map((c) => `<td class="num">${fn(c)}</td>`).join("")}</tr>`).join("")}
        <tr><td>Sequence</td>${cands.map((c) => `<td class="seq-cell">${esc(c.sequence)}</td>`).join("")}</tr>
        <tr><td></td>${cands.map((c) => `<td><button type="button" class="text-button" data-remove="${esc(c.id)}">Remove</button></td>`).join("")}</tr>
      </tbody>`;
    $$("[data-remove]").forEach((b) => b.onclick = () => toggleShortlist(b.dataset.remove));
    renderReport(cands);
  }

  function renderReport(cands) {
    const report = $("#report");
    if (!report) return;
    report.hidden = false;
    $("#report-date").textContent = new Date().toISOString().slice(0, 10);
    $("#report-body").innerHTML = cands.map((c) => `
      <h3>${esc(c.id)} · ${esc(c.target_name)} · ${esc(c.species_name)}</h3>
      <img class="report-structure" src="../structures/candidates/${esc(c.id)}.png" alt="Predicted complex for ${esc(c.id)}: chain A toxin, chain B binder">
      <p class="report-seq">${esc(c.sequence)}</p>
      <table>
        <tbody>
          <tr><th>Scaffold</th><td>${esc(c.scaffold)} (${esc(c.scaffold_pdb || "")})</td><th>Length</th><td>${c.length} aa</td></tr>
          <tr><th>pLDDT</th><td>${fmt(c.metrics.plddt, 1)}</td><th>ipTM / ipSAE</th><td>${fmt(c.metrics.iptm)} / ${fmt(c.metrics.ipsae)}</td></tr>
          <tr><th>Interface area</th><td>${fmt(c.metrics.interface_area, 0)} Å²</td><th>Net charge</th><td>${fmt(c.metrics.net_charge, 1)}</td></tr>
          <tr><th>Interface</th><td>${fmt(c.component_scores.binding)}</td><th>Stability</th><td>${fmt(c.component_scores.stability)}</td></tr>
          <tr><th>Coverage</th><td>${pct(c.component_scores.coverage)}</td><th>Final score</th><td>${fmt(weightedScore(c))}</td></tr>
        </tbody>
      </table>`).join("");
  }

  function flashStatus(msg) {
    const el = $("#share-status");
    if (!el) return;
    el.textContent = msg;
    setTimeout(() => { el.textContent = ""; }, 3500);
  }

  // --------------------------------- routing ----------------------------------

  function showView(name) {
    state.view = name;
    for (const id of ["atlas", "detail", "shortlist", "methods", "data", "report"]) {
      const el = $(`#view-${id}`);
      if (el) el.hidden = id !== name;
    }
    $$("[data-nav]").forEach((a) => {
      const nav = a.dataset.nav;
      const active = (nav === name) ||
        (name === "detail" && nav === "atlas") ||
        (name === "report" && nav === "atlas");
      a.setAttribute("aria-current", active ? "page" : "false");
    });
  }

  function renderRoute() {
    const raw = location.hash.replace(/^#\/?/, "") || "atlas";
    const [path] = raw.split("?");
    const [route, arg] = path.split("/");
    if (route === "candidate" && arg) {
      showView("detail");
      renderDetail(arg);
    } else if (route === "shortlist") {
      const query = new URLSearchParams(raw.split("?")[1] || "");
      const sid = query.get("sid");
      showView("shortlist");
      if (sid && API) {
        renderShortlist();
        loadSharedShortlist(sid).then((ok) => { if (ok) renderShortlist(); });
        return;
      }
      const fromUrl = parseShortlistFromUrl();
      if (fromUrl) {
        state.shortlist = [...new Set([...fromUrl, ...state.shortlist])].slice(0, MAX_SHORTLIST);
        state.shareId = null;
        try { localStorage.removeItem("viperbinder.share.v1"); } catch { /* private mode */ }
        saveShortlist();
        renderShortlistCount();
      }
      renderShortlist();
    } else if (route === "methods") {
      showView("methods");
      renderFilterSummary();
    } else if (route === "data") {
      showView("data");
    } else if (route === "report" && arg) {
      showView("report");
      renderSingleReport(arg);
    } else {
      showView("atlas");
      renderLedger();
      renderTargetNote();
    }
    window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
  }

  function renderSingleReport(id) {
    const c = findCandidate(id);
    if (!c) return;
    $("#single-report").innerHTML = `
      <div class="report-head"><h2>Candidate report</h2><p class="mono">${esc(c.id)} · ${new Date().toISOString().slice(0, 10)}</p></div>
      <p class="report-caveat"><strong>Computational candidate only.</strong> No therapeutic, dose, treatment plan or clinical recommendation. No neutralisation or efficacy is claimed. Laboratory validation is required.</p>
      <h3>${esc(c.target_name)} · ${esc(c.species_name)}</h3>
      <img class="report-structure" src="../structures/candidates/${esc(c.id)}.png" alt="Predicted complex for ${esc(c.id)}: chain A toxin, chain B binder">
      <p class="report-seq">${esc(c.sequence)}</p>
      <table><tbody>
        <tr><th>Scaffold</th><td>${esc(c.scaffold)} (${esc(c.scaffold_pdb || "")})</td><th>Length</th><td>${c.length} aa</td></tr>
        <tr><th>pLDDT</th><td>${fmt(c.metrics.plddt, 1)}</td><th>ipTM / ipSAE</th><td>${fmt(c.metrics.iptm)} / ${fmt(c.metrics.ipsae)}</td></tr>
        <tr><th>Interface area</th><td>${fmt(c.metrics.interface_area, 0)} Å²</td><th>Net charge</th><td>${fmt(c.metrics.net_charge, 1)}</td></tr>
        <tr><th>Interface</th><td>${fmt(c.component_scores.binding)}</td><th>Stability</th><td>${fmt(c.component_scores.stability)}</td></tr>
        <tr><th>Coverage</th><td>${pct(c.component_scores.coverage)}</td><th>Final score</th><td>${fmt(weightedScore(c))}</td></tr>
      </tbody></table>
      <h3>Method</h3>
      <p>${esc(c.design_method)}. Boltz-2 single-sequence prediction; metrics computed with Biopython SASA and SciPy contact searches. See data/methods.md.</p>`;
  }

  // --------------------------------- controls ---------------------------------

  function bindControls() {
    const bindWeight = (id, key) => {
      const el = $(`#w-${id}`);
      const out = $(`#w-${id}-out`);
      el.addEventListener("input", () => {
        state.weights[key] = Number(el.value) / 100;
        out.textContent = el.value;
        if (state.view === "atlas") renderLedger();
        if (state.view === "detail" && state.detailId) renderDetail(state.detailId);
      });
    };
    bindWeight("binding", "binding");
    bindWeight("stability", "stability");
    bindWeight("coverage", "coverage");
    $("#reset-weights").onclick = () => {
      state.weights = { ...DEFAULT_WEIGHTS };
      for (const k of ["binding", "stability", "coverage"]) {
        $(`#w-${k}`).value = Math.round(DEFAULT_WEIGHTS[k] * 100);
        $(`#w-${k}-out`).textContent = Math.round(DEFAULT_WEIGHTS[k] * 100);
      }
      if (state.view === "atlas") renderLedger();
    };
    const bindFilter = (id, key, numeric = true) => {
      const el = $(`#f-${id}`);
      el.addEventListener("input", () => {
        const v = el.value.trim();
        state.filters[key] = v === "" ? null : (numeric ? Number(v) : v);
        renderLedger();
      });
    };
    bindFilter("binding", "binding");
    bindFilter("length", "length");
    bindFilter("cys", "cys");
    bindFilter("coverage", "coverage");
    const clearFilters = () => {
      state.filters = { binding: null, length: null, cys: null, coverage: null };
      for (const id of ["binding", "length", "cys", "coverage"]) $(`#f-${id}`).value = "";
      renderLedger();
    };
    $("#reset-filters").onclick = clearFilters;
    $("#empty-reset").onclick = clearFilters;
    $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; renderLedger(); });
    $("#clear-target").onclick = () => {
      state.target = "all";
      $$('#target-index input[name="target"]').forEach((el) => { el.checked = false; });
      renderLedger();
      renderTargetNote();
    };
    $("#retry-load").onclick = load;
    $("#copy-link").onclick = async () => {
      const url = (API && state.shareId)
        ? `${location.origin}${location.pathname}#/shortlist?sid=${encodeURIComponent(state.shareId)}`
        : `${location.origin}${location.pathname}#/shortlist?ids=${state.shortlist.join(",")}`;
      try {
        await navigator.clipboard.writeText(url);
        flashStatus("Share link copied.");
      } catch {
        flashStatus(url);
      }
    };
    $("#print-report").onclick = () => window.print();
    $("#print-now").onclick = () => window.print();
    $("#clear-shortlist").onclick = () => {
      state.shortlist = [];
      state.shareId = null;
      try { localStorage.removeItem("viperbinder.share.v1"); } catch { /* private mode */ }
      saveShortlist();
      renderShortlistCount();
      renderShortlist();
      if (state.view === "atlas") renderLedger();
    };
  }

  function boot() {
    if (!state.shortlist.length) {
      state.shareId = null;
      try { localStorage.removeItem("viperbinder.share.v1"); } catch { /* private mode */ }
    }
    bindControls();
    renderShortlistCount();
    window.addEventListener("hashchange", () => {
      state.detailId = null;
      renderRoute();
    });
    load();
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
