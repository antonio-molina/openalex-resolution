CREATE TEMP TABLE sub_positions AS
SELECT p.w,p.k,h.ts,COALESCE(d.profile_ref,p.ref) AS ref,
 IF(d.w IS NULL,p.state,'grouped') AS state,p.block,p.account,
 COALESCE(p.explicit_hold,FALSE) OR p.state='grouped_on_hold' AS held,
 COALESCE(i.repeated,FALSE) AS repeated,i.seed,h.doi,
 IF(h.doi IS NULL,CONCAT('w:',p.w),CONCAT('d:',h.doi)) AS paper,
 p.institutions,p.coauthors
FROM `__POSITIONS__` p JOIN `__HEADERS__` h USING(shard,w)
JOIN `__IDS__` i ON i.w=p.w AND i.k=p.k AND i.ts=h.ts
LEFT JOIN `__DELTA__` d ON p.w=d.w AND p.k=d.k AND h.ts=d.ts AND p.ref=d.previous_ref
