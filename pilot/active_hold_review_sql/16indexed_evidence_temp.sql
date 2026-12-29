CREATE TEMP TABLE hold_indexed AS
SELECT r.profile_ref,SAFE_CAST(REGEXP_EXTRACT(r.work_id,r'/W([0-9]+)$') AS INT64) AS w,
 r.author_offset AS k,JSON_VALUE(a.raw_author_json,'$.raw_name') AS raw_name,
 a.work_id IS NOT NULL AS exact_archive
FROM `__RELATED__` r JOIN hold_profiles h USING(profile_ref)
LEFT JOIN `__INDEXED_AUTHORS__` a USING(work_id,author_offset)
