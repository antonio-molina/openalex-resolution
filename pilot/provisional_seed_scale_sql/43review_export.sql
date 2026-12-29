WITH ranked AS (
 SELECT c.*,h.title,h.publication_date,s.doi,s.y,
  ROW_NUMBER() OVER(PARTITION BY c.seed,c.ref ORDER BY h.publication_date DESC,c.w DESC,c.k) AS recent
 FROM scale_review_sources c JOIN scale_review_headers h USING(w)
 JOIN `__SCOPE__` s USING(w,ts)
), proof AS (
 SELECT seed,lw AS w,lk AS k FROM scale_review_cases WHERE lw IS NOT NULL
 UNION DISTINCT SELECT seed,rw,rk FROM scale_review_cases WHERE rw IS NOT NULL
)
SELECT r.w,r.k,FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ',r.ts,'UTC') AS ts,r.seed,TO_HEX(r.ref) AS ref,
 r.profile_size,r.title,r.publication_date,r.doi,r.y,
 n.names[OFFSET(r.k)] AS raw_name,a.affiliations[OFFSET(r.k)].raw AS affiliations,
 FORMAT('https://openalex.org/W%d',r.w) AS work_id,
 IF(d.profile_ref IS NULL,NULL,UPPER(TO_HEX(d.profile_ref))) AS promoted_ref
FROM ranked r JOIN scale_raw_names n USING(w) JOIN scale_raw_affiliations a USING(w)
LEFT JOIN proof p USING(seed,w,k) LEFT JOIN scale_routes d ON d.old_ref=r.ref AND d.seed=r.seed
WHERE r.recent<=5 OR p.w IS NOT NULL
ORDER BY r.seed,r.ref,r.recent
