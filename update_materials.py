import json

existing_materials_path = 'materials.json'
with open(existing_materials_path, 'r') as f:
    materials = json.load(f)

new_materials = [
    # Family A
    {"name": "K13D2U/Cyanate Ester (UD)", "E1": 900, "E2": 5.5, "G12": 3.5, "rho": 2100, "sigma_f": 700, "Cm": 600, "alpha": 300, "kappa": 0.15, "Cp": 720, "tags": ["tie_min_weight_stiffness"], "application": "Ultra-high-modulus pitch fibre for spacecraft dimensionally stable structures and thermal straps."},
    {"name": "K13C2U/Epoxy (UD)", "E1": 800, "E2": 5.5, "G12": 3.5, "rho": 2080, "sigma_f": 750, "Cm": 550, "alpha": 250, "kappa": 0.12, "Cp": 730, "tags": ["tie_min_weight_stiffness"], "application": "High-modulus pitch fibre."},
    {"name": "XN-80/Epoxy (UD)", "E1": 780, "E2": 5.0, "G12": 3.5, "rho": 2170, "sigma_f": 540, "Cm": 520, "alpha": 200, "kappa": 0.10, "Cp": 740, "tags": ["tie_min_weight_stiffness"], "application": "Nippon Graphite fibre."},
    {"name": "XN-60/Epoxy (UD)", "E1": 600, "E2": 5.0, "G12": 3.5, "rho": 2100, "sigma_f": 600, "Cm": 420, "alpha": 150, "kappa": 0.08, "Cp": 750, "tags": ["beam_min_weight_stiffness"], "application": "Pitch based CF."},
    {"name": "M65J/Epoxy (UD)", "E1": 640, "E2": 5.4, "G12": 3.7, "rho": 1640, "sigma_f": 1400, "Cm": 620, "alpha": 1.2, "kappa": 0.12, "Cp": 840, "tags": ["beam_min_weight_stiffness"], "application": "Ultra-high-modulus PAN fibre."},
    {"name": "M70J/Epoxy (UD)", "E1": 680, "E2": 5.4, "G12": 3.7, "rho": 1650, "sigma_f": 1380, "Cm": 700, "alpha": 1.3, "kappa": 0.13, "Cp": 840, "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness"], "application": "Ultra-high-modulus PAN fibre."},
    {"name": "YS-95A/Cyanate Ester (UD)", "E1": 950, "E2": 5.5, "G12": 3.5, "rho": 2200, "sigma_f": 620, "Cm": 750, "alpha": 350, "kappa": 0.18, "Cp": 720, "tags": ["tie_min_weight_stiffness"], "application": "Pitch fibre."},
    {"name": "K1100/Epoxy Pitch (UD)", "E1": 965, "E2": 5.5, "G12": 3.5, "rho": 2130, "sigma_f": 700, "Cm": 800, "alpha": 400, "kappa": 0.20, "Cp": 720, "tags": ["tie_min_weight_stiffness"], "application": "Highest thermal conductivity pitch fibre."},
    {"name": "T1100G/Epoxy (UD)", "E1": 175, "E2": 8.0, "G12": 4.5, "rho": 1540, "sigma_f": 3400, "Cm": 220, "alpha": 0.82, "kappa": 0.06, "Cp": 900, "tags": ["beam_min_weight_strength", "spring_min_weight_energy"], "application": "Highest-tensile-strength Toray fibre."},
    {"name": "TR60S/Epoxy (UD)", "E1": 142, "E2": 9.5, "G12": 5.0, "rho": 1570, "sigma_f": 3100, "Cm": 90, "alpha": 0.80, "kappa": 0.05, "Cp": 900, "tags": ["beam_min_weight_strength", "beam_min_cost_stiffness"], "application": "Mitsubishi fibre."},
    {"name": "HexTow IM10/Epoxy (UD)", "E1": 170, "E2": 11.4, "G12": 5.1, "rho": 1570, "sigma_f": 3200, "Cm": 145, "alpha": 0.90, "kappa": 0.06, "Cp": 900, "tags": ["beam_min_weight_strength", "spring_min_weight_energy"], "application": "Hexcel IM fibre."},
    {"name": "Sigrafil C T50-4.8/Epoxy (UD)", "E1": 250, "E2": 8.0, "G12": 4.6, "rho": 1700, "sigma_f": 2100, "Cm": 200, "alpha": 0.85, "kappa": 0.06, "Cp": 900, "tags": ["beam_min_weight_stiffness"], "application": "SGL fibre."},
    # Family B
    {"name": "CFRP/LM-PAEK (UD)", "E1": 138, "E2": 9.0, "G12": 4.8, "rho": 1590, "sigma_f": 2000, "Cm": 170, "alpha": 0.71, "kappa": 0.05, "Cp": 940, "tags": ["beam_min_weight_stiffness", "tie_min_weight_stiffness"], "application": "Thermoplastic CFRP."},
    {"name": "CFRP/Polysulfone (UD)", "E1": 128, "E2": 9.0, "G12": 4.8, "rho": 1570, "sigma_f": 1800, "Cm": 140, "alpha": 0.65, "kappa": 0.04, "Cp": 980, "tags": ["beam_min_weight_stiffness"], "application": "Thermoplastic CFRP."},
    {"name": "CFRP/PEI (Ultem) (UD)", "E1": 130, "E2": 9.0, "G12": 4.8, "rho": 1570, "sigma_f": 1850, "Cm": 130, "alpha": 0.66, "kappa": 0.04, "Cp": 980, "tags": ["beam_min_weight_stiffness"], "application": "Thermoplastic CFRP."},
    {"name": "CFRP/PVDF (UD)", "E1": 115, "E2": 8.5, "G12": 4.5, "rho": 1620, "sigma_f": 1600, "Cm": 90, "alpha": 0.60, "kappa": 0.04, "Cp": 1000, "tags": ["beam_min_cost_stiffness"], "application": "Thermoplastic CFRP."},
    {"name": "CFRP/ABS (UD)", "E1": 95, "E2": 7.0, "G12": 3.5, "rho": 1480, "sigma_f": 1200, "Cm": 25, "alpha": 0.50, "kappa": 0.03, "Cp": 1200, "tags": ["beam_min_cost_stiffness", "beam_min_cost_strength"], "application": "Low cost thermoplastic CFRP."},
    {"name": "CFRP/Nylon-12 (UD)", "E1": 120, "E2": 8.0, "G12": 4.0, "rho": 1540, "sigma_f": 1700, "Cm": 55, "alpha": 0.55, "kappa": 0.04, "Cp": 1100, "tags": ["beam_min_cost_stiffness"], "application": "Thermoplastic CFRP."},
    {"name": "CFRP/PC (UD)", "E1": 110, "E2": 8.0, "G12": 4.0, "rho": 1530, "sigma_f": 1500, "Cm": 45, "alpha": 0.55, "kappa": 0.04, "Cp": 1100, "tags": ["beam_min_cost_stiffness"], "application": "Thermoplastic CFRP."},
    {"name": "CFRP/PLA (UD, Biocomposite)", "E1": 80, "E2": 6.0, "G12": 3.0, "rho": 1430, "sigma_f": 1000, "Cm": 20, "alpha": 0.40, "kappa": 0.03, "Cp": 1300, "tags": ["beam_min_cost_stiffness"], "application": "Bio-thermoplastic CFRP."},
    {"name": "CFRP/PMMA (UD)", "E1": 100, "E2": 7.5, "G12": 3.5, "rho": 1520, "sigma_f": 1400, "Cm": 35, "alpha": 0.50, "kappa": 0.03, "Cp": 1200, "tags": ["beam_min_cost_stiffness"], "application": "Thermoplastic CFRP."},
    {"name": "CFRP/TPU Flexible", "E1": 40, "E2": 5.0, "G12": 2.0, "rho": 1350, "sigma_f": 600, "Cm": 30, "alpha": 0.30, "kappa": 0.02, "Cp": 1500, "tags": ["spring_min_weight_energy"], "application": "Flexible thermoplastic CFRP."},
    # Family C
    {"name": "SiC/SiC (Woven, CVI)", "E1": 220, "E2": 220, "G12": 90, "rho": 2700, "sigma_f": 350, "Cm": 1800, "alpha": 18, "kappa": 0.0, "Cp": 800, "tags": ["beam_min_weight_stiffness"], "application": "Ceramic matrix composite."},
    {"name": "SiC/SiC (MI, GE Aviation)", "E1": 230, "E2": 230, "G12": 95, "rho": 2500, "sigma_f": 380, "Cm": 2000, "alpha": 20, "kappa": 0.0, "Cp": 800, "tags": ["beam_min_weight_stiffness"], "application": "Ceramic matrix composite."},
    {"name": "C/C Composite (2D)", "E1": 90, "E2": 90, "G12": 35, "rho": 1800, "sigma_f": 250, "Cm": 500, "alpha": 40, "kappa": 5.0, "Cp": 900, "tags": ["beam_min_weight_stiffness"], "application": "Carbon-carbon composite."},
    {"name": "C/C-SiC (DLR)", "E1": 130, "E2": 130, "G12": 50, "rho": 2100, "sigma_f": 300, "Cm": 900, "alpha": 30, "kappa": 2.0, "Cp": 850, "tags": ["beam_min_weight_stiffness"], "application": "Carbon-carbon/SiC composite."},
    {"name": "Al2O3/Al2O3 (Oxide CMC)", "E1": 150, "E2": 150, "G12": 60, "rho": 3200, "sigma_f": 280, "Cm": 1500, "alpha": 15, "kappa": 0.0, "Cp": 900, "tags": ["beam_min_weight_stiffness"], "application": "Oxide ceramic matrix composite."},
    {"name": "Nextel 610/Mullite CMC", "E1": 200, "E2": 200, "G12": 80, "rho": 3500, "sigma_f": 320, "Cm": 1800, "alpha": 12, "kappa": 0.0, "Cp": 900, "tags": ["beam_min_weight_stiffness"], "application": "Oxide ceramic matrix composite."},
    {"name": "Hi-Nicalon/BN/SiC", "E1": 210, "E2": 210, "G12": 85, "rho": 2600, "sigma_f": 340, "Cm": 2200, "alpha": 18, "kappa": 0.0, "Cp": 800, "tags": ["beam_min_weight_stiffness"], "application": "Ceramic matrix composite."},
    {"name": "Tyranno SA/SiC", "E1": 195, "E2": 195, "G12": 78, "rho": 2650, "sigma_f": 330, "Cm": 1900, "alpha": 16, "kappa": 0.0, "Cp": 800, "tags": ["beam_min_weight_stiffness"], "application": "Ceramic matrix composite."},
    {"name": "BN Fibre/Al2O3 CMC", "E1": 170, "E2": 170, "G12": 65, "rho": 3100, "sigma_f": 300, "Cm": 2500, "alpha": 20, "kappa": 0.0, "Cp": 850, "tags": ["beam_min_weight_stiffness"], "application": "Ceramic matrix composite."},
    {"name": "ZrO2 Fibre/Epoxy (UD)", "E1": 180, "E2": 15, "G12": 6.0, "rho": 3700, "sigma_f": 1200, "Cm": 300, "alpha": 2.5, "kappa": 0.0, "Cp": 600, "tags": ["beam_min_weight_stiffness"], "application": "Ceramic fibre reinforced composite."},
    # Family D
    {"name": "SiC/Al 6061 (25% Vf)", "E1": 115, "E2": 115, "G12": 42, "rho": 2800, "sigma_f": 400, "Cm": 90, "alpha": 15, "kappa": 12, "Cp": 850, "tags": ["tie_min_weight_stiffness", "em_max_field"], "application": "Metal matrix composite."},
    {"name": "SiC/Al 2124 (40% Vf)", "E1": 145, "E2": 145, "G12": 55, "rho": 2900, "sigma_f": 500, "Cm": 120, "alpha": 12, "kappa": 10, "Cp": 850, "tags": ["tie_min_weight_stiffness"], "application": "Metal matrix composite."},
    {"name": "B4C/Al (20% Vf)", "E1": 100, "E2": 100, "G12": 38, "rho": 2700, "sigma_f": 380, "Cm": 100, "alpha": 18, "kappa": 12, "Cp": 880, "tags": ["tie_min_weight_stiffness"], "application": "Metal matrix composite."},
    {"name": "TiB2/Ti-6Al-4V (UD)", "E1": 185, "E2": 185, "G12": 70, "rho": 4500, "sigma_f": 1100, "Cm": 1500, "alpha": 8, "kappa": 1.8, "Cp": 550, "tags": ["beam_min_weight_stiffness"], "application": "Metal matrix composite."},
    {"name": "Al2O3/Al (Duralcan 30%)", "E1": 108, "E2": 108, "G12": 40, "rho": 2850, "sigma_f": 390, "Cm": 85, "alpha": 16, "kappa": 11, "Cp": 860, "tags": ["tie_min_weight_stiffness"], "application": "Metal matrix composite."},
    {"name": "Graphite/Mg AZ91 (UD)", "E1": 90, "E2": 40, "G12": 20, "rho": 1800, "sigma_f": 300, "Cm": 150, "alpha": 100, "kappa": 10, "Cp": 950, "tags": ["em_max_field"], "application": "Metal matrix composite."},
    {"name": "SiC/Ti-3Al-2.5V", "E1": 190, "E2": 190, "G12": 72, "rho": 4400, "sigma_f": 1150, "Cm": 1600, "alpha": 9, "kappa": 2.0, "Cp": 540, "tags": ["beam_min_weight_stiffness"], "application": "Metal matrix composite."},
    {"name": "W-Cu (30/70)", "E1": 260, "E2": 260, "G12": 100, "rho": 13000, "sigma_f": 600, "Cm": 130, "alpha": 220, "kappa": 28, "Cp": 300, "tags": ["em_max_field"], "application": "Metal matrix composite."},
    {"name": "Mo-Cu (40/60)", "E1": 200, "E2": 200, "G12": 75, "rho": 9500, "sigma_f": 500, "Cm": 180, "alpha": 180, "kappa": 20, "Cp": 350, "tags": ["em_max_field"], "application": "Metal matrix composite."},
    {"name": "Al/Diamond MMC", "E1": 300, "E2": 300, "G12": 115, "rho": 3200, "sigma_f": 650, "Cm": 600, "alpha": 500, "kappa": 15, "Cp": 650, "tags": ["tie_min_weight_stiffness"], "application": "Metal matrix composite."},
    {"name": "Carbon/Copper (60% Vf)", "E1": 95, "E2": 45, "G12": 22, "rho": 4200, "sigma_f": 800, "Cm": 110, "alpha": 250, "kappa": 22, "Cp": 450, "tags": ["em_max_field"], "application": "Metal matrix composite."},
    {"name": "Graphene/Al Nanocomposite", "E1": 85, "E2": 85, "G12": 32, "rho": 2750, "sigma_f": 450, "Cm": 200, "alpha": 200, "kappa": 18, "Cp": 880, "tags": ["em_max_field", "tie_min_weight_stiffness"], "application": "Metal matrix composite."},
    # Family E
    {"name": "Flax/PLA (UD, Fully Bio)", "E1": 25, "E2": 5.0, "G12": 2.0, "rho": 1250, "sigma_f": 250, "Cm": 5, "alpha": 0.20, "kappa": 0.0, "Cp": 1350, "tags": ["beam_min_cost_stiffness", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Nettle/Epoxy (UD)", "E1": 38, "E2": 6.0, "G12": 2.5, "rho": 1300, "sigma_f": 350, "Cm": 3, "alpha": 0.22, "kappa": 0.0, "Cp": 1300, "tags": ["beam_min_cost_stiffness", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Abaca/Epoxy (UD)", "E1": 16, "E2": 4.0, "G12": 1.5, "rho": 1100, "sigma_f": 180, "Cm": 2, "alpha": 0.15, "kappa": 0.0, "Cp": 1400, "tags": ["beam_min_cost_strength", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Ramie/Epoxy (UD)", "E1": 44, "E2": 7.0, "G12": 2.8, "rho": 1350, "sigma_f": 400, "Cm": 4, "alpha": 0.25, "kappa": 0.0, "Cp": 1250, "tags": ["beam_min_cost_stiffness", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Cotton/Epoxy (UD)", "E1": 8, "E2": 3.0, "G12": 1.0, "rho": 1050, "sigma_f": 100, "Cm": 2, "alpha": 0.12, "kappa": 0.0, "Cp": 1500, "tags": ["beam_min_cost_strength", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Date Palm/Epoxy (UD)", "E1": 10, "E2": 3.5, "G12": 1.2, "rho": 1150, "sigma_f": 120, "Cm": 1, "alpha": 0.14, "kappa": 0.0, "Cp": 1450, "tags": ["beam_min_cost_strength", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Sugarcane Bagasse/Epoxy", "E1": 14, "E2": 4.5, "G12": 1.6, "rho": 1200, "sigma_f": 160, "Cm": 1, "alpha": 0.16, "kappa": 0.0, "Cp": 1400, "tags": ["beam_min_cost_strength", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Bamboo/HDPE (UD)", "E1": 16, "E2": 4.0, "G12": 1.5, "rho": 1000, "sigma_f": 150, "Cm": 2, "alpha": 0.18, "kappa": 0.0, "Cp": 1600, "tags": ["beam_min_cost_stiffness", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Rice Husk/PP Composite", "E1": 5, "E2": 2.5, "G12": 0.8, "rho": 950, "sigma_f": 60, "Cm": 1, "alpha": 0.10, "kappa": 0.0, "Cp": 1800, "tags": ["beam_min_cost_strength", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Wood-Cellulose/Epoxy", "E1": 9, "E2": 3.0, "G12": 1.0, "rho": 1100, "sigma_f": 110, "Cm": 3, "alpha": 0.13, "kappa": 0.0, "Cp": 1500, "tags": ["beam_min_cost_stiffness", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    {"name": "Basalt/PLA (UD, Bio-matrix)", "E1": 45, "E2": 8.0, "G12": 3.0, "rho": 2100, "sigma_f": 800, "Cm": 6, "alpha": 0.35, "kappa": 0.0, "Cp": 950, "tags": ["beam_min_cost_stiffness", "thermal_min_cost"], "application": "Bio-matrix composite."},
    {"name": "Pineapple Leaf/Epoxy (PALF)", "E1": 35, "E2": 6.0, "G12": 2.5, "rho": 1250, "sigma_f": 320, "Cm": 2, "alpha": 0.20, "kappa": 0.0, "Cp": 1350, "tags": ["beam_min_cost_stiffness", "thermal_min_cost"], "application": "Sustainable bio-composite."},
    # Family F
    {"name": "Vacuum Insulation Panel (VIP)", "E1": 0.1, "E2": 0.1, "G12": 0.05, "rho": 250, "sigma_f": 1, "Cm": 80, "alpha": 0.004, "kappa": 0.0, "Cp": 800, "tags": ["thermal_min_cost"], "application": "Thermal insulation panel."},
    {"name": "Pyrogel XTF Aerogel Blanket", "E1": 0.2, "E2": 0.2, "G12": 0.1, "rho": 170, "sigma_f": 2, "Cm": 220, "alpha": 0.012, "kappa": 0.0, "Cp": 800, "tags": ["thermal_min_cost"], "application": "Thermal insulation blanket."},
    {"name": "Aspen Spaceloft 10mm", "E1": 0.2, "E2": 0.2, "G12": 0.1, "rho": 150, "sigma_f": 2, "Cm": 250, "alpha": 0.014, "kappa": 0.0, "Cp": 800, "tags": ["thermal_min_cost"], "application": "Thermal insulation blanket."},
    {"name": "Phenolic Foam/Glass Scrim", "E1": 0.5, "E2": 0.5, "G12": 0.2, "rho": 50, "sigma_f": 3, "Cm": 12, "alpha": 0.022, "kappa": 0.0, "Cp": 1200, "tags": ["thermal_min_cost"], "application": "Thermal insulation panel."},
    {"name": "PIR Foam Board/Foil", "E1": 0.3, "E2": 0.3, "G12": 0.1, "rho": 30, "sigma_f": 1.5, "Cm": 7, "alpha": 0.023, "kappa": 0.0, "Cp": 1400, "tags": ["thermal_min_cost"], "application": "Thermal insulation board."},
    {"name": "EPS Foam/Glass (composite)", "E1": 0.4, "E2": 0.4, "G12": 0.15, "rho": 22, "sigma_f": 2, "Cm": 4, "alpha": 0.038, "kappa": 0.0, "Cp": 1300, "tags": ["thermal_min_cost"], "application": "Thermal insulation board."},
    {"name": "Mineral Fibre/Phenolic", "E1": 1.0, "E2": 1.0, "G12": 0.4, "rho": 110, "sigma_f": 5, "Cm": 8, "alpha": 0.035, "kappa": 0.0, "Cp": 800, "tags": ["thermal_min_cost"], "application": "Thermal insulation panel."},
    {"name": "Carbon Foam/Ceramic", "E1": 2.0, "E2": 2.0, "G12": 0.8, "rho": 200, "sigma_f": 15, "Cm": 400, "alpha": 0.30, "kappa": 2.0, "Cp": 850, "tags": ["thermal_min_cost"], "application": "Thermal insulation material."},
    {"name": "Silica Fibre Blanket", "E1": 0.3, "E2": 0.3, "G12": 0.1, "rho": 96, "sigma_f": 2, "Cm": 60, "alpha": 0.06, "kappa": 0.0, "Cp": 800, "tags": ["thermal_min_cost"], "application": "Thermal insulation blanket."},
    {"name": "Calcium Silicate Board", "E1": 5.0, "E2": 5.0, "G12": 2.0, "rho": 870, "sigma_f": 25, "Cm": 15, "alpha": 0.18, "kappa": 0.0, "Cp": 1000, "tags": ["thermal_min_cost"], "application": "Thermal insulation board."},
    # Family G
    {"name": "Aluminium/CFRP Hybrid (60% Al)", "E1": 90, "E2": 50, "G12": 20, "rho": 2400, "sigma_f": 700, "Cm": 100, "alpha": 120, "kappa": 15, "Cp": 900, "tags": ["em_max_field"], "application": "Electromagnet coil windings."},
    {"name": "Litz Wire/Epoxy Composite", "E1": 80, "E2": 30, "G12": 10, "rho": 7500, "sigma_f": 250, "Cm": 250, "alpha": 250, "kappa": 40, "Cp": 400, "tags": ["em_max_field"], "application": "Electromagnet coil windings."},
    {"name": "HTS YBCO Tape/Epoxy", "E1": 120, "E2": 40, "G12": 15, "rho": 5500, "sigma_f": 600, "Cm": 8000, "alpha": 50, "kappa": 100, "Cp": 300, "tags": ["em_max_field"], "application": "Superconducting tape."},
    {"name": "MnZn Ferrite/Polymer", "E1": 15, "E2": 15, "G12": 5, "rho": 4900, "sigma_f": 50, "Cm": 20, "alpha": 5, "kappa": 0.001, "Cp": 700, "tags": ["em_max_field"], "application": "Magnetic composite."},
    {"name": "NiZn Ferrite/Epoxy", "E1": 18, "E2": 18, "G12": 6, "rho": 5000, "sigma_f": 60, "Cm": 25, "alpha": 6, "kappa": 0.0005, "Cp": 600, "tags": ["em_max_field"], "application": "Magnetic composite."},
    {"name": "Graphene Foam/Epoxy", "E1": 10, "E2": 10, "G12": 4, "rho": 200, "sigma_f": 40, "Cm": 1000, "alpha": 10, "kappa": 8, "Cp": 1000, "tags": ["em_max_field"], "application": "Conductive composite foam."},
    {"name": "CNT Sheet/Epoxy (MWCNT)", "E1": 40, "E2": 15, "G12": 8, "rho": 800, "sigma_f": 300, "Cm": 1500, "alpha": 50, "kappa": 5, "Cp": 900, "tags": ["em_max_field"], "application": "Conductive composite sheet."},
    {"name": "Ni-coated CF/Epoxy (EM shield)", "E1": 130, "E2": 10, "G12": 5, "rho": 1600, "sigma_f": 1400, "Cm": 90, "alpha": 1.5, "kappa": 3, "Cp": 800, "tags": ["em_max_field"], "application": "EMI shielding composite."},
    # Family H
    {"name": "3D Braided CFRP (4-step)", "E1": 60, "E2": 25, "G12": 20, "rho": 1560, "sigma_f": 800, "Cm": 120, "alpha": 0.78, "kappa": 0.05, "Cp": 900, "tags": ["beam_min_weight_stiffness"], "application": "Through-thickness integrity."},
    {"name": "NCF Multiaxial ±45/0/90 CFRP", "E1": 55, "E2": 55, "G12": 30, "rho": 1550, "sigma_f": 700, "Cm": 80, "alpha": 0.76, "kappa": 0.05, "Cp": 900, "tags": ["beam_min_cost_stiffness"], "application": "Near-quasi-isotropic."},
    {"name": "Stitched CFRP Preform", "E1": 65, "E2": 65, "G12": 6, "rho": 1550, "sigma_f": 850, "Cm": 100, "alpha": 0.76, "kappa": 0.05, "Cp": 900, "tags": ["beam_min_weight_stiffness"], "application": "Delamination resistant."},
    {"name": "CFRP Triaxial Braid 0/±60", "E1": 70, "E2": 30, "G12": 25, "rho": 1560, "sigma_f": 900, "Cm": 95, "alpha": 0.78, "kappa": 0.05, "Cp": 900, "tags": ["column_min_cost_buckling"], "application": "Tube structures."},
    {"name": "Woven Kevlar/Carbon Hybrid", "E1": 50, "E2": 50, "G12": 4, "rho": 1450, "sigma_f": 800, "Cm": 75, "alpha": 0.40, "kappa": 0.02, "Cp": 1100, "tags": ["beam_min_weight_strength"], "application": "Impact + stiffness."},
    {"name": "Woven SiC/BN 8HS", "E1": 180, "E2": 180, "G12": 70, "rho": 2800, "sigma_f": 300, "Cm": 1800, "alpha": 18, "kappa": 0.0, "Cp": 800, "tags": ["beam_min_weight_stiffness"], "application": "CMC preform."},
    {"name": "2.5D Woven Carbon/Epoxy", "E1": 60, "E2": 60, "G12": 15, "rho": 1550, "sigma_f": 750, "Cm": 150, "alpha": 0.76, "kappa": 0.05, "Cp": 900, "tags": ["beam_min_weight_stiffness"], "application": "Thick section Z-binders."},
    {"name": "Knitted CFRP (Warp-knit)", "E1": 45, "E2": 45, "G12": 12, "rho": 1550, "sigma_f": 600, "Cm": 70, "alpha": 0.75, "kappa": 0.05, "Cp": 900, "tags": ["beam_min_cost_stiffness"], "application": "Drape-formable."},
    {"name": "Spread-Tow Biaxial ±45 CFRP", "E1": 20, "E2": 20, "G12": 45, "rho": 1550, "sigma_f": 400, "Cm": 110, "alpha": 0.76, "kappa": 0.05, "Cp": 900, "tags": ["column_min_cost_buckling"], "application": "Thin-ply shear panel."},
    {"name": "CFRP Tape Automated Layup (ATL)", "E1": 140, "E2": 10, "G12": 5, "rho": 1570, "sigma_f": 2000, "Cm": 85, "alpha": 0.82, "kappa": 0.05, "Cp": 900, "tags": ["beam_min_cost_stiffness"], "application": "AFP-grade surface quality."},
    # Family I
    {"name": "MXene/Epoxy (Ti3C2)", "E1": 15, "E2": 15, "G12": 5, "rho": 1500, "sigma_f": 120, "Cm": 500, "alpha": 5, "kappa": 15, "Cp": 900, "tags": ["em_max_field"], "application": "2D nanocomposite, EMI shielding."},
    {"name": "h-BN/Epoxy Nanocomposite", "E1": 12, "E2": 12, "G12": 4, "rho": 1400, "sigma_f": 100, "Cm": 200, "alpha": 8, "kappa": 0.0, "Cp": 1000, "tags": ["thermal_min_cost"], "application": "Electrically insulating, thermally conductive."},
    {"name": "Cellulose Nanocrystal/PLA", "E1": 10, "E2": 10, "G12": 3, "rho": 1300, "sigma_f": 80, "Cm": 50, "alpha": 0.5, "kappa": 0.0, "Cp": 1300, "tags": ["beam_min_cost_stiffness"], "application": "Ultra-low density bio-nano."},
    {"name": "Recycled Glass/Bio-resin (UD)", "E1": 35, "E2": 8, "G12": 3, "rho": 1800, "sigma_f": 600, "Cm": 2, "alpha": 0.3, "kappa": 0.0, "Cp": 850, "tags": ["beam_min_cost_stiffness"], "application": "Circular economy composite."},
    {"name": "WS2/Epoxy Nanocomposite", "E1": 14, "E2": 14, "G12": 5, "rho": 1600, "sigma_f": 110, "Cm": 300, "alpha": 1, "kappa": 0.0, "Cp": 900, "tags": ["beam_min_weight_stiffness"], "application": "Tribological + structural."},
    {"name": "Iron-rich Basalt/Epoxy", "E1": 85, "E2": 12, "G12": 4, "rho": 2700, "sigma_f": 1800, "Cm": 5, "alpha": 0.6, "kappa": 0.0, "Cp": 850, "tags": ["beam_min_cost_stiffness"], "application": "Volcanic basalt alt."},
    {"name": "CF/Shape Memory Polymer", "E1": 120, "E2": 5, "G12": 2, "rho": 1500, "sigma_f": 1500, "Cm": 150, "alpha": 0.7, "kappa": 0.05, "Cp": 1000, "tags": ["spring_min_weight_energy"], "application": "SMP matrix, actuation."},
    {"name": "CF/Phase-Change Material", "E1": 100, "E2": 6, "G12": 2.5, "rho": 1400, "sigma_f": 1200, "Cm": 120, "alpha": 0.6, "kappa": 0.04, "Cp": 2500, "tags": ["thermal_min_cost"], "application": "Thermal energy storage."},
    {"name": "Recycled CFRP/PP (GMT)", "E1": 40, "E2": 40, "G12": 15, "rho": 1450, "sigma_f": 300, "Cm": 10, "alpha": 0.5, "kappa": 0.03, "Cp": 1200, "tags": ["beam_min_cost_strength"], "application": "Glass mat thermoplastic equiv."},
    {"name": "Bio-derived Furan/Flax (UD)", "E1": 22, "E2": 4, "G12": 1.5, "rho": 1250, "sigma_f": 200, "Cm": 4, "alpha": 0.2, "kappa": 0.0, "Cp": 1350, "tags": ["beam_min_cost_stiffness"], "application": "100% bio, structural."}
]

# Ensure we don't duplicate materials
existing_names = {m['name'] for m in materials}
for nm in new_materials:
    if nm['name'] not in existing_names:
        materials.append(nm)

with open('materials.json', 'w') as f:
    json.dump(materials, f, indent=2)

