"""Bengali Crypto Market Intelligence Dashboard."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from datetime import datetime, timezone

# Ensure repository root is available for Streamlit Cloud imports.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import plotly.express as px
import streamlit as st
from alembic import command
from alembic.config import Config
from sqlalchemy import desc, select

from config.settings import settings
from src.database.models import (
    Asset,
    MarketData,
    MarketSignal,
    RiskAssessment,
    EtfFlow,
    MacroData,
    MacroMetric,
    StablecoinMetric,
    DefiMetric,
    ExchangeFlow,
    SentimentMetric,
    CycleMetric,
    NewsArticle,
    CollectionLog,
    DataQualityLog,
)
from src.database.session import session_scope
from src.intelligence import run_market_intelligence


st.set_page_config(
    page_title="Crypto Market Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("ক্রিপ্টো ও গ্লোবাল মার্কেট ইন্টেলিজেন্স")
st.caption("তথ্যভিত্তিক বাজার বিশ্লেষণ | Spot Market | বাংলা Dashboard")

if st.button("🔄 Dashboard Refresh"):
    st.rerun()


@st.cache_resource(show_spinner="Database তৈরি ও যাচাই করা হচ্ছে...")
def apply_database_migrations() -> str:
    """Apply all pending database migrations before dashboard queries."""

    database_url = settings.database_url

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL পাওয়া যায়নি। Streamlit Secrets-এ DATABASE_URL সেট করুন।"
        )

    # Alembic env.py reads DATABASE_URL from the environment.
    os.environ["DATABASE_URL"] = database_url

    alembic_config = Config(str(PROJECT_ROOT / "alembic.ini"))
    command.upgrade(alembic_config, "head")

    return "Database migration সফল হয়েছে।"


def money(value):
    if value is None:
        return "তথ্য নেই"
    try:
        number = float(value)
        if abs(number) >= 1_000_000_000:
            return f"${number / 1_000_000_000:,.2f}B"
        if abs(number) >= 1_000_000:
            return f"${number / 1_000_000:,.2f}M"
        return f"${number:,.2f}"
    except (TypeError, ValueError):
        return "তথ্য নেই"


def number(value, digits=2):
    if value is None:
        return "তথ্য নেই"
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return "তথ্য নেই"


def latest_rows(session, model, limit=10, order_column=None):
    column = order_column or model.observed_at
    return list(
        session.scalars(
            select(model).order_by(desc(column)).limit(limit)
        ).all()
    )


def latest_candles(session, symbol, limit=400):
    asset = session.scalar(
        select(Asset).where(
            Asset.symbol == symbol,
            Asset.is_active.is_(True),
        )
    )
    if asset is None:
        return None, []

    rows = list(
        session.scalars(
            select(MarketData)
            .where(
                MarketData.asset_id == asset.id,
                MarketData.timeframe == "1d",
            )
            .order_by(desc(MarketData.candle_open_time))
            .limit(limit)
        ).all()
    )
    return asset, list(reversed(rows))


def market_status_text(condition):
    return {
        "BULLISH": "বাজারের প্রবণতা ইতিবাচক",
        "BEARISH": "বাজারের প্রবণতা নেতিবাচক",
        "MIXED": "বাজারে মিশ্র সংকেত",
        "INSUFFICIENT_DATA": "পর্যাপ্ত তথ্য নেই",
    }.get(condition, "অজানা")


def decision_text(decision):
    return {
        "BUY": "কেনার সংকেত",
        "DCA": "ধাপে ধাপে কেনার সংকেত",
        "HOLD": "ধরে রাখুন",
        "WAIT": "অপেক্ষা করুন",
        "SELL": "বিক্রির সতর্কতা",
    }.get(decision, decision or "তথ্য নেই")


def risk_text(level):
    return {
        "LOW": "কম ঝুঁকি",
        "MODERATE": "মাঝারি ঝুঁকি",
        "HIGH": "উচ্চ ঝুঁকি",
        "CRITICAL": "অতি উচ্চ ঝুঁকি",
    }.get(level, level or "তথ্য নেই")


def show_analysis(result, symbol):
    st.subheader(f"{symbol} বাজার বিশ্লেষণ")

    if result.get("status") == "INSUFFICIENT_DATA":
        st.warning(result.get("reason", "পর্যাপ্ত তথ্য পাওয়া যায়নি।"))
        return

    decision = result.get("decision", "WAIT")
    risk = result.get("risk_score", 0)
    indicators = result.get("indicators", {})

    a, b, c, d = st.columns(4)
    a.metric("বর্তমান দাম", money(indicators.get("current_price")))
    b.metric("ঝুঁকি স্কোর", f"{risk}/100")
    c.metric(
        "বাজারের অবস্থা",
        market_status_text(result.get("market_condition")),
    )
    d.metric("সিদ্ধান্ত", decision_text(decision))

    st.write(f"**ঝুঁকির মাত্রা:** {risk_text(result.get('risk_level'))}")
    st.write(
        "**Accumulation / Distribution:** "
        + str(result.get("accumulation_distribution", "UNKNOWN"))
    )

    x, y, z = st.columns(3)
    x.metric("MA20", number(indicators.get("ma20")))
    y.metric("MA50", number(indicators.get("ma50")))
    z.metric("MA200", number(indicators.get("ma200")))

    st.metric("RSI (14)", number(indicators.get("rsi14")))

    st.write("**বিশ্লেষণের কারণ:**")
    for reason in result.get("reasons", []):
        st.write(f"- {reason}")

    st.caption(
        f"তথ্য: {result.get('data_points', 0)}টি দৈনিক Candle | "
        f"Data status: {result.get('data_status', 'UNKNOWN')} | "
        f"সময়: {result.get('assessed_at', 'N/A')}"
    )


try:
    # Run migrations before accessing any database table.
    migration_status = apply_database_migrations()
    st.success(migration_status)

    with session_scope() as session:

        # 1. MARKET OVERVIEW
        st.header("১. এখন মার্কেট কোন অবস্থায়?")

        market_data = {}

        for symbol in ("BTC", "ETH"):
            asset, candles = latest_candles(session, symbol)

            if candles:
                latest = candles[-1]
                previous = candles[-2] if len(candles) > 1 else None
                change = None

                if previous and float(previous.close_price) > 0:
                    change = (
                        (
                            float(latest.close_price)
                            / float(previous.close_price)
                        ) - 1
                    ) * 100

                market_data[symbol] = {
                    "price": float(latest.close_price),
                    "change": change,
                    "time": latest.candle_open_time,
                    "candles": len(candles),
                }

        btc, eth = st.columns(2)

        with btc:
            if "BTC" in market_data:
                item = market_data["BTC"]
                st.metric(
                    "Bitcoin (BTC)",
                    money(item["price"]),
                    f"{item['change']:.2f}%"
                    if item["change"] is not None else None,
                )
                st.caption(
                    f"শেষ Candle: {item['time']} | "
                    f"মোট Candle: {item['candles']}"
                )
            else:
                st.warning("BTC-এর Market Data পাওয়া যায়নি।")

        with eth:
            if "ETH" in market_data:
                item = market_data["ETH"]
                st.metric(
                    "Ethereum (ETH)",
                    money(item["price"]),
                    f"{item['change']:.2f}%"
                    if item["change"] is not None else None,
                )
                st.caption(
                    f"শেষ Candle: {item['time']} | "
                    f"মোট Candle: {item['candles']}"
                )
            else:
                st.warning("ETH-এর Market Data পাওয়া যায়নি।")

        st.divider()

        # 2. INTELLIGENCE ENGINE
        st.header("২. বাজারের ঝুঁকি ও সিদ্ধান্ত")

        col1, col2 = st.columns(2)

        with col1:
            btc_result = run_market_intelligence(
                session,
                symbol="BTC",
                timeframe="1d",
                save=False,
            )
            show_analysis(btc_result, "BTC")

        with col2:
            eth_result = run_market_intelligence(
                session,
                symbol="ETH",
                timeframe="1d",
                save=False,
            )
            show_analysis(eth_result, "ETH")

        st.info(
            "সহজ ব্যাখ্যা: WAIT মানে এখনই সিদ্ধান্ত নেওয়ার মতো "
            "নির্ভরযোগ্য সংকেত নেই। HOLD মানে বিদ্যমান অবস্থান "
            "পর্যবেক্ষণে রাখুন। SELL মানে ঝুঁকির সতর্কতা।"
        )

        st.divider()

        # 3. PRICE CHART
        st.header("৩. Bitcoin ও Ethereum Price History")

        chart_symbol = st.selectbox("কোন Coin দেখবেন?", ["BTC", "ETH"])
        _, chart_candles = latest_candles(
            session,
            chart_symbol,
            limit=200,
        )

        if chart_candles:
            chart_df = pd.DataFrame([
                {
                    "সময়": row.candle_open_time,
                    "দাম": float(row.close_price),
                    "Volume": float(row.volume),
                }
                for row in chart_candles
            ])

            fig = px.line(
                chart_df,
                x="সময়",
                y="দাম",
                title=f"{chart_symbol} Daily Price",
            )
            st.plotly_chart(fig, use_container_width=True)

            volume_fig = px.bar(
                chart_df,
                x="সময়",
                y="Volume",
                title=f"{chart_symbol} Daily Trading Volume",
            )
            st.plotly_chart(volume_fig, use_container_width=True)
        else:
            st.warning("চার্ট দেখানোর মতো তথ্য নেই।")

        st.divider()

        # 4. ETF INTELLIGENCE
        st.header("৪. ETF ও Institutional Flow")

        etf_rows = latest_rows(session, EtfFlow, 10)

        if etf_rows:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Ticker": row.ticker,
                        "Asset": row.asset_symbol,
                        "Net Flow": money(row.net_flow),
                        "AUM": money(row.aum),
                        "সময়": row.observed_at,
                    }
                    for row in etf_rows
                ]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("ETF Flow Data এখনও পাওয়া যায়নি।")

        st.divider()

        # 5. MACRO ECONOMY
        st.header("৫. Global Economy ও Macro")

        macro_rows = latest_rows(session, MacroData, 10)

        if macro_rows:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Indicator": row.indicator,
                        "Value": number(row.value, 4),
                        "Region": row.region,
                        "সময়": row.observed_at,
                    }
                    for row in macro_rows
                ]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            macro_metrics = latest_rows(session, MacroMetric, 10)

            if macro_metrics:
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Indicator": row.indicator,
                            "Value": number(row.value, 4),
                            "Region": row.region,
                            "সময়": row.observed_at,
                        }
                        for row in macro_metrics
                    ]),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Macro Data এখনও পাওয়া যায়নি।")

        st.divider()

        # 6. STABLECOIN INTELLIGENCE
        st.header("৬. Stablecoin Market")

        stable_rows = latest_rows(session, StablecoinMetric, 10)

        if stable_rows:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Stablecoin": row.stablecoin,
                        "Chain": row.chain,
                        "Market Cap": money(row.market_cap),
                        "Supply": money(row.circulating_supply),
                        "Peg Price": number(row.peg_price, 4),
                        "সময়": row.observed_at,
                    }
                    for row in stable_rows
                ]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Stablecoin Data এখনও পাওয়া যায়নি।")

        st.divider()

        # 7. DEFI INTELLIGENCE
        st.header("৭. DeFi, TVL ও Revenue")

        defi_rows = latest_rows(session, DefiMetric, 10)

        if defi_rows:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Protocol": row.protocol,
                        "Chain": row.chain,
                        "TVL": money(row.tvl),
                        "Fees": money(row.fees),
                        "Revenue": money(row.revenue),
                        "সময়": row.observed_at,
                    }
                    for row in defi_rows
                ]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("DeFi Data এখনও পাওয়া যায়নি।")

        st.divider()

        # 8. EXCHANGE LIQUIDITY
        st.header("৮. Exchange Liquidity ও Flow")

        exchange_rows = latest_rows(session, ExchangeFlow, 10)

        if exchange_rows:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Exchange": row.exchange,
                        "Asset": row.asset_symbol,
                        "Inflow": money(row.inflow),
                        "Outflow": money(row.outflow),
                        "Net Flow": money(row.net_flow),
                        "সময়": row.observed_at,
                    }
                    for row in exchange_rows
                ]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Exchange Flow Data এখনও পাওয়া যায়নি।")

        st.divider()

        # 9. SENTIMENT & CYCLE
        st.header("৯. Market Psychology ও Crypto Cycle")

        sentiment_rows = latest_rows(session, SentimentMetric, 10)
        cycle_rows = latest_rows(session, CycleMetric, 10)

        left, right = st.columns(2)

        with left:
            st.subheader("Market Sentiment")

            if sentiment_rows:
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Metric": row.metric_name,
                            "Score": number(row.score),
                            "Classification": row.classification,
                            "সময়": row.observed_at,
                        }
                        for row in sentiment_rows
                    ]),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Sentiment Data নেই।")

        with right:
            st.subheader("Crypto Cycle")

            if cycle_rows:
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Metric": row.metric_name,
                            "Value": number(row.value, 4),
                            "Zone": row.zone,
                            "সময়": row.observed_at,
                        }
                        for row in cycle_rows
                    ]),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Cycle Data নেই।")

        st.divider()

        # 10. NEWS INTELLIGENCE
        st.header("১০. সর্বশেষ Crypto ও Global News")

        news_rows = latest_rows(
            session,
            NewsArticle,
            10,
            order_column=NewsArticle.published_at,
        )

        if news_rows:
            for article in news_rows:
                st.markdown(f"**{article.title}**")
                st.caption(
                    f"Category: {article.category} | "
                    f"Published: {article.published_at or 'সময় নেই'}"
                )

                if article.url:
                    st.markdown(
                        f"[সম্পূর্ণ সংবাদ পড়ুন]({article.url})"
                    )

                st.divider()
        else:
            st.info("News Data এখনও পাওয়া যায়নি।")

        # 11. HISTORICAL DECISIONS
        st.header("১১. Historical Market Decisions")

        signal_rows = list(
            session.scalars(
                select(MarketSignal)
                .order_by(desc(MarketSignal.created_at))
                .limit(30)
            ).all()
        )

        if signal_rows:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Decision": decision_text(row.decision),
                        "Confidence": number(row.confidence),
                        "কারণ": row.rationale,
                        "সময়": row.created_at,
                    }
                    for row in signal_rows
                ]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("আগের কোনো Market Decision সংরক্ষিত নেই।")

        # 12. DATA QUALITY & COLLECTION STATUS
        st.header("১২. Data Collection ও Data Quality")

        log_col1, log_col2 = st.columns(2)

        with log_col1:
            st.subheader("Collection Logs")

            collection_rows = latest_rows(
                session,
                CollectionLog,
                10,
                order_column=CollectionLog.started_at,
            )

            if collection_rows:
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Dataset": row.dataset,
                            "Status": row.status,
                            "Records": row.records_count,
                            "সময়": row.started_at,
                            "Error": row.error_message,
                        }
                        for row in collection_rows
                    ]),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Collection Log নেই।")

        with log_col2:
            st.subheader("Data Quality Logs")

            quality_rows = latest_rows(
                session,
                DataQualityLog,
                10,
                order_column=DataQualityLog.checked_at,
            )

            if quality_rows:
                st.dataframe(
                    pd.DataFrame([
                        {
                            "Dataset": row.dataset,
                            "Status": row.status,
                            "Severity": row.severity,
                            "Check": row.check_name,
                            "সময়": row.checked_at,
                        }
                        for row in quality_rows
                    ]),
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Data Quality Log নেই।")

        st.caption(
            "Dashboard তৈরি: "
            + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        )

except Exception as exc:
    st.error("Dashboard-এর তথ্য লোড করা যায়নি।")
    st.error(f"কারণ: {type(exc).__name__}: {exc}")
    st.info(
        "DATABASE_URL, Database connection এবং প্রয়োজনীয় "
        "migration ঠিক আছে কি না পরীক্ষা করতে হবে।"
    )
