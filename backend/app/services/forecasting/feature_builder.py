"""Feature builder converting Chronos probabilistic quantiles into quantitative features.
Never emits standalone BUY/SELL commands.
"""
from typing import Any, Dict


def build_forecast_features(forecast: Dict[str, Any]) -> Dict[str, Any]:
    last_px = float(forecast["last_price"])
    q10_end = float(forecast["quantiles"]["q10"][-1])
    q50_end = float(forecast["quantiles"]["q50"][-1])
    q90_end = float(forecast["quantiles"]["q90"][-1])

    expected_return_pct = ((q50_end - last_px) / last_px) * 100.0 if last_px else 0.0
    uncertainty_width_pct = ((q90_end - q10_end) / last_px) * 100.0 if last_px else 0.0
    upside = max(0.0, q90_end - q50_end)
    downside = max(1e-6, q50_end - q10_end)
    asymmetry_ratio = upside / downside

    return {
        "shadow_only": True,
        "feature_role": "probabilistic_feature_only_not_standalone_order",
        "expected_return_pct": round(expected_return_pct, 4),
        "uncertainty_width_pct": round(uncertainty_width_pct, 4),
        "upside_downside_asymmetry": round(asymmetry_ratio, 3),
        "q10_terminal": q10_end,
        "q50_terminal": q50_end,
        "q90_terminal": q90_end,
    }
