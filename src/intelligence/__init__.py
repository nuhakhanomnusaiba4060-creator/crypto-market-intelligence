
"""Conservative market intelligence engine.

Uses stored OHLCV candles only. Missing data never produces a BUY signal.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from statistics import fmean
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import Asset, MarketData, RiskAssessment, MarketSignal


ENGINE_VERSION = "1.0.0"
DEFAULT_SYMBOL = "BTC"
DEFAULT_TIMEFRAME = "1d"
MINIMUM_CANDLES = 200


@dataclass
class IntelligenceResult:
    symbol: str
    timeframe: str
    decision: str
    risk_score: int
    risk_level: str
    market_condition: str
    accumulation_distribution: str
    confidence: float
    indicators: dict[str, Any]
    reasons: list[str]
    data_points: int
    data_status: str
    assessed_at: str


def _number(value: Any) -> float | None:
    if value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result > 0 else None


def _sma(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return fmean(values[-period:])


def _rsi(values: list[float], period: int = 14) -> float | None:
    if len(values) <= period:
        return None

    changes = [
        values[index] - values[index - 1]
        for index in range(1, len(values))
    ]

    gains = [max(change, 0.0) for change in changes[-period:]]
    losses = [abs(min(change, 0.0)) for change in changes[-period:]]

    average_gain = fmean(gains)
    average_loss = fmean(losses)

    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0

    relative_strength = average_gain / average_loss
    return 100.0 - (100.0 / (1.0 + relative_strength))


class MarketIntelligenceEngine:
    """Analyze stored market candles and save conservative decisions."""

    def __init__(self, session: Session):
        self.session = session

    def _load_asset(self, symbol: str) -> Asset | None:
        statement = select(Asset).where(
            Asset.symbol == symbol.upper(),
            Asset.is_active.is_(True),
        )
        return self.session.scalar(statement)

    def _load_candles(
        self,
        asset_id: int,
        timeframe: str,
    ) -> list[MarketData]:
        statement = (
            select(MarketData)
            .where(
                MarketData.asset_id == asset_id,
                MarketData.timeframe == timeframe,
            )
            .order_by(MarketData.candle_open_time.desc())
            .limit(400)
        )
        rows = list(self.session.scalars(statement).all())
        return list(reversed(rows))

    @staticmethod
    def _risk_level(score: int) -> str:
        if score >= 75:
            return "CRITICAL"
        if score >= 60:
            return "HIGH"
        if score >= 40:
            return "MODERATE"
        return "LOW"

    def _analyze(
        self,
        symbol: str,
        timeframe: str,
        candles: list[MarketData],
    ) -> IntelligenceResult:
        closes = [
            float(row.close_price)
            for row in candles
            if _number(row.close_price) is not None
        ]
        volumes = [
            float(row.volume)
            for row in candles
            if row.volume is not None and float(row.volume) >= 0
        ]

        now = datetime.now(timezone.utc).isoformat()

        if len(closes) < MINIMUM_CANDLES:
            return IntelligenceResult(
                symbol=symbol,
                timeframe=timeframe,
                decision="WAIT",
                risk_score=50,
                risk_level="MODERATE",
                market_condition="INSUFFICIENT_DATA",
                accumulation_distribution="UNKNOWN",
                confidence=0.0,
                indicators={
                    "available_candles": len(closes),
                    "required_candles": MINIMUM_CANDLES,
                },
                reasons=[
                    "MA200 বিশ্লেষণের জন্য পর্যাপ্ত Candle Data নেই।",
                    "পর্যাপ্ত তথ্য না পাওয়া পর্যন্ত BUY/SELL সিদ্ধান্ত দেওয়া হবে না।",
                ],
                data_points=len(closes),
                data_status="INSUFFICIENT_DATA",
                assessed_at=now,
            )

        ma20 = _sma(closes, 20)
        ma50 = _sma(closes, 50)
        ma200 = _sma(closes, 200)
        rsi = _rsi(closes)
        current_price = closes[-1]

        risk = 30
        reasons: list[str] = []

        if ma20 is not None and ma50 is not None:
            if ma20 < ma50:
                risk += 15
                reasons.append("MA20, MA50-এর নিচে: স্বল্পমেয়াদি দুর্বলতা।")
            else:
                risk -= 5
                reasons.append("MA20, MA50-এর ওপরে: স্বল্পমেয়াদি শক্তি।")

        if ma50 is not None and ma200 is not None:
            if ma50 < ma200:
                risk += 25
                reasons.append("MA50, MA200-এর নিচে: দীর্ঘমেয়াদি দুর্বল প্রবণতা।")
            else:
                risk -= 10
                reasons.append("MA50, MA200-এর ওপরে: দীর্ঘমেয়াদি প্রবণতা ইতিবাচক।")

        if current_price < ma200:
            risk += 15
            reasons.append("দাম MA200-এর নিচে রয়েছে।")
        else:
            reasons.append("দাম MA200-এর ওপরে রয়েছে।")

        if rsi is not None:
            if rsi >= 70:
                risk += 10
                reasons.append("RSI 70 বা তার বেশি: অতিরিক্ত কেনাকাটার ঝুঁকি।")
            elif rsi <= 30:
                reasons.append("RSI 30 বা তার নিচে: বাজার অতিরিক্ত বিক্রির অঞ্চলে।")

        risk = max(0, min(100, risk))

        if ma20 < ma50 and ma50 < ma200:
            condition = "BEARISH"
        elif ma20 > ma50 and ma50 > ma200:
            condition = "BULLISH"
        else:
            condition = "MIXED"

        volume_condition = "UNKNOWN"
        accumulation_distribution = "UNKNOWN"

        if len(volumes) >= 20 and len(closes) >= 20:
            recent_volume = fmean(volumes[-5:])
            previous_volume = fmean(volumes[-20:-5])
            price_change = closes[-1] - closes[-6]

            if previous_volume > 0:
                volume_ratio = recent_volume / previous_volume
                volume_condition = round(volume_ratio, 3)

                if volume_ratio >= 1.2 and price_change > 0:
                    accumulation_distribution = "POSSIBLE_ACCUMULATION"
                elif volume_ratio >= 1.2 and price_change < 0:
                    accumulation_distribution = "POSSIBLE_DISTRIBUTION"

        if accumulation_distribution == "POSSIBLE_ACCUMULATION":
            reasons.append(
                "দাম ও Volume একসঙ্গে বাড়ছে: সম্ভাব্য Accumulation। "
                "এটি নিশ্চিত প্রমাণ নয়।"
            )
        elif accumulation_distribution == "POSSIBLE_DISTRIBUTION":
            reasons.append(
                "দাম কমার সঙ্গে Volume বাড়ছে: সম্ভাব্য Distribution। "
                "এটি নিশ্চিত প্রমাণ নয়।"
            )

        risk_level = self._risk_level(risk)

        # Conservative decisions: this first version does not issue BUY.
        if condition == "BEARISH" and risk >= 60:
            decision = "SELL"
        elif risk >= 60:
            decision = "WAIT"
        elif condition == "BULLISH" and risk < 40 and rsi is not None and rsi < 70:
            decision = "HOLD"
        else:
            decision = "WAIT"

        confidence = min(0.75, len(closes) / 400)

        return IntelligenceResult(
            symbol=symbol,
            timeframe=timeframe,
            decision=decision,
            risk_score=risk,
            risk_level=risk_level,
            market_condition=condition,
            accumulation_distribution=accumulation_distribution,
            confidence=round(confidence, 2),
            indicators={
                "current_price": current_price,
                "ma20": round(ma20, 8),
                "ma50": round(ma50, 8),
                "ma200": round(ma200, 8),
                "rsi14": round(rsi, 2) if rsi is not None else None,
                "volume_condition": volume_condition,
            },
            reasons=reasons,
            data_points=len(closes),
            data_status="SUFFICIENT",
            assessed_at=now,
        )

    def analyze(
        self,
        symbol: str = DEFAULT_SYMBOL,
        timeframe: str = DEFAULT_TIMEFRAME,
        save: bool = True,
    ) -> dict[str, Any]:
        symbol = symbol.upper().strip()

        asset = self._load_asset(symbol)
        if asset is None:
            return {
                "status": "INSUFFICIENT_DATA",
                "decision": "WAIT",
                "reason": f"{symbol} Asset Database-এ পাওয়া যায়নি।",
            }

        candles = self._load_candles(asset.id, timeframe)
        result = self._analyze(symbol, timeframe, candles)
        output = asdict(result)

        if not save:
            return output

        try:
            assessment = RiskAssessment(
                risk_score=result.risk_score,
                risk_level=result.risk_level,
                summary=(
                    f"{symbol}: {result.market_condition}; "
                    f"Decision: {result.decision}"
                ),
                components={
                    "indicators": result.indicators,
                    "reasons": result.reasons,
                    "data_points": result.data_points,
                    "data_status": result.data_status,
                    "accumulation_distribution": (
                        result.accumulation_distribution
                    ),
                },
                assessed_at=datetime.now(timezone.utc),
                engine_version=ENGINE_VERSION,
            )
            self.session.add(assessment)
            self.session.flush()

            signal = MarketSignal(
                asset_id=asset.id,
                risk_assessment_id=assessment.id,
                decision=result.decision,
                confidence=result.confidence,
                rationale="; ".join(result.reasons),
                supporting_data={
                    "indicators": result.indicators,
                    "market_condition": result.market_condition,
                    "data_status": result.data_status,
                },
                target_data={},
            )
            self.session.add(signal)
            self.session.commit()

            output["saved"] = True
            output["risk_assessment_id"] = assessment.id
            output["market_signal_id"] = signal.id
            return output

        except Exception:
            self.session.rollback()
            raise


def run_market_intelligence(
    session: Session,
    symbol: str = DEFAULT_SYMBOL,
    timeframe: str = DEFAULT_TIMEFRAME,
    save: bool = True,
) -> dict[str, Any]:
    """Convenience function for application and workflow integration."""

    engine = MarketIntelligenceEngine(session)
    return engine.analyze(
        symbol=symbol,
        timeframe=timeframe,
        save=save,
    )
