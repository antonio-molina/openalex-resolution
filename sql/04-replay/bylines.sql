WITH selected AS (
  SELECT CONCAT('https://openalex.org/W', CAST(work_num AS STRING)) AS work_id
  FROM UNNEST([__WORK_NUMBERS__]) AS work_num
),
source AS (
  SELECT w.id AS work_id,
         FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ', w.updated_date, 'UTC') AS ts,
         w.doi, w.is_retracted,
         ARRAY(SELECT AS STRUCT k AS author_offset, a.element.raw_author_name AS raw_name,
                      a.element.raw_orcid AS raw_orcid
               FROM UNNEST(w.authorships.list) a WITH OFFSET k ORDER BY k) AS byline
  FROM `singular-ally-404614.openalex_sept26.works_raw` w JOIN selected ON w.id = selected.work_id
),
sharded AS (
  SELECT *, SUBSTR(TO_HEX(SHA256(work_id)), 1, 3) AS raw_shard
  FROM source
)
SELECT SUBSTR(raw_shard, 1, 2) AS shard,
       ARRAY_AGG(STRUCT(work_id, ts, doi, is_retracted, byline) ORDER BY work_id, ts) AS records
FROM sharded
GROUP BY shard
ORDER BY shard
