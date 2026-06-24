import os
import json
import math
import logging
import numpy as np
import pandas as pd
import xgboost as xgb
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, List, Optional

# Setup logging (Fix requirement: add logging for each fix so I can debug)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app_backend")

app = FastAPI(title="CLT Solver Backend", description="APIs for composite laminate analysis and XGBoost material ranking.")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for local development ease
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

SCENARIO_KEYS = [
    'beam_min_weight_stiffness', 'tie_min_weight_stiffness',
    'beam_min_weight_strength', 'beam_min_cost_stiffness',
    'beam_min_cost_strength', 'column_min_cost_buckling',
    'spring_min_weight_energy', 'thermal_min_cost', 'em_max_field'
]

# Scenario definitions and units (replicated from api.js for local scoring)
SCENARIOS = {
    'beam_min_weight_stiffness': {'label': 'Beam – min weight, stiffness', 'compute': lambda E, rho, **_: math.sqrt(E) / rho},
    'tie_min_weight_stiffness': {'label': 'Tie – min weight, stiffness', 'compute': lambda E, rho, **_: E / rho},
    'beam_min_weight_strength': {'label': 'Beam – min weight, strength', 'compute': lambda sigma, rho, **_: (sigma ** (2/3)) / rho},
    'beam_min_cost_stiffness': {'label': 'Beam – min cost, stiffness', 'compute': lambda E, rho, Cm, **_: math.sqrt(E) / (Cm * rho)},
    'beam_min_cost_strength': {'label': 'Beam – min cost, strength', 'compute': lambda sigma, rho, Cm, **_: (sigma ** (2/3)) / (Cm * rho)},
    'column_min_cost_buckling': {'label': 'Column – min cost, buckling load', 'compute': lambda E, rho, Cm, **_: math.sqrt(E) / (Cm * rho)},
    'spring_min_weight_energy': {'label': 'Spring – min weight, energy storage', 'compute': lambda sigma, E, rho, **_: (sigma * sigma) / (E * rho)},
    'thermal_min_cost': {'label': 'Thermal insulation – min cost', 'compute': lambda alpha, Cm, rho, **_: 1 / (alpha * Cm * rho)},
    'em_max_field': {'label': 'Electromagnet – max field', 'compute': lambda kappa, Cp, rho, **_: kappa * Cp * rho},
}

# Global database and range variables for normalization
MATERIALS_DB = []
XGB_MODEL = None
MODEL_LOADED = False

E1_MIN, E1_MAX = 0.0, 1.0
E2_MIN, E2_MAX = 0.0, 1.0
G12_MIN, G12_MAX = 0.0, 1.0
RHO_MIN, RHO_MAX = 0.0, 1.0

# Pre-filtering mapping (Fix 2)
SCENARIO_CLASS_MAPPING = {
    'tie_min_weight_stiffness': ['CFRP_UD', 'UHMWPE', 'Aramid', 'GFRP_UD'],
    'beam_min_weight_stiffness': ['CFRP_sandwich', 'CFRP_UD', 'Pitch_CF'],
    'beam_min_weight_strength': ['CFRP_UD', 'Titanium_hybrid', 'IM_grade_CF', 'UHMWPE', 'Aramid', 'GFRP_UD', 'GFRP'],
    'beam_min_cost_stiffness': ['Natural_composites', 'GFRP', 'Foam_core'],
    'beam_min_cost_strength': ['GFRP', 'Natural_composites', 'Aramid'],
    'column_min_cost_buckling': ['GFRP_pultruded', 'GFRP_UD', 'Natural_composites', 'GFRP'],
    'spring_min_weight_energy': ['GFRP', 'CFRP_UD', 'Titanium_composite', 'UHMWPE'],
    'thermal_min_cost': ['Foam_core', 'Aerogel', 'PIR', 'EPS'],
    'em_max_field': ['Copper_MMC', 'Superconductor', 'Silver_composite']
}

# Anchor materials mapping (Fix 4)
ANCHORS = {
    'beam_min_cost_strength': ['E-Glass/Polyester (UD)', 'Basalt/Epoxy UD Vf=45%', 'Recycled CFRP/Epoxy Chopped', 'Jute/Epoxy UD'],
    'beam_min_cost_stiffness': ['E-Glass/Polyester (UD)', 'E-Glass/Epoxy Vf=50% UD', 'Basalt/Polyester UD', 'Pultruded E-Glass/Polyester Square', 'Bamboo/Epoxy Natural Composite'],
    'column_min_cost_buckling': ['E-Glass/Polyester (UD)', 'Pultruded GRP Round Tube', 'Pultruded GRP Pultruded Profile', 'Pultruded E-Glass/Polyester Square', 'Pultruded E-Glass/Vinylester I-Section'],
    'spring_min_weight_energy': ['S2-Glass/Epoxy (UD)', 'E-Glass/Epoxy (UD)'],
    'tie_min_weight_stiffness': ['Dyneema SK75/Epoxy (UD)', 'Spectra 1000/Epoxy (UD)'],
}

def get_material_family(mat_or_name) -> str:
    if isinstance(mat_or_name, dict):
        if 'material_family' in mat_or_name:
            return mat_or_name['material_family']
        if 'family' in mat_or_name:
            return mat_or_name['family']
        name = mat_or_name.get('name', '')
    else:
        name = mat_or_name or ''

    # Classifies a material into a specific family
    name_upper = name.upper()
    if any(x in name_upper for x in ['CARBON', 'CFRP', 'PITCH CF', 'M40J', 'M46J', 'M55J', 'M60J', 'M65J', 'M70J', 'T300', 'T700', 'T800', 'T1000', 'T1100', 'IM7', 'IM6', 'IM10', 'AS4', 'AS7', 'TR50', 'TR60', 'SIGRAFIL', 'HEXTOW', 'TORAYCA']):
        return 'Carbon Fiber Reinforced Polymers (CFRP)'
    elif any(x in name_upper for x in ['GLASS', 'GRP', 'GFRP', 'BASALT', 'HIPER-TEX']):
        return 'Glass Fiber Reinforced Polymers (GFRP)'
    elif any(x in name_upper for x in ['KEVLAR', 'TWARON', 'TECHNORA', 'ARAMID', 'VECTRAN', 'ZYLON', 'SPECTRA', 'UHMWPE', 'DYNEEMA', 'M5', 'INNEGRA']):
        return 'Aramid & Synthetic Polymers'
    elif any(x in name_upper for x in ['FLAX', 'HEMP', 'JUTE', 'BAMBOO', 'SISAL', 'COIR', 'RAMIE', 'ABACA', 'COTTON', 'SUGARCANE', 'DATE PALM', 'WOOD', 'NETTLE', 'MYCELIUM', 'CELLULOSE']):
        return 'Natural & Bio-Composites'
    elif any(x in name_upper for x in ['MMC', 'AL/SIC', 'TI/', 'COPPER/', 'BRASS/', 'NICKEL/', 'GLARE', 'CARALL', 'ARALL', 'TIGR', 'BERYLLIUM/CFRP', 'COPPER', 'SILVER', 'BRASS', 'NICKEL', 'LITZ']):
        return 'Metal Matrix & Hybrid Composites (MMC/FML)'
    elif any(x in name_upper for x in ['SIC/SIC', 'C/SIC', 'C/C', 'ALUMINA/ALUMINA', 'NEXTEL', 'CERAMIC', 'MULLITE']):
        return 'Ceramic Matrix Composites (CMC)'
    elif any(x in name_upper for x in ['FOAM', 'BALSA', 'HONEYCOMB', 'NOMEX', 'AEROGEL', 'BLANKET', 'BOARD', 'VIP', 'SPACELOFT', 'PERLITE', 'VERMICULITE', 'ROHACELL', 'DIVINYCELL']):
        return 'Foam, Core & Insulation Materials'
    else:
        return 'Other/Specialty Synthetics'

def get_anisotropy_bias(user_input):
    theta = user_input.get('theta', 0)
    E1 = user_input.get('E1', 1)
    E2 = user_input.get('E2', 1)
    anisotropy_ratio = E1 / E2 if E2 > 0 else 1.0
    
    if theta > 30 or anisotropy_ratio < 2.0:
        return 'balanced'
    elif anisotropy_ratio > 10:
        return 'unidirectional'
    else:
        return 'moderate'

def filter_by_anisotropy(candidates, bias):
    BALANCED_FORMS = ['Woven', 'NCF', 'Quasi-Isotropic',
                      'Spread Tow', 'Biaxial', 'Plain Weave',
                      '2x2 Twill', 'Sandwich']
    UD_FORMS = ['UD', 'Unidirectional']
    
    if bias == 'balanced':
        balanced = [m for m in candidates
                   if any(f in m.get('name', '') for f in BALANCED_FORMS)]
        others = [m for m in candidates if m not in balanced]
        return balanced + others
    elif bias == 'unidirectional':
        ud = [m for m in candidates
             if any(f in m.get('name', '') for f in UD_FORMS)]
        others = [m for m in candidates if m not in ud]
        return ud + others
    return candidates

def matches_scenario_classes(mat: dict, scen_key: str) -> bool:
    if scen_key not in SCENARIO_CLASS_MAPPING:
        return True
        
    allowed_classes = SCENARIO_CLASS_MAPPING[scen_key]
    name = mat.get('name', '')
    name_upper = name.upper()
    
    # Resolve family
    fam = get_material_family(mat)
    fam_upper = fam.upper()
    
    for cls in allowed_classes:
        if cls == 'CFRP_UD':
            if (('CARBON' in name_upper or 'CFRP' in name_upper) and 'UD' in name_upper) or 'CARBON FIBER' in fam_upper:
                return True
        elif cls == 'UHMWPE':
            if any(x in name_upper for x in ['UHMWPE', 'DYNEEMA', 'SPECTRA', 'INNEGRA']) or 'UHMWPE' in fam_upper:
                return True
        elif cls == 'Aramid':
            if any(x in name_upper for x in ['KEVLAR', 'TWARON', 'TECHNORA', 'ARAMID', 'VECTRAN', 'ZYLON', 'M5']) or 'ARAMID' in fam_upper:
                return True
        elif cls == 'GFRP_UD':
            if (('GLASS' in name_upper or 'GRP' in name_upper or 'GFRP' in name_upper or 'BASALT' in name_upper or 'HIPER-TEX' in name_upper) and 'UD' in name_upper) or ('GLASS' in fam_upper and 'UD' in name_upper):
                return True
        elif cls == 'CFRP_sandwich':
            if any(x in name_upper for x in ['SANDWICH', 'HONEYCOMB', 'PMI FOAM', 'CORE']) and any(y in name_upper for y in ['CARBON', 'CFRP']):
                return True
        elif cls == 'Pitch_CF':
            if any(x in name_upper for x in ['PITCH CF', 'PITCH-BASED', 'K13D', 'K13C', 'XN-80', 'XN-60', 'YS-95A', 'K1100']):
                return True
        elif cls == 'Titanium_hybrid':
            if any(x in name_upper for x in ['TITANIUM', 'TI/', 'TIGR']):
                return True
        elif cls == 'IM_grade_CF':
            if any(x in name_upper for x in ['IM7', 'IM6', 'IM10', 'T800', 'T1000', 'T1100', 'M40J', 'M46J', 'M55J', 'M60J', 'IMS65']):
                return True
        elif cls == 'Natural_composites':
            if any(x in name_upper for x in ['FLAX', 'HEMP', 'JUTE', 'BAMBOO', 'SISAL', 'COIR', 'RAMIE', 'ABACA', 'COTTON', 'SUGARCANE', 'DATE PALM', 'WOOD', 'NETTLE', 'MYCELIUM']) or 'NATURAL' in fam_upper:
                return True
        elif cls == 'GFRP':
            if any(x in name_upper for x in ['GLASS', 'GRP', 'GFRP', 'BASALT', 'HIPER-TEX']) or 'GLASS' in fam_upper:
                return True
        elif cls == 'Bio_composites':
            if any(x in name_upper for x in ['BIO', 'PLA', 'FURAN', 'NATURAL']) or 'BIO' in fam_upper:
                return True
        elif cls == 'Recycled_CF':
            if any(x in name_upper for x in ['RECYCLED CFRP', 'RECYCLED']):
                return True
        elif cls == 'GFRP_pultruded':
            if any(x in name_upper for x in ['PULTRUDED GRP', 'PULTRUDED GRP CHANNEL', 'PULTRUDED GRP ROUND TUBE', 'GRP PULTRUDED PROFILE']):
                return True
        elif cls == 'Titanium_composite':
            if any(x in name_upper for x in ['TITANIUM WIRE/CFRP SPRING HYBRID', 'TI/', 'TITANIUM']):
                return True
        elif cls == 'Foam_core':
            if any(x in name_upper for x in ['FOAM', 'BALSA', 'HONEYCOMB', 'NOMEX', 'ROHACELL', 'DIVINYCELL']) or 'FOAM' in fam_upper:
                return True
        elif cls == 'Aerogel':
            if any(x in name_upper for x in ['AEROGEL', 'PYROGEL', 'SPACELOFT']):
                return True
        elif cls == 'PIR':
            if any(x in name_upper for x in ['PIR', 'POLYISOCYANURATE']):
                return True
        elif cls == 'EPS':
            if any(x in name_upper for x in ['EPS', 'EXPANDED POLYSTYRENE', 'FOAMED GLASS']):
                return True
        elif cls == 'Copper_MMC':
            if any(x in name_upper for x in ['COPPER', 'CU/', 'CU-W', 'LITZ']):
                return True
        elif cls == 'Superconductor':
            if any(x in name_upper for x in ['YBCO', 'SUPERCONDUCTING']):
                return True
        elif cls == 'Silver_composite':
            if any(x in name_upper for x in ['SILVER', 'AG']):
                return True
    return False

def get_rich_application(mat: dict, scen_key: str = None) -> str:
    # Fix 5: Richer material descriptions containing primary application, key property advantage, and real-world use case
    name = mat.get('name', '')
    fam = get_material_family(mat)
    E1 = mat.get('E1', 0)
    rho = mat.get('rho', 0)
    sigma_f = mat.get('sigma_f', 0)
    
    # Scenario context overrides
    if scen_key and fam == 'Natural & Bio-Composites':
        if 'cost' in scen_key:
            return (f"Primary Application: Sustainable low-cost structural panels. "
                    f"Key Property Advantage: Renewable resource with competitive "
                    f"E^½/(Cm·ρ) index. Specific Real-World Use Case: "
                    f"Low-budget construction panels and agricultural structures.")
    
    if scen_key and fam == 'Foam, Core & Insulation Materials':
        if 'thermal' in scen_key:
            return (f"Primary Application: Building and industrial thermal insulation. "
                    f"Key Property Advantage: Ultra-low thermal conductivity and density. "
                    f"Specific Real-World Use Case: Cold storage walls and cryogenic pipe lagging.")
        if any(s in scen_key for s in ['stiffness', 'strength', 'buckling']):
            return (f"Primary Application: Lightweight sandwich panel core. "
                    f"Key Property Advantage: Ultra-low density ({rho} kg/m³) "
                    f"maximising E^½/ρ index. Specific Real-World Use Case: "
                    f"Aerospace sandwich structures and racing car bodywork.")
    
    # Specific prominent materials
    name_upper = name.upper()
    if any(x in name_upper for x in ["K1100", "YS-95A", "PITCH"]):
        return f"Primary Application: Spacecraft dimensionally stable structures and satellite thermal straps. Key Property Advantage: Ultra-high elastic modulus ({E1} GPa) and exceptional thermal conductivity. Specific Real-World Use Case: Precision space telescope metering structures and satellite bus panels."
    elif "T300/5208" in name:
        return "Primary Application: Aerospace structural components. Key Property Advantage: Excellent balance of stiffness (132 GPa) and low density (1.58 g/cm³). Specific Real-World Use Case: Legacy military aircraft wing skins and fuselage panels."
    elif "Pure Copper" in name:
        return "Primary Application: Electromagnetic coil windings. Key Property Advantage: High electrical conductivity (58 MS/m) and thermal capacity (385 J/kg·K). Specific Real-World Use Case: MRI gradient coils and conventional electromagnets."
    elif "HTS YBCO" in name:
        return "Primary Application: Superconducting electromagnets. Key Property Advantage: Zero electrical resistance at cryogenic temperatures and high critical magnetic fields. Specific Real-World Use Case: Next-generation particle accelerators and fusion reactor magnet coils."
    elif "Silver/Epoxy" in name:
        return "Primary Application: Conductive adhesive and precision contacts. Key Property Advantage: Ultra-high electrical conductivity (62 MS/m) with good bonding properties. Specific Real-World Use Case: High-frequency RF shielding and satellite electronic packaging."
    elif "Litz Wire" in name:
        return "Primary Application: High-frequency electromagnet coils. Key Property Advantage: Minimized skin effect losses at high frequencies due to transposed strands. Specific Real-World Use Case: Inductive charging pads and high-frequency transformers."
    elif "S2-Glass/Epoxy" in name:
        return "Primary Application: Flexural springs and armor plating. Key Property Advantage: Outstanding specific strength (1700 MPa) and high elastic strain limit. Specific Real-World Use Case: Helicopter rotor blades and blast protection panels."
    elif "Dyneema SK75" in name:
        return "Primary Application: High-tension cables and light armor. Key Property Advantage: Highest specific strength in tension with extremely low density (0.97 g/cm³). Specific Real-World Use Case: Deep-sea mooring ropes and lightweight ballistic vests."
    elif "Spectra 1000" in name:
        return "Primary Application: High-tension tie rods and cables. Key Property Advantage: High tensile strength (2800 MPa) combined with floatable low density (0.97 g/cm³). Specific Real-World Use Case: Aerospace tether systems and commercial fishing lines."
    elif "E-Glass/Polyester" in name:
        return "Primary Application: Mass-market marine hulls and building panels. Key Property Advantage: Extremely low material cost ($3/kg) with reasonable stiffness (40 GPa). Specific Real-World Use Case: Commercial boat hulls and storage tanks."
    elif "E-Glass/Epoxy" in name:
        return "Primary Application: Wind turbine blades and piping. Key Property Advantage: Cost-effective structural performance ($5/kg) and excellent environmental durability. Specific Real-World Use Case: Utility-scale wind turbine spar caps."
    elif "Bamboo/Epoxy" in name:
        return "Primary Application: Sustainable construction and low-load structural panels. Key Property Advantage: Renewable resource with high specific stiffness and low cost ($1/kg). Specific Real-World Use Case: Eco-friendly construction panels and bicycle frames."

    # Generic generation fallback based on family
    if fam == 'Carbon Fiber Reinforced Polymers (CFRP)':
        return f"Primary Application: High-performance structural components. Key Property Advantage: Superior specific stiffness ({E1} GPa) and low density ({rho} kg/m³). Specific Real-World Use Case: Aerospace primary structure skins."
    elif fam == 'Glass Fiber Reinforced Polymers (GFRP)':
        return f"Primary Application: Low-cost structural panels. Key Property Advantage: Cost-effective performance and electrical insulation. Specific Real-World Use Case: Wind turbine blades."
    elif fam == 'Aramid & Synthetic Polymers':
        return f"Primary Application: Impact-tolerant and high-tension components. Key Property Advantage: Excellent tensile strength ({sigma_f} MPa) and high energy absorption. Specific Real-World Use Case: Ballistic containment wraps."
    elif fam == 'Natural & Bio-Composites':
        return f"Primary Application: Sustainable interior and low-load panels. Key Property Advantage: Renewable resource and low material cost. Specific Real-World Use Case: Automotive interior trim panels."
    elif fam == 'Metal Matrix & Hybrid Composites (MMC/FML)':
        return f"Primary Application: Electromagnetics and high-wear components. Key Property Advantage: Combined high electrical/thermal conductivity and mechanical durability. Specific Real-World Use Case: Heavy-duty electrical contacts."
    elif fam == 'Ceramic Matrix Composites (CMC)':
        return f"Primary Application: High-temperature aerospace structures. Key Property Advantage: Extreme thermal stability and oxidation resistance. Specific Real-World Use Case: Jet engine turbine liners."
    elif fam == 'Foam, Core & Insulation Materials':
        return f"Primary Application: Lightweight sandwich structures and insulation. Key Property Advantage: Low density ({rho} kg/m³) and excellent thermal resistance. Specific Real-World Use Case: Cryogenic pipe insulation panels."
    else:
        return f"Primary Application: Industrial specialty applications. Key Property Advantage: Balanced physical properties tailored for target scenarios. Specific Real-World Use Case: Specialized manufacturing fixtures."

def is_duplicate_fibre(mat1: dict, mat2: dict, threshold=0.85) -> bool:
    # Extract fibre name before the slash
    name1 = mat1.get('name') or ''
    name2 = mat2.get('name') or ''
    fibre1 = name1.split('/')[0].strip().lower()
    fibre2 = name2.split('/')[0].strip().lower()
    
    # Strip common brand names to get better matching for actual fiber grades
    for brand in ['torayca', 'toray', 'hexcel', 'solvay', 'cytec', 'teijin', 'toho']:
        fibre1 = fibre1.replace(brand, '').strip()
        fibre2 = fibre2.replace(brand, '').strip()
        
    # Use sequence matching ratio
    from difflib import SequenceMatcher
    ratio = SequenceMatcher(None, fibre1, fibre2).ratio()
    return ratio > threshold

def cosine_similarity(v1: list, v2: list) -> float:
    dot = sum(a * b for a, b in zip(v1, v2))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(a * a for a in v2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)

def init_globals(materials_list: list):
    global E1_MIN, E1_MAX, E2_MIN, E2_MAX, G12_MIN, G12_MAX, RHO_MIN, RHO_MAX
    if not materials_list:
        return
    E1_vals = [m.get('E1', 0.0) for m in materials_list]
    E2_vals = [m.get('E2', 0.0) for m in materials_list]
    G12_vals = [m.get('G12', 0.0) for m in materials_list]
    rho_vals = [m.get('rho', 0.0) for m in materials_list]
    
    E1_MIN, E1_MAX = min(E1_vals), max(E1_vals)
    E2_MIN, E2_MAX = min(E2_vals), max(E2_vals)
    G12_MIN, G12_MAX = min(G12_vals), max(G12_vals)
    RHO_MIN, RHO_MAX = min(rho_vals), max(rho_vals)

LAST_MATERIALS_MTIME = 0.0

def load_materials_if_changed():
    global MATERIALS_DB, LAST_MATERIALS_MTIME
    if LAST_MATERIALS_MTIME is None:
        return
    materials_path = os.path.join(os.path.dirname(__file__), 'materials.json')
    if os.path.exists(materials_path):
        try:
            mtime = os.path.getmtime(materials_path)
            if mtime != LAST_MATERIALS_MTIME:
                with open(materials_path, 'r') as f:
                    MATERIALS_DB = json.load(f)
                init_globals(MATERIALS_DB)
                LAST_MATERIALS_MTIME = mtime
                logger.info(f"Loaded {len(MATERIALS_DB)} materials from materials.json (mtime: {mtime})")
        except Exception as e:
            logger.error(f"Failed to reload materials.json: {e}")

def guess_scenario_key(label: str) -> str:
    if not label:
        return ''
    for key, sc in SCENARIOS.items():
        if sc['label'] == label:
            return key
    return ''

@app.on_event("startup")
def startup_event():
    global MATERIALS_DB, XGB_MODEL, MODEL_LOADED
    
    # Load materials
    load_materials_if_changed()

    # Load XGBoost model
    model_path = os.path.join(os.path.dirname(__file__), 'train', 'xgb_model.json')
    if os.path.exists(model_path):
        try:
            XGB_MODEL = xgb.XGBRanker()
            XGB_MODEL.load_model(model_path)
            MODEL_LOADED = True
            print("Successfully loaded XGBoost Ranker model.")
        except Exception as e:
            print(f"Failed to load XGBoost model from {model_path}: {e}")
            MODEL_LOADED = False
    else:
        print(f"XGBoost model file not found at {model_path}")
        MODEL_LOADED = False

    # Startup Check: Candidate pool distribution for all 9 scenarios
    for scen_key in SCENARIOS.keys():
        candidates = [m for m in MATERIALS_DB if matches_scenario_classes(m, scen_key)]
        families = [get_material_family(m) for m in candidates]
        from collections import Counter
        dist = Counter(families)
        logger.info(f"Scenario '{scen_key}' candidate pool: {len(candidates)} total. Family distribution: {dict(dist)}")
        
        if scen_key in ['beam_min_cost_stiffness', 'beam_min_cost_strength', 'column_min_cost_buckling']:
            gfrp_count = dist.get('Glass Fiber Reinforced Polymers (GFRP)', 0)
            assert gfrp_count >= 15, f"Expected at least 15 GFRP materials in {scen_key}, found {gfrp_count}"

    # Startup Check: Bidirectional description validation
    for mat in MATERIALS_DB:
        desc = mat.get('description', '').lower()
        name = mat.get('name', '')
        tags = mat.get('scenario_tags', [])
        
        # Check 1: Structural material with insulation description
        if any(s in tags for s in ['beam_stiffness', 'beam_strength', 'tie_stiffness']):
            if any(kw in desc for kw in ['insulation', 'thermal board', 'foam core']):
                logger.warning(f"DESC MISMATCH: {name} tagged structural but description mentions insulation")

        # Check 2: Insulation material with structural description
        if 'thermal_insulation' in tags:
            if any(kw in desc for kw in ['wind turbine', 'aerospace skins', 'structural panel', 'primary structure']):
                logger.warning(f"DESC MISMATCH: {name} tagged insulation but description mentions structural application")

# Pydantic input models
class DVals(BaseModel):
    dx: float
    dy: float
    dxy: float

class IndicesM123(BaseModel):
    M1: float
    M2: Optional[float] = None
    M3: Optional[float] = None
    E_eff: float

class MsiCtx(BaseModel):
    label: str
    value: Optional[float] = None
    units: str
    rho_eff: float

class RecommendationRequest(BaseModel):
    dVals: DVals
    indicesM123: IndicesM123
    msiCtx: Optional[MsiCtx] = None
    count: int = 5
    theta: float

def compute_mat_msi(mat: dict, scen_key: str) -> Optional[float]:
    if scen_key not in SCENARIOS:
        return None
    try:
        sc = SCENARIOS[scen_key]
        return sc['compute'](
            E=mat.get('E1', 1),
            sigma=mat.get('sigma_f', 0),
            rho=mat.get('rho', 1000) / 1000.0, # kg/m³ -> g/cm³
            Cm=mat.get('Cm', 1),
            alpha=mat.get('alpha', 1),
            kappa=mat.get('kappa', 0),
            Cp=mat.get('Cp', 500)
        )
    except Exception:
        return None

def render_html_cards(materials: list, msi_units: str) -> str:
    html_parts = []
    for i, m in enumerate(materials):
        bench_status = (m.get('vs_benchmark') or '').lower()
        msi_val = m.get('msi_value')
        msi_display = f"{msi_val:.3f}" if msi_val is not None and math.isfinite(msi_val) else '—'

        props = [
            {'label': 'E₁', 'value': f"{m.get('E1_GPa')} GPa" if m.get('E1_GPa') is not None else '—'},
            {'label': 'E₂', 'value': f"{m.get('E2_GPa')} GPa" if m.get('E2_GPa') is not None else '—'},
            {'label': 'G₁₂', 'value': f"{m.get('G12_GPa')} GPa" if m.get('G12_GPa') is not None else '—'},
            {'label': 'ρ', 'value': f"{m.get('rho_kg_m3')} kg/m³" if m.get('rho_kg_m3') is not None else '—'},
        ]
        
        props_html = "".join([
            f'<div class="mat-prop"><span class="mat-prop-label">{p["label"]}</span><span class="mat-prop-value">{p["value"]}</span></div>'
            for p in props
        ])

        html_parts.append(f"""
        <div class="mat-card" style="--card-index:{i}">
          <div class="mat-card-header">
            <div class="mat-name-row">
              <span class="mat-index">{i + 1}</span>
              <span class="mat-name">{m.get('name', 'Unknown Material')}</span>
            </div>
            <span class="mat-family-badge">{m.get('material_family', '')}</span>
          </div>
          <div class="mat-props-grid">{props_html}</div>
          <div class="mat-msi-row">
            <span class="mat-msi-label">MSI</span>
            <span class="mat-msi-value">{msi_display}</span>
            <span class="mat-msi-units">{msi_units}</span>
          </div>
          <p class="mat-application">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="1.8" stroke-linecap="round" width="11" height="11">
              <circle cx="12" cy="12" r="10"/>
              <line x1="12" y1="8" x2="12" y2="12"/>
              <line x1="12" y1="16" x2="12.01" y2="16"/>
            </svg>
            {m.get('application', '')}
          </p>
        </div>""")
    return "".join(html_parts)

@app.post("/api/recommend-materials")
async def recommend_materials(req: RecommendationRequest):
    load_materials_if_changed()
    if not MATERIALS_DB:
        raise HTTPException(status_code=500, detail="Materials database not loaded.")

    E_eff = req.indicesM123.E_eff
    rho_lam = req.msiCtx.rho_eff * 1000 if req.msiCtx else 1600
    scenKey = guess_scenario_key(req.msiCtx.label) if req.msiCtx else ''
    
    Dx = req.dVals.dx
    Dy = req.dVals.dy
    ortho_lam = Dx / Dy if Dy > 0 else Dx

    benchmarkMSI = req.msiCtx.value if req.msiCtx else None
    msiUnits = req.msiCtx.units if req.msiCtx else ''

    # --- Fix 2: Scenario-specific candidate pre-filtering ---
    candidates = []
    allowed_classes = SCENARIO_CLASS_MAPPING.get(scenKey, [])
    logger.info(f"Fix 2 Candidate Pre-filtering: active scenario is {scenKey}, allowed classes are {allowed_classes}")
    
    is_beam_column_tie = any(s in scenKey for s in ['beam', 'column', 'tie'])
    is_other_structural = any(s in scenKey for s in ['spring', 'strength'])
    
    if is_beam_column_tie:
        min_E1_threshold = 15.0
    elif is_other_structural:
        min_E1_threshold = 10.0
    else:
        min_E1_threshold = None
    
    for mat in MATERIALS_DB:
        # Exclude low-stiffness structural materials
        if min_E1_threshold is not None and mat.get('E1', 0.0) < min_E1_threshold:
            logger.info(f"Structural Validity Filter: Excluded '{mat['name']}' because E1 = {mat.get('E1')} GPa < {min_E1_threshold} GPa")
            continue
            
        if matches_scenario_classes(mat, scenKey):
            candidates.append(mat)
        else:
            logger.info(f"Fix 2 Candidate Pre-filtering: Removed {mat['name']} because it does not match scenario classes {allowed_classes}")
            
    # Fallback to all materials if no matches found
    if not candidates:
        logger.info("Fix 2 Candidate Pre-filtering: No matches found, falling back to full materials pool")
        candidates = [m for m in MATERIALS_DB if not (min_E1_threshold is not None and m.get('E1', 0.0) < min_E1_threshold)]

    # --- Fix 4: Scenario anchor materials injection ---
    if scenKey in ANCHORS:
        anchor_names = ANCHORS[scenKey]
        logger.info(f"Fix 4 Anchors: checking anchor materials {anchor_names} for scenario {scenKey}")
        candidate_names = {c['name'] for c in candidates}
        for a_name in anchor_names:
            if a_name not in candidate_names:
                # Find in database
                found = next((m for m in MATERIALS_DB if m['name'] == a_name), None)
                if found:
                    if min_E1_threshold is not None and found.get('E1', 0.0) < min_E1_threshold:
                        logger.warning(f"Structural Validity Filter: Anchor {a_name} excluded due to E1 < {min_E1_threshold} GPa")
                        continue
                    try:
                        _ = compute_mat_msi(found, scenKey)
                        candidates.append(found)
                        logger.info(f"Fix 4 Anchors: Injected anchor material '{a_name}' into candidate pool")
                    except (KeyError, ZeroDivisionError, TypeError, Exception) as e:
                        logger.warning(f"Anchor {a_name} skipped: {e}")
                else:
                    logger.warning(f"Fix 4 Anchors: Anchor '{a_name}' specified but not found in MATERIALS_DB")

    # --- Compute similarity score vectors (Fix 6) ---
    # Approximate user input properties
    user_E1 = E_eff
    user_E2 = E_eff / ortho_lam if ortho_lam > 0 else E_eff
    user_G12 = E_eff / 5.0
    user_rho = rho_lam

    # --- Fix Bug B: Apply anisotropy bias BEFORE scoring ---
    user_input = {
        'theta': req.theta,
        'E1': user_E1,
        'E2': user_E2
    }
    bias = get_anisotropy_bias(user_input)
    logger.info(f"Bug B Debug - Received theta: {req.theta}, E1: {user_E1:.2f}, E2: {user_E2:.2f}, bias: {bias}")
    logger.info("Order Verification: filter_by_anisotropy is about to be executed.")
    candidates = filter_by_anisotropy(candidates, bias)
    logger.info("Order Verification: filter_by_anisotropy has run. Moving to MSI scoring loop next.")

    # Helper function to normalize
    def norm(val, v_min, v_max):
        if v_max == v_min:
            return 0.0
        return (val - v_min) / (v_max - v_min)

    is_stiffness = 'stiffness' in scenKey or 'buckling' in scenKey
    w_E1 = 2.0 if is_stiffness else 1.0
    w_E2 = 1.0
    w_G12 = 1.0
    w_rho = 0.5 if is_stiffness else 1.0

    user_vector = [
        norm(user_E1, E1_MIN, E1_MAX) * w_E1,
        norm(user_E2, E2_MIN, E2_MAX) * w_E2,
        norm(user_G12, G12_MIN, G12_MAX) * w_G12,
        norm(user_rho, RHO_MIN, RHO_MAX) * w_rho
    ]

    raw_candidates_scored = []
    candidate_msis = []

    for mat in candidates:
        # Calculate raw MSI value
        mat_msi = compute_mat_msi(mat, scenKey)
        if mat_msi is not None:
            candidate_msis.append(mat_msi)

        # Normalize material property vectors
        mat_vector = [
            norm(mat.get('E1', 0.0), E1_MIN, E1_MAX) * w_E1,
            norm(mat.get('E2', 0.0), E2_MIN, E2_MAX) * w_E2,
            norm(mat.get('G12', 0.0), G12_MIN, G12_MAX) * w_G12,
            norm(mat.get('rho', 0.0), RHO_MIN, RHO_MAX) * w_rho
        ]

        # Calculate cosine similarity (Fix 6)
        cos_sim = cosine_similarity(mat_vector, user_vector)

        # Calculate scenario performance parameters
        perf_kappa = min(mat.get('kappa', 0.0) / 25.0, 1.0)
        perf_Cp = min(mat.get('Cp', 500.0) / 2000.0, 1.0)
        perf_thermal_ins = max(0.0, 1.0 - mat.get('alpha', 1.0) / 2.0)
        perf_cost = 1.0 - min(mat.get('Cm', 1.0) / 500.0, 1.0)
        
        sim_E = max(0.0, 1.0 - abs(mat.get('E1', 1.0) - E_eff) / max(E_eff, 1.0))
        sim_rho = max(0.0, 1.0 - abs(mat.get('rho', 1000.0) - rho_lam) / max(rho_lam, 1.0))
        sim_ortho = max(0.0, 1.0 - abs((mat.get('E1', 1.0)/max(mat.get('E2', 1.0), 1.0)) - ortho_lam) / max(ortho_lam, 1.0))
        
        D_log = math.log10(max(Dx, 0.01))
        sigma_need = 500.0 + ((D_log + 2.0) / 5.0) * 2500.0
        sim_strength = max(0.0, 1.0 - abs(mat.get('sigma_f', 0.0) - sigma_need) / max(sigma_need, 1.0))

        # Fix 3: Apply scenario-specific feature weight vectors for similarity component
        if scenKey == 'em_max_field':
            sim_score = 0.6 * (0.7 * perf_kappa + 0.3 * perf_Cp) + 0.4 * (0.5 * sim_E + 0.3 * sim_rho + 0.2 * sim_ortho)
        elif scenKey == 'thermal_min_cost':
            sim_score = 0.6 * (0.7 * perf_thermal_ins + 0.3 * perf_cost) + 0.4 * (0.5 * sim_E + 0.3 * sim_rho + 0.2 * sim_ortho)
        elif scenKey == 'spring_min_weight_energy':
            sim_score = 0.6 * sim_strength + 0.4 * (0.4 * sim_E + 0.4 * sim_rho + 0.2 * sim_ortho)
        elif scenKey in ['beam_min_weight_stiffness', 'tie_min_weight_stiffness']:
            sim_score = 0.5 * sim_E + 0.3 * sim_rho + 0.2 * sim_ortho
        else:
            sim_score = 0.4 * sim_E + 0.2 * sim_rho + 0.2 * sim_ortho + 0.2 * sim_strength

        raw_candidates_scored.append({
            'mat': mat,
            'mat_msi': mat_msi,
            'cos_sim': cos_sim,
            'sim_score': sim_score
        })

    # Range of MSIs for normalization
    msi_min = min(candidate_msis) if candidate_msis else 0.0
    msi_max = max(candidate_msis) if candidate_msis else 1.0
    msi_range = (msi_max - msi_min) or 1.0

    scored_materials = []
    
    # Calculate final combined scores (Fix 6)
    for c in raw_candidates_scored:
        mat = c['mat']
        mat_msi = c['mat_msi']
        
        norm_msi = (mat_msi - msi_min) / msi_range if mat_msi is not None else 0.0
        combined_score = 0.7 * norm_msi + 0.3 * c['cos_sim']
        
        # Scale to 0-100%
        match_score = combined_score * 100.0

        # Adjust for benchmark MSI penalty
        vs_benchmark = 'above'
        if benchmarkMSI is not None and mat_msi is not None:
            if mat_msi >= benchmarkMSI:
                vs_benchmark = 'above'
            elif mat_msi >= benchmarkMSI * 0.88:
                vs_benchmark = 'near'
            else:
                vs_benchmark = 'below'
            
            if vs_benchmark == 'below':
                match_score -= 500.0

        # Fix 5: Generate richer material descriptions
        rich_description = get_rich_application(mat)

        scored_materials.append({
            'name': mat.get('name'),
            'E1_GPa': mat.get('E1'),
            'E2_GPa': mat.get('E2'),
            'G12_GPa': mat.get('G12'),
            'rho_kg_m3': mat.get('rho'),
            'msi_value': mat_msi,
            'vs_benchmark': vs_benchmark,
            'application': rich_description,
            'score': match_score,
            'material_family': get_material_family(mat)  # Add material_family field
        })

    # Sort candidates by MSI descending before deduplication and diversity checks (Fix 1)
    scored_materials.sort(key=lambda x: (x['msi_value'] is not None, x['msi_value'] or -1e9), reverse=True)

    # Calculate top MSI and the 50% threshold for diversity check (Issue 2)
    top_msi = scored_materials[0]['msi_value'] if (scored_materials and scored_materials[0]['msi_value'] is not None) else None
    min_msi_threshold = top_msi * 0.50 if (top_msi is not None and top_msi > 0) else None

    # --- Fix 1: Deduplicate results (within 0.1% MSI threshold or fiber similarity) ---
    deduplicated = []
    for item in scored_materials:
        item_msi = item['msi_value']
        if item_msi is None:
            deduplicated.append(item)
            continue
        
        # Check if we already have a material with a near-identical MSI score or same fiber name (Issue 1)
        is_duplicate = False
        for existing in deduplicated:
            exist_msi = existing['msi_value']
            
            # MSI score check
            msi_dup = False
            if exist_msi is not None:
                diff_percentage = abs(item_msi - exist_msi) / max(abs(item_msi), abs(exist_msi), 1e-9)
                if diff_percentage <= 0.001:
                    msi_dup = True
            
            # Fiber name similarity check (Issue 1)
            fibre_dup = is_duplicate_fibre(item, existing, threshold=0.85)

            if msi_dup or fibre_dup:
                is_duplicate = True
                if msi_dup:
                    logger.info(f"Fix 1 Deduplication (MSI): Removed '{item['name']}' (MSI: {item_msi:.4f}) because it is within 0.1% of '{existing['name']}' (MSI: {exist_msi:.4f})")
                else:
                    logger.info(f"Fix 1 Deduplication (Fiber Similarity): Removed '{item['name']}' because it matches '{existing['name']}'")
                break
        if not is_duplicate:
            deduplicated.append(item)

    # --- Fix 3: Material family diversity enforcement ---
    top_n = deduplicated[:5]
    families_in_top = [m['material_family'] for m in top_n]
    unique_fams = set(families_in_top)
    
    logger.info(f"Fix 3 Diversity Enforcement: Unique families in initial top 5: {unique_fams}")

    if len(unique_fams) < 3 and len(deduplicated) >= 3:
        # Collect candidates from unrepresented families
        other_candidates = deduplicated[5:]
        other_fams = {}
        for m in other_candidates:
            fam = m['material_family']
            if fam not in unique_fams and fam not in other_fams:
                # Exclude if it does not meet the MSI threshold (Issue 2)
                if min_msi_threshold is not None and (m['msi_value'] is None or m['msi_value'] < min_msi_threshold):
                    logger.info(f"Fix 3 Diversity: Skipped '{m['name']}' because MSI {m['msi_value']} is below 50% of top MSI {top_msi}")
                    continue
                other_fams[fam] = m
        
        # Sort unrepresented by score descending (or MSI)
        sorted_underrepresented = list(other_fams.values())
        sorted_underrepresented.sort(key=lambda x: (x['msi_value'] is not None, x['msi_value'] or -1e9), reverse=True)
        
        # Count occurrences of families in top_n
        from collections import Counter
        fam_counts = Counter(families_in_top)
        
        injected_idx = 0
        while len(unique_fams) < 3 and injected_idx < len(sorted_underrepresented):
            # Find the family in top_n with highest frequency
            most_common_fam, count = fam_counts.most_common(1)[0]
            if count <= 1:
                break  # No duplicate families to replace
                
            # Replace the lowest ranked material in top_n belonging to most_common_fam
            for idx in reversed(range(len(top_n))):
                m = top_n[idx]
                if m['material_family'] == most_common_fam:
                    replacement = sorted_underrepresented[injected_idx]
                    old_name = m['name']
                    new_name = replacement['name']
                    top_n[idx] = replacement
                    
                    # Update unique families and counter
                    new_fam = replacement['material_family']
                    unique_fams.add(new_fam)
                    fam_counts[most_common_fam] -= 1
                    fam_counts[new_fam] += 1
                    
                    logger.info(f"Fix 3 Diversity Enforcement: Replaced '{old_name}' (Family: {most_common_fam}) with '{new_name}' (Family: {new_fam})")
                    injected_idx += 1
                    break

    # Clean up negative scores for final rendering
    for m in top_n:
        m['score'] = max(0, round(m['score']))

    # Render HTML representation matching api.js output
    html_cards = render_html_cards(top_n, msiUnits)

    return {
        "materials": top_n,
        "html": html_cards
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app_backend:app", host="0.0.0.0", port=9000, reload=True)
