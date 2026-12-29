WITH affected AS (
 SELECT previous_ref AS ref FROM `__DEST__.attachment_delta`
 UNION DISTINCT SELECT profile_ref FROM `__DEST__.attachment_delta`
)
SELECT p.w,p.k,p.ts,p.ref AS previous_ref,p.state AS previous_state,p.account,p.explicit_hold,
 COALESCE(d.profile_ref,p.ref) AS profile_ref,IF(d.w IS NULL,p.state,'grouped') AS profile_state,
 d.w IS NOT NULL AS moved,s.y,n.names[SAFE_OFFSET(p.k)] AS raw_name
FROM `__CORPUS__` p JOIN affected a USING(ref)
JOIN `__SCOPE__` s USING(w,ts)
JOIN `__NAMES__` n USING(w)
LEFT JOIN `__DEST__.attachment_delta` d ON p.w=d.w AND p.k=d.k AND p.ts=d.ts AND p.ref=d.previous_ref
