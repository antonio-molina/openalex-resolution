CREATE TEMP TABLE sub_draft AS
SELECT g.survivor AS provisional_survivor,g.members AS previous_refs,g.source_profiles,g.bylines,
 g.block,g.seed,g.kind,g.signal,s.papers,IF(c.survivor IS NULL,m.ref,NULL) AS established_ref,
 ARRAY(SELECT AS STRUCT w,k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',ts,'UTC') AS source_updated_at,paper
  FROM UNNEST(IF(c.survivor IS NULL,m.anchors,[]))) AS established_witnesses,
 ARRAY(SELECT AS STRUCT w,k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',ts,'UTC') AS source_updated_at,paper FROM UNNEST(s.witnesses)
  QUALIFY ROW_NUMBER() OVER(PARTITION BY paper ORDER BY ts DESC,w,k)=1
  ORDER BY ts DESC,w,k LIMIT 2) AS source_witnesses,
 IF(m.ref IS NOT NULL AND c.survivor IS NULL,'attach_established',
    IF(c.survivor IS NOT NULL,'consolidate_anchor_collision','consolidate_no_unique_anchor')) AS decision,
 CASE
   WHEN m.ref IS NOT NULL AND c.survivor IS NULL THEN CONCAT(
    'This provisional subgroup shares a compatible full name and ',IF(g.kind='affiliation','a specific affiliation','a distinctive coauthor'),
    ' with the established profile across two separate publications on each side.')
   ELSE CONCAT('The provisional profiles share an OpenAlex author ID, a compatible full name and ',
    IF(g.kind='affiliation','a specific affiliation','a distinctive coauthor'),' across separate publications.')
 END AS explanation
FROM sub_groups g JOIN sub_supported s USING(survivor)
LEFT JOIN sub_matches m USING(survivor) LEFT JOIN sub_collisions c USING(survivor)
