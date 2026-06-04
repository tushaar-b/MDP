import pandas as pd
import xgboost as xgb
from sklearn.metrics import ndcg_score
import numpy as np

def main():
    print("Loading test data...")
    test_df = pd.read_parquet('test_set.parquet')
    
    print("Loading XGBoost model...")
    model = xgb.XGBRanker()
    model.load_model('xgb_model.json')
    
    features = test_df[[f'f{i}' for i in range(14)]]
    y_true = test_df['label']
    groups = test_df.groupby('query_id')
    
    print("Predicting...")
    preds = model.predict(features)
    test_df['pred'] = preds
    
    ndcg_scores = []
    
    for qid, group in test_df.groupby('query_id'):
        y_true_q = group['label'].values.reshape(1, -1)
        y_pred_q = group['pred'].values.reshape(1, -1)
        
        # If all ground truth labels are the same (e.g. 0), ndcg is 1.0 or ill-defined.
        if len(np.unique(y_true_q)) > 1:
            score = ndcg_score(y_true_q, y_pred_q, k=5)
            ndcg_scores.append(score)
            
    avg_ndcg = np.mean(ndcg_scores)
    print(f"Validation NDCG@5: {avg_ndcg:.4f}")
    if avg_ndcg >= 0.92:
        print("SUCCESS: NDCG@5 >= 0.92")
    else:
        print("WARNING: NDCG@5 < 0.92")

if __name__ == '__main__':
    main()
