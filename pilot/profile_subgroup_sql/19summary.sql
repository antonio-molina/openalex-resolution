WITH inventory AS (
 SELECT COUNT(*) AS positions,COUNTIF(state='provisional') AS provisional,COUNTIF(held) AS held,
 COUNT(DISTINCT w) AS works FROM sub_positions
), outcomes AS (
 SELECT g.survivor,g.members,g.source_profiles,g.bylines,s.papers,m.ref AS target,
 c.survivor IS NOT NULL AS collision,m.anchors,m.members AS source_witnesses
 FROM sub_groups g JOIN sub_supported s USING(survivor)
 LEFT JOIN sub_matches m USING(survivor) LEFT JOIN sub_collisions c USING(survivor)
)
SELECT inventory.*, (SELECT COUNT(*) FROM outcomes) AS subgroups,
 (SELECT SUM(source_profiles) FROM outcomes) AS participating_profiles,
 (SELECT SUM(bylines) FROM outcomes) AS participating_bylines,
 (SELECT COUNTIF(target IS NOT NULL AND NOT collision) FROM outcomes) AS attachments,
 (SELECT SUM(IF(target IS NOT NULL AND NOT collision,bylines,0)) FROM outcomes) AS attached_bylines,
 (SELECT SUM(IF(target IS NOT NULL AND NOT collision,source_profiles,0)) FROM outcomes) AS attached_profiles,
 (SELECT COUNTIF(collision) FROM outcomes) AS collision_groups,
 (SELECT COUNTIF(target IS NOT NULL AND NOT collision AND
    (ARRAY_LENGTH(anchors)!=2 OR ARRAY_LENGTH(source_witnesses)!=2
    OR anchors[SAFE_OFFSET(0)].paper=anchors[SAFE_OFFSET(1)].paper
    OR source_witnesses[SAFE_OFFSET(0)].paper=source_witnesses[SAFE_OFFSET(1)].paper)) FROM outcomes) AS invalid
FROM inventory
