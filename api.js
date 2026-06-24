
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
  // ══ EXPANSION PACK A: High-modulus UD CFRP (fills tie_min_weight_stiffness gap) ══
  {
    name: 'M40J/Epoxy (UD)',
    E1: 377, E2: 6.3, G12: 4.2, rho: 1610, sigma_f: 1720, Cm: 280,
    alpha: 0.95, kappa: 0.09, Cp: 860,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'High-modulus Toray fibre; spacecraft booms, telescope mirror mounts, and antenna structures.',
  },
  {
    name: 'M46J/Epoxy (UD)',
    E1: 436, E2: 5.8, G12: 3.9, rho: 1620, sigma_f: 1570, Cm: 400,
    alpha: 1.0, kappa: 0.10, Cp: 850,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'Very-high-modulus carbon fibre for dimensionally stable space structures and LIDAR mounts.',
  },
  {
    name: 'M60J/Epoxy (UD)',
    E1: 588, E2: 5.4, G12: 3.7, rho: 1630, sigma_f: 1470, Cm: 550,
    alpha: 1.1, kappa: 0.11, Cp: 840,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'Ultra-high-modulus PAN fibre; precision optical bench structures requiring near-zero CTE.',
  },
  {
    name: 'T800S/3900-2B Carbon/Epoxy (UD)',
    E1: 161, E2: 8.5, G12: 4.9, rho: 1560, sigma_f: 2740, Cm: 115,
    alpha: 0.84, kappa: 0.06, Cp: 910,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Toray high-strength IM fibre; Airbus A350 wing stringers and fuselage frames.',
  },
  {
    name: 'IMS65/Epoxy (UD)',
    E1: 160, E2: 8.0, G12: 4.6, rho: 1540, sigma_f: 3040, Cm: 130,
    alpha: 0.82, kappa: 0.06, Cp: 905,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'SGL Carbon intermediate-modulus fibre; motorsport monocoques and high-end pressure vessels.',
  },
  {
    name: 'TR50S/Epoxy (UD)',
    E1: 135, E2: 9.5, G12: 5.0, rho: 1580, sigma_f: 2550, Cm: 68,
    alpha: 0.80, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'beam_min_cost_stiffness'],
    application: 'Mitsubishi standard-modulus high-tensile fibre; wind energy spar caps and civil bridges.',
  },
  {
    name: 'AS7/8552 Carbon/Epoxy (UD)',
    E1: 138, E2: 9.7, G12: 5.1, rho: 1580, sigma_f: 2137, Cm: 75,
    alpha: 0.82, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'beam_min_cost_stiffness', 'column_min_cost_buckling'],
    application: 'Cost-optimised standard-modulus CFRP for commercial aircraft secondary and primary structures.',
  },

  // ══ EXPANSION PACK B: Cost-optimised structural (fills beam_min_cost_strength + column gap) ══
  {
    name: 'CFRP/Polyamide-6 Thermoplastic (UD)',
    E1: 130, E2: 9.0, G12: 4.8, rho: 1560, sigma_f: 1950, Cm: 60,
    alpha: 0.75, kappa: 0.05, Cp: 1100,
    tags: ['beam_min_weight_stiffness', 'beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling'],
    application: 'Press-consolidatable thermoplastic CFRP; automotive structural inserts with recyclability.',
  },
  {
    name: 'CFRP/Polypropylene Thermoplastic (UD)',
    E1: 110, E2: 8.0, G12: 4.0, rho: 1440, sigma_f: 1600, Cm: 30,
    alpha: 0.60, kappa: 0.04, Cp: 1300,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling'],
    application: 'Low-cost stampable CFRTP for high-volume automotive underbody and bracket applications.',
  },
  {
    name: 'E-Glass/Polyester (UD)',
    E1: 40, E2: 10, G12: 3.5, rho: 1900, sigma_f: 700, Cm: 3,
    alpha: 0.30, kappa: 0.0, Cp: 840,
    // thermal: α=0.30 < 0.5, Cm=$3 → qualifies
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Cheapest structural composite; mass-market boat hulls, storage tanks, and building panels.',
  },
  {
    name: 'Recycled CFRP/Epoxy (UD)',
    E1: 70, E2: 7.0, G12: 3.8, rho: 1500, sigma_f: 900, Cm: 25,
    alpha: 0.65, kappa: 0.04, Cp: 900,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling'],
    application: 'Pyrolysis-recovered carbon fibre; sustainable secondary structures and automotive panels.',
  },
  {
    name: 'Pultruded CFRP Rod/Epoxy',
    E1: 150, E2: 9.0, G12: 5.0, rho: 1570, sigma_f: 2000, Cm: 50,
    alpha: 0.80, kappa: 0.05, Cp: 900,
    tags: ['tie_min_weight_stiffness', 'beam_min_cost_stiffness', 'column_min_cost_buckling'],
    application: 'Continuous pultrusion process CFRP rod for cable-stayed bridges and stay cables.',
  },
  {
    name: 'Bamboo/Epoxy Natural Composite',
    E1: 18, E2: 5.0, G12: 1.8, rho: 900, sigma_f: 280, Cm: 1,
    alpha: 0.15, kappa: 0.0, Cp: 1500,
    // thermal: α=0.15 excellent, Cm=$1 → strong qualifier
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Renewable bamboo composite for developing-world construction and low-load structural panels.',
  },
  {
    name: 'Sisal/Polyester (UD)',
    E1: 14, E2: 4.0, G12: 1.5, rho: 1150, sigma_f: 200, Cm: 1,
    alpha: 0.12, kappa: 0.0, Cp: 1400,
    // thermal: α=0.12, Cm=$1 → excellent qualifier
    tags: ['beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Ultra-low-cost natural fibre for agricultural machinery guards and thermal insulation panels.',
  },

  // ══ EXPANSION PACK C: Thermal insulators (fills thermal_min_cost gap to 12+) ══
  {
    name: 'Aerogel/Glass Fibre Composite',
    E1: 0.5, E2: 0.5, G12: 0.2, rho: 200, sigma_f: 8, Cm: 180,
    alpha: 0.015, kappa: 0.0, Cp: 840,
    // thermal: α=0.015 (world-class insulator!), Cm=$180 → just qualifies
    tags: ['thermal_min_cost'],
    application: 'Silica aerogel blanket; cryogenic pipe insulation, building envelope, and space thermal control.',
  },
  {
    name: 'Polyurethane Foam/Glass Fibre Sandwich',
    E1: 2.5, E2: 2.5, G12: 1.0, rho: 80, sigma_f: 15, Cm: 8,
    alpha: 0.03, kappa: 0.0, Cp: 1400,
    // thermal: α=0.03 excellent, Cm=$8, ρ=80 (ultra-light) → top thermal qualifier
    tags: ['thermal_min_cost'],
    application: 'Structural insulated panel for cold-chain logistics, refrigerated vehicles, and building walls.',
  },
  {
    name: 'Cork/Epoxy Composite',
    E1: 0.8, E2: 0.8, G12: 0.3, rho: 250, sigma_f: 5, Cm: 6,
    alpha: 0.04, kappa: 0.0, Cp: 1900,
    // thermal: α=0.04 excellent, Cm=$6 → qualifies
    tags: ['thermal_min_cost'],
    application: 'Natural cork composite for vibration-damping thermal insulation in aerospace fairings and flooring.',
  },
  {
    name: 'Rock Wool/Phenolic Composite',
    E1: 1.5, E2: 1.5, G12: 0.5, rho: 120, sigma_f: 12, Cm: 5,
    alpha: 0.035, kappa: 0.0, Cp: 840,
    // thermal: α=0.035 excellent, Cm=$5 → qualifies
    tags: ['thermal_min_cost'],
    application: 'Mineral wool fire-resistant insulation panel for industrial furnaces and building fire barriers.',
  },
  {
    name: 'Syntactic Foam/Epoxy (Hollow Glass)',
    E1: 6.0, E2: 6.0, G12: 2.2, rho: 600, sigma_f: 80, Cm: 20,
    alpha: 0.12, kappa: 0.0, Cp: 1050,
    // thermal: α=0.12, Cm=$20 → qualifies
    tags: ['thermal_min_cost', 'beam_min_cost_stiffness'],
    application: 'Syntactic foam for deep-sea buoyancy modules and thermal insulation in subsea pipelines.',
  },

  // ══ EXPANSION PACK D: Electromagnet conductors (fills em_max_field to 8+) ══
  {
    name: 'Pure Copper Wire/Epoxy Laminate',
    E1: 120, E2: 120, G12: 45, rho: 8900, sigma_f: 200, Cm: 10,
    alpha: 390, kappa: 58, Cp: 385,
    // em: kappa=58 MS/m (pure copper) → maximum qualifier
    tags: ['em_max_field'],
    application: 'Copper-wound coil laminate for conventional electromagnets and MRI gradient coil bobbins.',
  },
  {
    name: 'Silver/Epoxy Conductor Composite',
    E1: 76, E2: 76, G12: 28, rho: 10500, sigma_f: 170, Cm: 800,
    alpha: 430, kappa: 62, Cp: 235,
    // em: kappa=62 MS/m (highest conductor) → top qualifier
    tags: ['em_max_field'],
    application: 'Silver paste composite for high-frequency RF coils and precision electrical contacts.',
  },
  {
    name: 'Aluminium/Glass Fibre Hybrid (GLARE)',
    E1: 66, E2: 66, G12: 25, rho: 2310, sigma_f: 620, Cm: 90,
    alpha: 60, kappa: 8, Cp: 900,
    // em: kappa=8 MS/m → qualifies
    tags: ['em_max_field', 'beam_min_cost_stiffness', 'column_min_cost_buckling'],
    application: 'GLARE fibre-metal laminate for fuselage skins with superior fatigue and lightning-strike resistance.',
  },
  {
    name: 'Beryllium/CFRP Hybrid',
    E1: 295, E2: 30, G12: 15, rho: 2100, sigma_f: 450, Cm: 1200,
    alpha: 200, kappa: 22, Cp: 1820,
    // em: kappa=22 MS/m → qualifies
    tags: ['em_max_field', 'tie_min_weight_stiffness'],
    application: 'Beryllium hybrid for precision aerospace mirrors and radiation-transparent structural components.',
  },
  {
    name: 'CFRP/Copper Foil Hybrid (EMI)',
    E1: 90, E2: 15, G12: 6, rho: 3000, sigma_f: 700, Cm: 120,
    alpha: 50, kappa: 25, Cp: 600,
    // em: kappa=25 MS/m (copper-level) → strong qualifier
    tags: ['em_max_field'],
    application: 'Carbon/copper hybrid for electromagnet coil windings needing both conductivity and structural rigidity.',
  },

  // ══ EXPANSION PACK E: Spring / energy storage (fills spring gap) ══
  {
    name: 'Zylon PBO/Epoxy (UD)',
    E1: 180, E2: 4.0, G12: 2.2, rho: 1560, sigma_f: 3700, Cm: 400,
    alpha: 0.06, kappa: 0.0, Cp: 1200,
    tags: ['beam_min_weight_strength', 'beam_min_weight_stiffness', 'spring_min_weight_energy'],
    application: 'Highest-strength organic fibre; pressure vessels, racing chassis, and ballistic applications.',
  },
  {
    name: 'Dyneema SK75/Epoxy (UHMWPE UD)',
    E1: 105, E2: 3.5, G12: 1.0, rho: 970, sigma_f: 2500, Cm: 50,
    alpha: 0.25, kappa: 0.0, Cp: 1900,
    // thermal: α=0.25 < 0.5, Cm=$50 → qualifies
    tags: ['beam_min_weight_strength', 'spring_min_weight_energy', 'thermal_min_cost'],
    application: 'Ultra-light UHMWPE fibre; soft body armour, cut-resistant structural panels, and sailboat rigging.',
  },
  {
    name: 'T1000G/Epoxy (UD)',
    E1: 170, E2: 8.0, G12: 4.5, rho: 1550, sigma_f: 3040, Cm: 180,
    alpha: 0.82, kappa: 0.06, Cp: 900,
    tags: ['beam_min_weight_strength', 'spring_min_weight_energy', 'beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'Highest tensile strength Toray fibre; Type V pressure vessels and sporting goods spars.',
  },
  {
    name: 'Titanium Wire/CFRP Spring Hybrid',
    E1: 115, E2: 12, G12: 6.0, rho: 2800, sigma_f: 1400, Cm: 200,
    alpha: 7, kappa: 0.5, Cp: 700,
    tags: ['spring_min_weight_energy', 'beam_min_weight_strength'],
    application: 'Titanium-CFRP hybrid leaf spring for automotive suspension with fatigue-resistant energy storage.',
  },
  {
    name: 'S-Glass/Epoxy High-Strength (UD)',
    E1: 60, E2: 16, G12: 8, rho: 1980, sigma_f: 2000, Cm: 15,
    alpha: 0.40, kappa: 0.0, Cp: 840,
    // thermal: α=0.40 < 0.5, Cm=$15 → qualifies
    tags: ['spring_min_weight_energy', 'beam_min_cost_strength', 'beam_min_cost_stiffness', 'thermal_min_cost'],
    application: 'High-strength S-glass for filament-wound pressure vessels, flexural springs, and sports equipment.',
  },
  {
    name: 'Carbon/Epoxy Spread-Tow Thin-Ply (UD)',
    E1: 148, E2: 9.5, G12: 5.2, rho: 1550, sigma_f: 2800, Cm: 140,
    alpha: 0.85, kappa: 0.06, Cp: 910,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy', 'tie_min_weight_stiffness'],
    application: 'Thin-ply CFRP with suppressed micro-cracking; high fatigue life for racing wings and UAV spars.',
  },

  // ══ EXPANSION PACK F: Advanced Synthetics and Metal Matrices ══
  {
    name: 'Graphene Aerogel/Epoxy',
    E1: 0.1, E2: 0.1, G12: 0.05, rho: 50, sigma_f: 2, Cm: 1500,
    alpha: 0.005, kappa: 1.0, Cp: 800,
    tags: ['thermal_min_cost'],
    application: 'Ultra-lightweight thermal insulator and conductive matrix for advanced aerospace applications.',
  },
  {
    name: 'Boron Nitride Nanotube/Polymer (BNNT-P)',
    E1: 180, E2: 15, G12: 8, rho: 1400, sigma_f: 2300, Cm: 8000,
    alpha: 150, kappa: 0.0, Cp: 850,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'High thermal conductivity with electrical insulation; structural components for satellites.',
  },
  {
    name: 'Magnesium/Silicon Carbide MMC (UD)',
    E1: 110, E2: 110, G12: 45, rho: 2000, sigma_f: 500, Cm: 200,
    alpha: 80, kappa: 12, Cp: 1000,
    tags: ['beam_min_weight_stiffness', 'em_max_field'],
    application: 'Lightweight metal matrix composite for space structures needing thermal management and stiffness.',
  },
  {
    name: 'Tungsten/Copper Composite (W-Cu)',
    E1: 280, E2: 280, G12: 110, rho: 15000, sigma_f: 800, Cm: 150,
    alpha: 200, kappa: 30, Cp: 200,
    tags: ['em_max_field'],
    application: 'High-density, highly conductive composite for heat sinks, electrical contacts, and radiation shielding.',
  },
  {
    name: 'Quartz/Cyanate Ester (UD)',
    E1: 30, E2: 10, G12: 4, rho: 1750, sigma_f: 1200, Cm: 180,
    alpha: 0.25, kappa: 0.0, Cp: 800,
    tags: ['beam_min_cost_stiffness', 'thermal_min_cost'],
    application: 'Low dielectric constant radome structural material with good high-temperature stability.',
  },

  // ══ EXPANSION PACK G: Novel Bio-Composites ══
  {
    name: 'Mycelium/Hemp Core Sandwich Panel',
    E1: 1.2, E2: 1.2, G12: 0.5, rho: 180, sigma_f: 4, Cm: 2,
    alpha: 0.06, kappa: 0.0, Cp: 1600,
    tags: ['thermal_min_cost'],
    application: 'Ultra-low-cost, fully biodegradable structural and acoustic insulation panel for green building.',
  },
  {
    name: 'Spider Silk/Protein Matrix (UD)',
    E1: 20, E2: 2, G12: 1, rho: 1300, sigma_f: 1100, Cm: 10000,
    alpha: 0.2, kappa: 0.0, Cp: 1400,
    tags: ['spring_min_weight_energy', 'beam_min_weight_strength'],
    application: 'Incredible energy absorption and toughness; advanced impact-resistant panels and sutures.',
  },

  // ══ EXPANSION: High-Performance UD CFRP Variants ══
  {
    name: 'T700SC/LY556 Carbon/Epoxy (UD)',
    E1: 125, E2: 8.0, G12: 4.0, rho: 1540, sigma_f: 2400, Cm: 48,
    alpha: 0.78, kappa: 0.05, Cp: 920,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'beam_min_cost_stiffness', 'spring_min_weight_energy'],
    application: 'Cost-efficient Toray T700SC with hot-cure epoxy; wind turbine spar caps and drone frames.',
  },
  {
    name: 'T300/914 Carbon/Epoxy (UD)',
    E1: 130, E2: 10.0, G12: 5.5, rho: 1580, sigma_f: 1450, Cm: 75,
    alpha: 0.85, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_cost_stiffness'],
    application: 'Hexcel 914 toughened epoxy system; legacy military aircraft repair patches and wing skins.',
  },
  {
    name: 'HTS40/Epoxy (UD)',
    E1: 120, E2: 8.5, G12: 4.5, rho: 1530, sigma_f: 2300, Cm: 55,
    alpha: 0.8, kappa: 0.05, Cp: 910,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'beam_min_cost_stiffness'],
    application: 'Toho Tenax HTS40; automotive structural components and industrial pressure vessels.',
  },
  {
    name: 'STS40/Epoxy (UD)',
    E1: 110, E2: 8.0, G12: 4.2, rho: 1520, sigma_f: 2100, Cm: 45,
    alpha: 0.78, kappa: 0.05, Cp: 910,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'beam_min_cost_stiffness', 'beam_min_cost_strength'],
    application: 'Teijin standard-modulus fibre for cost-effective industrial CFRP applications.',
  },
  {
    name: 'T1100G/Epoxy (UD)',
    E1: 175, E2: 8.5, G12: 4.8, rho: 1560, sigma_f: 3200, Cm: 220,
    alpha: 0.84, kappa: 0.06, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Toray next-gen fibre exceeding T1000G; advanced aerospace primary structures.',
  },
  {
    name: 'M55J/Epoxy (UD)',
    E1: 340, E2: 6.0, G12: 4.0, rho: 1620, sigma_f: 1650, Cm: 320,
    alpha: 0.98, kappa: 0.1, Cp: 850,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'Toray high-modulus fibre for satellite antenna reflectors and telescope booms.',
  },
  {
    name: 'T800H/Epoxy Toughened (UD)',
    E1: 155, E2: 9.5, G12: 5.2, rho: 1560, sigma_f: 2600, Cm: 105,
    alpha: 0.83, kappa: 0.06, Cp: 910,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Toray T800H with toughened resin for damage-tolerant fuselage panels and wing boxes.',
  },
  {
    name: 'IM10/Epoxy (UD)',
    E1: 172, E2: 9.0, G12: 5.0, rho: 1570, sigma_f: 2900, Cm: 200,
    alpha: 0.88, kappa: 0.06, Cp: 905,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Hexcel IM10 ultra-high-strength intermediate-modulus fibre for next-gen aerostructures.',
  },

  // ══ EXPANSION: Woven & Multiaxial CFRP ══
  {
    name: 'Woven Carbon/Epoxy 5HS Satin',
    E1: 68, E2: 68, G12: 5.2, rho: 1560, sigma_f: 880, Cm: 90,
    alpha: 0.76, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_cost_stiffness'],
    application: '5-harness satin CFRP for complex double-curvature aero surfaces and nacelle liners.',
  },
  {
    name: 'Woven Carbon/Epoxy 8HS Satin',
    E1: 72, E2: 72, G12: 5.0, rho: 1555, sigma_f: 860, Cm: 92,
    alpha: 0.75, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_cost_stiffness'],
    application: '8-harness satin weave with excellent drapeability for doubly-curved aerospace panels.',
  },
  {
    name: 'Biaxial NCF Carbon/Epoxy [0/90]',
    E1: 75, E2: 75, G12: 4.8, rho: 1550, sigma_f: 950, Cm: 80,
    alpha: 0.78, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_cost_stiffness'],
    application: 'Non-crimp fabric biaxial CFRP for wind blade shells and marine racing hulls.',
  },
  {
    name: 'Triaxial NCF Carbon/Epoxy [0/±45]',
    E1: 55, E2: 40, G12: 18, rho: 1560, sigma_f: 720, Cm: 85,
    alpha: 0.8, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'beam_min_cost_stiffness'],
    application: 'Triaxial NCF with excellent shear performance for torsion-loaded racing car chassis tubes.',
  },
  {
    name: 'Spread-Tow Carbon/Epoxy Fabric',
    E1: 70, E2: 70, G12: 5.5, rho: 1540, sigma_f: 1000, Cm: 150,
    alpha: 0.8, kappa: 0.05, Cp: 905,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Ultra-thin spread-tow woven fabric for high-performance sporting goods and UAV skins.',
  },

  // ══ EXPANSION: Thermoplastic CFRP ══
  {
    name: 'CF/PEKK Thermoplastic (UD)',
    E1: 137, E2: 9.0, G12: 5.0, rho: 1580, sigma_f: 2050, Cm: 190,
    alpha: 0.72, kappa: 0.05, Cp: 1040,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'PEKK-matrix CFRP for weldable thermoplastic aerostructures and out-of-autoclave processing.',
  },
  {
    name: 'CF/LM-PAEK Thermoplastic (UD)',
    E1: 133, E2: 8.5, G12: 4.8, rho: 1570, sigma_f: 1980, Cm: 170,
    alpha: 0.7, kappa: 0.05, Cp: 1030,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Low-melt PAEK for automated fibre placement thermoplastic fuselage skin panels.',
  },
  {
    name: 'CF/Elium Thermoplastic (UD)',
    E1: 120, E2: 8.0, G12: 4.2, rho: 1500, sigma_f: 1800, Cm: 40,
    alpha: 0.65, kappa: 0.04, Cp: 1100,
    tags: ['beam_min_weight_stiffness', 'beam_min_cost_stiffness', 'beam_min_cost_strength'],
    application: 'Arkema Elium recyclable liquid thermoplastic resin infusion CFRP for wind blades.',
  },

  // ══ EXPANSION: Glass Fibre Variants ══
  {
    name: 'ECR-Glass/Epoxy (UD)',
    E1: 44, E2: 11, G12: 5.0, rho: 2050, sigma_f: 980, Cm: 7,
    alpha: 0.33, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Corrosion-resistant ECR glass for chemical plant ducting and flue gas desulphurisation.',
  },
  {
    name: 'C-Glass/Epoxy (UD)',
    E1: 40, E2: 10, G12: 4.0, rho: 2000, sigma_f: 750, Cm: 5,
    alpha: 0.3, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Chemical-resistant C-glass for acid-resistant pipework and chemical storage liners.',
  },
  {
    name: 'D-Glass/Epoxy (UD)',
    E1: 38, E2: 9, G12: 3.5, rho: 1900, sigma_f: 680, Cm: 8,
    alpha: 0.28, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'thermal_min_cost'],
    application: 'Low-dielectric D-glass for microwave-transparent radomes and PCB laminates.',
  },
  {
    name: 'HiPer-tex Glass/Epoxy (UD)',
    E1: 58, E2: 15, G12: 7.5, rho: 2010, sigma_f: 1900, Cm: 14,
    alpha: 0.39, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'spring_min_weight_energy', 'thermal_min_cost'],
    application: '3B HiPer-tex high-performance glass fibre for wind blade spar caps and leaf springs.',
  },
  {
    name: 'Woven S-Glass/Epoxy Fabric',
    E1: 30, E2: 30, G12: 6.0, rho: 1990, sigma_f: 550, Cm: 14,
    alpha: 0.38, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Woven S-glass fabric for ballistic armour backing and structural boat hull reinforcement.',
  },

  // ══ EXPANSION: Aramid Variants ══
  {
    name: 'Technora/Epoxy (UD)',
    E1: 72, E2: 5.0, G12: 2.2, rho: 1400, sigma_f: 1600, Cm: 42,
    alpha: 0.04, kappa: 0.0, Cp: 1400,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'thermal_min_cost'],
    application: 'Teijin co-polymer aramid with superior chemical and UV resistance for marine structures.',
  },
  {
    name: 'Kevlar 149/Epoxy (UD)',
    E1: 105, E2: 6.0, G12: 2.8, rho: 1400, sigma_f: 1200, Cm: 60,
    alpha: 0.04, kappa: 0.0, Cp: 1420,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'thermal_min_cost'],
    application: 'Highest-modulus aramid fibre for dimensionally stable cable and tension-member applications.',
  },
  {
    name: 'Woven Kevlar/Epoxy Fabric',
    E1: 30, E2: 30, G12: 5.0, rho: 1400, sigma_f: 500, Cm: 38,
    alpha: 0.04, kappa: 0.0, Cp: 1420,
    tags: ['beam_min_weight_strength', 'thermal_min_cost'],
    application: 'Balanced aramid fabric for soft body armour, helmets, and blast containment wraps.',
  },
  {
    name: 'Vectran/Epoxy (UD)',
    E1: 65, E2: 4.0, G12: 2.0, rho: 1400, sigma_f: 1700, Cm: 80,
    alpha: 0.04, kappa: 0.0, Cp: 1100,
    tags: ['beam_min_weight_strength', 'spring_min_weight_energy', 'thermal_min_cost'],
    application: 'Kuraray liquid crystal polymer fibre; Mars airbag landing systems and cut-resistant gloves.',
  },

  // ══ EXPANSION: Natural Fibre Composites ══
  {
    name: 'Flax/Epoxy (UD)',
    E1: 28, E2: 5.0, G12: 2.0, rho: 1300, sigma_f: 280, Cm: 5,
    alpha: 0.14, kappa: 0.0, Cp: 1500,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'European flax composite for automotive interior panels and sustainable sporting goods.',
  },
  {
    name: 'Hemp/Epoxy (UD)',
    E1: 20, E2: 4.0, G12: 1.5, rho: 1250, sigma_f: 220, Cm: 3,
    alpha: 0.12, kappa: 0.0, Cp: 1500,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Industrial hemp composite for sustainable building panels and automotive door liners.',
  },
  {
    name: 'Jute/Polyester (UD)',
    E1: 16, E2: 3.5, G12: 1.2, rho: 1200, sigma_f: 180, Cm: 2,
    alpha: 0.13, kappa: 0.0, Cp: 1400,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Ultra-low-cost jute composite for packaging, furniture, and non-structural building panels.',
  },
  {
    name: 'Kenaf/Epoxy (UD)',
    E1: 18, E2: 4.0, G12: 1.4, rho: 1200, sigma_f: 200, Cm: 2,
    alpha: 0.11, kappa: 0.0, Cp: 1450,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Kenaf bast fibre composite for automotive parcel shelves and green building cladding.',
  },
  {
    name: 'Coir/Polyester (Woven)',
    E1: 5, E2: 5, G12: 1.0, rho: 1100, sigma_f: 80, Cm: 1,
    alpha: 0.1, kappa: 0.0, Cp: 1500,
    tags: ['beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Coconut coir composite for low-cost thermal insulation and erosion control geotextiles.',
  },
  {
    name: 'Ramie/Epoxy (UD)',
    E1: 25, E2: 4.5, G12: 1.8, rho: 1280, sigma_f: 260, Cm: 4,
    alpha: 0.13, kappa: 0.0, Cp: 1450,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'High-cellulose ramie fibre composite for sustainable packaging and structural panels.',
  },
  {
    name: 'Abaca/Epoxy (UD)',
    E1: 19, E2: 4.0, G12: 1.3, rho: 1230, sigma_f: 240, Cm: 3,
    alpha: 0.12, kappa: 0.0, Cp: 1450,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Manila hemp composite for marine cordage replacement and biodegradable structural panels.',
  },

  // ══ EXPANSION: Basalt Fibre Variants ══
  {
    name: 'Basalt/Vinyl Ester (UD)',
    E1: 85, E2: 12, G12: 3.5, rho: 2100, sigma_f: 1200, Cm: 10,
    alpha: 0.4, kappa: 0.0, Cp: 860,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Corrosion-resistant basalt composite for chemical plant infrastructure and rebar replacement.',
  },
  {
    name: 'Woven Basalt/Epoxy Fabric',
    E1: 45, E2: 45, G12: 5.0, rho: 2100, sigma_f: 500, Cm: 9,
    alpha: 0.38, kappa: 0.0, Cp: 860,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Woven basalt fabric for fire-resistant panels, exhaust wraps, and infrastructure repair.',
  },
  {
    name: 'Basalt/PEEK Thermoplastic (UD)',
    E1: 88, E2: 12.5, G12: 4.0, rho: 2150, sigma_f: 1300, Cm: 35,
    alpha: 0.42, kappa: 0.0, Cp: 1050,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Recyclable thermoplastic basalt composite for chemical-resistant and fire-safe structures.',
  },

  // ══ EXPANSION: Ceramic Matrix Composites ══
  {
    name: 'SiC/SiC CMC',
    E1: 250, E2: 250, G12: 100, rho: 2700, sigma_f: 300, Cm: 3000,
    alpha: 25, kappa: 0.0, Cp: 750,
    tags: [],
    application: 'Silicon carbide fibre/matrix CMC for jet engine turbine shrouds and combustor liners.',
  },
  {
    name: 'C/SiC CMC',
    E1: 180, E2: 180, G12: 70, rho: 2200, sigma_f: 280, Cm: 2500,
    alpha: 40, kappa: 0.5, Cp: 800,
    tags: [],
    application: 'Carbon fibre/SiC matrix CMC for aircraft brake discs and re-entry thermal protection.',
  },
  {
    name: 'C/C Composite',
    E1: 200, E2: 200, G12: 80, rho: 1700, sigma_f: 250, Cm: 2000,
    alpha: 120, kappa: 2.0, Cp: 720,
    tags: ['beam_min_weight_stiffness'],
    application: 'Carbon/carbon composite for rocket nozzle throats, Formula 1 brake discs, and furnace elements.',
  },
  {
    name: 'Alumina/Alumina CMC (Ox-Ox)',
    E1: 200, E2: 200, G12: 80, rho: 3500, sigma_f: 280, Cm: 1800,
    alpha: 12, kappa: 0.0, Cp: 880,
    tags: [],
    application: 'Oxide-oxide CMC for exhaust-washed structures and turbine engine combustor insulation.',
  },

  // ══ EXPANSION: Metal Matrix Composites ══
  {
    name: 'Al/SiC Particle MMC (20vol%)',
    E1: 100, E2: 100, G12: 38, rho: 2800, sigma_f: 450, Cm: 30,
    alpha: 140, kappa: 18, Cp: 850,
    tags: ['em_max_field', 'beam_min_cost_stiffness'],
    application: 'Aluminium-SiC particulate composite for electronic packaging and brake rotors.',
  },
  {
    name: 'Al/SiC Fibre MMC (UD)',
    E1: 210, E2: 120, G12: 55, rho: 2900, sigma_f: 800, Cm: 150,
    alpha: 100, kappa: 15, Cp: 820,
    tags: ['beam_min_weight_stiffness', 'em_max_field'],
    application: 'Continuous SiC fibre reinforced aluminium for high-temperature fan blades and struts.',
  },
  {
    name: 'Al/B4C MMC (Neutron Absorber)',
    E1: 115, E2: 115, G12: 45, rho: 2600, sigma_f: 380, Cm: 80,
    alpha: 120, kappa: 12, Cp: 900,
    tags: ['em_max_field', 'beam_min_cost_stiffness'],
    application: 'Boron carbide aluminium composite for nuclear spent fuel storage racks and shielding.',
  },
  {
    name: 'Ti/SiC MMC (UD)',
    E1: 200, E2: 140, G12: 60, rho: 3800, sigma_f: 1200, Cm: 500,
    alpha: 15, kappa: 1.0, Cp: 580,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Titanium-SiC composite for jet engine compressor blisks and fan blade containment rings.',
  },
  {
    name: 'Cu/W MMC (75W-25Cu)',
    E1: 310, E2: 310, G12: 120, rho: 14500, sigma_f: 600, Cm: 120,
    alpha: 220, kappa: 35, Cp: 220,
    tags: ['em_max_field'],
    application: 'Tungsten-copper MMC for high-voltage electrical contacts and plasma-facing fusion components.',
  },
  {
    name: 'Al2O3/Al MMC (Lanxide)',
    E1: 130, E2: 130, G12: 50, rho: 3300, sigma_f: 350, Cm: 60,
    alpha: 100, kappa: 10, Cp: 820,
    tags: ['beam_min_cost_stiffness', 'em_max_field'],
    application: 'Alumina-reinforced aluminium for brake callipers and wear-resistant tooling.',
  },

  // ══ EXPANSION: Fibre Metal Laminates ══
  {
    name: 'GLARE 2 (Al/S-Glass)',
    E1: 65, E2: 50, G12: 20, rho: 2350, sigma_f: 700, Cm: 85,
    alpha: 55, kappa: 7, Cp: 870,
    tags: ['em_max_field', 'beam_min_cost_stiffness', 'column_min_cost_buckling'],
    application: 'GLARE-2 fibre metal laminate for fuselage crown panels with superior fatigue life.',
  },
  {
    name: 'GLARE 5 (Al/S-Glass Cross-Ply)',
    E1: 55, E2: 55, G12: 22, rho: 2380, sigma_f: 580, Cm: 90,
    alpha: 58, kappa: 6, Cp: 870,
    tags: ['em_max_field', 'beam_min_cost_stiffness'],
    application: 'Cross-ply GLARE for fuselage belly skins requiring impact and flame resistance.',
  },
  {
    name: 'TiGr (Ti/Graphite FML)',
    E1: 140, E2: 80, G12: 30, rho: 3200, sigma_f: 1000, Cm: 350,
    alpha: 10, kappa: 1.5, Cp: 650,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Titanium-graphite hybrid laminate for high-temperature nacelle and pylon structures.',
  },
  {
    name: 'CARALL (Carbon/Aluminium FML)',
    E1: 90, E2: 75, G12: 28, rho: 2200, sigma_f: 750, Cm: 110,
    alpha: 50, kappa: 10, Cp: 850,
    tags: ['beam_min_weight_stiffness', 'em_max_field'],
    application: 'Carbon-aluminium FML for lightning-strike-tolerant wing skins with fatigue crack bridging.',
  },

  // ══ EXPANSION: Electromagnetic / High-Conductivity ══
  {
    name: 'Aluminium 6061/Epoxy Laminate',
    E1: 69, E2: 69, G12: 26, rho: 2700, sigma_f: 310, Cm: 5,
    alpha: 167, kappa: 25, Cp: 896,
    tags: ['em_max_field', 'beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling'],
    application: 'Aluminium sheet laminate for EMI shielding enclosures and low-cost conductive panels.',
  },
  {
    name: 'Brass/Epoxy Conductor Laminate',
    E1: 100, E2: 100, G12: 38, rho: 8500, sigma_f: 350, Cm: 12,
    alpha: 109, kappa: 15, Cp: 380,
    tags: ['em_max_field'],
    application: 'Brass laminate for electromagnetic shielding in MRI rooms and high-frequency electronics.',
  },
  {
    name: 'Nickel/Epoxy Conductor Laminate',
    E1: 200, E2: 200, G12: 78, rho: 8900, sigma_f: 500, Cm: 25,
    alpha: 90, kappa: 14, Cp: 444,
    tags: ['em_max_field'],
    application: 'Nickel laminate for high-temperature electromagnet coils and corrosion-resistant shielding.',
  },
  {
    name: 'CFRP/Aluminium Mesh Hybrid',
    E1: 85, E2: 12, G12: 5.5, rho: 1900, sigma_f: 1200, Cm: 100,
    alpha: 30, kappa: 5, Cp: 800,
    tags: ['beam_min_weight_stiffness', 'em_max_field'],
    application: 'CFRP with expanded aluminium mesh for lightning strike protection on aircraft wing skins.',
  },
  {
    name: 'Silver-Plated CFRP (UD)',
    E1: 130, E2: 10, G12: 5.5, rho: 1700, sigma_f: 1400, Cm: 200,
    alpha: 5, kappa: 8, Cp: 850,
    tags: ['beam_min_weight_stiffness', 'em_max_field'],
    application: 'Silver-coated carbon fibre for EMI shielding in satellite bus structures.',
  },
  {
    name: 'Nickel-Coated CFRP (UD)',
    E1: 128, E2: 10, G12: 5.3, rho: 1650, sigma_f: 1350, Cm: 120,
    alpha: 3, kappa: 4, Cp: 870,
    tags: ['beam_min_weight_stiffness', 'em_max_field'],
    application: 'Nickel-plated carbon fibre for ground planes and electromagnetic interference shielding.',
  },

  // ══ EXPANSION: Thermal Insulators ══
  {
    name: 'Phenolic Foam/Glass Composite',
    E1: 1.8, E2: 1.8, G12: 0.6, rho: 100, sigma_f: 10, Cm: 6,
    alpha: 0.025, kappa: 0.0, Cp: 1200,
    tags: ['thermal_min_cost'],
    application: 'Fire-resistant phenolic foam insulation for offshore platform fire walls and tunnel linings.',
  },
  {
    name: 'PIR Foam/Glass Fibre Composite',
    E1: 2.0, E2: 2.0, G12: 0.8, rho: 60, sigma_f: 12, Cm: 7,
    alpha: 0.022, kappa: 0.0, Cp: 1300,
    tags: ['thermal_min_cost'],
    application: 'Polyisocyanurate foam insulation for cold storage buildings and industrial pipe lagging.',
  },
  {
    name: 'Calcium Silicate/Glass Fibre Board',
    E1: 3.0, E2: 3.0, G12: 1.0, rho: 250, sigma_f: 8, Cm: 4,
    alpha: 0.06, kappa: 0.0, Cp: 900,
    tags: ['thermal_min_cost'],
    application: 'High-temperature calcium silicate board for furnace linings and industrial pipe insulation.',
  },
  {
    name: 'Ceramic Fibre Blanket/Binder',
    E1: 0.3, E2: 0.3, G12: 0.1, rho: 128, sigma_f: 3, Cm: 12,
    alpha: 0.08, kappa: 0.0, Cp: 1050,
    tags: ['thermal_min_cost'],
    application: 'Alumina-silica ceramic blanket for kiln and furnace insulation up to 1400°C.',
  },
  {
    name: 'Expanded Perlite/Binder Composite',
    E1: 0.4, E2: 0.4, G12: 0.15, rho: 130, sigma_f: 2, Cm: 2,
    alpha: 0.05, kappa: 0.0, Cp: 1000,
    tags: ['thermal_min_cost'],
    application: 'Expanded perlite insulation for cryogenic pipe and LNG tank thermal protection.',
  },
  {
    name: 'Vermiculite/Cement Board',
    E1: 2.5, E2: 2.5, G12: 0.9, rho: 350, sigma_f: 6, Cm: 3,
    alpha: 0.07, kappa: 0.0, Cp: 950,
    tags: ['thermal_min_cost'],
    application: 'Fire-resistant vermiculite board for passive fire protection in steelwork and tunnels.',
  },
  {
    name: 'Microporous Silica Insulation',
    E1: 0.2, E2: 0.2, G12: 0.08, rho: 280, sigma_f: 1.5, Cm: 150,
    alpha: 0.02, kappa: 0.0, Cp: 900,
    tags: ['thermal_min_cost'],
    application: 'Ultra-low-conductivity microporous board for nuclear and aerospace thermal protection.',
  },
  {
    name: 'Foamed Glass Composite (Cellular)',
    E1: 1.0, E2: 1.0, G12: 0.4, rho: 160, sigma_f: 5, Cm: 8,
    alpha: 0.04, kappa: 0.0, Cp: 840,
    tags: ['thermal_min_cost'],
    application: 'Closed-cell foamed glass for below-grade insulation and cryogenic tank support pads.',
  },

  // ══ EXPANSION: Spring / Energy Absorption ══
  {
    name: 'Torayca T1100G/Toughened Epoxy (UD)',
    E1: 175, E2: 8.5, G12: 4.8, rho: 1550, sigma_f: 3300, Cm: 230,
    alpha: 0.83, kappa: 0.06, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy', 'tie_min_weight_stiffness'],
    application: 'Highest-performance Toray fibre with toughened matrix for damage-tolerant racing and space structures.',
  },
  {
    name: 'Spectra 1000/Epoxy (UD)',
    E1: 110, E2: 3.5, G12: 1.2, rho: 970, sigma_f: 2800, Cm: 60,
    alpha: 0.25, kappa: 0.0, Cp: 1900,
    tags: ['beam_min_weight_strength', 'spring_min_weight_energy', 'thermal_min_cost'],
    application: 'Honeywell Spectra ultra-high-molecular-weight PE fibre for ballistic panels and tow cables.',
  },
  {
    name: 'Innegra/Epoxy (UD)',
    E1: 15, E2: 2.0, G12: 0.8, rho: 900, sigma_f: 700, Cm: 20,
    alpha: 0.15, kappa: 0.0, Cp: 1800,
    tags: ['spring_min_weight_energy', 'thermal_min_cost'],
    application: 'Polypropylene fibre with exceptional impact energy absorption for helmets and kayaks.',
  },
  {
    name: 'Kevlar/Carbon Hybrid (UD)',
    E1: 95, E2: 7.0, G12: 3.5, rho: 1450, sigma_f: 1600, Cm: 60,
    alpha: 0.4, kappa: 0.03, Cp: 1100,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Aramid-carbon inter-ply hybrid combining stiffness and impact tolerance for racing hulls.',
  },
  {
    name: 'Glass/Carbon Hybrid (UD)',
    E1: 80, E2: 10, G12: 4.5, rho: 1700, sigma_f: 1400, Cm: 30,
    alpha: 0.5, kappa: 0.02, Cp: 880,
    tags: ['beam_min_cost_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Glass-carbon inter-ply hybrid for cost-optimised wind turbine spar caps and bicycle frames.',
  },

  // ══ EXPANSION: Ultra-High-Temperature / Aerospace ══
  {
    name: 'Carbon/Polyimide (UD PMR-15)',
    E1: 140, E2: 9.5, G12: 5.0, rho: 1560, sigma_f: 1600, Cm: 250,
    alpha: 0.85, kappa: 0.05, Cp: 1000,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Polyimide matrix CFRP for sustained 300°C service in engine nacelles and missile structures.',
  },
  {
    name: 'Carbon/Cyanate Ester (UD)',
    E1: 138, E2: 10.0, G12: 5.3, rho: 1570, sigma_f: 1700, Cm: 200,
    alpha: 0.5, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Ultra-low-moisture-absorption CFRP for satellite structures and space telescope mirrors.',
  },
  {
    name: 'SiC Fibre/Ti MMC (SCS-6/Ti-6Al-4V)',
    E1: 220, E2: 150, G12: 65, rho: 3900, sigma_f: 1500, Cm: 800,
    alpha: 12, kappa: 0.8, Cp: 560,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'SCS-6 SiC monofilament in titanium matrix for jet engine compressor bling and rings.',
  },
  {
    name: 'Sapphire/Ni Superalloy MMC',
    E1: 250, E2: 250, G12: 95, rho: 7200, sigma_f: 800, Cm: 2500,
    alpha: 20, kappa: 5, Cp: 450,
    tags: ['em_max_field'],
    application: 'Single-crystal sapphire fibre in nickel superalloy for turbine blade root reinforcement.',
  },

  // ══ EXPANSION: Foam Core & Sandwich ══
  {
    name: 'PMI Foam Core (Rohacell 110)',
    E1: 0.18, E2: 0.18, G12: 0.07, rho: 110, sigma_f: 3.5, Cm: 80,
    alpha: 0.03, kappa: 0.0, Cp: 1300,
    tags: ['thermal_min_cost'],
    application: 'Closed-cell PMI foam core for high-performance aerospace sandwich panels and radomes.',
  },
  {
    name: 'PVC Foam Core (Divinycell H80)',
    E1: 0.09, E2: 0.09, G12: 0.03, rho: 80, sigma_f: 2.2, Cm: 15,
    alpha: 0.03, kappa: 0.0, Cp: 1300,
    tags: ['thermal_min_cost'],
    application: 'Cross-linked PVC foam core for marine sandwich panels and wind turbine nacelle covers.',
  },
  {
    name: 'Balsa Core (End-Grain)',
    E1: 4.0, E2: 0.3, G12: 0.15, rho: 150, sigma_f: 12, Cm: 5,
    alpha: 0.05, kappa: 0.0, Cp: 1500,
    tags: ['beam_min_cost_stiffness', 'thermal_min_cost'],
    application: 'Natural end-grain balsa for sandwich panel cores in wind blades and marine structures.',
  },
  {
    name: 'Aluminium Honeycomb Core (3003)',
    E1: 1.5, E2: 0.8, G12: 0.4, rho: 50, sigma_f: 3.5, Cm: 30,
    alpha: 100, kappa: 15, Cp: 900,
    tags: ['em_max_field'],
    application: 'Aluminium honeycomb core for lightweight aerospace floor panels and antenna reflectors.',
  },
  {
    name: 'Nomex Honeycomb Core',
    E1: 0.08, E2: 0.04, G12: 0.03, rho: 48, sigma_f: 2.5, Cm: 50,
    alpha: 0.04, kappa: 0.0, Cp: 1400,
    tags: ['thermal_min_cost'],
    application: 'Aramid paper honeycomb for helicopter rotor blade sandwich panels and aircraft floors.',
  },

  // ══ EXPANSION: 3D-Printed / Additive Composites ══
  {
    name: 'Continuous CF/Nylon (3D Printed)',
    E1: 60, E2: 4.0, G12: 2.5, rho: 1400, sigma_f: 700, Cm: 150,
    alpha: 0.6, kappa: 0.03, Cp: 1100,
    tags: ['beam_min_weight_stiffness'],
    application: 'Markforged-style continuous CF in nylon for rapid prototyping of structural brackets and jigs.',
  },
  {
    name: 'Chopped CF/PETG (3D Printed)',
    E1: 8, E2: 8, G12: 3, rho: 1250, sigma_f: 70, Cm: 25,
    alpha: 0.2, kappa: 0.0, Cp: 1200,
    tags: ['beam_min_cost_stiffness', 'thermal_min_cost'],
    application: 'Short carbon fibre filled PETG for FDM-printed tooling and functional prototypes.',
  },
  {
    name: 'Chopped CF/Nylon (SLS)',
    E1: 10, E2: 10, G12: 3.8, rho: 1200, sigma_f: 85, Cm: 80,
    alpha: 0.25, kappa: 0.01, Cp: 1200,
    tags: ['beam_min_cost_stiffness'],
    application: 'SLS-printed carbon-filled nylon for complex topology-optimised structural components.',
  },
  {
    name: 'Continuous GF/Nylon (3D Printed)',
    E1: 25, E2: 4.0, G12: 2.0, rho: 1500, sigma_f: 400, Cm: 80,
    alpha: 0.3, kappa: 0.0, Cp: 1100,
    tags: ['beam_min_cost_stiffness', 'thermal_min_cost'],
    application: 'Continuous glass fibre in nylon for additively manufactured tooling and end-use parts.',
  },

  // ══ EXPANSION: Specialty / Niche ══
  {
    name: 'CFRP Filament Wound Tube (±55°)',
    E1: 30, E2: 30, G12: 40, rho: 1560, sigma_f: 600, Cm: 70,
    alpha: 0.8, kappa: 0.05, Cp: 900,
    tags: ['beam_min_cost_stiffness'],
    application: 'Hoop-dominant filament wound CFRP tube for pressure vessels and torque shafts.',
  },
  {
    name: 'GRP Filament Wound Pipe (±55°)',
    E1: 18, E2: 18, G12: 10, rho: 1900, sigma_f: 350, Cm: 5,
    alpha: 0.32, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Glass-epoxy filament wound pipe for water, oil, and chemical transport infrastructure.',
  },
  {
    name: 'CFRP Pultruded I-Beam Profile',
    E1: 140, E2: 10, G12: 5.0, rho: 1580, sigma_f: 1800, Cm: 55,
    alpha: 0.82, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'beam_min_cost_stiffness', 'tie_min_weight_stiffness'],
    application: 'Pultruded CFRP structural profile for bridge deck beams and overhead conductor rails.',
  },
  {
    name: 'GRP Pultruded Profile',
    E1: 30, E2: 8, G12: 3.5, rho: 1900, sigma_f: 450, Cm: 4,
    alpha: 0.3, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Low-cost pultruded GRP shapes for walkways, handrails, and corrosion-resistant grating.',
  },
  {
    name: 'Prepreg SMC (Sheet Moulding Compound)',
    E1: 15, E2: 15, G12: 5.5, rho: 1850, sigma_f: 200, Cm: 4,
    alpha: 0.28, kappa: 0.0, Cp: 1000,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Glass SMC for high-volume automotive body panels, electrical enclosures, and manhole covers.',
  },
  {
    name: 'BMC (Bulk Moulding Compound)',
    E1: 10, E2: 10, G12: 4, rho: 1900, sigma_f: 100, Cm: 3,
    alpha: 0.25, kappa: 0.0, Cp: 1000,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Injection-mouldable short glass/polyester for electrical switchgear and automotive headlamps.',
  },
  {
    name: 'CFRP/Nomex Sandwich Panel',
    E1: 50, E2: 50, G12: 3.0, rho: 400, sigma_f: 180, Cm: 200,
    alpha: 0.15, kappa: 0.02, Cp: 1100,
    tags: ['beam_min_weight_stiffness', 'thermal_min_cost'],
    application: 'Ultra-light CFRP-skinned Nomex sandwich for satellite bus panels and racing car bodywork.',
  },
  {
    name: 'GRP/Balsa Sandwich Panel',
    E1: 15, E2: 15, G12: 2.0, rho: 500, sigma_f: 120, Cm: 8,
    alpha: 0.1, kappa: 0.0, Cp: 1200,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'thermal_min_cost'],
    application: 'Cost-effective glass/balsa sandwich for wind turbine nacelle covers and boat decks.',
  },

  // ══ EXPANSION: Additional Structural ══
  {
    name: 'Carbon/Benzoxazine (UD)',
    E1: 135, E2: 9.5, G12: 5.0, rho: 1560, sigma_f: 1700, Cm: 160,
    alpha: 0.8, kappa: 0.05, Cp: 950,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'Near-zero-shrinkage benzoxazine CFRP for dimensionally critical tooling and hot structures.',
  },
  {
    name: 'Carbon/Epoxy Prepreg Tape (ATL)',
    E1: 145, E2: 10, G12: 5.3, rho: 1570, sigma_f: 2200, Cm: 100,
    alpha: 0.85, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Automated tape-laid CFRP for high-rate production of fuselage barrels and wing covers.',
  },
  {
    name: 'Dry Carbon NCF/RTM Epoxy',
    E1: 80, E2: 80, G12: 5.0, rho: 1540, sigma_f: 900, Cm: 65,
    alpha: 0.78, kappa: 0.05, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'beam_min_cost_stiffness'],
    application: 'Resin transfer moulded NCF CFRP for high-rate automotive roof panels and B-pillars.',
  },
  {
    name: 'Toray 2510 OOA Prepreg (UD)',
    E1: 127, E2: 8.4, G12: 4.2, rho: 1550, sigma_f: 2400, Cm: 60,
    alpha: 0.8, kappa: 0.05, Cp: 920,
    tags: ['beam_min_weight_stiffness', 'beam_min_weight_strength', 'beam_min_cost_stiffness', 'spring_min_weight_energy'],
    application: 'Out-of-autoclave prepreg for cost-effective aerospace structures cured in ovens.',
  },
  {
    name: 'Hexcel HexPly M21e/IMA (UD)',
    E1: 165, E2: 10.5, G12: 5.2, rho: 1580, sigma_f: 2800, Cm: 130,
    alpha: 0.88, kappa: 0.06, Cp: 900,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength', 'spring_min_weight_energy'],
    application: 'Airbus-qualified toughened prepreg for A350 XWB primary structures and fairings.',
  },
  {
    name: 'Solvay CYCOM 5320-1/T650 (UD)',
    E1: 145, E2: 9.5, G12: 5.0, rho: 1570, sigma_f: 2400, Cm: 110,
    alpha: 0.85, kappa: 0.05, Cp: 905,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'beam_min_weight_strength'],
    application: 'OOA-capable toughened epoxy prepreg for large aerospace panel manufacturing.',
  },

  // ══ EXPANSION: Column Buckling / Cost Optimised ══
  {
    name: 'Pultruded GRP Channel',
    E1: 28, E2: 7, G12: 3.0, rho: 1900, sigma_f: 400, Cm: 4,
    alpha: 0.3, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Pultruded glass channel sections for cable trays, structural grating, and marine walkways.',
  },
  {
    name: 'Pultruded GRP Round Tube',
    E1: 32, E2: 8, G12: 3.5, rho: 1900, sigma_f: 450, Cm: 4,
    alpha: 0.3, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'GRP round tube for fencing posts, handrails, and corrosion-resistant structural columns.',
  },
  {
    name: 'Infused GFRP (VARTM E-Glass/Epoxy)',
    E1: 42, E2: 11, G12: 4.5, rho: 2000, sigma_f: 900, Cm: 6,
    alpha: 0.32, kappa: 0.0, Cp: 840,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Vacuum-infused E-glass composite for large marine hulls and wind turbine blade shells.',
  },
  {
    name: 'GFRP/PP Thermoplastic (Twintex)',
    E1: 18, E2: 18, G12: 3.0, rho: 1650, sigma_f: 280, Cm: 5,
    alpha: 0.25, kappa: 0.0, Cp: 1100,
    tags: ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling', 'thermal_min_cost'],
    application: 'Glass-polypropylene thermoplastic composite for automotive underbody shields and luggage bins.',
  },

  // ══ EXPANSION: High-Modulus / Space ══
  {
    name: 'Pitch CF P-100/Epoxy (UD)',
    E1: 720, E2: 5.0, G12: 3.5, rho: 1900, sigma_f: 900, Cm: 500,
    alpha: 200, kappa: 0.12, Cp: 750,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'Pitch-based ultra-high-modulus fibre for satellite thermal straps and space telescope metering.',
  },
  {
    name: 'Pitch CF K1352U/Cyanate Ester (UD)',
    E1: 620, E2: 5.2, G12: 3.6, rho: 1950, sigma_f: 800, Cm: 450,
    alpha: 250, kappa: 0.13, Cp: 740,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness'],
    application: 'Mitsubishi pitch fibre for ultra-stable space optical benches and satellite bus panels.',
  },
  {
    name: 'Boron/Al MMC (UD)',
    E1: 230, E2: 140, G12: 55, rho: 2600, sigma_f: 1200, Cm: 1000,
    alpha: 80, kappa: 12, Cp: 750,
    tags: ['beam_min_weight_stiffness', 'tie_min_weight_stiffness', 'em_max_field'],
    application: 'Boron fibre in aluminium matrix for Space Shuttle mid-fuselage tubular struts.',
  },
  {
    name: 'Nextel 720/Alumina CMC',
    E1: 210, E2: 210, G12: 85, rho: 3600, sigma_f: 320, Cm: 1900,
    alpha: 14, kappa: 0.0, Cp: 870,
    tags: [],
    application: 'Next-gen oxide CMC for industrial gas turbine combustor liners and exhaust nozzles.',
  },
];



/* ─── MATERIAL MATCH ENGINE ──────────────────── */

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
/* ─── AI INFERENCE: ONNX MODEL LAZY LOADING ─── */
let _ortSession = null;
let _ortLoadFailed = false;

async function _loadModel() {
  if (_ortSession) return _ortSession;
  if (_ortLoadFailed) return null;
  try {
    _ortSession = await ort.InferenceSession.create('model.onnx');
    return _ortSession;
  } catch (err) {
    console.error("Failed to load ONNX model. Falling back to deterministic JS scorers.", err);
    _ortLoadFailed = true;
    return null;
  }
}

/* ─── AI INFERENCE: FEATURE EXTRACTION ─── */
const _ML_SCENARIO_KEYS = [
    'beam_min_weight_stiffness', 'tie_min_weight_stiffness',
    'beam_min_weight_strength', 'beam_min_cost_stiffness',
    'beam_min_cost_strength', 'column_min_cost_buckling',
    'spring_min_weight_energy', 'thermal_min_cost', 'em_max_field'
];

function _buildFeatureVector(mat, scenKey, E_eff, rho_lam, D11, D22) {
  const ortho = D11 / Math.max(D22, 1e-9);
  const D11_log = Math.log10(Math.max(D11, 0.001));
  const scen_idx = _ML_SCENARIO_KEYS.indexOf(scenKey) !== -1 ? _ML_SCENARIO_KEYS.indexOf(scenKey) : 0;
  
  const mat_E1 = mat.E1 || 1;
  const mat_rho = mat.rho || 1;
  const mat_sigma_f = mat.sigma_f || 0;
  const mat_Cm = mat.Cm || 1;
  const mat_alpha = mat.alpha || 1;
  const mat_kappa = mat.kappa || 0;
  
  const specific_stiffness = mat_E1 / Math.max(mat_rho, 1);
  const spring_index = (mat_sigma_f ** 2) / Math.max(mat_E1, 1);
  const thermal_idx = 1 / Math.max(mat_alpha * mat_Cm * (mat_rho / 1000.0), 1e-9);
  
  return [
    E_eff, rho_lam, D11_log, ortho, scen_idx,
    mat_E1, mat_rho, mat_sigma_f, mat_Cm, mat_alpha, mat_kappa,
    specific_stiffness, spring_index, thermal_idx
  ];
}

window.CLT.fetchMaterialMatch = async function (dVals, indicesM123, msiCtx, theta = 0.0, count = 5) {
  // --- FastAPI Backend Fetch with Fallback ---
  try {
    const backendResponse = await fetch('http://localhost:9000/api/recommend-materials', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ dVals, indicesM123, msiCtx, count, theta })
    });
    if (backendResponse.ok) {
      const data = await backendResponse.json();
      if (data && data.html) {
        console.debug("[CLT] Recommendations loaded from FastAPI backend.");
        return data.html;
      }
    }
  } catch (err) {
    console.warn("FastAPI backend matching failed, falling back to local JS matching:", err.message);
  }

  const E_eff = indicesM123.E_eff || 50;
  const rho_lam = msiCtx?.rho_eff != null ? msiCtx.rho_eff * 1000 : 1600;
  const scenKey = msiCtx ? _guessScenarioKey(msiCtx.label) : '';

  const Dx = parseFloat(dVals.dx) || 1;
  const Dy = parseFloat(dVals.dy) || 1;
  const ortho_lam = Dx / Dy;

  const benchmarkMSI = msiCtx?.value ?? null;
  const msiUnits = msiCtx?.units || '';

  const session = await _loadModel();
  
  const scored = [];
  
  if (session) {
    const numMaterials = MATERIAL_DB.length;
    const featuresArray = new Float32Array(numMaterials * 14);
    for (let i = 0; i < numMaterials; i++) {
      const f = _buildFeatureVector(MATERIAL_DB[i], scenKey, E_eff, rho_lam, Dx, Dy);
      for (let j = 0; j < 14; j++) {
        featuresArray[i * 14 + j] = f[j];
      }
    }
    try {
      const tensor = new ort.Tensor('float32', featuresArray, [numMaterials, 14]);
      const results = await session.run({ 'float_input': tensor });
      const outputName = session.outputNames[0];
      const scores = results[outputName].data;
      
      let maxScore = -Infinity;
      let minScore = Infinity;
      for (let i = 0; i < numMaterials; i++) {
        let val = Number(scores[i]);
        if (val > maxScore) maxScore = val;
        if (val < minScore) minScore = val;
      }
      const scoreRange = (maxScore - minScore) || 1;
      
      for (let i = 0; i < numMaterials; i++) {
        const mat = MATERIAL_DB[i];
        let base_score = ((Number(scores[i]) - minScore) / scoreRange) * 100;
        
        const mat_msi = _computeMatMSI(mat, msiCtx);
        let vs_benchmark = 'above';
        if (benchmarkMSI != null && mat_msi != null) {
          if (mat_msi >= benchmarkMSI) vs_benchmark = 'above';
          else if (mat_msi >= benchmarkMSI * 0.88) vs_benchmark = 'near';
          else vs_benchmark = 'below';
          
          if (vs_benchmark === 'below') {
             base_score -= 500;
          }
        }
        scored.push({ ...mat, score: base_score, mat_msi, vs_benchmark });
      }
    } catch (err) {
      console.error("Inference failed, falling back to JS", err);
    }
  }
  
  if (scored.length === 0) {
    for (const mat of MATERIAL_DB) {
      let score = _scenarioScore(mat, scenKey, { E_eff, rho_lam, ortho_lam, Dx });

      const mat_msi = _computeMatMSI(mat, msiCtx);
      let vs_benchmark = 'above';
      
      if (benchmarkMSI != null && mat_msi != null) {
        if (mat_msi >= benchmarkMSI) vs_benchmark = 'above';
        else if (mat_msi >= benchmarkMSI * 0.88) vs_benchmark = 'near';
        else vs_benchmark = 'below';

        if (vs_benchmark === 'below') {
          score -= 500;
        }
      }
      scored.push({ ...mat, score: Math.round(score), mat_msi, vs_benchmark });
    }
  }

  scored.sort((a, b) => b.score - a.score);
  const topN = scored.slice(0, count);

  const materials = topN.map(m => ({
    name: m.name,
    E1_GPa: m.E1,
    E2_GPa: m.E2,
    G12_GPa: m.G12,
    rho_kg_m3: m.rho,
    msi_value: m.mat_msi,
    msi_units: msiUnits,
    vs_benchmark: m.vs_benchmark,
    application: m.application,
    score: typeof m.score === 'number' && m.score < 0 ? 0 : Math.round(m.score || 0),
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

  // ── Tie scenario: E/ρ — higher E is ALWAYS better, proximity is wrong ──
  // For tie and column buckling, reward materials that EXCEED E_eff, not match it
  const isTie = scenKey === 'tie_min_weight_stiffness' || scenKey === 'column_min_cost_buckling';

  if (isTie) {
    // E₁ performance (45 pts) — reward materials >= E_eff, penalise below
    const eRatio = mat.E1 / Math.max(E_eff, 1);
    if (eRatio >= 1) {
      // Above or equal: full marks up to 2× (reward upgrades)
      score += 45 * Math.min(eRatio / 2, 1);
    } else {
      // Below: penalise proportionally — 50% of E_eff gets 0 pts
      score += 45 * Math.max(0, (eRatio - 0.5) / 0.5);
    }

    // Density (30 pts) — lower is always better for E/ρ
    // ρ ≤ 1400 kg/m³ → full marks; 3000+ → zero
    const rho_norm = Math.min(mat.rho / 3000, 1);
    score += 30 * (1 - rho_norm);

    // Tag bonus (15 pts)
    if (scenKey && mat.tags.includes(scenKey)) score += 15;

    // Cost reasonable (10 pts) — Cm < $500/kg
    const cm_norm = Math.min(mat.Cm / 500, 1);
    score += 10 * (1 - cm_norm);

  } else {
    // ── All other structural scenarios: proximity-based is correct ──
    // E₁ proximity (30 pts) — gaussian falloff, ±60% tolerance
    const eRatio = Math.abs(mat.E1 - E_eff) / Math.max(E_eff, 1);
    score += 30 * Math.max(0, 1 - eRatio / 0.6);

    // Scenario tag (20 pts)
    if (scenKey && mat.tags.includes(scenKey)) score += 20;

    // Density class (20 pts) — ±35% of laminate rho
    const rhoRatio = Math.abs(mat.rho - rho_lam) / rho_lam;
    score += 20 * Math.max(0, 1 - rhoRatio / 0.35);

    // Orthotropy match (15 pts)
    const mat_ortho = mat.E1 / Math.max(mat.E2, 1);
    const orthoRatio = Math.abs(mat_ortho - ortho_lam) / Math.max(ortho_lam, 1);
    score += 15 * Math.max(0, 1 - orthoRatio / 2.0);

    // Strength demand (15 pts)
    const D_log = Math.log10(Math.max(Dx, 0.01));
    const sigma_need = 500 + ((D_log + 2) / 5) * 2500;
    const sigRatio = Math.abs(mat.sigma_f - sigma_need) / Math.max(sigma_need, 1);
    score += 15 * Math.max(0, 1 - sigRatio / 1.5);
  }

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
    const benchStatus = (m.vs_benchmark || '').toLowerCase();
    const badgeCls = benchStatus === 'above' ? 'mat-badge--above'
                   : benchStatus === 'near'  ? 'mat-badge--near'
                   : 'mat-badge--below';
    const badgeTxt = benchStatus === 'above' ? '↑ Above benchmark'
                   : benchStatus === 'near'  ? '≈ Near benchmark'
                   : '↓ Below benchmark';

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