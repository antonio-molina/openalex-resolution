CREATE TEMP TABLE po_anchor_features AS
SELECT d.*,f.seed,f.doi,f.institutions,f.coauthors,h.year,h.published,h.topic,h.subfield,
 ARRAY(SELECT DISTINCT x FROM UNNEST(REGEXP_EXTRACT_ALL(
   REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(d.block,NFKD),r'\p{M}',''),r'[\p{L}]{2,}')) x ORDER BY x) AS tokens
FROM po_anchor_positions d JOIN `__FEATURES__` f USING(w,k,ts) JOIN `__WORKS__` h USING(w,ts)
