CREATE TEMP TABLE hold_name_forms AS
WITH observed AS (
 SELECT profile_ref,raw_name,w,k,ts,'current_works_raw' AS origin,member FROM hold_current
 UNION ALL
 SELECT profile_ref,raw_name,w,k,CAST(NULL AS TIMESTAMP),'indexed_replay_archive',FALSE FROM hold_indexed
 UNION ALL
 SELECT profile_ref,canonical_name,CAST(NULL AS INT64),CAST(NULL AS INT64),CAST(NULL AS TIMESTAMP),'catalog_name',FALSE
 FROM hold_profiles
), names AS (
 SELECT profile_ref,REGEXP_REPLACE(TRIM(NORMALIZE_AND_CASEFOLD(raw_name,NFKC)),r'\s+',' ') AS folded,
  ARRAY_AGG(STRUCT(raw_name,w,k,ts,origin,member)
            ORDER BY (origin='catalog_name'),member DESC,origin,w,k,ts LIMIT 1)[OFFSET(0)] AS witness
 FROM observed WHERE raw_name IS NOT NULL AND TRIM(raw_name)!=''
 GROUP BY profile_ref,folded
)
SELECT profile_ref,COUNT(*) AS forms,
 ARRAY_AGG(STRUCT(
   TO_JSON_STRING([witness.raw_name,folded,NORMALIZE(folded,NFD)]) AS payload,
   witness.raw_name,witness.w,witness.k,witness.ts,witness.origin
 ) ORDER BY folded LIMIT 65) AS items
FROM names GROUP BY profile_ref
