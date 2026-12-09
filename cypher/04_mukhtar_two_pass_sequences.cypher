// The next-attempt ID includes failed attempts, so the traversal cannot skip one.
MATCH (origin:Player)-[a:PASSED_TO {match_id: 3877072}]->(via:Player)
      -[b:PASSED_TO {match_id: 3877072}]->(:Player {id: 24451})
WHERE a.possession_id = b.possession_id AND a.period = b.period
  AND a.team_id = b.team_id AND a.next_pass_attempt_id = b.event_id
RETURN b.possession_id AS possession, a.event_index AS first_event, b.event_index AS second_event,
       b.minute AS minute, b.second AS second, origin.name AS origin, via.name AS intermediary
ORDER BY second_event;
