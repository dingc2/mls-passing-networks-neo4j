import json
import os
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

from pitch import arrow, pitch
from presentation_content import INTRO, SAMPLE, STEPS

ROOT = Path(__file__).resolve().parents[1]
slides = ["Opening", "Before import", "After import"]
for number, step in enumerate(STEPS, 1):
    slides.append(f"Query {number} · {step[0]}")
slides.append("Wrap-up")


@st.cache_data
def match_events():
    path = ROOT / "data/raw/events/3877072.json"
    return {event["index"]: event for event in json.loads(path.read_text())}


def move(offset):
    st.session_state.slide += offset
    st.session_state.pop("query_output", None)


index = st.sidebar.selectbox("Slide", range(len(slides)), format_func=slides.__getitem__, key="slide",
                             on_change=lambda: st.session_state.pop("query_output", None))
st.caption(f"DS 5760 · Cheng Ding · Slide {index + 1} of {len(slides)}")
if index == 0:
    st.title("Neo4j with soccer")
    st.subheader(INTRO)
    st.write(SAMPLE)
    st.subheader("Why Neo4j?")
    st.write("Following two directed passes reveals who started a move and which teammate connected it.")
    st.code("(passer)-[:PASSED_TO]->(recipient)", language="text")
elif index == 1:
    st.title("Data from StatsBomb")
    st.write("At 45:46, Jacob Shaffelburg passed to Hany Mukhtar. The outer player field identifies the passer.")
    event = match_events()[1886]
    fields = {key: event[key] for key in ("index", "minute", "second", "type", "player", "location")}
    fields["pass"] = {key: event["pass"][key] for key in ("recipient", "end_location")}
    st.caption("Selected fields from StatsBomb event 1886")
    st.code("{\n" + ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in fields.items()) + "\n}", language="json")
elif index == 2:
    st.title("Import into Neo4j")
    st.code(
        '(passer:Player {id: 26152, name: "Jacob Shaffelburg"})\n'
        '  -[:PASSED_TO {period: 2, minute: 45, second: 46}]->\n'
        '(recipient:Player {id: 24451, name: "Hany Mukhtar"})',
        language="cypher",
    )
    st.write("Both nodes have the Player label. Their IDs identify the players across matches. "
             "The arrow records one completed pass from Shaffelburg to Mukhtar.")
    st.subheader("Properties on PASSED_TO")
    st.markdown(
        "- **Which pass?** `event_id` identifies the StatsBomb event. `event_index` (1886) gives its order in the match.\n"
        "- **Who, when, and where?** `team_id` (1938) and `match_id` (3877072) identify Nashville and the game. "
        "`period`, `minute`, and `second` place the pass at 45:46 in the second half. "
        "`start_location` and `end_location` trace it from [105.6, 47.7] to [100.2, 46.3].\n"
        "- **Which sequence?** `possession_id` (82) groups events in the same possession. "
        "When another pass is attempted in that possession and half, `next_pass_attempt_id` identifies it."
    )
    st.subheader("How players and teams connect to the match")
    st.code(
        '(mukhtar:Player)-[:APPEARED_IN {team_id: 1938, starter: false}]->(game:Match)\n'
        '(nashville:Team)-[:PLAYED_IN {side: "away"}]->(game)',
        language="cypher",
    )
    st.write("Team nodes store `id` and `name`. Match nodes store `id`, `date`, `home_score`, and `away_score`. "
             "Here, `starter: false` tells us Mukhtar came on as a substitute, and `side` tells us Nashville played away.")
elif index == len(slides) - 1:
    st.title("What counts as a passing connection?")
    st.subheader("Event order matters")
    st.write("The next pass attempt identifies the two-pass move even when pressure and ball receipts appear between passes.")
    st.subheader("Lineups change the comparison")
    st.write("Count a zero when both players appeared and never connected. Exclude the match when either player sat out.")
else:
    number = index - 2
    kind, title, guide, _, _ = STEPS[number - 1]
    st.caption(f"Query {number} of {len(STEPS)} · {kind}")
    st.title(title)
    st.write(guide)
    source, = (ROOT / "cypher").glob(f"{number:02}_*.cypher")
    statement = source.read_text().strip()
    st.code(statement, language="cypher")
    if st.button("Run", type="primary", key=f"run_{number}"):
        st.session_state.pop("query_output", None)
        try:
            with st.spinner("Running in Neo4j…"):
                response = requests.post(
                    os.getenv("NEO4J_HTTP_URI", "http://127.0.0.1:7474") + "/db/neo4j/tx/commit",
                    auth=("neo4j", os.getenv("NEO4J_PASSWORD", "soccer-local")),
                    json={"statements": [{"statement": statement}]}, timeout=(4, 60),
                )
                response.raise_for_status()
                payload = response.json()
                if payload["errors"]:
                    st.error(payload["errors"][0]["message"])
                else:
                    st.session_state.query_output = (statement, payload["results"][0])
        except requests.RequestException as error:
            st.error(f"Could not run this query. Check the Neo4j connection and click Run again. {error}")

    output = st.session_state.get("query_output")
    if output and output[0] == statement:
        result = output[1]
        rows = pd.DataFrame([r["row"] for r in result["data"]], columns=result["columns"])
        st.subheader("Output from Neo4j")
        st.caption(f"{len(rows)} rows returned")
        if number in (6, 7) and not rows.empty:
            players = sorted(set(rows.passer) | set(rows.recipient))
            focus = st.selectbox("Player connections", [None, *players], format_func=lambda p: p or "All players")
            if focus:
                rows = rows[(rows.passer == focus) | (rows.recipient == focus)]
        st.dataframe(rows, hide_index=True)
        if not rows.empty and number in (1, 5):
            x = "supplier_name" if number == 1 else "start_minute"
            st.bar_chart(rows, x=x, y="completed_passes")
        if number == 3 and not rows.empty:
            events = match_events()
            selected = st.selectbox("Highlight a pass", [None, *rows.event_index],
                                    format_func=lambda i: "All passes" if i is None else
                                    f"{events[i]['minute']}:{events[i]['second']:02d} · {events[i]['player']['name']}")
            fig = pitch()
            for row in rows.itertuples():
                event = events[row.event_index]
                color = "#ffe383" if selected in (None, row.event_index) else "#83a798"
                arrow(fig, event["location"], row.end_location, row.supplier, 2, color)
            st.plotly_chart(fig, theme=None)

back, forward = st.columns(2)
back.button("← Back", disabled=index == 0, on_click=move, args=(-1,))
forward.button("Next →", disabled=index == len(slides) - 1, on_click=move, args=(1,), type="primary")
