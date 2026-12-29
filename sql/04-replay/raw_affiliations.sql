WITH selected AS (
  SELECT CONCAT('https://openalex.org/W', CAST(work_num AS STRING)) AS work_id
  FROM UNNEST([__WORK_NUMBERS__]) AS work_num
),
source AS (
  SELECT w.id AS work_id,
         FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%E6SZ', w.updated_date, 'UTC') AS ts,
         ARRAY(SELECT AS STRUCT k AS author_offset,
                      ARRAY(SELECT AS STRUCT n AS affiliation_offset, x.element AS raw
                            FROM UNNEST(a.element.raw_affiliation_strings.list) x WITH OFFSET n ORDER BY n) AS claims
               FROM UNNEST(w.authorships.list) a WITH OFFSET k ORDER BY k) AS byline
  FROM `singular-ally-404614.openalex_sept26.works_raw` w JOIN selected ON w.id = selected.work_id
)
SELECT SUBSTR(TO_HEX(SHA256(work_id)), 1, 2) AS shard,
       ARRAY_AGG(STRUCT(work_id, ts, byline) ORDER BY work_id, ts) AS records
FROM source
GROUP BY shard
ORDER BY shard
