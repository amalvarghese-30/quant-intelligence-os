"""Amazon Chronos-T5-Tiny CPU Shadow Forecasting Service.
- Begins with amazon/chronos-t5-tiny on completed 5-minute bars (CPU-only, bounded).
- Shadow-only initially: outputs probabilistic quantiles (q10, q50, q90), NOT standalone BUY/SELL commands.
- Falls back cleanly to a statistical quantile benchmark if torch/chronos are not installed on low-RAM CPU hosts.
"""
from datetime import datetime, timezone
import time
from typing import Any, Dict, List
import numpy as np


class ChronosService:
    model_id = "amazon/chronos-t5-tiny"
    shadow_only = True

    def __init__(self) -> None:
        self._pipeline = None
        self._chronos_available = False
        self._checked = False

    def _try_load(self) -> None:
        if self._checked:
            return
        self._checked = True
        try:
            import torch  # type: ignore
            from chronos import ChronosPipeline  # type: ignore

            self._pipeline = ChronosPipeline.from_pretrained(
                self.model_id,
                device_map="cpu",
                torch_dtype=torch.float32,
            )
            self._chronos_available = True
        except Exception:
            self._chronos_available = False

    def status(self) -> Dict[str, Any]:
        self._try_load()
        return {
            "model_id": self.model_id,
            "chronos_installed": self._chronos_available,
            "shadow_only": self.shadow_only,
            "device": "cpu",
            "mode": "chronos-t5-tiny" if self._chronos_available else "statistical_quantile_benchmark",
            "note": (
                "Amazon Chronos-T5-Tiny active on CPU."
                if self._chronos_available
                else "chronos/torch not installed on CPU host; running lightweight statistical quantile benchmark in shadow mode."
            ),
        }

    def forecast_quantiles(
        self,
        closes: List[float],
        horizon: int = 6,
        bar_interval: str = "5m",
    ) -> Dict[str, Any]:
        if not closes or len(closes) < 20:
            raise ValueError("At least 20 completed bars are required for Chronos shadow forecasting.")

        t0 = time.monotonic()
        self._try_load()
        arr = np.asarray(closes[-256:], dtype=float)  # Bounded context for 6GB CPU host
        last_px = float(arr[-1])

        if self._chronos_available and self._pipeline is not None:
            import torch  # type: ignore

            ctx = torch.tensor(arr, dtype=torch.float32)
            samples = self._pipeline.predict(ctx, prediction_length=horizon, num_samples=20)[0].numpy()
            q10 = [round(float(x), 4) for x in np.quantile(samples, 0.10, axis=0)]
            q50 = [round(float(x), 4) for x in np.quantile(samples, 0.50, axis=0)]
            q90 = [round(float(x), 4) for x in np.quantile(samples, 0.90, axis=0)]
            backend = "amazon/chronos-t5-tiny"
        else:
            # Lightweight statistical quantile benchmark (random-walk + drift + empirical vol)
            rets = np.diff(np.log(np.maximum(arr, 1e-6)))
            mu = float(np.mean(rets[-30:]))
            sigma = float(np.std(rets[-30:])) if len(rets) >= 5 else 0.003
            sigma = max(sigma, 1e-4)
            q10, q50, q90 = [], [], []
            for h in range(1, horizon + 1):
                med = last_px * np.exp(mu * h)
                low = last_px * np.exp(mu * h - 1.2816 * sigma * np.sqrt(h))
                high = last_px * np.exp(mu * h + 1.2816 * sigma * np.sqrt(h))
                q10.append(round(float(low), 4))
                q50.append(round(float(med), 4))
                q90.append(round(float(high), 4))
            backend = "statistical_quantile_benchmark"

        elapsed_ms = round((time.monotonic() - t0) * 1000, 2)
        return {
            "model_id": self.model_id,
            "backend": backend,
            "shadow_only": True,
            "bar_interval": bar_interval,
            "last_price": last_px,
            "horizon": horizon,
            "inference_ms": elapsed_ms,
            "quantiles": {"q10": q10, "q50": q50, "q90": q90},
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        }


chronos_service = ChronosService()
