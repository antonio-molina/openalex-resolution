CREATE TEMP TABLE ef_review_names AS
SELECT p.w,p.k,p.ts,
 r.authors[SAFE_OFFSET(p.k)].name AS raw_name,r.authors[SAFE_OFFSET(p.k)].account AS raw_orcid,
 ARRAY_LENGTH(r.authors) AS raw_author_count,
 ARRAY(SELECT AS STRUCT k,x.name FROM UNNEST(r.authors) x WITH OFFSET k
       WHERE ABS(k-p.k)<=2 AND k!=p.k ORDER BY k) AS neighbors,
 (SELECT COUNT(*) FROM UNNEST(r.authors) x
  WHERE NORMALIZE_AND_CASEFOLD(x.name)=NORMALIZE_AND_CASEFOLD(r.authors[SAFE_OFFSET(p.k)].name)) AS raw_name_occurrences
FROM (SELECT DISTINCT w,k,ts FROM ef_report_keys) p JOIN ef_review_raw_arrays r USING(w,ts)
