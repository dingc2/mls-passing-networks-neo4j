// Keeping both halves makes a half with no suppliers visible as an empty list.
UNWIND [1, 2] AS half
CALL (half) {
    MATCH (supplier:Player)-[p:PASSED_TO {match_id: 3877072}]->(:Player {id: 24451})
    WHERE p.period = half
    WITH supplier, count(p) AS passes
    ORDER BY passes DESC, supplier.name
    LIMIT 3
    RETURN collect({name: supplier.name, passes: passes}) AS top_suppliers
}
RETURN half, top_suppliers
ORDER BY half;
