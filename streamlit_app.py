"""Streamlit entry point for Crypto Market Intelligence."""

import streamlit as st

from config.settings import settings
from src.utils.logging_config import configure_logging

configure_logging(settings.log_level)

st.set_page_config(
    page_title=settings.app_name,
    page_icon="📊",
    layout="wide",
)

st.title("Crypto Market Intelligence")
st.caption("Evidence-based cryptocurrency market research.")

st.info(
    "Foundation initialized. Market data modules "
    "will be connected in subsequent development phases."
)

st.write("Environment:", settings.environment)
st.write("Timezone:", settings.timezone)
st.write("Database configured:", bool(settings.database_url))
