/**
 * api.js — Backend / Calculation layer
 *
 * Pure engineering computations and AI API calls.
 * No DOM access — entirely separated from the UI layer (app.js).
 *
 * Loaded as a plain <script> before app.js.
 * All functions are attached to the global window.CLT namespace.
 *
 * NOTE: The Gemini API key is NOT stored here.
 * All AI requests are routed through /api/gemini (a secure server proxy).
 */

window.CLT = window.CLT || {};

// ─── PROXY ENDPOINT (no key exposed) ─────────────────────
const MODEL_PROXY = '/api/gemini';

/* ─── RETRY HELPER ──────────────────────────────────────── */
async function fetchWithRetry(url, options, maxRetries = 3) {
  let delay = 1000;
  for (let attempt = 0; attempt <= maxRetries; attempt++) {
    const res = await fetch(url, options);
    if (res.status !== 429 && res.status !== 503) return res;
    if (attempt === maxRetries) return res;
    await new Promise(r => setTimeout(r, delay));
    delay *= 2;
  }
}

/* ─── SCENARIO DEFINITIONS ──────────────────────────────── */
/**
 * All 9 standard Ashby MSI scenarios.
 * Each entry defines: label, formula display string, variable requirements,
 * units string, key for localStorage, and compute function.
 *
 * Variable units assumed by all compute functions:
 *   E     — effective in-plane modulus [GPa]
 *   sigma — allowable stress [MPa]
 *   rho   — effective density [g/cm³]
 *   Cm    — material cost [$/kg]
 *   alpha — thermal conductivity [W/m·K]
 *   kappa — electrical conductivity [MS/m]  (mega-siemens/m)
 *   Cp    — specific heat capacity [J/kg·K]
 */
window.CLT.SCENARIOS = {
  beam_min_weight_stiffness: {
    label: 'Beam – min weight, stiffness',
    formulaStr: 'E^½ / ρ',
    formulaFull: 'E^(1/2) / rho',
    units: 'GPa^½·cm³/g',
    needsCm: false,
    needsSigma: false,
    needsAlpha: false,
    needsKappaCp: false,
    compute: ({ E, rho }) => Math.sqrt(E) / rho,
  },
  tie_min_weight_stiffness: {
    label: 'Tie – min weight, stiffness',
    formulaStr: 'E / ρ',
    formulaFull: 'E / rho',
    units: 'GPa·cm³/g',
    needsCm: false,
    needsSigma: false,
    needsAlpha: false,
    needsKappaCp: false,
    compute: ({ E, rho }) => E / rho,
  },
  beam_min_weight_strength: {
    label: 'Beam – min weight, strength',
    formulaStr: 'σ^⅔ / ρ',
    formulaFull: 'sigma^(2/3) / rho',
    units: 'MPa^⅔·cm³/g',
    needsCm: false,
    needsSigma: true,
    needsAlpha: false,
    needsKappaCp: false,
    compute: ({ sigma, rho }) => Math.pow(sigma, 2 / 3) / rho,
  },
  beam_min_cost_stiffness: {
    label: 'Beam – min cost, stiffness',
    formulaStr: 'E^½ / (Cₘ·ρ)',
    formulaFull: 'E^(1/2) / (Cm * rho)',
    units: 'GPa^½·cm³/(g·$/kg)',
    needsCm: true,
    needsSigma: false,
    needsAlpha: false,
    needsKappaCp: false,
    compute: ({ E, rho, Cm }) => Math.sqrt(E) / (Cm * rho),
  },
  beam_min_cost_strength: {
    label: 'Beam – min cost, strength',
    formulaStr: 'σ^⅔ / (Cₘ·ρ)',
    formulaFull: 'sigma^(2/3) / (Cm * rho)',
    units: 'MPa^⅔·cm³/(g·$/kg)',
    needsCm: true,
    needsSigma: true,
    needsAlpha: false,
    needsKappaCp: false,
    compute: ({ sigma, rho, Cm }) => Math.pow(sigma, 2 / 3) / (Cm * rho),
  },
  column_min_cost_buckling: {
    label: 'Column – min cost, buckling load',
    formulaStr: 'E^½ / (Cₘ·ρ)',
    formulaFull: 'E^(1/2) / (Cm * rho)',
    units: 'GPa^½·cm³/(g·$/kg)',
    needsCm: true,
    needsSigma: false,
    needsAlpha: false,
    needsKappaCp: false,
    compute: ({ E, rho, Cm }) => Math.sqrt(E) / (Cm * rho),
  },
  spring_min_weight_energy: {
    label: 'Spring – min weight, energy storage',
    formulaStr: 'σ² / (E·ρ)',
    formulaFull: 'sigma^2 / (E * rho)',
    units: 'MPa²·cm³/(GPa·g)',
    needsCm: false,
    needsSigma: true,
    needsAlpha: false,
    needsKappaCp: false,
    compute: ({ sigma, E, rho }) => (sigma * sigma) / (E * rho),
  },
  thermal_min_cost: {
    label: 'Thermal insulation – min cost',
    formulaStr: '1 / (α·Cₘ·ρ)',
    formulaFull: '1 / (alpha * Cm * rho)',
    units: '1 / (W·m⁻¹K⁻¹·$/kg·g·cm⁻³)',
    needsCm: true,
    needsSigma: false,
    needsAlpha: true,
    needsKappaCp: false,
    compute: ({ alpha, Cm, rho }) => 1 / (alpha * Cm * rho),
  },
  em_max_field: {
    label: 'Electromagnet – max field',
    formulaStr: 'κ·Cₚ·ρ',
    formulaFull: 'kappa * Cp * rho',
    units: 'MS/m · J/(kg·K) · g/cm³',
    needsCm: false,
    needsSigma: false,
    needsAlpha: false,
    needsKappaCp: true,
    compute: ({ kappa, Cp, rho }) => kappa * Cp * rho,
  },
};

/* ─── LAMINATE CALCULATIONS ─────────────────────────────── */

/**
 * Compute reduced stiffness (Q) and its transformed variants for a ply.
 */
window.CLT.computePlyContribution = function (ply, z_bot) {
  const { t, theta_rad, E1, E2, v12, v21, G12 } = ply;

  const denom = 1 - v12 * v21;

  const Q11 = (E1 * 1e9) / denom;
  const Q22 = (E2 * 1e9) / denom;
  const Q12 = (v12 * E2 * 1e9) / denom;
  const Q66 = G12 * 1e9;

  const c = Math.cos(theta_rad);
  const s = Math.sin(theta_rad);
  const c2 = c * c, s2 = s * s, c4 = c2 * c2, s4 = s2 * s2, c2s2 = c2 * s2;

  const Q11b = Q11 * c4 + 2 * (Q12 + 2 * Q66) * c2s2 + Q22 * s4;
  const Q22b = Q11 * s4 + 2 * (Q12 + 2 * Q66) * c2s2 + Q22 * c4;
  const Q12b = (Q11 + Q22 - 4 * Q66) * c2s2 + Q12 * (c4 + s4);
  const Q66b = (Q11 + Q22 - 2 * Q12 - 2 * Q66) * c2s2 + Q66 * (s4 + c4);

  const zt_m = (z_bot + t) / 1000;
  const zb_m = z_bot / 1000;
  const Dfac = (Math.pow(zt_m, 3) - Math.pow(zb_m, 3)) / 3;

  const t_m = t / 1000;

  return {
    D11: Q11b * Dfac,
    D22: Q22b * Dfac,
    D66: Q66b * Dfac,
    A11: Q11b * t_m,
    A22: Q22b * t_m,
    A12: Q12b * t_m,
    A66: Q66b * t_m,
    z_top: z_bot + t,
  };
};

/**
 * Full laminate analysis: assembles D-matrix and A-matrix.
 */
window.CLT.runLaminateAnalysis = function (layerData) {
  let totalT = 0;
  layerData.forEach(l => (totalT += l.t));

  let D11 = 0, D22 = 0, D66 = 0;
  let A11 = 0, A22 = 0, A12 = 0, A66 = 0;
  let z_bot = -totalT / 2;

  const processed = layerData.map(ply => {
    const r = window.CLT.computePlyContribution(ply, z_bot);
    D11 += r.D11; D22 += r.D22; D66 += r.D66;
    A11 += r.A11; A22 += r.A22; A12 += r.A12; A66 += r.A66;
    z_bot = r.z_top;
    return { ...ply, ...r };
  });

  const h_m = totalT / 1000;
  const det_A = A11 * A22 - A12 * A12;
  const a11 = det_A > 1e-30 ? A22 / det_A : 0;
  const E_eff = (a11 > 0 && h_m > 0) ? (1 / (h_m * a11)) / 1e9 : 0;
  const E_b = h_m > 0 ? (12 * D11 / Math.pow(h_m, 3)) / 1e9 : 0;

  return { D11, D22, D66, A11, A22, A12, A66, E_eff, E_b, totalT, plies: processed };
};

/* ─── SCENARIO-BASED MSI ENGINE ─────────────────────────── */

window.CLT.computeMSI = function (p) {
  const { scenarioKey, E, sigma, rho, Cm, alpha, kappa, Cp,
    customFormula, sigmaIsUserSupplied } = p;

  if (scenarioKey === 'custom') {
    if (!customFormula) throw new Error('No custom formula provided.');
    if (typeof math === 'undefined') throw new Error('mathjs not loaded.');
    const scope = {
      E: E || 0, sigma: sigma || 0, rho: rho || 1,
      Cm: Cm || 1, alpha: alpha || 1, kappa: kappa || 1, Cp: Cp || 1,
    };
    const value = math.evaluate(customFormula, scope);
    return {
      value, formulaStr: customFormula, formulaFull: customFormula,
      units: 'custom', label: 'Custom Index', sigmaIsUserSupplied,
    };
  }

  const sc = window.CLT.SCENARIOS[scenarioKey];
  if (!sc) throw new Error(`Unknown scenario: ${scenarioKey}`);

  const value = sc.compute({ E, sigma, rho, Cm, alpha, kappa, Cp });
  return {
    value,
    formulaStr: sc.formulaStr,
    formulaFull: sc.formulaFull,
    units: sc.units,
    label: sc.label,
    sigmaIsUserSupplied,
  };
};

/* ─── CLASSIC M1/M2/M3 INDICES ──────────────────────────── */
window.CLT.computeSelectionIndices = function ({ rho, E1, E2, sigf, Dx, h }) {
  const E_eff = Math.sqrt(E1 * E2);
  const h_m = h / 1000;
  const M1 = (Math.pow(E_eff, 1 / 3) * Math.pow(1e9, 1 / 3)) / rho;
  const M2 = sigf > 0 ? Math.sqrt(sigf * 1e6) / rho : null;
  const M3 = h_m > 0 ? Dx / (rho * Math.pow(h_m, 3)) : null;
  return { M1, M2, M3, E_eff };
};

/* ─── MATERIAL DATABASE ──────────────────────────────────── */
/**
 * Curated composite material database.
 * All values are typical/nominal for unidirectional plies.
 *
 * E1, E2        — [GPa]   longitudinal / transverse modulus
 * G12           — [GPa]   in-plane shear modulus
 * rho           — [kg/m³] density
 * sigma_f       — [MPa]   longitudinal tensile strength
 * Cm            — [$/kg]  approximate material cost
 * alpha         — [W/m·K] thermal conductivity (through-thickness approx)
 * kappa         — [MS/m]  electrical conductivity
 * Cp            — [J/kg·K] specific heat
 * tags          — scenario keys this material is well-suited for
 * application   — one-sentence description
 *
 * TAG RULES (enforced):
 *   thermal_min_cost  → only if α < 0.5 W/m·K AND Cm < $200/kg
 *   em_max_field      → only if kappa > 1 MS/m
 */
const MATERIAL_DB = [
  {
    name: 'T300/5208 Carbon/Epoxy (UD)',
    E1: 132, E2: 10.8, G12: 5.6, rho: 1580, sigma_f: 1500, Cm: 80,
    alpha: 0.87, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Aerospace primary structures requiring highest stiffness-to-weight; widely used as benchmark CFRP.',
  },
  {
    name: 'T700/M21 Carbon/Epoxy (UD)',
    E1: 127, E2: 9.0, G12: 4.9, rho: 1550, sigma_f: 2100, Cm: 70,
    alpha: 0.80, kappa: 0.05, Cp: 920,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Civil and aerospace laminates; excellent tensile strength with competitive cost.',
  },
  {
    name: 'IM7/8552 Carbon/Epoxy (UD)',
    E1: 164, E2: 11.4, G12: 5.1, rho: 1570, sigma_f: 2724, Cm: 120,
    alpha: 0.90, kappa: 0.06, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy', 'beam_min_cost_stiffness'],
    application: 'High-performance aerospace and motorsport skins demanding very high stiffness and strength.',
  },
  {
    name: 'AS4/3501-6 Carbon/Epoxy (UD)',
    E1: 138, E2: 9.7, G12: 7.1, rho: 1600, sigma_f: 1860, Cm: 65,
    alpha: 0.80, kappa: 0.04, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_cost_stiffness', 'column_min_cost_buckling'],
    application: 'General-purpose CFRP for structural panels and pressure vessels; good shear stiffness.',
  },
  {
    name: 'E-Glass/Epoxy (UD)',
    E1: 45, E2: 12, G12: 5.5, rho: 2100, sigma_f: 1020, Cm: 5,
    alpha: 0.35, kappa: 0.0, Cp: 840,
    // thermal_min_cost: α=0.35 < 0.5, Cm=$5 → qualifies
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Low-cost marine and wind-turbine blades; electrically non-conductive.',
  },
  {
    name: 'S2-Glass/Epoxy (UD)',
    E1: 55, E2: 16, G12: 7.6, rho: 2000, sigma_f: 1700, Cm: 12,
    alpha: 0.40, kappa: 0.0, Cp: 840,
    // thermal_min_cost: α=0.40 < 0.5, Cm=$12 → qualifies
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'spring_min_weight_energy', 'thermal_min_cost'],
    application: 'Pressure vessels and ballistic panels where higher strength glass is justified.',
  },
  {
    name: 'Kevlar 49/Epoxy (UD)',
    E1: 76, E2: 5.5, G12: 2.3, rho: 1380, sigma_f: 1400, Cm: 35,
    alpha: 0.04, kappa: 0.0, Cp: 1420,
    // thermal_min_cost: α=0.04 (exceptional!), Cm=$35 → strong qualifier
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'thermal_min_cost'],
    application: 'Lightweight ballistic and pressure vessel applications; excellent tensile specific strength and outstanding thermal insulation.',
  },
  {
    name: 'M55J/Cyanate Ester (UD)',
    E1: 324, E2: 6.8, G12: 4.2, rho: 1630, sigma_f: 1700, Cm: 350,
    alpha: 0.50, kappa: 0.10, Cp: 850,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'Satellite and space structures requiring extremely high axial stiffness with low CTE.',
  },
  {
    name: 'CFRP/PEEK (UD)',
    E1: 135, E2: 10, G12: 5.1, rho: 1600, sigma_f: 2070, Cm: 200,
    alpha: 0.70, kappa: 0.05, Cp: 1050,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Thermoplastic CFRP for aerostructures requiring damage tolerance and out-of-autoclave repairability.',
  },
  {
    name: 'Flax/Bio-epoxy (UD)',
    E1: 28, E2: 7, G12: 3.0, rho: 1300, sigma_f: 300, Cm: 4,
    alpha: 0.23, kappa: 0.0, Cp: 1300,
    // thermal_min_cost: α=0.23, Cm=$4 → good qualifier
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Sustainable bio-composite for non-structural panels with good damping and low cost.',
  },
  {
    name: 'Boron/Epoxy (UD)',
    E1: 201, E2: 21.7, G12: 5.4, rho: 2000, sigma_f: 1550, Cm: 900,
    alpha: 0.30, kappa: 0.0, Cp: 750,
    // thermal_min_cost: α=0.30 good BUT Cm=$900 → fails cost criterion, removed
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'column_min_cost_buckling'],
    application: 'High-stiffness aerospace skins and stiffeners where axial modulus is critical.',
  },
  {
    name: 'Carbon/Aluminium MMC (UD)',
    E1: 160, E2: 90, G12: 40, rho: 2550, sigma_f: 900, Cm: 600,
    alpha: 120, kappa: 10, Cp: 750,
    // thermal_min_cost REMOVED: α=120 W/m·K — this is a thermal CONDUCTOR
    // em_max_field: kappa=10 MS/m → qualifies
    tags: ['em_max_field', 'tie_min_weight_stiffness'],
    application: 'Metal-matrix composite for thermal management and high-stiffness space structures.',
  },
  {
    name: 'SiC/SiC Ceramic Composite',
    E1: 200, E2: 200, G12: 83, rho: 2500, sigma_f: 300, Cm: 1500,
    alpha: 20, kappa: 0.0, Cp: 750,
    // thermal_min_cost REMOVED: α=20 W/m·K — thermal conductor, not insulator
    tags: ['beam_min_weight_stiffness'],
    application: 'Ceramic matrix composite for ultra-high-temperature turbine and re-entry applications.',
  },
  {
    name: 'Copper/CFRP Hybrid',
    E1: 90, E2: 15, G12: 6, rho: 3000, sigma_f: 700, Cm: 120,
    alpha: 50, kappa: 25, Cp: 600,
    // em_max_field: kappa=25 MS/m (copper-level) → strong qualifier
    tags: ['em_max_field'],
    application: 'Electromagnet coil windings requiring high electrical conductivity with structural stiffness.',
  },
  // ── NEW MATERIALS ────────────────────────────────────────
  {
    name: 'T800H/3900-2 Carbon/Epoxy (UD)',
    E1: 157, E2: 9.0, G12: 5.0, rho: 1560, sigma_f: 2650, Cm: 110,
    alpha: 0.85, kappa: 0.06, Cp: 910,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy', 'beam_min_cost_stiffness'],
    application: 'Boeing/Airbus fuselage skins; excellent fatigue resistance and high compressive strength.',
  },
  {
    name: 'T1000G/epoxy (UD)',
    E1: 170, E2: 8.0, G12: 4.5, rho: 1550, sigma_f: 3040, Cm: 180,
    alpha: 0.82, kappa: 0.06, Cp: 900,
    tags: ['beam_min_weight_strength', 'spring_min_weight_energy', 'beam_min_weight_stiffness'],
    application: 'Highest-tensile-strength Toray fibre; used in pressure vessels and sporting goods.',
  },
  {
    name: 'MR60H/epoxy (UD)',
    E1: 155, E2: 9.5, G12: 5.2, rho: 1550, sigma_f: 2900, Cm: 95,
    alpha: 0.83, kappa: 0.05, Cp: 905,
    tags: ['beam_min_weight_strength', 'beam_min_weight_stiffness', 'spring_min_weight_energy'],
    application: 'Cost-competitive high-strength CFRP for automotive and industrial structures.',
  },
  {
    name: 'IM6/epoxy (UD)',
    E1: 148, E2: 10.3, G12: 5.5, rho: 1560, sigma_f: 2480, Cm: 90,
    alpha: 0.85, kappa: 0.05, Cp: 910,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'beam_min_cost_stiffness'],
    application: 'Intermediate-modulus fibre widely used in defence and commercial aerostructures.',
  },
  {
    name: 'Pitch CF (K13D)/Cyanate Ester (UD)',
    E1: 900, E2: 5.5, G12: 3.5, rho: 2100, sigma_f: 700, Cm: 600,
    alpha: 300, kappa: 0.15, Cp: 720,
    // thermal_min_cost REMOVED: α=300 W/m·K — ultra-high thermal CONDUCTOR (used as thermal straps!)
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'Ultra-high-modulus pitch fibre for spacecraft dimensionally stable structures and thermal straps.',
  },
  {
    name: 'Basalt Fibre/Epoxy (UD)',
    E1: 89, E2: 13, G12: 3.8, rho: 2630, sigma_f: 1900, Cm: 6,
    alpha: 0.65, kappa: 0.0, Cp: 840,
    // thermal_min_cost: α=0.65 slightly above threshold → excluded
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling'],
    application: 'Low-cost volcanic-rock fibre; good chemical resistance for civil and marine structures.',
  },
  {
    name: 'Natural Jute/Epoxy (UD)',
    E1: 22, E2: 3.5, G12: 1.5, rho: 1200, sigma_f: 180, Cm: 2,
    alpha: 0.17, kappa: 0.0, Cp: 1360,
    // thermal_min_cost: α=0.17, Cm=$2 → excellent qualifier
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Ultra-low-cost bio-composite for packaging, interior panels, and developing-world applications.',
  },
  {
    name: 'Hemp/Bio-resin (UD)',
    E1: 35, E2: 8, G12: 2.5, rho: 1250, sigma_f: 550, Cm: 3,
    alpha: 0.20, kappa: 0.0, Cp: 1500,
    // thermal_min_cost: α=0.20, Cm=$3 → excellent qualifier
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Renewable hemp fibre composite for sustainable structural and acoustic panels.',
  },
  {
    name: 'Woven Carbon/Epoxy (Plain)',
    E1: 70, E2: 70, G12: 5.0, rho: 1550, sigma_f: 900, Cm: 85,
    alpha: 0.75, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_cost_stiffness'],
    application: 'Balanced woven CFRP for quasi-isotropic panels and cosmetic/structural components.',
  },
  {
    name: 'Woven E-Glass/Epoxy (Plain)',
    E1: 24, E2: 24, G12: 4.5, rho: 1900, sigma_f: 440, Cm: 6,
    alpha: 0.30, kappa: 0.0, Cp: 840,
    // thermal_min_cost: α=0.30, Cm=$6 → qualifies
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Low-cost balanced glass cloth laminate for boat hulls, tooling, and general purpose panels.',
  },
  {
    name: 'Carbon/BMI (UD)',
    E1: 145, E2: 10.5, G12: 5.3, rho: 1590, sigma_f: 1900, Cm: 160,
    alpha: 0.80, kappa: 0.05, Cp: 880,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Bismaleimide matrix CFRP for hot structures (engine nacelles, military aircraft) up to 200 °C.',
  },
  {
    name: 'Carbon/Phenolic (UD)',
    E1: 130, E2: 9.0, G12: 4.8, rho: 1560, sigma_f: 1400, Cm: 55,
    alpha: 0.60, kappa: 0.04, Cp: 1100,
    // thermal_min_cost REMOVED: α=0.60 above threshold, Cm=$55 — ablative structural material
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Ablative and high-temperature structural composite for rocket nozzles and re-entry heat shields.',
  },
  {
    name: 'UHMWPE/Epoxy (Dyneema UD)',
    E1: 100, E2: 3.5, G12: 1.0, rho: 970, sigma_f: 2400, Cm: 50,
    alpha: 0.25, kappa: 0.0, Cp: 1900,
    // thermal_min_cost: α=0.25, Cm=$50, ρ=970 (lightest!) → good qualifier
    tags: ['beam_min_weight_strength', 'tie_min_weight_stiffness', 'thermal_min_cost'],
    application: 'Ultra-lightweight ballistic armour and soft body armour; extremely high specific strength.',
  },
  {
    name: 'Zylon (PBO)/Epoxy (UD)',
    E1: 180, E2: 4.0, G12: 2.2, rho: 1560, sigma_f: 3700, Cm: 400,
    alpha: 0.06, kappa: 0.0, Cp: 1200,
    // thermal_min_cost: α=0.06 excellent, BUT Cm=$400 → fails cost criterion
    tags: ['beam_min_weight_strength', 'beam_min_weight_stiffness', 'spring_min_weight_energy'],
    application: 'Highest-strength organic fibre for pressure vessels, racing, and ballistic applications.',
  },
  {
    name: 'Alumina/Epoxy (UD)',
    E1: 210, E2: 210, G12: 80, rho: 3900, sigma_f: 250, Cm: 40,
    alpha: 30, kappa: 0.0, Cp: 880,
    // thermal_min_cost REMOVED: α=30 W/m·K — thermal conductor
    tags: ['beam_min_weight_stiffness'],
    application: 'Ceramic fibre reinforced composite for high-temperature and wear-resistant applications.',
  },
  {
    name: 'Titanium/CFRP Hybrid Laminate',
    E1: 148, E2: 12, G12: 6.5, rho: 2400, sigma_f: 1800, Cm: 250,
    alpha: 8, kappa: 0.5, Cp: 700,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'GLARE-style metal-fibre hybrid for impact-tolerant fuselage panels and leading edges.',
  },
  {
    name: 'Aluminium/CFRP ARALL Hybrid',
    E1: 66, E2: 66, G12: 25, rho: 2310, sigma_f: 620, Cm: 90,
    alpha: 60, kappa: 8, Cp: 900,
    // em_max_field: kappa=8 MS/m → qualifies
    // thermal_min_cost REMOVED: α=60 W/m·K — conductor
    tags: ['beam_min_cost_stiffness', 'tie_min_weight_stiffness', 'em_max_field'],
    application: 'Aramid-reinforced aluminium laminate for fuselage skins with superior fatigue crack retardation.',
  },
  {
    name: 'Nextel 610/Alumina CMC',
    E1: 230, E2: 230, G12: 90, rho: 3800, sigma_f: 350, Cm: 2000,
    alpha: 15, kappa: 0.0, Cp: 880,
    // thermal_min_cost REMOVED: α=15 W/m·K — conductor; Cm=$2000 fails both criteria
    tags: [],
    application: 'Oxide ceramic matrix composite for sustained service above 1000 °C in turbine liners.',
  },
  {
    name: 'Carbon Nanotube/Epoxy (SWCNT, 5 wt%)',
    E1: 190, E2: 12, G12: 6.0, rho: 1400, sigma_f: 2200, Cm: 5000,
    alpha: 1.5, kappa: 0.08, Cp: 950,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Experimental nano-reinforced composite; research-grade stiffness and multifunctional properties.',
  },
  {
    name: 'Graphene Platelet/Epoxy (3 wt%)',
    E1: 155, E2: 10, G12: 5.5, rho: 1450, sigma_f: 1800, Cm: 3000,
    alpha: 2.0, kappa: 0.10, Cp: 980,
    // em_max_field: kappa=0.10 too low; removed
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Graphene nano-composite for multifunctional structures combining stiffness and EMI shielding.',
  },
];

/* ─── RULE-BASED MATERIAL MATCH ENGINE ──────────────────── */

/**
 * Scores each material against the computed laminate context using
 * SCENARIO-AWARE scoring. Each scenario family weights the properties
 * that actually appear in its MSI formula.
 *
 * Thermal:    α (40) + Cm (30) + ρ (20) + tag (10)
 * EM:         κ (50) + Cp (30) + ρ (10) + tag (10)
 * Spring:     σ (35) + σ²/E (30) + low-ρ (25) + tag (10)
 * Structural: E-proximity (30) + tag (20) + ρ-class (20) + orthotropy (15) + σ-demand (15)
 *
 * @param {object} dVals        - D-matrix values from CLT analysis
 * @param {object} indicesM123  - M1/M2/M3 indices including E_eff
 * @param {object} msiCtx       - Active MSI context (label, value, units, rho_eff)
 * @param {number} count        - Number of results to return (default: 5)
 */
window.CLT.fetchMaterialMatch = async function (dVals, indicesM123, msiCtx, count = 5) {
  const E_eff = indicesM123.E_eff || 50;
  const rho_lam = msiCtx?.rho_eff != null ? msiCtx.rho_eff * 1000 : 1600;
  const scenKey = msiCtx ? _guessScenarioKey(msiCtx.label) : '';

  const Dx = parseFloat(dVals.dx) || 1;
  const Dy = parseFloat(dVals.dy) || 1;
  const ortho_lam = Dx / Dy;

  const scored = MATERIAL_DB.map(mat => {
    const score = _scenarioScore(mat, scenKey, { E_eff, rho_lam, ortho_lam, Dx });
    const mat_msi = _computeMatMSI(mat, msiCtx);
    return { ...mat, score: Math.round(score), mat_msi };
  });

  scored.sort((a, b) => b.score - a.score);
  const topN = scored.slice(0, count);

  const benchmarkMSI = msiCtx?.value ?? null;
  const msiUnits = msiCtx?.units || '';

  const materials = topN.map(m => ({
    name: m.name,
    E1_GPa: m.E1,
    E2_GPa: m.E2,
    G12_GPa: m.G12,
    rho_kg_m3: m.rho,
    msi_value: m.mat_msi,
    msi_units: msiUnits,
    vs_benchmark: (benchmarkMSI != null && m.mat_msi != null)
      ? (m.mat_msi >= benchmarkMSI ? 'above' : 'below')
      : 'above',
    application: m.application,
    score: m.score,
  }));

  return _renderMaterialCards(materials, msiCtx);
};

/* ─── SCENARIO SCORING DISPATCHER ───────────────────────── */

/**
 * Master dispatcher — picks a scoring strategy based on the active scenario.
 * Returns a 0–100 score.
 */
function _scenarioScore(mat, scenKey, ctx) {
  switch (scenKey) {
    case 'thermal_min_cost': return _scoreThermal(mat, ctx);
    case 'em_max_field': return _scoreEM(mat, ctx);
    case 'spring_min_weight_energy': return _scoreSpring(mat, ctx);
    default: return _scoreStructural(mat, scenKey, ctx);
  }
}

/**
 * Thermal insulation scorer.
 * Formula: 1 / (α · Cₘ · ρ)  →  want LOW α, LOW Cm, LOW ρ
 */
function _scoreThermal(mat, { rho_lam }) {
  let score = 0;

  // Thermal conductivity (40 pts) — dominant property
  // α ≤ 0.05 W/m·K → full marks; α ≥ 2.0 → zero
  const alpha_norm = Math.min(mat.alpha / 2.0, 1.0);
  score += 40 * (1 - alpha_norm);

  // Cost (30 pts) — Cm in formula denominator, lower is better
  // Cm ≤ $5/kg → full marks; $500+ → zero
  const cm_norm = Math.min(mat.Cm / 500, 1.0);
  score += 30 * (1 - cm_norm);

  // Density (20 pts) — lower is better
  // ρ ≤ 1000 kg/m³ → full marks; 3500+ → zero
  const rho_norm = Math.min(mat.rho / 3500, 1.0);
  score += 20 * (1 - rho_norm);

  // Scenario tag bonus (10 pts)
  if (mat.tags.includes('thermal_min_cost')) score += 10;

  return score;
}

/**
 * Electromagnet scorer.
 * Formula: κ · Cp · ρ  →  want HIGH κ, HIGH Cp, HIGH ρ
 */
function _scoreEM(mat) {
  let score = 0;

  // Electrical conductivity (50 pts) — dominant property
  // κ = 25 MS/m (copper-level) → full marks; 0 → zero
  const kappa_norm = Math.min(mat.kappa / 25, 1.0);
  score += 50 * kappa_norm;

  // Specific heat (30 pts) — higher is better
  const cp_norm = Math.min(mat.Cp / 2000, 1.0);
  score += 30 * cp_norm;

  // Density (10 pts) — higher gives more volumetric heat capacity
  const rho_norm = Math.min(mat.rho / 5000, 1.0);
  score += 10 * rho_norm;

  // Tag bonus (10 pts)
  if (mat.tags.includes('em_max_field')) score += 10;

  return score;
}

/**
 * Spring / energy storage scorer.
 * Formula: σ² / (E · ρ)  →  want HIGH σ, LOW E (relative to σ), LOW ρ
 */
function _scoreSpring(mat) {
  let score = 0;

  // High strength (35 pts)
  const sig_norm = Math.min(mat.sigma_f / 4000, 1.0);
  score += 35 * sig_norm;

  // High σ²/E ratio (30 pts) — the actual spring index numerator/denominator
  // T1000G: 3040² / 170 ≈ 54,400 MPa²/GPa → use as reference ceiling
  const ratio = mat.sigma_f > 0 ? (mat.sigma_f * mat.sigma_f) / Math.max(mat.E1, 1) : 0;
  const ratio_norm = Math.min(ratio / 55000, 1.0);
  score += 30 * ratio_norm;

  // Low density (25 pts)
  const rho_norm = Math.min(mat.rho / 3000, 1.0);
  score += 25 * (1 - rho_norm);

  // Tag bonus (10 pts)
  if (mat.tags.includes('spring_min_weight_energy')) score += 10;

  return score;
}

/**
 * Structural scorer — stiffness / strength / cost variants.
 * Uses E-proximity, density class, orthotropy, and strength demand.
 *
 * FIXED: sigma_need now uses a properly scaled log10(D11) mapping
 * instead of the original near-zero heuristic.
 */
function _scoreStructural(mat, scenKey, { E_eff, rho_lam, ortho_lam, Dx }) {
  let score = 0;

  // E₁ proximity (30 pts) — gaussian falloff, ±50% tolerance
  const eRatio = Math.abs(mat.E1 - E_eff) / Math.max(E_eff, 1);
  score += 30 * Math.max(0, 1 - eRatio / 0.5);

  // Scenario tag (20 pts)
  if (scenKey && mat.tags.includes(scenKey)) score += 20;

  // Density class (20 pts) — ±30% of laminate rho
  const rhoRatio = Math.abs(mat.rho - rho_lam) / rho_lam;
  score += 20 * Math.max(0, 1 - rhoRatio / 0.3);

  // Orthotropy match (15 pts) — E1/E2 vs Dx/Dy
  const mat_ortho = mat.E1 / mat.E2;
  const orthoRatio = Math.abs(mat_ortho - ortho_lam) / Math.max(ortho_lam, 1);
  score += 15 * Math.max(0, 1 - orthoRatio / 2.0);

  // Strength demand (15 pts) — FIXED heuristic
  // D11 in N·m; log10 range: -2 (thin/soft) to ~3 (thick/stiff)
  // Map to 500–3000 MPa strength demand
  const D_log = Math.log10(Math.max(Dx, 0.01));
  const sigma_need = 500 + ((D_log + 2) / 5) * 2500;
  const sigRatio = Math.abs(mat.sigma_f - sigma_need) / Math.max(sigma_need, 1);
  score += 15 * Math.max(0, 1 - sigRatio / 1.5);

  return score;
}

/* ─── HELPERS ────────────────────────────────────────────── */

/**
 * Compute the scenario MSI for a material in the database.
 * Returns null if inputs aren't available for the formula.
 */
function _computeMatMSI(mat, msiCtx) {
  if (!msiCtx) return null;
  const sc = window.CLT.SCENARIOS[_guessScenarioKey(msiCtx.label)];
  if (!sc) return null;
  try {
    return sc.compute({
      E: mat.E1,
      sigma: mat.sigma_f,
      rho: mat.rho / 1000,   // kg/m³ → g/cm³
      Cm: mat.Cm,
      alpha: mat.alpha,
      kappa: mat.kappa,
      Cp: mat.Cp,
    });
  } catch (_) { return null; }
}

/**
 * Map scenario label back to its key for tag matching.
 */
function _guessScenarioKey(label) {
  if (!label) return '';
  for (const [key, sc] of Object.entries(window.CLT.SCENARIOS)) {
    if (sc.label === label) return key;
  }
  return '';
}

/**
 * Renders material objects as structured HTML cards.
 * (Identical signature to the original so app.js needs zero changes.)
 */
function _renderMaterialCards(materials, msiCtx) {
  const msiUnits = msiCtx?.units || '';

  return materials.map((m, i) => {
    const above = (m.vs_benchmark || '').toLowerCase() === 'above';
    const badgeCls = above ? 'mat-badge--above' : 'mat-badge--below';
    const badgeTxt = above ? '↑ Above benchmark' : '↓ Below benchmark';

    const msiDisplay = (m.msi_value != null && isFinite(m.msi_value))
      ? Number(m.msi_value).toFixed(3)
      : '—';

    const scoreDisplay = m.score != null ? `${m.score}% match` : '';

    const props = [
      { label: 'E₁', value: m.E1_GPa != null ? `${m.E1_GPa} GPa` : '—' },
      { label: 'E₂', value: m.E2_GPa != null ? `${m.E2_GPa} GPa` : '—' },
      { label: 'G₁₂', value: m.G12_GPa != null ? `${m.G12_GPa} GPa` : '—' },
      { label: 'ρ', value: m.rho_kg_m3 != null ? `${m.rho_kg_m3} kg/m³` : '—' },
    ];

    const propsHTML = props.map(p =>
      `<div class="mat-prop">
        <span class="mat-prop-label">${p.label}</span>
        <span class="mat-prop-value">${p.value}</span>
      </div>`
    ).join('');

    return `
    <div class="mat-card" style="--card-index:${i}">
      <div class="mat-card-header">
        <div class="mat-name-row">
          <span class="mat-index">${i + 1}</span>
          <span class="mat-name">${m.name || 'Unknown Material'}</span>
        </div>
        <div style="display:flex;flex-direction:column;align-items:flex-end;gap:4px">
          <span class="mat-badge ${badgeCls}">${badgeTxt}</span>
          ${scoreDisplay ? `<span style="font-size:11px;opacity:0.6">${scoreDisplay}</span>` : ''}
        </div>
      </div>
      <div class="mat-props-grid">${propsHTML}</div>
      <div class="mat-msi-row">
        <span class="mat-msi-label">MSI</span>
        <span class="mat-msi-value">${msiDisplay}</span>
        <span class="mat-msi-units">${msiUnits}</span>
      </div>
      <p class="mat-application">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"
             stroke-width="1.8" stroke-linecap="round" width="11" height="11">
          <circle cx="12" cy="12" r="10"/>
          <line x1="12" y1="8" x2="12" y2="12"/>
          <line x1="12" y1="16" x2="12.01" y2="16"/>
        </svg>
        ${m.application || ''}
      </p>
    </div>`;
  }).join('');
}