CREATE TEMP TABLE lm_evidence AS
WITH observed AS (
 SELECT c.*,q AS witness,s.source IS NOT NULL AS specific_aff,hl.subfield IS NOT NULL AND hl.subfield=hr.subfield AS subfield,
  hl.topic IS NOT NULL AND hl.topic=hr.topic AS topic,ABS(hl.year-hr.year)<=5 AS timed,
  COALESCE(f.profiles,1000000000) AS name_refs
 FROM lm_claims c CROSS JOIN UNNEST(c.proof) q
 JOIN lm_works hl ON hl.w=q.l.w AND hl.ts=q.l.ts
 JOIN lm_works hr ON hr.w=q.r.w AND hr.ts=q.r.ts
 LEFT JOIN lm_aff_specific s USING(source,target)
 LEFT JOIN lm_name_freq f ON f.block=q.l.block
 QUALIFY ROW_NUMBER() OVER(PARTITION BY c.source,c.target ORDER BY
  q.l.block=q.r.block DESC,
  CASE q.kind WHEN 'orcid' THEN 6 WHEN 'seed_team' THEN 5 WHEN 'context_team' THEN 4
    WHEN 'context_aff_field' THEN 4 WHEN 'seed_aff' THEN 3 ELSE 1 END DESC,
  (hl.subfield=hr.subfield) DESC,ABS(hl.year-hr.year),q.l.w DESC,q.r.w DESC,q.kind)=1
)
SELECT * EXCEPT(proof), IFNULL(subfield,FALSE) AS common_subfield,
 IFNULL(topic,FALSE) AS common_topic,IFNULL(timed,FALSE) AS close_years
FROM observed
