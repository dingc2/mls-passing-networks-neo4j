import os

import streamlit as st

st.set_page_config(page_title="Neo4j with soccer", layout="wide")
presentation = st.Page("presentation.py", title="Class presentation", default=True)
explorer = st.Page("main.py", title="Live pitch explorer", url_path="explorer")
if os.getenv("NEO4J_URI"):
    st.navigation([presentation, explorer]).run()
else:
    st.navigation([presentation]).run()
