CREATE TEMP TABLE os_surviving_choices AS
WITH remapped_separations AS (
 SELECT DISTINCT LEAST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS a,
                 GREATEST(COALESCE(a.target,m.a),COALESCE(b.target,m.b)) AS b
 FROM os_separations m LEFT JOIN os_merges a ON a.source=m.a
 LEFT JOIN os_merges b ON b.source=m.b
), blocked_keys AS (
 SELECT w,k,ts,LOGICAL_OR(broad_account) AS broad_account,LOGICAL_OR(broad_context) AS broad_context
 FROM os_checked WHERE target IS NULL GROUP BY w,k,ts
), eligible AS (
 SELECT c.*,COALESCE(r.target,c.target) AS survivor,d.n AS survivor_n,
 b.w IS NOT NULL AS bounded
 FROM os_checked c LEFT JOIN os_merges r ON r.source=c.target
 JOIN os_established d ON d.ref=COALESCE(r.target,c.target)
 JOIN os_profiles a ON a.ref=c.source
 LEFT JOIN remapped_separations s ON s.a=LEAST(c.source,d.ref) AND s.b=GREATEST(c.source,d.ref)
 LEFT JOIN blocked_keys b ON b.w=c.w AND b.k=c.k AND b.ts=c.ts
 WHERE c.constraint_result='eligible' AND d.account_count<=1 AND d.name_count<=32
   AND (a.account IS NULL OR d.account IS NULL OR a.account=d.account) AND s.a IS NULL
   AND (b.w IS NULL OR (NOT b.broad_account AND (c.same_account OR
        (SELECT COUNTIF(w.team_hit) FROM UNNEST(c.witnesses) w)>=2)))
   AND (r.source IS NULL OR
        c.rule='same_effective_orcid'
        OR (d.name_count=1 AND c.focal_block=d.names[SAFE_OFFSET(0)])
        OR likely_name_guard(TO_JSON_STRING(STRUCT([c.focal_block] AS a,d.names AS b)))='compatible')
 QUALIFY ROW_NUMBER() OVER(PARTITION BY c.w,c.k,c.ts,COALESCE(r.target,c.target)
         ORDER BY c.score DESC,c.same_account DESC,c.target)=1
)
SELECT w,k,ts,source,
 ARRAY_AGG(STRUCT(survivor,target,score,rule,witnesses,same_account,survivor_n,source_account)
           ORDER BY score DESC,survivor_n DESC,survivor LIMIT 2) AS choices,
 COUNT(*) AS survivors
FROM eligible GROUP BY w,k,ts,source
