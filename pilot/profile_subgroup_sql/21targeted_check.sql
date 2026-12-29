SELECT g.survivor,g.kind,g.signal,g.source_profiles,g.bylines,s.papers,m.ref AS proposed_anchor,
 c.survivor IS NOT NULL AS collision,m.anchors,m.members AS source_witnesses
FROM sub_groups g JOIN sub_supported s USING(survivor)
LEFT JOIN sub_matches m USING(survivor) LEFT JOIN sub_collisions c USING(survivor)
WHERE g.block='shahaboddin shamshirband'
ORDER BY g.bylines DESC,g.survivor
