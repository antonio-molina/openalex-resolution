CREATE TEMP TABLE indexed_payload
PARTITION BY RANGE_BUCKET(shard, GENERATE_ARRAY(0, 8, 1)) AS
WITH evidence AS (
 SELECT e.ref,ARRAY_AGG(STRUCT(CAST(e.w AS STRING) AS w,e.k,CAST(e.ts AS STRING) AS ts,e.account,e.doi,
          e.name,t.title_key,CAST(t.published AS STRING) AS published,e.y)
          ORDER BY t.published DESC,e.w,e.k) AS members
 FROM indexed_positions e LEFT JOIN indexed_titles t USING(w,ts)
 GROUP BY e.ref
)
SELECT CAST(ABS(MOD(FARM_FINGERPRINT(g.account),8)) AS INT64) AS shard,g.account,g.cohort,
 TO_JSON_STRING(STRUCT(g.account,g.cohort,g.positions AS postings,g.refs,
 ARRAY_AGG(STRUCT(p.ref,h.state,h.n,h.repeated,h.works,p.positions AS postings,e.members)
   ORDER BY p.ref) AS profiles)) AS payload
FROM indexed_gate g JOIN indexed_postings p USING(account)
JOIN indexed_histories h USING(ref) JOIN evidence e USING(ref)
WHERE g.status='score'
GROUP BY shard,g.account,g.cohort,g.positions,g.refs
