# Inter Miami and Nashville SC passing networks

Cheng Ding · DS 5760 NoSQL for Modern Data Science Applications

Who got the ball to Hany Mukhtar in Nashville’s 0–0 draw with Inter Miami? I used Neo4j and Streamlit to map 5,132 completed passes across six MLS matches. Mukhtar came on at halftime and received 24 passes from nine teammates. On Miami’s side, Tomás Avilés found Kamal Miller 21 times. That accounted for 3.07% of Miami’s passes, up from 0.66% across their other five games. The comparison taught me to check the lineups first. If both players appeared and never exchanged a pass, that game counts as zero. If either player stayed on the bench, I leave the game out.

**For class** Start the project below, then open the [live Streamlit presentation](http://localhost:8501/). Use the [ten-minute guide](#ten-minute-presentation) to walk through the queries. The [offline walkthrough](in-class-demo.html) is available as a fallback.

![Nashville pitch map showing the 24 passes to Mukhtar and the nine teammates who supplied him](screenshots/mukhtar-pass-map.png)

*Aníbal Godoy led Nashville with six completed passes to Mukhtar.*

![Inter Miami pitch map showing its ten most frequent directed passing connections against Nashville](screenshots/miami-passing-connections.png)

*Each Miami arrow connects a pair’s average pass origin and destination. Thicker arrows represent a larger share of the team’s 685 completions.*

## Run locally

Install Python 3 and Docker with Compose v2. Start Docker and run these commands from the project directory. The initial download and build need internet access for match data, container images, and Python packages.

```sh
python3 scripts/check_data.py
docker compose up -d --build --wait
docker compose exec -T neo4j sh -c 'cypher-shell -u neo4j -p "$LOCAL_PASSWORD"' < cypher/schema.cypher
docker compose run --rm --no-deps app python scripts/import_matches.py
```

Open the [Streamlit presentation](http://localhost:8501/). Use **Next** or the sidebar slide selector, and click **Run** on each query slide to execute its Cypher against Neo4j. Select **Live pitch explorer** in the sidebar to explore a match, team, and half. To run Cypher directly, open [Neo4j Browser](http://localhost:7474) and sign in with `neo4j` / `soccer-local`. Both services listen on localhost.

To set a different password, put `NEO4J_PASSWORD=your-password` in `.env` before the first startup. Use that password for Neo4j Browser as well. Run `docker compose down` to stop the services while retaining the named database volume. On a second import, the importer matches passes by event ID and verifies the stored passes against the source.

## Data and graph design

The six 2023 MLS matches all feature Inter Miami. Nashville appears once. The downloader caches one event file per match and the shared match index. A completed pass is a `Pass` event with a recipient ID and no recorded outcome. This yields 5,132 passes, including 685 by Miami and 265 by Nashville in their draw. The importer checks each event ID, passer, recipient, and team before committing. [StatsBomb Open Data](https://github.com/statsbomb/open-data) · [Match index used for this project](https://github.com/statsbomb/open-data/blob/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/data/matches/44/107.json)

<img src="app/assets/statsbomb.png" width="135" alt="StatsBomb">

Neo4j fits this question because its directed relationships preserve who passed to whom and let Cypher follow a sequence through an intermediary. Each completed pass is represented as a directed `(Player)-[:PASSED_TO]->(Player)` relationship. Each relationship stores the match, team, clock, possession, event order, and pitch coordinates. It also stores the next pass attempt’s ID so the traversal cannot skip a failed attempt.

Teams connect to matches through `PLAYED_IN`. Starting lineups and substitutions establish each player’s `APPEARED_IN` relationships, including appearances with zero completed passes.

## Cypher query demonstrations

Queries 1–6 examine Inter Miami’s 0–0 draw with Nashville SC (StatsBomb match 3877072). Query 7 compares Miami’s passing in that game with the other five matches in the sample. Each CSV contains the full Neo4j result in query order.

| Query | Finding | Cypher | Complete output |
| --- | --- | --- | --- |
| 1. Search · Who supplied Mukhtar? | Nine Nashville teammates completed 24 passes to him. Aníbal Godoy led with six. | [Query 1](cypher/01_mukhtar_suppliers.cypher) | [9 suppliers](results/mukhtar_suppliers.csv) |
| 2. Ranking · Who led in each half? | Mukhtar entered at halftime. The first half has an empty list. In the second, Godoy supplied six passes, followed by Daniel Lovitz and Jacob Shaffelburg with four each. | [Query 2](cypher/02_mukhtar_top_suppliers_by_half.cypher) | [2 halves](results/mukhtar_top_suppliers_by_half.csv) |
| 3. Spatial range · Which passes reached the attacking third? | Six passes to Mukhtar ended at or beyond x = 80 on the 120-unit pitch. Shaffelburg found him there twice, including at 45:46. | [Query 3](cypher/03_mukhtar_attacking_third.cypher) | [6 passes and endpoints](results/mukhtar_attacking_third.csv) |
| 4. Traversal · How did the ball reach Mukhtar in two passes? | Seventeen sequences reached him through consecutive pass attempts in one possession. The first was Lukas MacNaughton → Shaffelburg → Mukhtar at 45:46. | [Query 4](cypher/04_mukhtar_two_pass_sequences.cypher) | [17 sequences](results/mukhtar_two_pass_sequences.csv) |
| 5. Time · When did Miami complete the most passes? | Miami peaked at 149 passes from 30:00 to halftime. The six intervals sum to 685, with stoppage time included in each half’s final interval. | [Query 5](cypher/05_miami_passes_by_interval.cypher) | [6 intervals](results/miami_passes_by_interval.csv) |
| 6. Aggregation · Which Miami connection was most frequent? | Sergio Busquets → Lionel Messi led with 27 passes, or 3.94% of Miami’s 685 completions. Reversing the direction gives a separate pair. | [Query 6](cypher/06_miami_pair_shares.cypher) | [138 directed pairs](results/miami_nashville_pair_shares.csv) |
| 7. Comparison · Which connections changed most? | Tomás Avilés → Kamal Miller rose 2.41 percentage points against a five-game baseline. Robert Taylor → Diego Gómez fell 2.60 points, with only one eligible comparison game. | [Query 7](cypher/07_miami_pair_share_changes.cypher) | [192 pair comparisons](results/miami_pair_share_changes.csv) |

For query 7, each other match where both players appeared for Miami contributes equally to the average. An eligible game with no passes in that direction contributes a zero share. Pairs with no eligible comparison game are excluded.

## Ten-minute presentation

Start the services and import the data as described above, then open the [Streamlit presentation](http://localhost:8501/). Click **Run** on a query slide to execute the displayed Cypher and see its live result. Query 3 includes a pitch and pass selector, while queries 6 and 7 allow filtering by player. The sidebar also opens the live pitch explorer, the project’s web UI extension.

If the live database is unavailable, open [the in-class demo](in-class-demo.html) locally in a browser. Use **Next** or the right arrow. Advance once to see the Cypher and again to see the finding and every saved result row in query order.

| Time | What to show |
| --- | --- |
| 0:00–1:00 | Show event 1886 in the raw JSON, then advance to its Neo4j model. Point out the passer, recipient, and properties on the arrow. |
| 1:00–3:00 | Questions 1–2. Identify Mukhtar’s suppliers and explain the empty first half. |
| 3:00–5:30 | Questions 3–4. Select the 45:46 pass on the interactive pitch. Advance to the traversal and follow event 1886 back through Shaffelburg to MacNaughton. |
| 5:30–7:30 | Questions 5–6. Find Miami’s busiest interval and use the full-match total to explain the Busquets → Messi share. |
| 7:30–9:15 | Question 7. Compare Avilés → Miller with its five-game baseline and explain the one-game baseline for Taylor → Gómez. |
| 9:15–10:00 | Wrap up with the challenges of reconstructing consecutive passes and comparing changing lineups. |

For questions from the class, use **Live pitch explorer** in the Streamlit sidebar. After updating a query or CSV export, run `python3 scripts/build_demo.py` to refresh the offline walkthrough from the cached Nashville event file and saved result CSVs.

