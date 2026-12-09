// Compare directed pairs whose players appeared for Miami against Nashville.
// Each eligible comparison match contributes one equally weighted percentage.
MATCH (:Team {id: 1975})-[:PLAYED_IN]->(m:Match)
WITH m, COUNT { ()-[:PASSED_TO {match_id: m.id, team_id: 1975}]->() } AS team_total
MATCH (a:Player)-[:APPEARED_IN {team_id: 1975}]->(m)<-[:APPEARED_IN {team_id: 1975}]-(b:Player)
WHERE a <> b
WITH a, b, m, team_total,
     COUNT { (a)-[:PASSED_TO {match_id: m.id, team_id: 1975}]->(b) } AS passes
WITH a, b,
     max(CASE WHEN m.id = 3877072 THEN passes END) AS nashville_passes,
     max(CASE WHEN m.id = 3877072 THEN 100.0 * passes / team_total END) AS nashville_pct,
     avg(CASE WHEN m.id <> 3877072 THEN 100.0 * passes / team_total END) AS baseline_pct,
     count(CASE WHEN m.id <> 3877072 THEN 1 END) AS eligible_matches
WHERE nashville_pct IS NOT NULL AND eligible_matches > 0
  AND (nashville_passes > 0 OR baseline_pct > 0)
RETURN a.name AS passer, b.name AS recipient, nashville_passes, nashville_pct,
       eligible_matches, baseline_pct, nashville_pct - baseline_pct AS change_pp
ORDER BY change_pp DESC, passer, recipient;
