WITH mapping AS (
 SELECT previous_ref AS member,survivor FROM `__DEST__.profile_merge_routes`
 UNION ALL SELECT preserved_or_origin_ref,profile_ref FROM `__DEST__.profile_merge_totals` WHERE NOT promoted
)
SELECT m.survivor AS profile_ref,p.w,p.k,p.ts,s.y,
 NULLIF(TRIM(n.names[SAFE_OFFSET(p.k)]),'') AS raw_name
FROM mapping m JOIN `__POSITIONS__` p ON p.profile_ref=m.member
JOIN `__SCOPE__` s USING(w,ts) JOIN `__NAMES__` n USING(w)
