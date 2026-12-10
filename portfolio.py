"""Standalone NextPlay case study. Run with python -m streamlit run portfolio.py."""

from base64 import b64encode
from html import escape
from pathlib import Path
from string import Template

import streamlit as st
from streamlit import runtime

from portfolio_assets.evidence_render import BENCHMARK_FILES, ML_FILES, archive, benchmark_content, ml_content, read_json


ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "portfolio_assets"
WALKTHROUGH = ROOT / "static" / "nextplay-walkthrough.mp4"
RED_TEAM_VIDEO = ROOT / "static" / "nextplay-red-team-insufficient-evidence.mp4"
PRODUCT_URL = "https://nextplay-careers.streamlit.app/"
SOURCE_URL = "https://github.com/ocrose2003-duke/NextPlay"
SHOTS = ("career-discovery", "related-occupation", "experience", "evidence", "workspace", "explore", "saved", "before")


def video_player(video, *, label, caption, poster=""):
    if not video.is_file() or not runtime.exists():
        return '<p>Video is unavailable.</p>'

    # Register each video on the same session-scoped media route used by st.video.
    path = runtime.get_instance().media_file_mgr.add(str(video), "video/mp4", f"portfolio.{video.stem}")
    url = escape("./" + path.lstrip("/"), quote=True)
    poster_attribute = f' poster="{poster}"' if poster else ""
    return f"""
      <video controls playsinline preload="metadata"{poster_attribute} width="1920" height="1038"
             aria-label="{label}">
        <source src="{url}" type="video/mp4">
        <a href="{url}">Open video file</a>
      </video>
      <figcaption><strong>{caption}</strong><a href="{url}">Open video file ↗</a></figcaption>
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
        walkthrough_player=video_player(
            WALKTHROUGH, label="NextPlay project walkthrough", caption="Project walkthrough",
            poster=images["career_discovery"],
        ),
        red_team_player=video_player(
            RED_TEAM_VIDEO, label="Red-Team Demonstration: Insufficient Evidence", caption="Silent recording",
        ),
        product_url=PRODUCT_URL,
        source_url=SOURCE_URL,
    ),
    js=(ASSETS / "portfolio.js").read_text(encoding="utf-8"),
    isolate_styles=False,
)
portfolio(data=publication_payload(), key="portfolio")
