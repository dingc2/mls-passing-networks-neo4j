// Inter Miami vs Nashville SC, passes received by Hany Mukhtar.
MATCH (supplier:Player)-[p:PASSED_TO {match_id: 3877072}]->(:Player {id: 24451})
RETURN supplier.name AS supplier_name, count(p) AS completed_passes
ORDER BY completed_passes DESC, supplier_name;
