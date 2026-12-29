CREATE TEMP TABLE eq_cross_draft AS
SELECT g.survivor AS provisional_survivor,g.members AS previous_refs,g.source_profiles,g.bylines,
 g.block,g.signature,g.coauthor_a,g.coauthor_b,s.papers,CAST(NULL AS STRING) AS established_ref,
 ARRAY(SELECT AS STRUCT w,k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',ts,'UTC') AS source_updated_at,paper
   FROM UNNEST(g.witnesses) QUALIFY ROW_NUMBER() OVER(PARTITION BY paper ORDER BY ts DESC,w,k)=1
   ORDER BY ts DESC,w,k LIMIT 2) AS source_witnesses,
 'The provisional profiles share the same full name, normalized raw affiliation and two distinctive coauthors on separate works.' AS explanation
FROM eq_cross_groups g JOIN eq_cross_supported s USING(survivor)
WHERE g.bylines=s.positions
