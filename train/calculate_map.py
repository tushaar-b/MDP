import pandas as pd
import xgboost as xgb
from sklearn.metrics import average_precision_score
import numpy as np

def calculate_map_at_k(y_true, y_pred, k=None, threshold=1):
    """
    Calculates Average Precision for a single query.
    y_true: true relevance labels (graded)
    y_pred: predicted relevance scores
    k: cut-off rank (optional)
    threshold: value >= threshold is considered relevant (binary 1), < threshold is irrelevant (binary 0)
    """
    # Binarize relevance
    y_true_binary = (y_true >= threshold).astype(int)
    
    # If there are no relevant items in the ground truth, AP is undefined (or 0)
    if np.sum(y_true_binary) == 0:
        return 0.0
    
    # If all items are relevant, AP is 1.0 (since precision is always 1)
    if np.sum(y_true_binary) == len(y_true_binary):
        return 1.0

    # Sort predicted scores in descending order and get corresponding true labels
    sort_indices = np.argsort(y_pred)[::-1]
    y_true_sorted = y_true_binary[sort_indices]
    
    if k is not None:
        y_true_sorted = y_true_sorted[:k]
        total_relevant = min(np.sum(y_true_binary), k)
    else:
        total_relevant = np.sum(y_true_binary)
        
    if total_relevant == 0:
        return 0.0
        
    running_relevant = 0
    ap = 0.0
    
    for i, label in enumerate(y_true_sorted):
        if label == 1:
            running_relevant += 1
            precision_at_i = running_relevant / (i + 1)
            ap += precision_at_i
            
    return ap / total_relevant

def main():
    print("Loading test data...")
    test_df = pd.read_parquet('test_set.parquet')
    
    print("Loading XGBoost model...")
    model = xgb.XGBRanker()
    model.load_model('xgb_model.json')
    
    features = test_df[[f'f{i}' for i in range(14)]]
    print("Predicting...")
    test_df['pred'] = model.predict(features)
    
    # We will compute MAP at different relevance thresholds:
    # 1. Any positive label (threshold = 1) -> Standard XGBoost MAP behavior
    # 2. Medium relevance (threshold = 10)
    # 3. High relevance (threshold = 15)
    # 4. Strict relevance (threshold = 20)
    
    thresholds = [1, 10, 15, 20]
    
    print("\n--- Mean Average Precision (mAP) Evaluation ---")
    for t in thresholds:
        ap_scores = []
        ap_scores_k5 = []
        
        for qid, group in test_df.groupby('query_id'):
            y_true_q = group['label'].values
            y_pred_q = group['pred'].values
            
            # Skip queries that have no relevant items at this threshold
            if np.sum(y_true_q >= t) == 0:
                continue
                
            ap = calculate_map_at_k(y_true_q, y_pred_q, k=None, threshold=t)
            ap_k5 = calculate_map_at_k(y_true_q, y_pred_q, k=5, threshold=t)
            
            ap_scores.append(ap)
            ap_scores_k5.append(ap_k5)
            
        mean_ap = np.mean(ap_scores) if ap_scores else 0.0
        mean_ap_k5 = np.mean(ap_scores_k5) if ap_scores_k5 else 0.0
        
        print(f"Relevance Threshold (label >= {t}):")
        print(f"  - mAP (All ranks): {mean_ap:.4f}")
        print(f"  - mAP@5:           {mean_ap_k5:.4f}")

if __name__ == '__main__':
    main()
