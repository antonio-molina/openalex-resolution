WITH chosen AS (
 SELECT published_ref,n,n_2026,block,compact FROM eligible_groups WHERE published_ref IS NOT NULL
 ORDER BY FARM_FINGERPRINT(published_ref),published_ref LIMIT 30
)
SELECT g.published_ref,g.block,g.n,g.n_2026,
 ARRAY_AGG(STRUCT(c.id,c.ts,c.k,c.raw_name,c.seed) ORDER BY c.id,c.k LIMIT 12) examples_2025
FROM chosen g JOIN classified_account c USING(compact,block)
JOIN assignments a USING(id,ts,k)
WHERE a.status='matched_2026_orcid_name'
GROUP BY 1,2,3,4 ORDER BY 1
