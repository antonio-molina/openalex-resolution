CREATE TEMP TABLE broader_contests AS
WITH links AS (
 SELECT w,k,ts,profile_ref,peer.w AS pw,peer.k AS pk,peer.ts AS pts,0 AS priority
 FROM `__HITS__`
 UNION ALL
 SELECT t.w,t.k,t.ts,c.profile_ref,c.witness.w,c.witness.k,c.witness.ts,1
 FROM `__OLD_CONTESTS__` t,UNNEST(t.candidates) c
), routed AS (
 SELECT l.w,l.k,l.ts,l.pw,l.pk,l.pts,p.profile_ref,l.priority
 FROM links l JOIN `__INVENTORY__` p ON p.w=l.pw AND p.k=l.pk AND p.ts=l.pts
 LEFT JOIN `__BASE__.profile_redirects` d ON d.previous_ref=l.profile_ref
 WHERE p.profile_state='grouped' AND p.profile_ref=COALESCE(d.profile_ref,l.profile_ref)
), distinct_links AS (
 SELECT w,k,ts,profile_ref,
        ARRAY_AGG(STRUCT(pw AS w,pk AS k,pts AS ts) ORDER BY priority,pw,pk LIMIT 1)[OFFSET(0)] AS witness
 FROM routed GROUP BY w,k,ts,profile_ref
), candidate_sets AS (
 SELECT w,k,ts,ARRAY_AGG(STRUCT(profile_ref,witness) ORDER BY profile_ref) AS candidates
 FROM distinct_links GROUP BY w,k,ts HAVING COUNT(*)>1
)
SELECT c.w,c.k,c.ts,s.y,i.seed,i.previous_ref AS original_ref,c.candidates
FROM candidate_sets c JOIN `__INVENTORY__` i USING(w,k,ts)
JOIN `__WORK_SCOPE__` s USING(w,ts)
WHERE i.profile_state IN ('provisional','unresolved')
  AND NOT EXISTS (
   SELECT 1 FROM `__BASE__.multiple_orcid_holds` h
   WHERE h.work_id=CONCAT('https://openalex.org/W',CAST(c.w AS STRING))
     AND h.source_updated_at=c.ts AND h.author_offset=c.k
  )
