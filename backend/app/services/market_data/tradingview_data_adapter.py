"""Prototype MCX candle/history adapter for ravalmeet/TradingView-Data.
Research/prototype adapter only:
- Do NOT label production-ready based on README 'realtime' claims.
- Do NOT use in live automated trading or ML training without explicit written data rights.
"""
from datetime import datetime, timezone
import time
from app.services.market_data.provider_base import (
    AdapterResult,
    DataRights,
    MarketDataAdapter,
    NormalizedBar,
    ProviderRole,
)


class TradingViewDataAdapter(MarketDataAdapter):
    provider_id = "tradingview_data_prototype"
    role = ProviderRole.PRIMARY
    enabled = True
    data_rights = DataRights(
        automated_collection=False,
        internal_storage=True,
        algorithmic_decision_support=True,
        paper_trading=True,
        live_trading=False,
        ml_training=False,
        written_terms_ref="Unofficial TradingView-Data prototype (ravalmeet/TradingView-Data). Verify symbol mapping, timestamps & data rights before live/ML use.",
    )

    def fetch_bars(
        self,
        symbol: str = "CRUDEOIL",
        exchange: str = "MCX",
        interval: str = "5m",
        n_bars: int = 100,
        expiry: str = "",
    ) -> AdapterResult:
        t0 = time.monotonic()
        try:
            # Optional community package: tvDatafeed / TradingViewData
            from tvDatafeed import Interval, TvDatafeed  # type: ignore

            interval_map = {
                "1m": Interval.in_1_minute,
                "3m": Interval.in_3_minute,
                "5m": Interval.in_5_minute,
                "15m": Interval.in_15_minute,
                "1h": Interval.in_1_hour,
                "1d": Interval.in_daily,
            }
            tv = TvDatafeed()
            df = tv.get_hist(
                symbol=symbol,
                exchange=exchange,
                interval=interval_map.get(interval, Interval.in_5_minute),
                n_bars=min(n_bars, 5000),
            )
            if df is None or df.empty:
                return AdapterResult(
                    provider_id=self.provider_id,
                    role=self.role,
                    available=False,
                    fresh=False,
                    latency_ms=round((time.monotonic() - t0) * 1000, 1),
                    error="TradingView-Data returned empty dataframe for MCX symbol.",
                    data_rights=self.data_rights,
                )

            now_iso = datetime.now(timezone.utc).isoformat()
            bars = []
            for idx, row in df.iterrows():
                ts_iso = idx.tz_localize("UTC").isoformat() if idx.tzinfo is None else idx.astimezone(timezone.utc).isoformat()
                bars.append(
                    NormalizedBar(
                        symbol=symbol,
                        exchange=exchange,
                        expiry=expiry,
                        interval=interval,
                        timestamp_utc=ts_iso,
                        received_at_utc=now_iso,
                        open=float(row["open"]),
                        high=float(row["high"]),
                        low=float(row["low"]),
                        close=float(row["close"]),
                        volume=float(row.get("volume", 0.0)),
                        source=self.provider_id,
                        is_executable=False,
                    )
                )
            return AdapterResult(
                provider_id=self.provider_id,
                role=self.role,
                available=True,
                fresh=True,
                bars=bars,
                latency_ms=round((time.monotonic() - t0) * 1000, 1),
                data_rights=self.data_rights,
                metadata={"prototype": True, "max_bars_limit": 5000},
            )
        except ImportError:
            return AdapterResult(
                provider_id=self.provider_id,
                role=self.role,
                available=False,
                fresh=False,
                latency_ms=round((time.monotonic() - t0) * 1000, 1),
                error="Prototype package 'tvDatafeed' (ravalmeet/TradingView-Data) is not installed. Pin commit SHA and verify data rights before installing.",
                data_rights=self.data_rights,
            )
        except Exception as exc:
            return AdapterResult(
                provider_id=self.provider_id,
                role=self.role,
                available=False,
                fresh=False,
                latency_ms=round((time.monotonic() - t0) * 1000, 1),
                error=f"TradingView-Data prototype error: {exc}",
                data_rights=self.data_rights,
            )
