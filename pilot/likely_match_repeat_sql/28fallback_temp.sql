CREATE TEMP TABLE lm_fallback AS
WITH alternatives AS (
 SELECT a.source,p.target,p AS best,a.choices[SAFE_OFFSET(1)] AS runner,
   p.target AS direct_target,[a.source] AS path,1 AS hops
 FROM lm_available a LEFT JOIN lm_rooted_paths existing USING(source)
 CROSS JOIN UNNEST(a.choices) p
 LEFT JOIN lm_rooted_paths outgoing ON outgoing.source=p.target
 WHERE existing.source IS NULL AND outgoing.source IS NULL
 AND (a.choices[SAFE_OFFSET(1)] IS NULL OR a.choices[OFFSET(0)].score>a.choices[SAFE_OFFSET(1)].score
      OR p.same_account
      OR (p.same_id AND p.witness.r.block=a.choices[OFFSET(0)].witness.r.block
          AND p.witness.r.seed=a.choices[OFFSET(0)].witness.r.seed
          AND (p.name_refs<=40 OR p.team OR p.aff)))
 AND (p.target_state='grouped' AND p.source_state='provisional'
      OR p.target_state=p.source_state AND (p.target_n>p.source_n OR (p.target_n=p.source_n AND p.target<a.source)))
 QUALIFY ROW_NUMBER() OVER(PARTITION BY a.source ORDER BY p.score DESC,p.target_n DESC,p.target)=1
), roots AS (
 SELECT target FROM lm_rooted_paths UNION DISTINCT SELECT target FROM alternatives
)
SELECT a.* FROM alternatives a LEFT JOIN roots r ON r.target=a.source WHERE r.target IS NULL
