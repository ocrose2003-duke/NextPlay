"""Standalone NextPlay case study. Run with python -m streamlit run portfolio.py."""

from base64 import b64encode
from html import escape
import os
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

import streamlit as st
from streamlit import runtime

from portfolio_assets.evidence_render import BENCHMARK_FILES, ML_FILES, archive, benchmark_content, ml_content, read_json


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "portfolio_assets"
WALKTHROUGH = ROOT / "static" / "nextplay-walkthrough.mp4"
SHOTS = ("career-discovery", "related-occupation", "experience", "evidence", "workspace", "explore", "saved", "before")


def configured_url(setting):
    url = os.environ.get(setting, "").strip()
    try:
        location = urlsplit(url)
        if location.scheme == "https" and location.hostname and location.username is None:
            return escape(url, quote=True)
    except ValueError:
        pass
    return ""


def external_link(url, label, missing):
    if url:
        return f'<a class="text-link" href="{url}">{label} <span aria-hidden="true">↗</span></a>'
    return f'<span class="pending">{missing}</span>'


def walkthrough_player(poster):
    if not WALKTHROUGH.is_file() or not runtime.exists():
        return '<p>Walkthrough video is unavailable.</p>'

    # Register the file on the same session-scoped media route used by st.video.
    path = runtime.get_instance().media_file_mgr.add(str(WALKTHROUGH), "video/mp4", "portfolio.walkthrough")
    url = escape("./" + path.lstrip("/"), quote=True)
    return f"""
      <video controls playsinline preload="metadata" poster="{poster}" width="1920" height="1038"
             aria-label="NextPlay project walkthrough">
        <source src="{url}" type="video/mp4">
        <a href="{url}">Open the NextPlay walkthrough video</a>
      </video>
      <figcaption><strong>Project walkthrough</strong><a href="{url}">Open video file ↗</a></figcaption>
    """


@st.cache_data
def publication_payload():
    return {
        "landscape": read_json("portfolio_assets/landscape.json"),
        "archives": {
            "benchmark": b64encode(archive(
                BENCHMARK_FILES, "Run python3 nextplay_benchmark.py replay. See BENCHMARK_SUBMISSION.md."
            )).decode("ascii"),
            "ml": b64encode(archive(
                ML_FILES, "Use these data, artifacts and reports with the NextPlay source tree. See CAREER_EXPLORATION.md."
            )).decode("ascii"),
        },
    }


st.set_page_config(page_title="NextPlay — Olivia Rose", layout="wide")
st.html(ASSETS / "portfolio.css")

app_url = configured_url("NEXTPLAY_PORTFOLIO_APP_URL")
source_url = configured_url("NEXTPLAY_PORTFOLIO_SOURCE_URL")
images = {
    name.replace("-", "_"): "data:image/webp;base64,"
    + b64encode((ASSETS / "screenshots" / f"{name}.webp").read_bytes()).decode("ascii")
    for name in SHOTS
}

template = Template((ASSETS / "portfolio.html").read_text(encoding="utf-8"))
portfolio = st.components.v2.component(
    "nextplay_case_study",
    html=template.substitute(
        **images, **benchmark_content(), **ml_content(),
        walkthrough_player=walkthrough_player(images["career_discovery"]),
        hero_app=app_url or "#interactive",
        hero_source=source_url or "#resources",
        app_link=external_link(app_url, "Open NextPlay", "Hosted application URL pending"),
        source_link=external_link(source_url, "Open the submission repository", "Submission repository or archive pending"),
    ),
    js=(ASSETS / "portfolio.js").read_text(encoding="utf-8"),
    isolate_styles=False,
)
portfolio(data=publication_payload(), key="portfolio")
