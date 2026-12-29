CREATE TEMP TABLE representative_sample AS
WITH frame AS (
 SELECT p.w,p.k,p.y,p.n,p.profile,p.block,p.seed,p.code,
        CASE WHEN p.y<=2018 THEN '2014-2018' WHEN p.y<=2022 THEN '2019-2022' ELSE '2023-2026' END AS era,
        a.compact IS NOT NULL AS has_orcid,
        CASE WHEN p.code='P' AND g.active THEN 'grouped'
             WHEN p.code IN ('U','N','S') THEN 'unresolved'
             ELSE 'held' END AS lifecycle,
        FARM_FINGERPRINT(CONCAT('argos-history-representative-01|',CAST(p.w AS STRING),'|',CAST(p.k AS STRING))) AS rank_hash
 FROM rule_positions p
 LEFT JOIN rule_accounts a USING(compact)
 LEFT JOIN rule_profiles g USING(profile)
), ranked AS (
 SELECT *,COUNT(*) OVER split AS population,ROW_NUMBER() OVER (split ORDER BY rank_hash,w,k) AS draw
 FROM frame
 WINDOW split AS (PARTITION BY era,has_orcid,lifecycle)
)
SELECT * EXCEPT(rank_hash) FROM ranked
WHERE draw<=IF(lifecycle='unresolved',16,6)
