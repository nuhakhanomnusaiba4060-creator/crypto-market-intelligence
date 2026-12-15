
"""Dashboard components for crypto market intelligence."""

from __future__ import annotations

from typing import Any, Mapping


def _format_number(value: Any, decimals: int = 2) -> str:
    """Format a numeric value without inventing missing data."""
    if value is None or isinstance(value, bool):
        return "N/A"

    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return "N/A"

    if not __import__("math").isfinite(number):
        return "N/A"

    return f"{number:,.{decimals}f}"


def _format_ratio(value: Any) -> str:
    """Format a ratio as a percentage."""
    if value is None:
        return "N/A"

    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return "N/A"

    if not __import__("math").isfinite(number):
        return "N/A"

    return f"{number * 100:.2f}%"


def render_cycle_valuation(
    st: Any,
    cycle_analysis: Mapping[str, Any] | None,
) -> None:
    """Render cycle and discount/premium analysis in Streamlit."""
    st.subheader("Crypto Cycle & Valuation Analysis")

    if not isinstance(cycle_analysis, Mapping):
        st.info("Cycle Analysis data is not available.")
        return

    if cycle_analysis.get("status") != "success":
        st.warning("Cycle Analysis is not in a successful state.")
        return

    cycle = cycle_analysis.get("cycle") or {}
    valuation = cycle_analysis.get("valuation") or {}
    indicators = cycle_analysis.get("indicators") or {}
    scores = cycle_analysis.get("scores") or {}
    quality = cycle_analysis.get("data_quality") or {}

    if not isinstance(cycle, Mapping):
        cycle = {}

    if not isinstance(valuation, Mapping):
        valuation = {}

    if not isinstance(indicators, Mapping):
        indicators = {}

    if not isinstance(scores, Mapping):
        scores = {}

    if not isinstance(quality, Mapping):
        quality = {}

    # 1. Main cycle information
    st.markdown("#### Market Cycle")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Cycle Stage",
        str(cycle.get("stage") or "Unknown"),
    )

    col2.metric(
        "Market Trend",
        str(cycle.get("trend") or "Unknown"),
    )

    col3.metric(
        "Market Behavior",
        str(cycle.get("market_behavior") or "Unknown"),
    )

    # 2. Discount / Premium valuation
    st.markdown("#### Discount / Premium Zone")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Overall Valuation Zone",
        str(valuation.get("zone") or "Unknown"),
    )

    col2.metric(
        "MA200 Valuation",
        str(valuation.get("ma200_zone") or "Unknown"),
    )

    col3.metric(
        "Realized Price Valuation",
        str(valuation.get("realized_price_zone") or "Unknown"),
    )

    # 3. Valuation reference data
    st.markdown("#### Valuation Reference")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Current Price",
        _format_number(valuation.get("price")),
    )

    col2.metric(
        "MA200",
        _format_number(valuation.get("ma200")),
    )

    col3.metric(
        "Realized Price",
        _format_number(valuation.get("realized_price")),
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Price / MA200",
        _format_ratio(valuation.get("price_to_ma200")),
    )

    col2.metric(
        "Price / Realized Price",
        _format_ratio(valuation.get("price_to_realized_price")),
    )

    # 4. Data source and timestamp
    st.markdown("#### Data Information")

    col1, col2 = st.columns(2)

    col1.write(
        f"**Data Timestamp:** "
        f"{valuation.get('data_timestamp') or 'N/A'}"
    )

    col2.write(
        f"**Data Source:** "
        f"{valuation.get('data_source') or 'N/A'}"
    )

    st.caption(
        f"Analysis generated at: "
        f"{cycle_analysis.get('analyzed_at') or 'N/A'}"
    )

    # 5. CBBI
    st.markdown("#### CBBI Analysis")

    col1, col2 = st.columns(2)

    col1.metric(
        "CBBI Value",
        _format_number(indicators.get("cbbi"), 1),
    )

    col2.metric(
        "CBBI Zone",
        str(indicators.get("cbbi_zone") or "Unavailable"),
    )

    # 6. Failed cycle status
    st.markdown("#### Failed Cycle Detection")

    failed_status = cycle.get(
        "failed_cycle_status",
        "unknown",
    )

    if failed_status == "warning":
        st.warning("Failed Cycle Warning Detected")
    elif failed_status == "no_confirmed_warning":
        st.success("No Confirmed Failed Cycle Warning")
    else:
        st.info("Failed Cycle Status Unavailable")

    warnings = cycle_analysis.get("warnings") or []

    if warnings:
        st.markdown("**Warnings:**")
        for warning in warnings:
            st.write(f"- {warning}")

    # 7. Scores and data quality
    st.markdown("#### Analysis Confidence & Data Quality")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Confidence",
        f"{_format_number(scores.get('confidence'), 1)}%",
    )

    col2.metric(
        "Trend Score",
        (
            f"{_format_number(scores.get('trend_score'), 1)}%"
            if scores.get("trend_score") is not None
            else "N/A"
        ),
    )

    col3.metric(
        "Data Coverage",
        (
            f"{_format_number(quality.get('coverage_percent'), 1)}%"
            if quality.get("coverage_percent") is not None
            else "N/A"
        ),
    )

    # 8. Supporting evidence
    evidence = cycle_analysis.get("evidence") or []

    if evidence:
        with st.expander("Cycle Analysis Evidence"):
            for item in evidence:
                st.write(f"- {item}")

    limitations = cycle_analysis.get("limitations") or []

    if limitations:
        with st.expander("Analysis Limitations"):
            for item in limitations:
                st.write(f"- {item}")


__all__ = [
    "render_cycle_valuation",
]
