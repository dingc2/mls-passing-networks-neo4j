// The denominator is all Miami completions in this match, across both halves.
MATCH (a:Player)-[p:PASSED_TO {match_id: 3877072, team_id: 1975}]->(b:Player)
WITH a, b, count(p) AS passes
WITH sum(passes) AS team_total,
     collect({passer: a.name, recipient: b.name, passes: passes}) AS pairs
UNWIND pairs AS pair
RETURN pair.passer AS passer, pair.recipient AS recipient, pair.passes AS passes,
       team_total, round(100.0 * pair.passes / team_total, 4) AS share_pct
ORDER BY passes DESC, passer, recipient;
