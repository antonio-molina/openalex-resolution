CREATE TEMP TABLE selection AS
WITH raw_status AS (
 SELECT v.id, v.ts,p.id IS NOT NULL included,
 CASE WHEN v.pub IS NULL OR EXTRACT(YEAR FROM v.pub)!=2026 THEN 'out_of_year'
 WHEN v.doi IS NULL THEN 'no_doi'
 WHEN v.kind='retraction' THEN 'direct'
 WHEN v.kind IS NULL OR v.kind NOT IN ('article','review') THEN 'other_type'
 WHEN v.src='repository' THEN 'repository'
 WHEN v.src IS NULL THEN 'unknown_type_of_source'
 WHEN v.para IS NOT FALSE THEN 'paratext_or_null' ELSE 'direct' END reason
 FROM versions v LEFT JOIN projected p USING(id,ts)
), grouped AS (
 SELECT id,ARRAY_AGG(s ORDER BY ts) states FROM raw_status s GROUP BY id HAVING COUNT(*)=2
)
SELECT id,states[OFFSET(0)].included old_in, states[OFFSET(1)].included new_in,
 states[OFFSET(0)].reason old_reason,states[OFFSET(1)].reason new_reason
FROM grouped
