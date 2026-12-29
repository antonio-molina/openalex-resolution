CREATE TEMP TABLE affiliation_claims AS
WITH linked AS (
 SELECT work_num,author_offset,raw,CAST(NULL AS INT64) AS raw_offset,original_offset AS linked_offset,ids
 FROM linked_text JOIN linked_ids USING(work_num,author_offset,original_offset)
), both AS (
 SELECT work_num,author_offset,raw,original_offset AS raw_offset,CAST(NULL AS INT64) AS linked_offset,
 ARRAY<STRING>[] AS ids FROM raw_evidence
 UNION ALL SELECT * FROM linked
), claims AS (
 SELECT work_num,author_offset,raw,
 IFNULL(ARRAY_AGG(raw_offset IGNORE NULLS ORDER BY raw_offset),[]) AS raw_offsets,
 IFNULL(ARRAY_AGG(linked_offset IGNORE NULLS ORDER BY linked_offset),[]) AS linked_offsets,
 ARRAY_CONCAT_AGG(ids) AS linked_ids
 FROM both GROUP BY work_num,author_offset,raw
)
SELECT work_num,author_offset,raw,
 TRIM(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(IFNULL(raw,''),NFKC),r'[^\p{L}\p{N}]+',' ')) AS normalized,
 raw_offsets,linked_offsets,
 ARRAY(SELECT DISTINCT COALESCE(REGEXP_EXTRACT(UPPER(i),r'(?:^|/)(I[0-9]+)$'),i)
       FROM UNNEST(linked_ids) i ORDER BY 1) AS source_ids,
 ARRAY(SELECT DISTINCT token FROM UNNEST(REGEXP_EXTRACT_ALL(LOWER(IFNULL(raw,'')),r'https?://ror\.org/(0[0-9a-z]{6}[0-9]{2})\b')) token
       ORDER BY 1) AS raw_rors
FROM claims
