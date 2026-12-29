CREATE TEMP TABLE sampled_histories AS
WITH bounded_context AS (
 SELECT w,k,profile,exact_full_name,compatible_full_name,same_valid_raw_account,seed_requires_corroboration,
        FALSE AS grouped_control
 FROM rule_context_pairs
 UNION ALL
 SELECT s.w,s.k,s.profile,TRUE,TRUE,FALSE,FALSE,TRUE
 FROM representative_sample s JOIN work_scope q ON q.w=s.w
 WHERE s.lifecycle='grouped' AND NOT q.sensitive
), samples AS (
 SELECT c.*,t.y AS target_year,t.doi AS target_doi,t.ts AS target_update
 FROM bounded_context c JOIN work_scope t USING(w)
), choices AS (
 SELECT s.*,p.w AS peer_work,p.k AS peer_offset,p.y AS peer_year,p.doi AS peer_doi,p.ts AS peer_update,p.block AS peer_block
 FROM samples s JOIN rule_profile_works p USING(profile)
 WHERE p.w!=s.w AND p.doi IS DISTINCT FROM s.target_doi
 QUALIFY ROW_NUMBER() OVER (PARTITION BY s.w,s.k,s.profile,p.doi
      ORDER BY ABS(p.y-s.target_year),p.y DESC,p.w DESC,p.k)=1
)
SELECT * FROM choices
QUALIFY ROW_NUMBER() OVER (PARTITION BY w,k,profile
      ORDER BY ABS(peer_year-target_year),peer_year DESC,peer_work DESC,peer_offset)<=5
