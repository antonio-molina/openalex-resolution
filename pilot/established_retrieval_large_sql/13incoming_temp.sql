CREATE TEMP TABLE ef_incoming AS
SELECT f.*, p.seed, p.institutions, p.coauthors, h.topic,h.subfield,
 ARRAY(SELECT DISTINCT x FROM UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(f.block,NFKD),r'\p{M}',''),r'[\p{L}]{2,}')) x ORDER BY x) AS tokens,
 COALESCE(d.outcome,'unclassified') AS prior_outcome
FROM ef_frame f JOIN `__FEATURES__` p USING(w,k,ts)
JOIN `__WORKS__` h USING(w,ts)
LEFT JOIN `__DECISIONS__` d ON d.ref=f.source
