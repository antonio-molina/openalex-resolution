CREATE TEMP TABLE rule_target_inst AS
WITH target_keys AS (SELECT DISTINCT w,k FROM rule_context_pairs),
scope_keys AS (SELECT t.w,t.k,s.ts FROM target_keys t JOIN work_scope s USING(w))
SELECT t.w,t.k,ARRAY_AGG(DISTINCT a.institution_id) AS institutions
FROM scope_keys t JOIN `singular-ally-404614.openalex_resolution_sept26_replay_2014_2026_v1.affiliation_decisions` a
 ON a.work_num=t.w AND a.author_offset=t.k AND a.source_updated_at=t.ts
WHERE a.affiliation_state='proposed' AND a.institution_id IS NOT NULL
GROUP BY t.w,t.k
