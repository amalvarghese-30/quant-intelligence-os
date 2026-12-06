"""Forecast Evaluator: MAE, RMSE, Pinball (Quantile) Loss, Calibration & Directional Accuracy."""
from typing import Any, Dict, List
import numpy as np


def pinball_loss(y_true: np.ndarray, y_pred: np.ndarray, q: float) -> float:
    err = y_true - y_pred
    return float(np.mean(np.maximum(q * err, (q - 1.0) * err)))


def evaluate_forecasts(
    actuals: List[float],
    q10_preds: List[float],
    q50_preds: List[float],
    q90_preds: List[float],
    prev_closes: List[float],
) -> Dict[str, Any]:
    if not actuals or not (len(actuals) == len(q10_preds) == len(q50_preds) == len(q90_preds) == len(prev_closes)):
        raise ValueError("All forecast evaluation arrays must be non-empty and equal length.")

    y = np.asarray(actuals, dtype=float)
    q10 = np.asarray(q10_preds, dtype=float)
    q50 = np.asarray(q50_preds, dtype=float)
    q90 = np.asarray(q90_preds, dtype=float)
    prev = np.asarray(prev_closes, dtype=float)

    mae = float(np.mean(np.abs(y - q50)))
    rmse = float(np.sqrt(np.mean((y - q50) ** 2)))
    ql10 = pinball_loss(y, q10, 0.10)
    ql50 = pinball_loss(y, q50, 0.50)
    ql90 = pinball_loss(y, q90, 0.90)

    inside_band = np.sum((y >= q10) & (y <= q90))
    calibration_coverage_pct = (inside_band / len(y)) * 100.0

    actual_dir = np.sign(y - prev)
    pred_dir = np.sign(q50 - prev)
    dir_acc_pct = (np.sum(actual_dir == pred_dir) / len(y)) * 100.0

    return {
        "samples": len(y),
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "quantile_loss": {
            "q10": round(ql10, 4),
            "q50": round(ql50, 4),
            "q90": round(ql90, 4),
            "mean": round((ql10 + ql50 + ql90) / 3.0, 4),
        },
        "calibration_coverage_pct": round(float(calibration_coverage_pct), 2),
        "target_coverage_pct": 80.0,
        "directional_accuracy_pct": round(float(dir_acc_pct), 2),
    }
