import json
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import GroupShuffleSplit
import os

SCENARIO_KEYS = [
    'beam_min_weight_stiffness', 'tie_min_weight_stiffness',
    'beam_min_weight_strength', 'beam_min_cost_stiffness',
    'beam_min_cost_strength', 'column_min_cost_buckling',
    'spring_min_weight_energy', 'thermal_min_cost', 'em_max_field'
]

def load_materials(filepath='../materials.json'):
    with open(filepath, 'r') as f:
        return json.load(f)

def generate_synthetic_laminates(n=50000):
    np.random.seed(42)
    laminates = []
    for _ in range(n):
        lam = {
            'E_eff': np.random.uniform(5, 600),
            'rho_lam': np.random.uniform(900, 4000),
            'D11': 10 ** np.random.uniform(-3, 3),
            'D22': 10 ** np.random.uniform(-3, 3),
            'scenario': np.random.choice(SCENARIO_KEYS)
        }
        laminates.append(lam)
    return laminates

# --- Ported Scoring Logic from api.js ---
def score_thermal(mat, ctx):
    score = 0
    alpha_norm = min(mat.get('alpha', 1) / 2.0, 1.0)
    score += 40 * (1 - alpha_norm)
    cm_norm = min(mat.get('Cm', 1) / 500.0, 1.0)
    score += 30 * (1 - cm_norm)
    rho_norm = min(mat.get('rho', 1000) / 3500.0, 1.0)
    score += 20 * (1 - rho_norm)
    if 'thermal_min_cost' in mat.get('tags', []):
        score += 10
    return score

def score_em(mat, ctx):
    score = 0
    kappa = mat.get('kappa', 0)
    kappa_norm = min(kappa / 25.0, 1.0)
    score += 50 * kappa_norm
    
    Cp = mat.get('Cp', 500)
    cp_norm = min(Cp / 2000.0, 1.0)
    score += 30 * cp_norm
    
    rho = mat.get('rho', 1000)
    rho_norm = min(rho / 5000.0, 1.0)
    score += 10 * rho_norm
    
    if 'em_max_field' in mat.get('tags', []):
        score += 10
    return score

def score_spring(mat, ctx):
    score = 0
    sigma_f = mat.get('sigma_f', 0)
    sig_norm = min(sigma_f / 4000.0, 1.0)
    score += 35 * sig_norm
    
    E1 = max(mat.get('E1', 1), 1)
    ratio = (sigma_f * sigma_f) / E1 if sigma_f > 0 else 0
    ratio_norm = min(ratio / 55000.0, 1.0)
    score += 30 * ratio_norm
    
    rho = mat.get('rho', 1000)
    rho_norm = min(rho / 3000.0, 1.0)
    score += 25 * (1 - rho_norm)
    
    if 'spring_min_weight_energy' in mat.get('tags', []):
        score += 10
    return score

def score_structural(mat, scen_key, ctx):
    score = 0
    E_eff = ctx.get('E_eff', 50)
    rho_lam = ctx.get('rho_lam', 1600)
    ortho_lam = ctx.get('ortho_lam', 1.0)
    Dx = ctx.get('Dx', 1)
    
    is_tie = scen_key in ['tie_min_weight_stiffness', 'column_min_cost_buckling']
    
    mat_E1 = mat.get('E1', 1)
    mat_rho = mat.get('rho', 1000)
    mat_tags = mat.get('tags', [])
    mat_Cm = mat.get('Cm', 1)
    
    if is_tie:
        eRatio = mat_E1 / max(E_eff, 1.0)
        if eRatio >= 1.0:
            score += 45 * min(eRatio / 2.0, 1.0)
        else:
            score += 45 * max(0.0, (eRatio - 0.5) / 0.5)
            
        rho_norm = min(mat_rho / 3000.0, 1.0)
        score += 30 * (1.0 - rho_norm)
        
        if scen_key in mat_tags:
            score += 15
            
        cm_norm = min(mat_Cm / 500.0, 1.0)
        score += 10 * (1.0 - cm_norm)
    else:
        eRatio = abs(mat_E1 - E_eff) / max(E_eff, 1.0)
        score += 30 * max(0.0, 1.0 - eRatio / 0.6)
        
        if scen_key in mat_tags:
            score += 20
            
        rhoRatio = abs(mat_rho - rho_lam) / rho_lam
        score += 20 * max(0.0, 1.0 - rhoRatio / 0.35)
        
        mat_E2 = max(mat.get('E2', 1), 1)
        mat_ortho = mat_E1 / mat_E2
        orthoRatio = abs(mat_ortho - ortho_lam) / max(ortho_lam, 1.0)
        score += 15 * max(0.0, 1.0 - orthoRatio / 2.0)
        
        D_log = np.log10(max(Dx, 0.01))
        sigma_need = 500.0 + ((D_log + 2.0) / 5.0) * 2500.0
        mat_sigma_f = mat.get('sigma_f', 0)
        sigRatio = abs(mat_sigma_f - sigma_need) / max(sigma_need, 1.0)
        score += 15 * max(0.0, 1.0 - sigRatio / 1.5)
        
    return score

def scenario_score(mat, scen_key, ctx):
    if scen_key == 'thermal_min_cost': return score_thermal(mat, ctx)
    if scen_key == 'em_max_field': return score_em(mat, ctx)
    if scen_key == 'spring_min_weight_energy': return score_spring(mat, ctx)
    return score_structural(mat, scen_key, ctx)

def build_feature_vector(lam, mat):
    D11 = lam['D11']
    D22 = lam['D22']
    ortho = D11 / max(D22, 1e-9)
    D11_log = np.log10(max(D11, 0.001))
    scen_idx = SCENARIO_KEYS.index(lam['scenario'])
    
    mat_E1 = mat.get('E1', 1)
    mat_rho = mat.get('rho', 1)
    mat_sigma_f = mat.get('sigma_f', 0)
    mat_Cm = mat.get('Cm', 1)
    mat_alpha = mat.get('alpha', 1)
    mat_kappa = mat.get('kappa', 0)
    
    specific_stiffness = mat_E1 / max(mat_rho, 1)
    spring_index = (mat_sigma_f ** 2) / max(mat_E1, 1)
    thermal_idx = 1 / max(mat_alpha * mat_Cm * (mat_rho / 1000.0), 1e-9)
    
    return [
        lam['E_eff'], lam['rho_lam'], D11_log, ortho, scen_idx,
        mat_E1, mat_rho, mat_sigma_f, mat_Cm, mat_alpha, mat_kappa,
        specific_stiffness, spring_index, thermal_idx
    ]

def main():
    print("Loading materials...")
    materials = load_materials()
    print(f"Loaded {len(materials)} materials.")
    
    print("Generating synthetic laminates...")
    laminates = generate_synthetic_laminates(50000)  # Use 50k to be more accurate
    
    print("Building dataset...")
    records = []
    for qid, lam in enumerate(laminates):
        ctx = {
            'E_eff': lam['E_eff'],
            'rho_lam': lam['rho_lam'],
            'ortho_lam': lam['D11'] / max(lam['D22'], 1e-9),
            'Dx': lam['D11']
        }
        for mat in materials:
            score = scenario_score(mat, lam['scenario'], ctx)
            features = build_feature_vector(lam, mat)
            records.append({
                'query_id': qid,
                'label': int(min(max(score * 31.0 / 100.0, 0), 31)),
                **{f'f{i}': v for i, v in enumerate(features)}
            })
            
    df = pd.DataFrame(records)
    
    # Simple sampling to reduce size if needed (e.g. keep all positives, sample negatives)
    # But with 20k * 150 = 3M rows, XGBoost can handle it in reasonable time.
    
    print(f"Dataset shape: {df.shape}")
    
    # Split train/test by query_id
    gss = GroupShuffleSplit(test_size=0.2, n_splits=1, random_state=42)
    train_idx, test_idx = next(gss.split(df, groups=df['query_id']))
    
    train_df = df.iloc[train_idx]
    test_df = df.iloc[test_idx]
    
    # Save test set for validation script
    test_df.to_parquet('test_set.parquet')
    
    X_train = train_df[[f'f{i}' for i in range(14)]]
    y_train = train_df['label']
    q_train = train_df.groupby('query_id').size().values
    
    print("Training XGBRanker...")
    model = xgb.XGBRanker(
        objective='rank:ndcg',
        ndcg_exp_gain=False,
        tree_method='hist',
        n_estimators=500,
        max_depth=7,
        learning_rate=0.04,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=5,
        n_jobs=-1,
        eval_metric='ndcg@5',
        early_stopping_rounds=50,
    )
    
    # To use early stopping we need an eval set
    X_test = test_df[[f'f{i}' for i in range(14)]]
    y_test = test_df['label']
    q_test = test_df.groupby('query_id').size().values
    
    model.fit(
        X_train, y_train, group=q_train,
        eval_set=[(X_test, y_test)], eval_group=[q_test],
        verbose=10
    )
    
    model.save_model('xgb_model.json')
    print("Training complete. Model saved to xgb_model.json.")

if __name__ == '__main__':
    main()
