import os
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st
from neo4j import GraphDatabase
from neo4j.exceptions import DriverError, Neo4jError

from pitch import arrow, pitch

st.title("MLS passing networks")


@st.cache_resource
def graph():
    return GraphDatabase.driver(os.environ["NEO4J_URI"], auth=("neo4j", os.environ["NEO4J_PASSWORD"]))


def query(statement, **params):
    with graph().session(database="neo4j") as session:
        return session.run(statement, **params).data()


PASSES = """
MATCH (a:Player)-[p:PASSED_TO {match_id: $match, team_id: $team}]->(b:Player)
WHERE ($half = 0 OR p.period = $half) AND ($team <> 1938 OR b.id = 24451)
RETURN a.name AS passer, b.name AS recipient, p.start_location AS start,
       p.end_location AS end, p.minute AS minute, p.second AS second
ORDER BY p.event_index
"""

COMPARISON = """
MATCH (:Team {id: $team})-[:PLAYED_IN]->(m:Match)
WITH m, COUNT { ()-[p:PASSED_TO {match_id: m.id, team_id: $team}]->()
                WHERE $half = 0 OR p.period = $half } AS total
WHERE total > 0
MATCH (a:Player)-[:APPEARED_IN {team_id: $team}]->(m)<-[:APPEARED_IN {team_id: $team}]-(b:Player)
WHERE a <> b
WITH a, b, m, total, COUNT { (a)-[p:PASSED_TO {match_id: m.id, team_id: $team}]->(b)
                              WHERE $half = 0 OR p.period = $half } AS n
WITH a, b, max(CASE WHEN m.id = $match THEN n END) AS passes,
     max(CASE WHEN m.id = $match THEN 100.0*n/total END) AS share,
     avg(CASE WHEN m.id <> $match THEN 100.0*n/total END) AS baseline,
     count(CASE WHEN m.id <> $match THEN 1 END) AS games
WHERE passes IS NOT NULL AND (passes > 0 OR baseline > 0)
RETURN a.name AS Passer, b.name AS Recipient, passes AS Passes, share AS Share,
       baseline AS Average, share-baseline AS Change, games AS Games
ORDER BY Passes DESC, Passer, Recipient
"""


SEQUENCES = """
MATCH (origin:Player)-[a:PASSED_TO {match_id: $match, team_id: $team}]->(via:Player)
      -[b:PASSED_TO {match_id: $match, team_id: $team}]->(:Player {id: 24451})
WHERE a.next_pass_attempt_id = b.event_id AND a.possession_id = b.possession_id
  AND a.period = b.period AND ($half = 0 OR b.period = $half)
RETURN b.possession_id AS possession, b.minute AS minute, b.second AS second,
       origin.name AS origin, via.name AS intermediary
ORDER BY b.event_index
"""

INTERVALS = """
UNWIND [0, 15, 30, 45, 60, 75] AS start
WITH start, CASE WHEN start < 45 THEN 1 ELSE 2 END AS period
WHERE $half = 0 OR period = $half
OPTIONAL MATCH ()-[p:PASSED_TO {match_id: $match, team_id: $team}]->()
WHERE p.period = period AND p.minute >= start
  AND (start IN [30, 75] OR p.minute < start + 15)
RETURN start, count(p) AS passes ORDER BY start
"""


def sequence_view(params):
    rows = query(SEQUENCES, **params)
    if not rows:
        st.info("No two-pass sequences reached Mukhtar in this half.")
        return
    st.caption(f"{len(rows)} sequences · Consecutive pass attempts in the same possession")
    st.dataframe([{
        "Final pass": f"{r['minute']}:{r['second']:02}",
        "Possession": r["possession"], "First passer": r["origin"],
        "Second passer": r["intermediary"], "Recipient": "Hany Mukhtar",
    } for r in rows], hide_index=True, width="stretch")


def interval_view(params):
    labels = {0: "0–15", 15: "15–30", 30: "30–halftime",
              45: "45–60", 60: "60–75", 75: "75–full time"}
    rows = query(INTERVALS, **params)
    st.subheader("Miami completions by interval")
    st.caption("Intervals include their starting minute. Stoppage time stays in its half.")
    st.dataframe([{"Match minutes": labels[r["start"]], "Completed passes": r["passes"]}
                  for r in rows], hide_index=True, width="stretch")


def mukhtar_view(rows):
    st.subheader("Passes to Hany Mukhtar")
    if not rows:
        st.info("Mukhtar received no completed passes in this selection.")
        return
    attacking = st.checkbox("Attacking-third passes only", help="Show passes ending at x ≥ 80 on the 120-unit pitch.")
    if attacking:
        rows = [r for r in rows if r["end"][0] >= 80]
    if not rows:
        st.info("No passes to Mukhtar ended in the attacking third in this selection.")
        return
    fig = pitch()
    if attacking:
        fig.add_vrect(x0=80, x1=120, fillcolor="#ffe16b", opacity=0.12, line_width=0, layer="below")
    for r in rows:
        label = f"{r['minute']}:{r['second']:02} · {r['passer']} → Mukhtar"
        arrow(fig, r["start"], r["end"], label, 2, "#ffe16b")
    counts = Counter(r["passer"] for r in rows)
    st.caption(f"{len(rows)} completed passes from {len(counts)} suppliers · Attacking left to right →")
    field, side = st.columns([2, 1])
    field.plotly_chart(fig, width="stretch", theme=None)
    side.markdown("**Suppliers**")
    side.dataframe(pd.DataFrame(sorted(counts.items(), key=lambda item: (-item[1], item[0])), columns=["Player", "Passes"]), hide_index=True)


def network_view(rows, params):
    st.subheader("Passing connections")
    if not rows:
        st.info("No completed passes in this selection.")
        return
    df = pd.DataFrame(rows)
    players = sorted(set(df.passer) | set(df.recipient))
    focus = st.selectbox("Player connections", [None, *players], format_func=lambda p: p or "All players")
    visible = df if focus is None else df[(df.passer == focus) | (df.recipient == focus)]
    groups = visible.groupby(["passer", "recipient"], sort=True)
    fig = pitch()
    for (a, b), n in groups.size().sort_values(ascending=False, kind="stable").head(10).items():
        group = groups.get_group((a, b))
        start = group.start.apply(pd.Series).mean()
        end = group.end.apply(pd.Series).mean()
        pct = 100 * n / len(df)
        arrow(fig, start, end, f"{a} → {b}<br>{n} passes · {pct:.2f}%", 1 + pct, "#ffb8ca")
    st.caption(f"{len(df)} team completions · Up to 10 most frequent connections · Attacking left to right →")
    st.plotly_chart(fig, width="stretch", theme=None)
    st.caption("Arrows connect each pair’s average start and end locations. Width shows its share of team completions.")
    table = pd.DataFrame(query(COMPARISON, **params))
    if focus is not None:
        table = table[(table.Passer == focus) | (table.Recipient == focus)]
    st.subheader("Pair shares")
    st.caption("Average uses the same half selection in other matches where both players appeared. "
               "A pair with no completions in an eligible match contributes zero. Change is in percentage points.")
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        "Share": st.column_config.NumberColumn("Selected (%)", format="%.2f"),
        "Average": st.column_config.NumberColumn("Other matches (%)", format="%.2f"),
        "Change": st.column_config.NumberColumn("Change (pp)", format="%.2f"),
        "Games": "Eligible matches",
    })


def main():
    matches = query("""
        MATCH (h:Team)-[:PLAYED_IN {side:'home'}]->(m:Match)<-[:PLAYED_IN {side:'away'}]-(a:Team)
        RETURN m.id AS id, toString(m.date) AS date, h.name AS home, a.name AS away,
               h.id AS home_id, a.id AS away_id ORDER BY date
    """)
    totals = query("MATCH ()-[p:PASSED_TO]->() RETURN count(p) AS passes")[0]
    st.caption(f"{len(matches)} matches in Neo4j · {totals['passes']:,} completed passes")
    if not matches:
        st.info("Import the MLS matches to explore the passing networks.")
        return
    fixtures = {m["id"]: m for m in matches}
    ids = list(fixtures)
    left, middle, right = st.columns([2, 1, 1])
    def fixture_label(i):
        m = fixtures[i]
        return f"{m['date']} · {m['home']} vs {m['away']}"
    match = left.selectbox("Match", ids, index=ids.index(3877072) if 3877072 in ids else 0,
                           format_func=fixture_label)
    m = fixtures[match]
    teams = {m["home_id"]: m["home"], m["away_id"]: m["away"]}
    default = 1938 if 1938 in teams else 1975
    team = middle.selectbox("Team", list(teams), index=list(teams).index(default) if default in teams else 0,
                            format_func=teams.get, key=f"team_{match}")
    half = right.selectbox("Half", [0, 1, 2], format_func=["Full match", "First half", "Second half"].__getitem__)
    params = dict(match=match, team=team, half=half)
    rows = query(PASSES, **params)
    if team == 1938:
        passes_tab, sequences_tab = st.tabs(["Pass map and suppliers", "Two-pass sequences"])
        with passes_tab:
            mukhtar_view(rows)
        with sequences_tab:
            sequence_view(params)
    elif team == 1975:
        network_tab, interval_tab = st.tabs(["Connections and pair shares", "15-minute intervals"])
        with network_tab:
            network_view(rows, params)
        with interval_tab:
            interval_view(params)
    else:
        network_view(rows, params)


try:
    main()
except (Neo4jError, DriverError) as error:
    st.error(f"Could not read the graph. {error}")

st.image(str(Path(__file__).parent / "assets" / "statsbomb.png"), width=110)
st.caption("Data from StatsBomb Open Data.")
