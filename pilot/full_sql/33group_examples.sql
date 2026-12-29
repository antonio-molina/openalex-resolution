WITH chosen AS (
 SELECT compact,n,distinct_seeds FROM eligible_groups
 QUALIFY ROW_NUMBER() OVER(PARTITION BY distinct_seeds>1 ORDER BY FARM_FINGERPRINT(compact),compact)<=20
)
SELECT c.compact,g.n,g.distinct_seeds,
 ARRAY_AGG(STRUCT(c.id,c.ts,c.k,c.raw_name,c.seed,a.proposal) ORDER BY c.id,c.k LIMIT 12) examples
FROM chosen g JOIN classified_account c USING(compact)
JOIN assignments a USING(id,ts,k)
WHERE a.status='proposed_orcid_name'
GROUP BY 1,2,3 ORDER BY 1
