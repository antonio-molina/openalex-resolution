CREATE TEMP TABLE xid_headers
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 16, 1)) AS
WITH header AS (
 SELECT s.w,s.ts,EXTRACT(YEAR FROM r.publication_date) AS year,
  SAFE_CAST(REGEXP_EXTRACT(r.primary_topic.id,r'/T([0-9]+)$') AS INT64) AS topic,
  SAFE_CAST(REGEXP_EXTRACT(r.primary_topic.subfield.id,r'/([0-9]+)$') AS INT64) AS topic_family,
  NULLIF(REGEXP_REPLACE(LOWER(TRIM(s.doi)),r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)',''),'') AS doi,
  ARRAY(SELECT token FROM UNNEST(REGEXP_EXTRACT_ALL(REGEXP_REPLACE(
      NORMALIZE_AND_CASEFOLD(COALESCE(r.title,''),NFKD),r'\p{M}',''),r'[\p{L}\p{Nl}\p{No}]+')) token) AS words
 FROM `__SCOPE__` s JOIN `__RAW__` r ON r.id=CONCAT('https://openalex.org/W',s.w) AND r.updated_date=s.ts
)
SELECT MOD(w,16) AS shard,w,ts,year,topic,topic_family,doi,
 IF(ARRAY_LENGTH(words)>=5,FARM_FINGERPRINT(ARRAY_TO_STRING(words,' ')),NULL) AS title_key
FROM header
