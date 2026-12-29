CREATE TEMP TABLE split_partitions AS
WITH candidates AS (
 SELECT p.profile_ref,p.n
 FROM profile_catalog p JOIN `__BASE__.group_profiles` g USING(profile_ref)
 WHERE p.account_count BETWEEN 2 AND 4 AND p.n BETWEEN 4 AND 256 AND g.profile_state='grouped'
  AND IFNULL(g.replay_review_state,'') NOT IN ('held','hold_pending_indexed_doi_review')
), sides AS (
 SELECT i.profile_ref,i.account,COUNT(*) AS n,COUNT(DISTINCT i.w) AS works,
        COUNT(DISTINCT NULLIF(LOWER(TRIM(REGEXP_REPLACE(IFNULL(work.doi,''),r'^https?://(dx\.)?doi\.org/',''))),'')) AS dois,
        COUNT(DISTINCT i.block) AS names,MIN(i.block) AS name,
        COUNTIF(i.full_name AND NOT i.repeated AND i.profile_state='grouped' AND
                NOT STARTS_WITH(IFNULL(i.prior_reason,''),'hold_') AND i.prior_reason!='context_protected_attribution') AS clean,
        ARRAY_AGG(STRUCT(i.w,i.k,i.ts) ORDER BY i.w,i.k LIMIT 1)[OFFSET(0)] AS anchor
 FROM candidates c JOIN inventory i USING(profile_ref) JOIN current_works work USING(w)
 GROUP BY i.profile_ref,i.account
), partitioned AS (
 SELECT c.profile_ref,c.n AS all_members,ARRAY_AGG(STRUCT(s.account,s.n,s.name,s.anchor)
     ORDER BY s.n DESC,s.anchor.w,s.anchor.k) AS sides
 FROM candidates c JOIN sides s USING(profile_ref) GROUP BY c.profile_ref,c.n
 HAVING SUM(s.n)=c.n AND LOGICAL_AND(s.account IS NOT NULL AND s.n>=2 AND s.works=s.n AND s.dois=s.n AND s.names=1
        AND s.clean=s.n AND REGEXP_CONTAINS(s.name,r'^[a-z]+( [a-z]+)+$'))
)
SELECT p.profile_ref,side.account,side.n,side.name,side.anchor,ordinal=0 AS retains_reference
FROM partitioned p CROSS JOIN UNNEST(p.sides) side WITH OFFSET ordinal
WHERE NOT EXISTS (
 SELECT 1 FROM UNNEST(p.sides) a CROSS JOIN UNNEST(p.sides) b
 WHERE a.account<b.account AND EXISTS (
  SELECT 1 FROM UNNEST(SPLIT(a.name,' ')) x JOIN UNNEST(SPLIT(b.name,' ')) y ON x=y
 )
)
