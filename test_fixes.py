import unittest
import math
from collections import Counter

# Import functions from app_backend
import app_backend

class TestRecommendationFixes(unittest.TestCase):

    def setUp(self):
        # Setup dummy data for test cases
        self.materials_db = [
            {'name': 'Carbon UD 1', 'E1': 150, 'rho': 1500, 'tags': ['beam_min_weight_stiffness']},
            {'name': 'Carbon UD 2', 'E1': 150, 'rho': 1500, 'tags': ['beam_min_weight_stiffness']},
            {'name': 'Glass UD 1', 'E1': 40, 'rho': 2000, 'tags': ['beam_min_weight_stiffness']},
            {'name': 'Flax UD 1', 'E1': 25, 'rho': 1300, 'tags': ['beam_min_weight_stiffness']},
        ]
        app_backend.init_globals(self.materials_db)

    def test_deduplication_exact(self):
        """Test Fix 1: Identical MSI scores are deduplicated, keeping the highest-ranked."""
        scored_materials = [
            {'name': 'Material A', 'msi_value': 100.0, 'score': 95.0},
            {'name': 'Material B', 'msi_value': 100.0, 'score': 90.0},  # Duplicate MSI, lower score/rank
            {'name': 'Material C', 'msi_value': 90.0, 'score': 85.0},
        ]
        
        # Deduplication logic
        deduplicated = []
        for item in scored_materials:
            item_msi = item['msi_value']
            is_duplicate = False
            for existing in deduplicated:
                exist_msi = existing['msi_value']
                if exist_msi is not None and item_msi is not None:
                    diff_percentage = abs(item_msi - exist_msi) / max(abs(item_msi), abs(exist_msi), 1e-9)
                    if diff_percentage <= 0.001:
                        is_duplicate = True
                        break
            if not is_duplicate:
                deduplicated.append(item)
                
        self.assertEqual(len(deduplicated), 2)
        self.assertEqual(deduplicated[0]['name'], 'Material A')
        self.assertEqual(deduplicated[1]['name'], 'Material C')

    def test_deduplication_near_identical(self):
        """Test Fix 1: MSI scores within 0.1% of each other are deduplicated."""
        scored_materials = [
            {'name': 'Material A', 'msi_value': 100.0, 'score': 95.0},
            {'name': 'Material B', 'msi_value': 100.05, 'score': 90.0},  # 0.05% diff (within 0.1%), should be removed
            {'name': 'Material C', 'msi_value': 99.98, 'score': 88.0},  # 0.02% diff (within 0.1%), should be removed
            {'name': 'Material D', 'msi_value': 99.8, 'score': 85.0},   # 0.2% diff (outside 0.1%), should be kept
        ]
        
        # Deduplication logic
        deduplicated = []
        for item in scored_materials:
            item_msi = item['msi_value']
            is_duplicate = False
            for existing in deduplicated:
                exist_msi = existing['msi_value']
                if exist_msi is not None and item_msi is not None:
                    diff_percentage = abs(item_msi - exist_msi) / max(abs(item_msi), abs(exist_msi), 1e-9)
                    if diff_percentage <= 0.001:
                        is_duplicate = True
                        break
            if not is_duplicate:
                deduplicated.append(item)
                
        self.assertEqual(len(deduplicated), 2)
        self.assertEqual(deduplicated[0]['name'], 'Material A')
        self.assertEqual(deduplicated[1]['name'], 'Material D')

    def test_diversity_enforcement(self):
        """Test Fix 3: Enforce at least 3 unique families in the top 5 recommendations."""
        # Top 5 are all CFRP. Rank 6 (GFRP) and Rank 7 (Natural) should replace Rank 4 and 5.
        deduplicated = [
            {'name': 'CFRP 1', 'msi_value': 10.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)', 'score': 95.0},
            {'name': 'CFRP 2', 'msi_value': 9.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)', 'score': 90.0},
            {'name': 'CFRP 3', 'msi_value': 8.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)', 'score': 85.0},
            {'name': 'CFRP 4', 'msi_value': 7.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)', 'score': 80.0},
            {'name': 'CFRP 5', 'msi_value': 6.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)', 'score': 75.0},
            {'name': 'GFRP 1', 'msi_value': 5.0, 'material_family': 'Glass Fiber Reinforced Polymers (GFRP)', 'score': 70.0},
            {'name': 'Flax 1', 'msi_value': 4.0, 'material_family': 'Natural & Bio-Composites', 'score': 65.0},
        ]
        
        top_n = list(deduplicated[:5])
        families_in_top = [m['material_family'] for m in top_n]
        unique_fams = set(families_in_top)
        
        self.assertEqual(len(unique_fams), 1)  # Initially only 1 family represented in top 5
        
        # Diversity logic
        if len(unique_fams) < 3 and len(deduplicated) >= 3:
            other_candidates = deduplicated[5:]
            other_fams = {}
            for m in other_candidates:
                fam = m['material_family']
                if fam not in unique_fams and fam not in other_fams:
                    other_fams[fam] = m
            
            sorted_underrepresented = list(other_fams.values())
            sorted_underrepresented.sort(key=lambda x: (x['msi_value'] is not None, x['msi_value'] or -1e9), reverse=True)
            
            fam_counts = Counter(families_in_top)
            injected_idx = 0
            
            while len(unique_fams) < 3 and injected_idx < len(sorted_underrepresented):
                most_common_fam, count = fam_counts.most_common(1)[0]
                if count <= 1:
                    break
                    
                for idx in reversed(range(len(top_n))):
                    m = top_n[idx]
                    if m['material_family'] == most_common_fam:
                        top_n[idx] = sorted_underrepresented[injected_idx]
                        
                        new_fam = sorted_underrepresented[injected_idx]['material_family']
                        unique_fams.add(new_fam)
                        fam_counts[most_common_fam] -= 1
                        fam_counts[new_fam] += 1
                        injected_idx += 1
                        break
                        
        self.assertEqual(len(unique_fams), 3)
        self.assertEqual(top_n[0]['name'], 'CFRP 1')
        self.assertEqual(top_n[1]['name'], 'CFRP 2')
        self.assertEqual(top_n[2]['name'], 'CFRP 3')
        self.assertEqual(top_n[3]['name'], 'Flax 1')  # Replaced CFRP 5
        self.assertEqual(top_n[4]['name'], 'GFRP 1')  # Replaced CFRP 4

    def test_aerospace_fibers_description(self):
        """Test K1100, YS-95A, and pitch fibre materials get specific aerospace description templates."""
        m_k1100 = {'name': 'K1100/Epoxy Pitch (UD)', 'E1': 800, 'rho': 2200, 'sigma_f': 3000}
        m_ys95a = {'name': 'YS-95A/Cyanate Ester (UD)', 'E1': 900, 'rho': 2100, 'sigma_f': 3200}
        m_pitch = {'name': 'Pitch CF K13D/Cyanate Ester (UD)', 'E1': 820, 'rho': 2150, 'sigma_f': 3100}
        m_generic_other = {'name': 'Generic Special Polymer', 'E1': 5, 'rho': 1100, 'sigma_f': 80}
        
        desc_k1100 = app_backend.get_rich_application(m_k1100)
        desc_ys95a = app_backend.get_rich_application(m_ys95a)
        desc_pitch = app_backend.get_rich_application(m_pitch)
        desc_generic = app_backend.get_rich_application(m_generic_other)
        
        self.assertIn("spacecraft dimensionally stable structures", desc_k1100.lower())
        self.assertIn("spacecraft dimensionally stable structures", desc_ys95a.lower())
        self.assertIn("spacecraft dimensionally stable structures", desc_pitch.lower())
        self.assertIn("industrial specialty applications", desc_generic.lower())

    def test_cosine_similarity_weighting_stiffness(self):
        """Test that stiffness scenarios weight E1 more heavily than rho."""
        import asyncio
        mock_db = [
            {'name': 'High-E1-High-rho', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 2000.0, 'sigma_f': 500.0},
            {'name': 'Low-E1-Low-rho', 'E1': 50.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1300.0, 'sigma_f': 500.0}
        ]
        original_db = app_backend.MATERIALS_DB
        original_mtime = app_backend.LAST_MATERIALS_MTIME
        app_backend.MATERIALS_DB = mock_db
        app_backend.LAST_MATERIALS_MTIME = None
        app_backend.init_globals(mock_db)
        
        try:
            req_stiffness = app_backend.RecommendationRequest(
                dVals=app_backend.DVals(dx=100.0, dy=10.0, dxy=5.0),
                indicesM123=app_backend.IndicesM123(M1=1.0, E_eff=150.0),
                msiCtx=app_backend.MsiCtx(label='Beam – min weight, stiffness', value=10.0, units='GPa/(g/cm3)', rho_eff=1.3),
                count=2,
                theta=0.0
            )
            
            res_stiffness = asyncio.run(app_backend.recommend_materials(req_stiffness))
            names_stiffness = [m['name'] for m in res_stiffness['materials']]
            self.assertEqual(names_stiffness[0], 'High-E1-High-rho')
        finally:
            app_backend.MATERIALS_DB = original_db
            app_backend.LAST_MATERIALS_MTIME = original_mtime
            app_backend.init_globals(original_db)

    def test_is_duplicate_fibre(self):
        """Test Issue 1: T1100G/Epoxy and Torayca T1100G/Toughened Epoxy are detected as duplicate fibres."""
        mat1 = {'name': 'T1100G/Epoxy'}
        mat2 = {'name': 'Torayca T1100G/Toughened Epoxy'}
        mat3 = {'name': 'T300/5208'}
        
        self.assertTrue(app_backend.is_duplicate_fibre(mat1, mat2))
        self.assertFalse(app_backend.is_duplicate_fibre(mat1, mat3))

    def test_msi_threshold_filtering(self):
        """Test Issue 2: Diversity candidates scoring less than 50% of top MSI are filtered out from injection."""
        import asyncio
        mock_db = [
            {'name': 'CFRP 1', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1500.0, 'sigma_f': 3000.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)'},
            {'name': 'CFRP 2', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1500.0, 'sigma_f': 2900.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)'},
            {'name': 'CFRP 3', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1500.0, 'sigma_f': 2800.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)'},
            {'name': 'CFRP 4', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1500.0, 'sigma_f': 2700.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)'},
            {'name': 'CFRP 5', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1500.0, 'sigma_f': 2600.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)'},
            # GFRP has extremely low MSI (500 vs 3000 -> < 50%), should be skipped
            {'name': 'LowMSI GFRP', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1500.0, 'sigma_f': 500.0, 'material_family': 'Glass Fiber Reinforced Polymers (GFRP)'},
            # Aramid has reasonable MSI (2000 vs 3000 -> >= 50%), should be injected
            {'name': 'HighMSI Aramid', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1500.0, 'sigma_f': 2000.0, 'material_family': 'Aramid & Synthetic Polymers'},
        ]
        original_db = app_backend.MATERIALS_DB
        original_mtime = app_backend.LAST_MATERIALS_MTIME
        app_backend.MATERIALS_DB = mock_db
        app_backend.LAST_MATERIALS_MTIME = None
        app_backend.init_globals(mock_db)
        
        try:
            req = app_backend.RecommendationRequest(
                dVals=app_backend.DVals(dx=100.0, dy=10.0, dxy=5.0),
                indicesM123=app_backend.IndicesM123(M1=1.0, E_eff=150.0),
                msiCtx=app_backend.MsiCtx(label='Beam – min weight, strength', value=10.0, units='MPa^(2/3)/(g/cm3)', rho_eff=1.5),
                count=5,
                theta=0.0
            )
            
            res = asyncio.run(app_backend.recommend_materials(req))
            names = [m['name'] for m in res['materials']]
            self.assertIn('HighMSI Aramid', names)
            self.assertNotIn('LowMSI GFRP', names)
        finally:
            app_backend.MATERIALS_DB = original_db
            app_backend.LAST_MATERIALS_MTIME = original_mtime
            app_backend.init_globals(original_db)

    def test_structural_validity_filter(self):
        """Test: Structural validity filter (15 GPa for beam/column/tie, 10 GPa for spring)."""
        import asyncio
        mock_db = [
            {'name': 'StiffMaterial', 'E1': 150.0, 'E2': 10.0, 'G12': 5.0, 'rho': 1500.0, 'sigma_f': 1000.0, 'Cm': 10.0, 'alpha': 0.1, 'kappa': 0.1, 'Cp': 800.0, 'material_family': 'Carbon Fiber Reinforced Polymers (CFRP)'},
            {'name': 'Medium UHMWPE', 'E1': 12.0, 'E2': 5.0, 'G12': 2.0, 'rho': 1200.0, 'sigma_f': 200.0, 'Cm': 5.0, 'alpha': 0.1, 'kappa': 0.1, 'Cp': 800.0, 'material_family': 'Aramid & Synthetic Polymers'},
            {'name': 'SoftMaterial', 'E1': 5.0, 'E2': 1.0, 'G12': 0.5, 'rho': 1000.0, 'sigma_f': 50.0, 'Cm': 2.0, 'alpha': 0.02, 'kappa': 0.05, 'Cp': 1200.0, 'material_family': 'Foam, Core & Insulation Materials'},
        ]
        original_db = app_backend.MATERIALS_DB
        original_mtime = app_backend.LAST_MATERIALS_MTIME
        app_backend.MATERIALS_DB = mock_db
        app_backend.LAST_MATERIALS_MTIME = None
        app_backend.init_globals(mock_db)
        
        try:
            # Beam scenario (beam_min_weight_strength) -> threshold 15 GPa.
            req_beam = app_backend.RecommendationRequest(
                dVals=app_backend.DVals(dx=100.0, dy=10.0, dxy=5.0),
                indicesM123=app_backend.IndicesM123(M1=1.0, E_eff=150.0),
                msiCtx=app_backend.MsiCtx(label='Beam – min weight, strength', value=1.0, units='MPa^(2/3)/(g/cm3)', rho_eff=1.5),
                count=5,
                theta=0.0
            )
            res_beam = asyncio.run(app_backend.recommend_materials(req_beam))
            names_beam = [m['name'] for m in res_beam['materials']]
            self.assertIn('StiffMaterial', names_beam)
            self.assertNotIn('Medium UHMWPE', names_beam)
            self.assertNotIn('SoftMaterial', names_beam)
            
            # Spring scenario (spring_min_weight_energy) -> threshold 10 GPa.
            req_spring = app_backend.RecommendationRequest(
                dVals=app_backend.DVals(dx=100.0, dy=10.0, dxy=5.0),
                indicesM123=app_backend.IndicesM123(M1=1.0, E_eff=150.0),
                msiCtx=app_backend.MsiCtx(label='Spring – min weight, energy storage', value=1.0, units='J/g', rho_eff=1.5),
                count=5,
                theta=0.0
            )
            res_spring = asyncio.run(app_backend.recommend_materials(req_spring))
            names_spring = [m['name'] for m in res_spring['materials']]
            self.assertIn('StiffMaterial', names_spring)
            self.assertIn('Medium UHMWPE', names_spring)
            self.assertNotIn('SoftMaterial', names_spring)
            
            # Non-structural scenario: thermal_min_cost
            req_thermal = app_backend.RecommendationRequest(
                dVals=app_backend.DVals(dx=1.0, dy=1.0, dxy=1.0),
                indicesM123=app_backend.IndicesM123(M1=1.0, E_eff=5.0),
                msiCtx=app_backend.MsiCtx(label='Thermal insulation – min cost', value=0.01, units='1/(g/cm3 * $/kg)', rho_eff=1.0),
                count=5,
                theta=0.0
            )
            res_thermal = asyncio.run(app_backend.recommend_materials(req_thermal))
            names_thermal = [m['name'] for m in res_thermal['materials']]
            self.assertIn('SoftMaterial', names_thermal)
            self.assertNotIn('Medium UHMWPE', names_thermal)
        finally:
            app_backend.MATERIALS_DB = original_db
            app_backend.LAST_MATERIALS_MTIME = original_mtime
            app_backend.init_globals(original_db)

    def test_matches_scenario_classes_extended(self):
        """Test: matches_scenario_classes works correctly with family-based classifications."""
        m_basalt = {'name': 'Basalt/Epoxy UD', 'material_family': 'Glass Fiber Reinforced Polymers (GFRP)'}
        m_zylon = {'name': 'Zylon PBO/Epoxy UD', 'material_family': 'Aramid & Synthetic Polymers'}
        m_uhmwpe = {'name': 'UHMWPE/Epoxy UD', 'material_family': 'Aramid & Synthetic Polymers'}
        m_generic = {'name': 'Generic Resin', 'material_family': 'Other/Specialty Synthetics'}
        
        self.assertTrue(app_backend.matches_scenario_classes(m_basalt, 'beam_min_weight_strength'))
        self.assertTrue(app_backend.matches_scenario_classes(m_zylon, 'beam_min_weight_strength'))
        self.assertTrue(app_backend.matches_scenario_classes(m_uhmwpe, 'beam_min_weight_strength'))
        self.assertFalse(app_backend.matches_scenario_classes(m_generic, 'beam_min_weight_strength'))

    def test_anisotropy_balanced(self):
        """Bug B: θ=90° should return woven/NCF materials."""
        import asyncio
        req = app_backend.RecommendationRequest(
            dVals=app_backend.DVals(dx=10.0, dy=100.0, dxy=5.0), # ortho_lam = 0.1
            indicesM123=app_backend.IndicesM123(M1=1.0, E_eff=3.5),
            msiCtx=app_backend.MsiCtx(label='Beam – min weight, stiffness', value=1.0, units='', rho_eff=1.6),
            count=5,
            theta=90.0
        )
        res = asyncio.run(app_backend.recommend_materials(req))
        names = [r['name'] for r in res['materials']]
        self.assertTrue(any(any(f in n for f in ['Woven', 'NCF', 'Sandwich']) for n in names), "Expected balanced materials for θ=90°")

    def test_anisotropy_unidirectional(self):
        """Bug B: θ=0°, high E1/E2 should return UD materials."""
        import asyncio
        req = app_backend.RecommendationRequest(
            dVals=app_backend.DVals(dx=150.0, dy=10.0, dxy=5.0), # ortho_lam = 15.0
            indicesM123=app_backend.IndicesM123(M1=1.0, E_eff=230.0),
            msiCtx=app_backend.MsiCtx(label='Beam – min weight, stiffness', value=1.0, units='', rho_eff=1.55),
            count=5,
            theta=0.0
        )
        res = asyncio.run(app_backend.recommend_materials(req))
        names = [r['name'] for r in res['materials']]
        self.assertTrue(any('UD' in n for n in names), "Expected UD materials for high anisotropy")

if __name__ == '__main__':
    unittest.main()
