import xgboost as xgb
import onnxmltools
from onnxmltools.convert.xgboost.operator_converters.XGBoost import convert_xgboost
from onnxmltools.convert.common.data_types import FloatTensorType
import onnx

def main():
    print("Loading XGBoost model...")
    model = xgb.XGBRanker()
    model.load_model('xgb_model.json')
    
    print("Exporting to ONNX...")
    # XGBRanker uses the same underlying booster structure
    # We specify 14 float32 inputs
    initial_type = [('float_input', FloatTensorType([None, 14]))]
    
    # We convert the Booster, not the XGBRanker wrapper directly, sometimes it is more robust
    booster = model.get_booster()
    onnx_model = onnxmltools.convert_xgboost(booster, initial_types=initial_type)
    
    onnx.save(onnx_model, '../model.onnx')
    print("Exported ONNX model to ../model.onnx successfully.")

if __name__ == '__main__':
    main()
