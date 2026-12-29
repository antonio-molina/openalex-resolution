WITH outcomes AS (
 SELECT g.*,s.papers,m.ref AS target,m.anchors,
 ARRAY(SELECT AS STRUCT w,k,ts,paper FROM UNNEST(s.witnesses)
    QUALIFY ROW_NUMBER() OVER(PARTITION BY paper ORDER BY ts DESC,w,k)=1
    ORDER BY ts DESC,w,k LIMIT 2) AS source_witnesses,
 IF(m.ref IS NOT NULL AND c.survivor IS NULL,'attachment',
    IF(c.survivor IS NOT NULL,'consolidation_anchor_collision','consolidation_no_unique_anchor')) AS decision
 FROM sub_groups g JOIN sub_supported s USING(survivor)
 LEFT JOIN sub_matches m USING(survivor) LEFT JOIN sub_collisions c USING(survivor)
), sample AS (
 SELECT * FROM outcomes
 QUALIFY ROW_NUMBER() OVER(PARTITION BY decision='attachment' ORDER BY FARM_FINGERPRINT(survivor),survivor)<=100
)
SELECT TO_JSON_STRING(s) AS payload FROM sample s ORDER BY decision,survivor
