// On the 120-unit StatsBomb pitch, the attacking third starts at x = 80.
MATCH (supplier:Player)-[p:PASSED_TO {match_id: 3877072}]->(:Player {id: 24451})
WHERE p.end_location[0] >= 80
RETURN p.event_index AS event_index, p.minute AS minute, p.second AS second,
       supplier.name AS supplier, p.end_location AS end_location
ORDER BY event_index;
