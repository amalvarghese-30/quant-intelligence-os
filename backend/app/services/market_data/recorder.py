"""Permitted raw-event & normalized bar recorder (Parquet + bounded in-memory buffer)."""
from collections import deque
from dataclasses import asdict
from pathlib import Path
from typing import Deque, Dict, List
import pandas as pd
from app.core.config import settings
from app.services.market_data.provider_base import DataRights, NormalizedBar


class MarketDataRecorder:
    def __init__(self, max_memory_bars: int = 2000) -> None:
        self._buffer: Deque[Dict] = deque(maxlen=max_memory_bars)

    def record_bars(self, bars: List[NormalizedBar], rights: DataRights) -> int:
        if not rights.internal_storage:
            return 0
        if not bars:
            return 0
        rows = [asdict(b) for b in bars]
        self._buffer.extend(rows)

        sym = bars[0].symbol.replace("=", "_").replace(":", "_")
        interval = bars[0].interval
        path = Path(settings.PARQUET_DIR) / f"mcx_recorded_{sym}_{interval}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        df_new = pd.DataFrame(rows)
        if path.exists():
            df_old = pd.read_parquet(path)
            df = pd.concat([df_old, df_new], ignore_index=True).drop_duplicates(subset=["timestamp_utc", "source"]).sort_values("timestamp_utc")
        else:
            df = df_new
        df.to_parquet(path, index=False)
        return len(rows)

    def recent_events(self, limit: int = 50) -> List[Dict]:
        return list(self._buffer)[-limit:]


market_recorder = MarketDataRecorder()
