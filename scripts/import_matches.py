"""Import and reconcile the six StatsBomb MLS matches in one transaction."""

import os
from collections import Counter

from neo4j import GraphDatabase

from check_data import is_completed_pass, read_source

NASHVILLE_ID = 3877072


def appearance_rows(events):
    rows = []
    for event in events:
        kind = event["type"]["name"]
        if kind == "Starting XI":
            players = [entry["player"] for entry in event["tactics"]["lineup"]]
        elif kind == "Substitution":
            players = [event["substitution"]["replacement"]]
        else:
            continue
        for player in players:
            rows.append({**player, "team_id": event["team"]["id"], "starter": kind == "Starting XI"})
    return rows


def pass_rows(match_id, events):
    rows = []
    following = {}
    for event in sorted(events, key=lambda e: e["index"], reverse=True):
        if event["type"]["name"] != "Pass":
            continue
        possession = (event["period"], event["possession"])
        if is_completed_pass(event):
            rows.append({
                "passer": event["player"]["id"],
                "recipient": event["pass"]["recipient"]["id"],
                "properties": {
                    "event_id": event["id"], "match_id": match_id, "team_id": event["team"]["id"],
                    "period": event["period"], "minute": event["minute"], "second": event["second"],
                    "event_index": event["index"], "possession_id": event["possession"],
                    "start_location": event["location"], "end_location": event["pass"]["end_location"],
                    "next_pass_attempt_id": following.get(possession),
                },
            })
        following[possession] = event["id"]
    return rows


def import_match(tx, match, appearances, passes):
    teams = []
    for side in ("home", "away"):
        team = match[f"{side}_team"]
        teams.append({"id": team[f"{side}_team_id"], "name": team[f"{side}_team_name"], "side": side})
    tx.run("""
        MERGE (m:Match {id: $id})
        SET m.date = date($date), m.home_score = $home_score, m.away_score = $away_score
        WITH m UNWIND $teams AS row
        MERGE (t:Team {id: row.id}) SET t.name = row.name
        MERGE (t)-[r:PLAYED_IN]->(m) SET r.side = row.side
    """, id=match["match_id"], date=match["match_date"], home_score=match["home_score"],
           away_score=match["away_score"], teams=teams).consume()
    tx.run("""
        MATCH (m:Match {id: $id})
        UNWIND $rows AS row
        MERGE (p:Player {id: row.id}) SET p.name = row.name
        MERGE (p)-[a:APPEARED_IN]->(m) SET a.team_id = row.team_id, a.starter = row.starter
    """, id=match["match_id"], rows=appearances).consume()
    summary = tx.run("""
        UNWIND $rows AS row
        MATCH (a:Player {id: row.passer}), (b:Player {id: row.recipient})
        MERGE (a)-[p:PASSED_TO {event_id: row.properties.event_id}]->(b)
        SET p += row.properties
    """, rows=passes).consume()
    stored = tx.run("""
        MATCH (a:Player)-[p:PASSED_TO {match_id: $id}]->(b:Player)
        RETURN p.event_id AS event, a.id AS passer, b.id AS recipient, p.team_id AS team
    """, id=match["match_id"])
    actual = Counter(tuple(record.values()) for record in stored)
    expected = Counter((p["properties"]["event_id"], p["passer"], p["recipient"],
                        p["properties"]["team_id"]) for p in passes)
    if actual != expected:
        raise ValueError("Stored passes differ from the source. Rolling back this import.")
    return summary.counters.relationships_created


def import_sample(tx, sample, nashville_only):
    results = []
    for match, appearances, passes in sample:
        created = import_match(tx, match, appearances, passes)
        results.append((match["match_id"], len(passes), created))

    if not nashville_only:
        stored = tx.run("""
            MATCH ()-[p:PASSED_TO]->()
            RETURN p.match_id AS match_id, count(p) AS passes
        """)
        actual = {record["match_id"]: record["passes"] for record in stored}
        expected = {match_id: count for match_id, count, _ in results}
        if actual != expected or sum(actual.values()) != 5132:
            raise ValueError(f"Graph totals differ from the six-match source: {actual}")
    return results


def main(nashville_only=False):
    matches = read_source("matches/44/107.json")
    if nashville_only:
        matches = [match for match in matches if match["match_id"] == NASHVILLE_ID]

    sample = []
    for match in sorted(matches, key=lambda row: row["match_date"]):
        match_id = match["match_id"]
        events = read_source(f"events/{match_id}.json")
        passes = pass_rows(match_id, events)
        if match_id == NASHVILLE_ID:
            totals = Counter(row["properties"]["team_id"] for row in passes)
            if totals != {1938: 265, 1975: 685}:
                raise ValueError("Unexpected Nashville match source counts.")
        sample.append((match, appearance_rows(events), passes))

    match_ids = {match["match_id"] for match in matches}
    expected_matches = 1 if nashville_only else 6
    if len(matches) != expected_matches or len(match_ids) != expected_matches or NASHVILLE_ID not in match_ids:
        raise ValueError("Unexpected MLS match index.")
    with GraphDatabase.driver(os.environ["NEO4J_URI"], auth=("neo4j", os.environ["NEO4J_PASSWORD"])) as driver:
        with driver.session(database="neo4j") as session:
            results = session.execute_write(import_sample, sample, nashville_only)

    for match_id, count, created in results:
        print(f"Match {match_id}: verified {count} passes, created {created}.")
    print(f"Verified {sum(count for _, count, _ in results)} passes across {len(results)} matches.")


if __name__ == "__main__":
    main()
