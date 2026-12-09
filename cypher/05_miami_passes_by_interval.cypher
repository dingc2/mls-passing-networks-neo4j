// Minute boundaries are inclusive at the start. Stoppage time stays in its half.
UNWIND [0, 15, 30, 45, 60, 75] AS start_minute
OPTIONAL MATCH ()-[p:PASSED_TO {match_id: 3877072, team_id: 1975}]->()
WHERE p.period = CASE WHEN start_minute < 45 THEN 1 ELSE 2 END
  AND p.minute >= start_minute
  AND (start_minute IN [30, 75] OR p.minute < start_minute + 15)
RETURN start_minute, count(p) AS completed_passes
ORDER BY start_minute;
