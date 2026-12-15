
"""Streamlit entry point for Crypto Market Intelligence."""

import streamlit as st

from config.settings import settings
from src.utils.logging_config import configure_logging
from app.dashboard import render_cycle_valuation

configure_logging(settings.log_level)

st.set_page_config(
    page_title=settings.app_name,
    page_icon="📊",
    layout="wide",
)

st.title("Crypto Market Intelligence")
st.caption("Evidence-based cryptocurrency market research.")

# Environment information
with st.expander("System Information", expanded=False):
    st.write("Environment:", settings.environment)
    st.write("Timezone:", settings.timezone)
    st.write("Database configured:", bool(settings.database_url))

# Cycle Analysis Dashboard
st.header("Market Intelligence")

cycle_analysis = st.session_state.get("cycle_analysis")

render_cycle_valuation(
    st,
    cycle_analysis,
)

# Current integration status
if cycle_analysis is None:
    st.info(
        "Cycle Analysis data is not connected to the Streamlit "
        "pipeline yet. Dashboard integration is ready; "
        "live market data will appear after pipeline connection."
    )
