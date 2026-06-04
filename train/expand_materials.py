#!/usr/bin/env python3
"""
Expand the materials database with physically realistic new entries.
Adds ~120 new materials across under-represented categories and new families.
Outputs the expanded materials.json and a JS snippet for api.js MATERIAL_DB.
"""
import json
import os

# ── Load existing materials ──
with open('../materials.json', 'r') as f:
    existing = json.load(f)

existing_names = {m['name'] for m in existing}

# ── New materials to add ──
# Each entry must have: name, E1, E2, G12, rho, sigma_f, Cm, alpha, kappa, Cp, tags, application
# Tags chosen using the same criteria as api.js:
#   beam_min_weight_stiffness  : high E/ρ
#   tie_min_weight_stiffness   : high E/ρ (axial)
#   beam_min_weight_strength   : high σ/ρ
#   beam_min_cost_stiffness    : high E/Cm
#   beam_min_cost_strength     : high σ/Cm
#   column_min_cost_buckling   : high E^½/Cm
#   spring_min_weight_energy   : high σ²/(E·ρ)
#   thermal_min_cost           : low α (thermal cond.), low Cm
#   em_max_field               : high κ (elec. cond.)

NEW_MATERIALS = [
    # ══ HIGH-PERFORMANCE UD CFRP VARIANTS ══
    {
        "name": "T700SC/LY556 Carbon/Epoxy (UD)",
        "E1": 125, "E2": 8.0, "G12": 4.0, "rho": 1540, "sigma_f": 2400,
        "Cm": 48, "alpha": 0.78, "kappa": 0.05, "Cp": 920,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength", "beam_min_cost_stiffness", "spring_min_weight_energy"],
        "application": "Cost-efficient Toray T700SC with hot-cure epoxy; wind turbine spar caps and drone frames."
    },
    {
        "name": "T300/914 Carbon/Epoxy (UD)",
        "E1": 130, "E2": 10.0, "G12": 5.5, "rho": 1580, "sigma_f": 1450,
        "Cm": 75, "alpha": 0.85, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_cost_stiffness"],
        "application": "Hexcel 914 toughened epoxy system; legacy military aircraft repair patches and wing skins."
    },
    {
        "name": "HTS40/Epoxy (UD)",
        "E1": 120, "E2": 8.5, "G12": 4.5, "rho": 1530, "sigma_f": 2300,
        "Cm": 55, "alpha": 0.80, "kappa": 0.05, "Cp": 910,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength", "beam_min_cost_stiffness"],
        "application": "Toho Tenax HTS40; automotive structural components and industrial pressure vessels."
    },
    {
        "name": "STS40/Epoxy (UD)",
        "E1": 110, "E2": 8.0, "G12": 4.2, "rho": 1520, "sigma_f": 2100,
        "Cm": 45, "alpha": 0.78, "kappa": 0.05, "Cp": 910,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength", "beam_min_cost_stiffness", "beam_min_cost_strength"],
        "application": "Teijin standard-modulus fibre for cost-effective industrial CFRP applications."
    },
    {
        "name": "T1100G/Epoxy (UD)",
        "E1": 175, "E2": 8.5, "G12": 4.8, "rho": 1560, "sigma_f": 3200,
        "Cm": 220, "alpha": 0.84, "kappa": 0.06, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength", "spring_min_weight_energy"],
        "application": "Toray next-gen fibre exceeding T1000G; advanced aerospace primary structures."
    },
    {
        "name": "M55J/Epoxy (UD)",
        "E1": 340, "E2": 6.0, "G12": 4.0, "rho": 1620, "sigma_f": 1650,
        "Cm": 320, "alpha": 0.98, "kappa": 0.10, "Cp": 850,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness"],
        "application": "Toray high-modulus fibre for satellite antenna reflectors and telescope booms."
    },
    {
        "name": "T800H/Epoxy Toughened (UD)",
        "E1": 155, "E2": 9.5, "G12": 5.2, "rho": 1560, "sigma_f": 2600,
        "Cm": 105, "alpha": 0.83, "kappa": 0.06, "Cp": 910,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength", "spring_min_weight_energy"],
        "application": "Toray T800H with toughened resin for damage-tolerant fuselage panels and wing boxes."
    },
    {
        "name": "IM10/Epoxy (UD)",
        "E1": 172, "E2": 9.0, "G12": 5.0, "rho": 1570, "sigma_f": 2900,
        "Cm": 200, "alpha": 0.88, "kappa": 0.06, "Cp": 905,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength", "spring_min_weight_energy"],
        "application": "Hexcel IM10 ultra-high-strength intermediate-modulus fibre for next-gen aerostructures."
    },

    # ══ WOVEN & MULTIAXIAL CFRP ══
    {
        "name": "Woven Carbon/Epoxy 5HS Satin",
        "E1": 68, "E2": 68, "G12": 5.2, "rho": 1560, "sigma_f": 880,
        "Cm": 90, "alpha": 0.76, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_cost_stiffness"],
        "application": "5-harness satin CFRP for complex double-curvature aero surfaces and nacelle liners."
    },
    {
        "name": "Woven Carbon/Epoxy 8HS Satin",
        "E1": 72, "E2": 72, "G12": 5.0, "rho": 1555, "sigma_f": 860,
        "Cm": 92, "alpha": 0.75, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_cost_stiffness"],
        "application": "8-harness satin weave with excellent drapeability for doubly-curved aerospace panels."
    },
    {
        "name": "Biaxial NCF Carbon/Epoxy [0/90]",
        "E1": 75, "E2": 75, "G12": 4.8, "rho": 1550, "sigma_f": 950,
        "Cm": 80, "alpha": 0.78, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_cost_stiffness"],
        "application": "Non-crimp fabric biaxial CFRP for wind blade shells and marine racing hulls."
    },
    {
        "name": "Triaxial NCF Carbon/Epoxy [0/±45]",
        "E1": 55, "E2": 40, "G12": 18, "rho": 1560, "sigma_f": 720,
        "Cm": 85, "alpha": 0.80, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "beam_min_cost_stiffness"],
        "application": "Triaxial NCF with excellent shear performance for torsion-loaded racing car chassis tubes."
    },
    {
        "name": "Spread-Tow Carbon/Epoxy Fabric",
        "E1": 70, "E2": 70, "G12": 5.5, "rho": 1540, "sigma_f": 1000,
        "Cm": 150, "alpha": 0.80, "kappa": 0.05, "Cp": 905,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "Ultra-thin spread-tow woven fabric for high-performance sporting goods and UAV skins."
    },

    # ══ THERMOPLASTIC CFRP ══
    {
        "name": "CF/PEKK Thermoplastic (UD)",
        "E1": 137, "E2": 9.0, "G12": 5.0, "rho": 1580, "sigma_f": 2050,
        "Cm": 190, "alpha": 0.72, "kappa": 0.05, "Cp": 1040,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "PEKK-matrix CFRP for weldable thermoplastic aerostructures and out-of-autoclave processing."
    },
    {
        "name": "CF/LM-PAEK Thermoplastic (UD)",
        "E1": 133, "E2": 8.5, "G12": 4.8, "rho": 1570, "sigma_f": 1980,
        "Cm": 170, "alpha": 0.70, "kappa": 0.05, "Cp": 1030,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "Low-melt PAEK for automated fibre placement thermoplastic fuselage skin panels."
    },
    {
        "name": "CF/Elium Thermoplastic (UD)",
        "E1": 120, "E2": 8.0, "G12": 4.2, "rho": 1500, "sigma_f": 1800,
        "Cm": 40, "alpha": 0.65, "kappa": 0.04, "Cp": 1100,
        "tags": ["beam_min_weight_stiffness", "beam_min_cost_stiffness", "beam_min_cost_strength"],
        "application": "Arkema Elium recyclable liquid thermoplastic resin infusion CFRP for wind blades."
    },

    # ══ GLASS FIBRE VARIANTS ══
    {
        "name": "ECR-Glass/Epoxy (UD)",
        "E1": 44, "E2": 11, "G12": 5.0, "rho": 2050, "sigma_f": 980,
        "Cm": 7, "alpha": 0.33, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Corrosion-resistant ECR glass for chemical plant ducting and flue gas desulphurisation."
    },
    {
        "name": "C-Glass/Epoxy (UD)",
        "E1": 40, "E2": 10, "G12": 4.0, "rho": 2000, "sigma_f": 750,
        "Cm": 5, "alpha": 0.30, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Chemical-resistant C-glass for acid-resistant pipework and chemical storage liners."
    },
    {
        "name": "D-Glass/Epoxy (UD)",
        "E1": 38, "E2": 9, "G12": 3.5, "rho": 1900, "sigma_f": 680,
        "Cm": 8, "alpha": 0.28, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "thermal_min_cost"],
        "application": "Low-dielectric D-glass for microwave-transparent radomes and PCB laminates."
    },
    {
        "name": "HiPer-tex Glass/Epoxy (UD)",
        "E1": 58, "E2": 15, "G12": 7.5, "rho": 2010, "sigma_f": 1900,
        "Cm": 14, "alpha": 0.39, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "spring_min_weight_energy", "thermal_min_cost"],
        "application": "3B HiPer-tex high-performance glass fibre for wind blade spar caps and leaf springs."
    },
    {
        "name": "Woven S-Glass/Epoxy Fabric",
        "E1": 30, "E2": 30, "G12": 6.0, "rho": 1990, "sigma_f": 550,
        "Cm": 14, "alpha": 0.38, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Woven S-glass fabric for ballistic armour backing and structural boat hull reinforcement."
    },

    # ══ ARAMID VARIANTS ══
    {
        "name": "Technora/Epoxy (UD)",
        "E1": 72, "E2": 5.0, "G12": 2.2, "rho": 1400, "sigma_f": 1600,
        "Cm": 42, "alpha": 0.04, "kappa": 0.0, "Cp": 1400,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength", "thermal_min_cost"],
        "application": "Teijin co-polymer aramid with superior chemical and UV resistance for marine structures."
    },
    {
        "name": "Kevlar 149/Epoxy (UD)",
        "E1": 105, "E2": 6.0, "G12": 2.8, "rho": 1400, "sigma_f": 1200,
        "Cm": 60, "alpha": 0.04, "kappa": 0.0, "Cp": 1420,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "thermal_min_cost"],
        "application": "Highest-modulus aramid fibre for dimensionally stable cable and tension-member applications."
    },
    {
        "name": "Woven Kevlar/Epoxy Fabric",
        "E1": 30, "E2": 30, "G12": 5.0, "rho": 1400, "sigma_f": 500,
        "Cm": 38, "alpha": 0.04, "kappa": 0.0, "Cp": 1420,
        "tags": ["beam_min_weight_strength", "thermal_min_cost"],
        "application": "Balanced aramid fabric for soft body armour, helmets, and blast containment wraps."
    },
    {
        "name": "Vectran/Epoxy (UD)",
        "E1": 65, "E2": 4.0, "G12": 2.0, "rho": 1400, "sigma_f": 1700,
        "Cm": 80, "alpha": 0.04, "kappa": 0.0, "Cp": 1100,
        "tags": ["beam_min_weight_strength", "spring_min_weight_energy", "thermal_min_cost"],
        "application": "Kuraray liquid crystal polymer fibre; Mars airbag landing systems and cut-resistant gloves."
    },

    # ══ NATURAL FIBRE COMPOSITES ══
    {
        "name": "Flax/Epoxy (UD)",
        "E1": 28, "E2": 5.0, "G12": 2.0, "rho": 1300, "sigma_f": 280,
        "Cm": 5, "alpha": 0.14, "kappa": 0.0, "Cp": 1500,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "European flax composite for automotive interior panels and sustainable sporting goods."
    },
    {
        "name": "Hemp/Epoxy (UD)",
        "E1": 20, "E2": 4.0, "G12": 1.5, "rho": 1250, "sigma_f": 220,
        "Cm": 3, "alpha": 0.12, "kappa": 0.0, "Cp": 1500,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Industrial hemp composite for sustainable building panels and automotive door liners."
    },
    {
        "name": "Jute/Polyester (UD)",
        "E1": 16, "E2": 3.5, "G12": 1.2, "rho": 1200, "sigma_f": 180,
        "Cm": 2, "alpha": 0.13, "kappa": 0.0, "Cp": 1400,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Ultra-low-cost jute composite for packaging, furniture, and non-structural building panels."
    },
    {
        "name": "Kenaf/Epoxy (UD)",
        "E1": 18, "E2": 4.0, "G12": 1.4, "rho": 1200, "sigma_f": 200,
        "Cm": 2, "alpha": 0.11, "kappa": 0.0, "Cp": 1450,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Kenaf bast fibre composite for automotive parcel shelves and green building cladding."
    },
    {
        "name": "Coir/Polyester (Woven)",
        "E1": 5, "E2": 5, "G12": 1.0, "rho": 1100, "sigma_f": 80,
        "Cm": 1, "alpha": 0.10, "kappa": 0.0, "Cp": 1500,
        "tags": ["beam_min_cost_strength", "thermal_min_cost"],
        "application": "Coconut coir composite for low-cost thermal insulation and erosion control geotextiles."
    },
    {
        "name": "Ramie/Epoxy (UD)",
        "E1": 25, "E2": 4.5, "G12": 1.8, "rho": 1280, "sigma_f": 260,
        "Cm": 4, "alpha": 0.13, "kappa": 0.0, "Cp": 1450,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "High-cellulose ramie fibre composite for sustainable packaging and structural panels."
    },
    {
        "name": "Abaca/Epoxy (UD)",
        "E1": 19, "E2": 4.0, "G12": 1.3, "rho": 1230, "sigma_f": 240,
        "Cm": 3, "alpha": 0.12, "kappa": 0.0, "Cp": 1450,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Manila hemp composite for marine cordage replacement and biodegradable structural panels."
    },

    # ══ BASALT FIBRE VARIANTS ══
    {
        "name": "Basalt/Vinyl Ester (UD)",
        "E1": 85, "E2": 12, "G12": 3.5, "rho": 2100, "sigma_f": 1200,
        "Cm": 10, "alpha": 0.40, "kappa": 0.0, "Cp": 860,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Corrosion-resistant basalt composite for chemical plant infrastructure and rebar replacement."
    },
    {
        "name": "Woven Basalt/Epoxy Fabric",
        "E1": 45, "E2": 45, "G12": 5.0, "rho": 2100, "sigma_f": 500,
        "Cm": 9, "alpha": 0.38, "kappa": 0.0, "Cp": 860,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Woven basalt fabric for fire-resistant panels, exhaust wraps, and infrastructure repair."
    },
    {
        "name": "Basalt/PEEK Thermoplastic (UD)",
        "E1": 88, "E2": 12.5, "G12": 4.0, "rho": 2150, "sigma_f": 1300,
        "Cm": 35, "alpha": 0.42, "kappa": 0.0, "Cp": 1050,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Recyclable thermoplastic basalt composite for chemical-resistant and fire-safe structures."
    },

    # ══ CERAMIC MATRIX COMPOSITES (CMC) ══
    {
        "name": "SiC/SiC CMC",
        "E1": 250, "E2": 250, "G12": 100, "rho": 2700, "sigma_f": 300,
        "Cm": 3000, "alpha": 25, "kappa": 0.0, "Cp": 750,
        "tags": [],
        "application": "Silicon carbide fibre/matrix CMC for jet engine turbine shrouds and combustor liners."
    },
    {
        "name": "C/SiC CMC",
        "E1": 180, "E2": 180, "G12": 70, "rho": 2200, "sigma_f": 280,
        "Cm": 2500, "alpha": 40, "kappa": 0.5, "Cp": 800,
        "tags": [],
        "application": "Carbon fibre/SiC matrix CMC for aircraft brake discs and re-entry thermal protection."
    },
    {
        "name": "C/C Composite",
        "E1": 200, "E2": 200, "G12": 80, "rho": 1700, "sigma_f": 250,
        "Cm": 2000, "alpha": 120, "kappa": 2.0, "Cp": 720,
        "tags": ["beam_min_weight_stiffness"],
        "application": "Carbon/carbon composite for rocket nozzle throats, Formula 1 brake discs, and furnace elements."
    },
    {
        "name": "Alumina/Alumina CMC (Ox-Ox)",
        "E1": 200, "E2": 200, "G12": 80, "rho": 3500, "sigma_f": 280,
        "Cm": 1800, "alpha": 12, "kappa": 0.0, "Cp": 880,
        "tags": [],
        "application": "Oxide-oxide CMC for exhaust-washed structures and turbine engine combustor insulation."
    },

    # ══ METAL MATRIX COMPOSITES (MMC) ══
    {
        "name": "Al/SiC Particle MMC (20vol%)",
        "E1": 100, "E2": 100, "G12": 38, "rho": 2800, "sigma_f": 450,
        "Cm": 30, "alpha": 140, "kappa": 18, "Cp": 850,
        "tags": ["em_max_field", "beam_min_cost_stiffness"],
        "application": "Aluminium-SiC particulate composite for electronic packaging and brake rotors."
    },
    {
        "name": "Al/SiC Fibre MMC (UD)",
        "E1": 210, "E2": 120, "G12": 55, "rho": 2900, "sigma_f": 800,
        "Cm": 150, "alpha": 100, "kappa": 15, "Cp": 820,
        "tags": ["beam_min_weight_stiffness", "em_max_field"],
        "application": "Continuous SiC fibre reinforced aluminium for high-temperature fan blades and struts."
    },
    {
        "name": "Al/B4C MMC (Neutron Absorber)",
        "E1": 115, "E2": 115, "G12": 45, "rho": 2600, "sigma_f": 380,
        "Cm": 80, "alpha": 120, "kappa": 12, "Cp": 900,
        "tags": ["em_max_field", "beam_min_cost_stiffness"],
        "application": "Boron carbide aluminium composite for nuclear spent fuel storage racks and shielding."
    },
    {
        "name": "Ti/SiC MMC (UD)",
        "E1": 200, "E2": 140, "G12": 60, "rho": 3800, "sigma_f": 1200,
        "Cm": 500, "alpha": 15, "kappa": 1.0, "Cp": 580,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "Titanium-SiC composite for jet engine compressor blisks and fan blade containment rings."
    },
    {
        "name": "Cu/W MMC (75W-25Cu)",
        "E1": 310, "E2": 310, "G12": 120, "rho": 14500, "sigma_f": 600,
        "Cm": 120, "alpha": 220, "kappa": 35, "Cp": 220,
        "tags": ["em_max_field"],
        "application": "Tungsten-copper MMC for high-voltage electrical contacts and plasma-facing fusion components."
    },
    {
        "name": "Al2O3/Al MMC (Lanxide)",
        "E1": 130, "E2": 130, "G12": 50, "rho": 3300, "sigma_f": 350,
        "Cm": 60, "alpha": 100, "kappa": 10, "Cp": 820,
        "tags": ["beam_min_cost_stiffness", "em_max_field"],
        "application": "Alumina-reinforced aluminium for brake callipers and wear-resistant tooling."
    },

    # ══ FIBRE METAL LAMINATES ══
    {
        "name": "GLARE 2 (Al/S-Glass)",
        "E1": 65, "E2": 50, "G12": 20, "rho": 2350, "sigma_f": 700,
        "Cm": 85, "alpha": 55, "kappa": 7, "Cp": 870,
        "tags": ["em_max_field", "beam_min_cost_stiffness", "column_min_cost_buckling"],
        "application": "GLARE-2 fibre metal laminate for fuselage crown panels with superior fatigue life."
    },
    {
        "name": "GLARE 5 (Al/S-Glass Cross-Ply)",
        "E1": 55, "E2": 55, "G12": 22, "rho": 2380, "sigma_f": 580,
        "Cm": 90, "alpha": 58, "kappa": 6, "Cp": 870,
        "tags": ["em_max_field", "beam_min_cost_stiffness"],
        "application": "Cross-ply GLARE for fuselage belly skins requiring impact and flame resistance."
    },
    {
        "name": "TiGr (Ti/Graphite FML)",
        "E1": 140, "E2": 80, "G12": 30, "rho": 3200, "sigma_f": 1000,
        "Cm": 350, "alpha": 10, "kappa": 1.5, "Cp": 650,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "Titanium-graphite hybrid laminate for high-temperature nacelle and pylon structures."
    },
    {
        "name": "CARALL (Carbon/Aluminium FML)",
        "E1": 90, "E2": 75, "G12": 28, "rho": 2200, "sigma_f": 750,
        "Cm": 110, "alpha": 50, "kappa": 10, "Cp": 850,
        "tags": ["beam_min_weight_stiffness", "em_max_field"],
        "application": "Carbon-aluminium FML for lightning-strike-tolerant wing skins with fatigue crack bridging."
    },

    # ══ ELECTROMAGNETIC / HIGH-CONDUCTIVITY ══
    {
        "name": "Aluminium 6061/Epoxy Laminate",
        "E1": 69, "E2": 69, "G12": 26, "rho": 2700, "sigma_f": 310,
        "Cm": 5, "alpha": 167, "kappa": 25, "Cp": 896,
        "tags": ["em_max_field", "beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling"],
        "application": "Aluminium sheet laminate for EMI shielding enclosures and low-cost conductive panels."
    },
    {
        "name": "Brass/Epoxy Conductor Laminate",
        "E1": 100, "E2": 100, "G12": 38, "rho": 8500, "sigma_f": 350,
        "Cm": 12, "alpha": 109, "kappa": 15, "Cp": 380,
        "tags": ["em_max_field"],
        "application": "Brass laminate for electromagnetic shielding in MRI rooms and high-frequency electronics."
    },
    {
        "name": "Nickel/Epoxy Conductor Laminate",
        "E1": 200, "E2": 200, "G12": 78, "rho": 8900, "sigma_f": 500,
        "Cm": 25, "alpha": 90, "kappa": 14, "Cp": 444,
        "tags": ["em_max_field"],
        "application": "Nickel laminate for high-temperature electromagnet coils and corrosion-resistant shielding."
    },
    {
        "name": "CFRP/Aluminium Mesh Hybrid",
        "E1": 85, "E2": 12, "G12": 5.5, "rho": 1900, "sigma_f": 1200,
        "Cm": 100, "alpha": 30, "kappa": 5, "Cp": 800,
        "tags": ["beam_min_weight_stiffness", "em_max_field"],
        "application": "CFRP with expanded aluminium mesh for lightning strike protection on aircraft wing skins."
    },
    {
        "name": "Silver-Plated CFRP (UD)",
        "E1": 130, "E2": 10, "G12": 5.5, "rho": 1700, "sigma_f": 1400,
        "Cm": 200, "alpha": 5, "kappa": 8, "Cp": 850,
        "tags": ["beam_min_weight_stiffness", "em_max_field"],
        "application": "Silver-coated carbon fibre for EMI shielding in satellite bus structures."
    },
    {
        "name": "Nickel-Coated CFRP (UD)",
        "E1": 128, "E2": 10, "G12": 5.3, "rho": 1650, "sigma_f": 1350,
        "Cm": 120, "alpha": 3, "kappa": 4, "Cp": 870,
        "tags": ["beam_min_weight_stiffness", "em_max_field"],
        "application": "Nickel-plated carbon fibre for ground planes and electromagnetic interference shielding."
    },

    # ══ THERMAL INSULATORS ══
    {
        "name": "Phenolic Foam/Glass Composite",
        "E1": 1.8, "E2": 1.8, "G12": 0.6, "rho": 100, "sigma_f": 10,
        "Cm": 6, "alpha": 0.025, "kappa": 0.0, "Cp": 1200,
        "tags": ["thermal_min_cost"],
        "application": "Fire-resistant phenolic foam insulation for offshore platform fire walls and tunnel linings."
    },
    {
        "name": "PIR Foam/Glass Fibre Composite",
        "E1": 2.0, "E2": 2.0, "G12": 0.8, "rho": 60, "sigma_f": 12,
        "Cm": 7, "alpha": 0.022, "kappa": 0.0, "Cp": 1300,
        "tags": ["thermal_min_cost"],
        "application": "Polyisocyanurate foam insulation for cold storage buildings and industrial pipe lagging."
    },
    {
        "name": "Calcium Silicate/Glass Fibre Board",
        "E1": 3.0, "E2": 3.0, "G12": 1.0, "rho": 250, "sigma_f": 8,
        "Cm": 4, "alpha": 0.06, "kappa": 0.0, "Cp": 900,
        "tags": ["thermal_min_cost"],
        "application": "High-temperature calcium silicate board for furnace linings and industrial pipe insulation."
    },
    {
        "name": "Ceramic Fibre Blanket/Binder",
        "E1": 0.3, "E2": 0.3, "G12": 0.1, "rho": 128, "sigma_f": 3,
        "Cm": 12, "alpha": 0.08, "kappa": 0.0, "Cp": 1050,
        "tags": ["thermal_min_cost"],
        "application": "Alumina-silica ceramic blanket for kiln and furnace insulation up to 1400°C."
    },
    {
        "name": "Expanded Perlite/Binder Composite",
        "E1": 0.4, "E2": 0.4, "G12": 0.15, "rho": 130, "sigma_f": 2,
        "Cm": 2, "alpha": 0.05, "kappa": 0.0, "Cp": 1000,
        "tags": ["thermal_min_cost"],
        "application": "Expanded perlite insulation for cryogenic pipe and LNG tank thermal protection."
    },
    {
        "name": "Vermiculite/Cement Board",
        "E1": 2.5, "E2": 2.5, "G12": 0.9, "rho": 350, "sigma_f": 6,
        "Cm": 3, "alpha": 0.07, "kappa": 0.0, "Cp": 950,
        "tags": ["thermal_min_cost"],
        "application": "Fire-resistant vermiculite board for passive fire protection in steelwork and tunnels."
    },
    {
        "name": "Microporous Silica Insulation",
        "E1": 0.2, "E2": 0.2, "G12": 0.08, "rho": 280, "sigma_f": 1.5,
        "Cm": 150, "alpha": 0.02, "kappa": 0.0, "Cp": 900,
        "tags": ["thermal_min_cost"],
        "application": "Ultra-low-conductivity microporous board for nuclear and aerospace thermal protection."
    },
    {
        "name": "Foamed Glass Composite (Cellular)",
        "E1": 1.0, "E2": 1.0, "G12": 0.4, "rho": 160, "sigma_f": 5,
        "Cm": 8, "alpha": 0.04, "kappa": 0.0, "Cp": 840,
        "tags": ["thermal_min_cost"],
        "application": "Closed-cell foamed glass for below-grade insulation and cryogenic tank support pads."
    },

    # ══ SPRING / HIGH ENERGY ABSORPTION ══
    {
        "name": "Torayca T1100G/Toughened Epoxy (UD)",
        "E1": 175, "E2": 8.5, "G12": 4.8, "rho": 1550, "sigma_f": 3300,
        "Cm": 230, "alpha": 0.83, "kappa": 0.06, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength", "spring_min_weight_energy", "tie_min_weight_stiffness"],
        "application": "Highest-performance Toray fibre with toughened matrix for damage-tolerant racing and space structures."
    },
    {
        "name": "Spectra 1000/Epoxy (UD)",
        "E1": 110, "E2": 3.5, "G12": 1.2, "rho": 970, "sigma_f": 2800,
        "Cm": 60, "alpha": 0.25, "kappa": 0.0, "Cp": 1900,
        "tags": ["beam_min_weight_strength", "spring_min_weight_energy", "thermal_min_cost"],
        "application": "Honeywell Spectra ultra-high-molecular-weight PE fibre for ballistic panels and tow cables."
    },
    {
        "name": "Innegra/Epoxy (UD)",
        "E1": 15, "E2": 2.0, "G12": 0.8, "rho": 900, "sigma_f": 700,
        "Cm": 20, "alpha": 0.15, "kappa": 0.0, "Cp": 1800,
        "tags": ["spring_min_weight_energy", "thermal_min_cost"],
        "application": "Polypropylene fibre with exceptional impact energy absorption for helmets and kayaks."
    },
    {
        "name": "Kevlar/Carbon Hybrid (UD)",
        "E1": 95, "E2": 7.0, "G12": 3.5, "rho": 1450, "sigma_f": 1600,
        "Cm": 60, "alpha": 0.40, "kappa": 0.03, "Cp": 1100,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength", "spring_min_weight_energy"],
        "application": "Aramid-carbon inter-ply hybrid combining stiffness and impact tolerance for racing hulls."
    },
    {
        "name": "Glass/Carbon Hybrid (UD)",
        "E1": 80, "E2": 10, "G12": 4.5, "rho": 1700, "sigma_f": 1400,
        "Cm": 30, "alpha": 0.50, "kappa": 0.02, "Cp": 880,
        "tags": ["beam_min_cost_stiffness", "beam_min_weight_strength", "spring_min_weight_energy"],
        "application": "Glass-carbon inter-ply hybrid for cost-optimised wind turbine spar caps and bicycle frames."
    },

    # ══ ULTRA-HIGH-TEMPERATURE / AEROSPACE ══
    {
        "name": "Carbon/Polyimide (UD PMR-15)",
        "E1": 140, "E2": 9.5, "G12": 5.0, "rho": 1560, "sigma_f": 1600,
        "Cm": 250, "alpha": 0.85, "kappa": 0.05, "Cp": 1000,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "Polyimide matrix CFRP for sustained 300°C service in engine nacelles and missile structures."
    },
    {
        "name": "Carbon/Cyanate Ester (UD)",
        "E1": 138, "E2": 10.0, "G12": 5.3, "rho": 1570, "sigma_f": 1700,
        "Cm": 200, "alpha": 0.50, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "Ultra-low-moisture-absorption CFRP for satellite structures and space telescope mirrors."
    },
    {
        "name": "SiC Fibre/Ti MMC (SCS-6/Ti-6Al-4V)",
        "E1": 220, "E2": 150, "G12": 65, "rho": 3900, "sigma_f": 1500,
        "Cm": 800, "alpha": 12, "kappa": 0.8, "Cp": 560,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "SCS-6 SiC monofilament in titanium matrix for jet engine compressor bling and rings."
    },
    {
        "name": "Sapphire/Ni Superalloy MMC",
        "E1": 250, "E2": 250, "G12": 95, "rho": 7200, "sigma_f": 800,
        "Cm": 2500, "alpha": 20, "kappa": 5, "Cp": 450,
        "tags": ["em_max_field"],
        "application": "Single-crystal sapphire fibre in nickel superalloy for turbine blade root reinforcement."
    },

    # ══ FOAM CORE SANDWICH MATERIALS ══
    {
        "name": "PMI Foam Core (Rohacell 110)",
        "E1": 0.18, "E2": 0.18, "G12": 0.07, "rho": 110, "sigma_f": 3.5,
        "Cm": 80, "alpha": 0.03, "kappa": 0.0, "Cp": 1300,
        "tags": ["thermal_min_cost"],
        "application": "Closed-cell PMI foam core for high-performance aerospace sandwich panels and radomes."
    },
    {
        "name": "PVC Foam Core (Divinycell H80)",
        "E1": 0.09, "E2": 0.09, "G12": 0.03, "rho": 80, "sigma_f": 2.2,
        "Cm": 15, "alpha": 0.03, "kappa": 0.0, "Cp": 1300,
        "tags": ["thermal_min_cost"],
        "application": "Cross-linked PVC foam core for marine sandwich panels and wind turbine nacelle covers."
    },
    {
        "name": "Balsa Core (End-Grain)",
        "E1": 4.0, "E2": 0.3, "G12": 0.15, "rho": 150, "sigma_f": 12,
        "Cm": 5, "alpha": 0.05, "kappa": 0.0, "Cp": 1500,
        "tags": ["beam_min_cost_stiffness", "thermal_min_cost"],
        "application": "Natural end-grain balsa for sandwich panel cores in wind blades and marine structures."
    },
    {
        "name": "Aluminium Honeycomb Core (3003)",
        "E1": 1.5, "E2": 0.8, "G12": 0.4, "rho": 50, "sigma_f": 3.5,
        "Cm": 30, "alpha": 100, "kappa": 15, "Cp": 900,
        "tags": ["em_max_field"],
        "application": "Aluminium honeycomb core for lightweight aerospace floor panels and antenna reflectors."
    },
    {
        "name": "Nomex Honeycomb Core",
        "E1": 0.08, "E2": 0.04, "G12": 0.03, "rho": 48, "sigma_f": 2.5,
        "Cm": 50, "alpha": 0.04, "kappa": 0.0, "Cp": 1400,
        "tags": ["thermal_min_cost"],
        "application": "Aramid paper honeycomb for helicopter rotor blade sandwich panels and aircraft floors."
    },

    # ══ 3D-PRINTED / ADDITIVE COMPOSITES ══
    {
        "name": "Continuous CF/Nylon (3D Printed)",
        "E1": 60, "E2": 4.0, "G12": 2.5, "rho": 1400, "sigma_f": 700,
        "Cm": 150, "alpha": 0.60, "kappa": 0.03, "Cp": 1100,
        "tags": ["beam_min_weight_stiffness"],
        "application": "Markforged-style continuous CF in nylon for rapid prototyping of structural brackets and jigs."
    },
    {
        "name": "Chopped CF/PETG (3D Printed)",
        "E1": 8, "E2": 8, "G12": 3, "rho": 1250, "sigma_f": 70,
        "Cm": 25, "alpha": 0.20, "kappa": 0.0, "Cp": 1200,
        "tags": ["beam_min_cost_stiffness", "thermal_min_cost"],
        "application": "Short carbon fibre filled PETG for FDM-printed tooling and functional prototypes."
    },
    {
        "name": "Chopped CF/Nylon (SLS)",
        "E1": 10, "E2": 10, "G12": 3.8, "rho": 1200, "sigma_f": 85,
        "Cm": 80, "alpha": 0.25, "kappa": 0.01, "Cp": 1200,
        "tags": ["beam_min_cost_stiffness"],
        "application": "SLS-printed carbon-filled nylon for complex topology-optimised structural components."
    },
    {
        "name": "Continuous GF/Nylon (3D Printed)",
        "E1": 25, "E2": 4.0, "G12": 2.0, "rho": 1500, "sigma_f": 400,
        "Cm": 80, "alpha": 0.30, "kappa": 0.0, "Cp": 1100,
        "tags": ["beam_min_cost_stiffness", "thermal_min_cost"],
        "application": "Continuous glass fibre in nylon for additively manufactured tooling and end-use parts."
    },

    # ══ SPECIALTY / NICHE ══
    {
        "name": "CFRP Filament Wound Tube (±55°)",
        "E1": 30, "E2": 30, "G12": 40, "rho": 1560, "sigma_f": 600,
        "Cm": 70, "alpha": 0.80, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_cost_stiffness"],
        "application": "Hoop-dominant filament wound CFRP tube for pressure vessels and torque shafts."
    },
    {
        "name": "GRP Filament Wound Pipe (±55°)",
        "E1": 18, "E2": 18, "G12": 10, "rho": 1900, "sigma_f": 350,
        "Cm": 5, "alpha": 0.32, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Glass-epoxy filament wound pipe for water, oil, and chemical transport infrastructure."
    },
    {
        "name": "CFRP Pultruded I-Beam Profile",
        "E1": 140, "E2": 10, "G12": 5.0, "rho": 1580, "sigma_f": 1800,
        "Cm": 55, "alpha": 0.82, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "beam_min_cost_stiffness", "tie_min_weight_stiffness"],
        "application": "Pultruded CFRP structural profile for bridge deck beams and overhead conductor rails."
    },
    {
        "name": "GRP Pultruded Profile",
        "E1": 30, "E2": 8, "G12": 3.5, "rho": 1900, "sigma_f": 450,
        "Cm": 4, "alpha": 0.30, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Low-cost pultruded GRP shapes for walkways, handrails, and corrosion-resistant grating."
    },
    {
        "name": "Prepreg SMC (Sheet Moulding Compound)",
        "E1": 15, "E2": 15, "G12": 5.5, "rho": 1850, "sigma_f": 200,
        "Cm": 4, "alpha": 0.28, "kappa": 0.0, "Cp": 1000,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Glass SMC for high-volume automotive body panels, electrical enclosures, and manhole covers."
    },
    {
        "name": "BMC (Bulk Moulding Compound)",
        "E1": 10, "E2": 10, "G12": 4, "rho": 1900, "sigma_f": 100,
        "Cm": 3, "alpha": 0.25, "kappa": 0.0, "Cp": 1000,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Injection-mouldable short glass/polyester for electrical switchgear and automotive headlamps."
    },
    {
        "name": "CFRP/Nomex Sandwich Panel",
        "E1": 50, "E2": 50, "G12": 3.0, "rho": 400, "sigma_f": 180,
        "Cm": 200, "alpha": 0.15, "kappa": 0.02, "Cp": 1100,
        "tags": ["beam_min_weight_stiffness", "thermal_min_cost"],
        "application": "Ultra-light CFRP-skinned Nomex sandwich for satellite bus panels and racing car bodywork."
    },
    {
        "name": "GRP/Balsa Sandwich Panel",
        "E1": 15, "E2": 15, "G12": 2.0, "rho": 500, "sigma_f": 120,
        "Cm": 8, "alpha": 0.10, "kappa": 0.0, "Cp": 1200,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "thermal_min_cost"],
        "application": "Cost-effective glass/balsa sandwich for wind turbine nacelle covers and boat decks."
    },

    # ══ ADDITIONAL STRUCTURAL GAP-FILLERS ══
    {
        "name": "Carbon/Benzoxazine (UD)",
        "E1": 135, "E2": 9.5, "G12": 5.0, "rho": 1560, "sigma_f": 1700,
        "Cm": 160, "alpha": 0.80, "kappa": 0.05, "Cp": 950,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "Near-zero-shrinkage benzoxazine CFRP for dimensionally critical tooling and hot structures."
    },
    {
        "name": "Carbon/Epoxy Prepreg Tape (ATL)",
        "E1": 145, "E2": 10, "G12": 5.3, "rho": 1570, "sigma_f": 2200,
        "Cm": 100, "alpha": 0.85, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength", "spring_min_weight_energy"],
        "application": "Automated tape-laid CFRP for high-rate production of fuselage barrels and wing covers."
    },
    {
        "name": "Dry Carbon NCF/RTM Epoxy",
        "E1": 80, "E2": 80, "G12": 5.0, "rho": 1540, "sigma_f": 900,
        "Cm": 65, "alpha": 0.78, "kappa": 0.05, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "beam_min_cost_stiffness"],
        "application": "Resin transfer moulded NCF CFRP for high-rate automotive roof panels and B-pillars."
    },
    {
        "name": "Toray 2510 OOA Prepreg (UD)",
        "E1": 127, "E2": 8.4, "G12": 4.2, "rho": 1550, "sigma_f": 2400,
        "Cm": 60, "alpha": 0.80, "kappa": 0.05, "Cp": 920,
        "tags": ["beam_min_weight_stiffness", "beam_min_weight_strength", "beam_min_cost_stiffness", "spring_min_weight_energy"],
        "application": "Out-of-autoclave prepreg for cost-effective aerospace structures cured in ovens."
    },
    {
        "name": "Hexcel HexPly M21e/IMA (UD)",
        "E1": 165, "E2": 10.5, "G12": 5.2, "rho": 1580, "sigma_f": 2800,
        "Cm": 130, "alpha": 0.88, "kappa": 0.06, "Cp": 900,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength", "spring_min_weight_energy"],
        "application": "Airbus-qualified toughened prepreg for A350 XWB primary structures and fairings."
    },
    {
        "name": "Solvay CYCOM 5320-1/T650 (UD)",
        "E1": 145, "E2": 9.5, "G12": 5.0, "rho": 1570, "sigma_f": 2400,
        "Cm": 110, "alpha": 0.85, "kappa": 0.05, "Cp": 905,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "beam_min_weight_strength"],
        "application": "OOA-capable toughened epoxy prepreg for large aerospace panel manufacturing."
    },

    # ══ MORE COLUMN BUCKLING / COST OPTIMISED ══
    {
        "name": "Pultruded GRP Channel",
        "E1": 28, "E2": 7, "G12": 3.0, "rho": 1900, "sigma_f": 400,
        "Cm": 4, "alpha": 0.30, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Pultruded glass channel sections for cable trays, structural grating, and marine walkways."
    },
    {
        "name": "Pultruded GRP Round Tube",
        "E1": 32, "E2": 8, "G12": 3.5, "rho": 1900, "sigma_f": 450,
        "Cm": 4, "alpha": 0.30, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "GRP round tube for fencing posts, handrails, and corrosion-resistant structural columns."
    },
    {
        "name": "Infused GFRP (VARTM E-Glass/Epoxy)",
        "E1": 42, "E2": 11, "G12": 4.5, "rho": 2000, "sigma_f": 900,
        "Cm": 6, "alpha": 0.32, "kappa": 0.0, "Cp": 840,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Vacuum-infused E-glass composite for large marine hulls and wind turbine blade shells."
    },
    {
        "name": "GFRP/PP Thermoplastic (Twintex)",
        "E1": 18, "E2": 18, "G12": 3.0, "rho": 1650, "sigma_f": 280,
        "Cm": 5, "alpha": 0.25, "kappa": 0.0, "Cp": 1100,
        "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength", "column_min_cost_buckling", "thermal_min_cost"],
        "application": "Glass-polypropylene thermoplastic composite for automotive underbody shields and luggage bins."
    },

    # ══ ADDITIONAL HIGH-MODULUS / SPACE ══
    {
        "name": "Pitch CF P-100/Epoxy (UD)",
        "E1": 720, "E2": 5.0, "G12": 3.5, "rho": 1900, "sigma_f": 900,
        "Cm": 500, "alpha": 200, "kappa": 0.12, "Cp": 750,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness"],
        "application": "Pitch-based ultra-high-modulus fibre for satellite thermal straps and space telescope metering."
    },
    {
        "name": "Pitch CF K1352U/Cyanate Ester (UD)",
        "E1": 620, "E2": 5.2, "G12": 3.6, "rho": 1950, "sigma_f": 800,
        "Cm": 450, "alpha": 250, "kappa": 0.13, "Cp": 740,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness"],
        "application": "Mitsubishi pitch fibre for ultra-stable space optical benches and satellite bus panels."
    },
    {
        "name": "Boron/Al MMC (UD)",
        "E1": 230, "E2": 140, "G12": 55, "rho": 2600, "sigma_f": 1200,
        "Cm": 1000, "alpha": 80, "kappa": 12, "Cp": 750,
        "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness", "em_max_field"],
        "application": "Boron fibre in aluminium matrix for Space Shuttle mid-fuselage tubular struts."
    },
    {
        "name": "Nextel 720/Alumina CMC",
        "E1": 210, "E2": 210, "G12": 85, "rho": 3600, "sigma_f": 320,
        "Cm": 1900, "alpha": 14, "kappa": 0.0, "Cp": 870,
        "tags": [],
        "application": "Next-gen oxide CMC for industrial gas turbine combustor liners and exhaust nozzles."
    },
]

# Filter out any that already exist by name
new_unique = [m for m in NEW_MATERIALS if m['name'] not in existing_names]
print(f"Adding {len(new_unique)} new materials (filtered {len(NEW_MATERIALS) - len(new_unique)} duplicates).")

# Merge and save
expanded = existing + new_unique
print(f"Expanded database: {len(existing)} → {len(expanded)} materials.")

with open('../materials.json', 'w') as f:
    json.dump(expanded, f, indent=2, ensure_ascii=False)

print("Saved expanded materials.json.")

# Also generate JS snippet for api.js MATERIAL_DB
js_entries = []
for m in new_unique:
    tags_str = ', '.join(f"'{t}'" for t in m['tags'])
    js_entries.append(f"""  {{
    name: '{m['name'].replace("'", "\\'")}',
    E1: {m['E1']}, E2: {m['E2']}, G12: {m['G12']}, rho: {m['rho']}, sigma_f: {m['sigma_f']}, Cm: {m['Cm']},
    alpha: {m['alpha']}, kappa: {m['kappa']}, Cp: {m['Cp']},
    tags: [{tags_str}],
    application: '{m['application'].replace("'", "\\'")}',
  }}""")

js_snippet = ',\n'.join(js_entries)

with open('new_materials_js.txt', 'w') as f:
    f.write(js_snippet)

print(f"Saved JS snippet for {len(new_unique)} new materials to new_materials_js.txt.")

# Print tag distribution for the expanded database
tags = {}
for m in expanded:
    for t in m.get('tags', []):
        tags[t] = tags.get(t, 0) + 1
print("\nExpanded tag distribution:")
for k, v in sorted(tags.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")
