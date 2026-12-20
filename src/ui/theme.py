from pathlib import Path
from base64 import b64encode
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
IMAGES = {"hero":"lake0", "Vancouver":"van0", "Miami":"mia0"}


def apply():
    from src.ui.components import PATHS
    css = Path(__file__).with_name("styles.css").read_text("utf-8")
    for name, path in PATHS.items():
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg>'
        css += f'.{name}-icon{{mask:url("data:image/svg+xml;base64,{b64encode(svg.encode()).decode()}") center/contain no-repeat}}'
    for key, file in IMAGES.items():
        image = f'url("/app/static/{file}.jpg")' if (ROOT/"static"/f"{file}.jpg").is_file() else "none"
        css = css.replace("@"+key+"@", image)
    mark = b64encode((ROOT/"static/compass.svg").read_bytes()).decode()
    st.html("<style>"+css.replace("/app/static/compass.svg","data:image/svg+xml;base64,"+mark)+"</style>")
