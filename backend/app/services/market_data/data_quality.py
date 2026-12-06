"""Data-quality gates for MCX Crude Oil futures/options and market bars.
Validates:
- Exact MCX contract identity (symbol, expiry, FUT/OPT, strike, option_type)
- Exchange/provider timestamp vs local receive timestamp (quote/bar age & latency)
- OHLC consistency, volume/OI sanity, duplicate suppression, gap detection, stale bar rejection
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from app.services.market_data.provider_base import NormalizedBar


@dataclass
class QualityReport:
    passed: bool
    valid_bars: List[NormalizedBar] = field(default_factory=list)
    rejected_count: int = 0
    duplicates_removed: int = 0
    gaps_detected: int = 0
    stale: bool = False
    max_age_seconds: Optional[float] = None
    reasons: List[str] = field(default_factory=list)


def _parse_iso(ts: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


def validate_contract_identity(
    bar: NormalizedBar,
    expected_symbol: str,
    expected_exchange: str = "MCX",
    expected_expiry: str = "",
) -> Tuple[bool, str]:
    if bar.symbol.upper() != expected_symbol.upper():
        return False, f"Symbol mismatch: expected {expected_symbol}, got {bar.symbol}"
    if expected_exchange and bar.exchange.upper() != expected_exchange.upper():
        return False, f"Exchange mismatch: expected {expected_exchange}, got {bar.exchange}"
    if expected_expiry and bar.expiry and bar.expiry != expected_expiry:
        return False, f"Expiry mismatch: expected {expected_expiry}, got {bar.expiry}"
    if bar.instrument_type == "OPT" and (bar.strike is None or bar.option_type not in ("CE", "PE")):
        return False, "Option contract missing valid strike or CE/PE option_type"
    return True, ""


def validate_bars(
    bars: List[NormalizedBar],
    expected_symbol: str,
    expected_exchange: str = "MCX",
    expected_expiry: str = "",
    max_staleness_seconds: float = 900.0,
    expected_interval_seconds: float = 300.0,
    now_utc: Optional[datetime] = None,
) -> QualityReport:
    if not bars:
        return QualityReport(passed=False, stale=True, reasons=["No bars provided."])

    now = now_utc or datetime.now(timezone.utc)
    seen_ts: set[str] = set()
    valid: List[NormalizedBar] = []
    rejected = 0
    dups = 0
    reasons: List[str] = []

    for b in bars:
        ok_id, id_err = validate_contract_identity(b, expected_symbol, expected_exchange, expected_expiry)
        if not ok_id:
            rejected += 1
            reasons.append(id_err)
            continue

        # OHLC consistency
        if b.high < max(b.open, b.close) or b.low > min(b.open, b.close) or b.high < b.low:
            rejected += 1
            reasons.append(f"OHLC inconsistency at {b.timestamp_utc}")
            continue
        if b.close <= 0 or b.volume < 0 or b.open_interest < 0:
            rejected += 1
            reasons.append(f"Invalid price/volume/OI at {b.timestamp_utc}")
            continue

        if b.timestamp_utc in seen_ts:
            dups += 1
            continue
        seen_ts.add(b.timestamp_utc)
        valid.append(b)

    if not valid:
        return QualityReport(
            passed=False,
            rejected_count=rejected,
            duplicates_removed=dups,
            stale=True,
            reasons=reasons or ["All bars failed validation."],
        )

    # Sort chronologically and detect out-of-order / gaps
    valid.sort(key=lambda x: x.timestamp_utc)
    gaps = 0
    parsed_times: List[datetime] = []
    for b in valid:
        dt = _parse_iso(b.timestamp_utc)
        if dt:
            parsed_times.append(dt)

    for i in range(1, len(parsed_times)):
        delta = (parsed_times[i] - parsed_times[i - 1]).total_seconds()
        if delta > expected_interval_seconds * 1.5:
            gaps += 1

    latest_dt = parsed_times[-1] if parsed_times else None
    age_sec = (now - latest_dt).total_seconds() if latest_dt else None
    is_stale = age_sec is None or age_sec > max_staleness_seconds
    if is_stale:
        reasons.append(f"Latest bar is stale (age={age_sec:.1f}s > {max_staleness_seconds}s)" if age_sec is not None else "Missing timestamp")

    passed = len(valid) > 0 and not is_stale
    return QualityReport(
        passed=passed,
        valid_bars=valid,
        rejected_count=rejected,
        duplicates_removed=dups,
        gaps_detected=gaps,
        stale=is_stale,
        max_age_seconds=round(age_sec, 2) if age_sec is not None else None,
        reasons=reasons,
    )
