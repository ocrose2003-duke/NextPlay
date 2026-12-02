"""Standalone NextPlay landing page. Run with streamlit run landing_preview.py."""

import streamlit as st

from components.landing import show_landing

st.set_page_config(page_title="NextPlay | The game doesn’t end here", layout="wide")

show_landing()
