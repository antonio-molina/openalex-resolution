CREATE TEMP TABLE ef_choices AS
WITH safe AS (
 SELECT w,k,ts,MAX(candidate_count) AS candidate_count,MAX(supported_count) AS supported_count,
  MIN(score) AS shown_floor,
  ARRAY_AGG(STRUCT(target,rule,score,verdict,rank,witnesses,context_papers,team_papers,aff_papers)
            ORDER BY (verdict='eligible') DESC,rank LIMIT 3) AS choices
 FROM ef_checked GROUP BY w,k,ts
), ranked AS (
 SELECT i.*,IFNULL(s.candidate_count,0) AS candidate_count,IFNULL(s.supported_count,0) AS supported_count,
  s.choices[SAFE_OFFSET(0)] AS best,s.choices[SAFE_OFFSET(1)] AS runner,s.shown_floor
 FROM ef_incoming i LEFT JOIN safe s USING(w,k,ts)
)
SELECT *,CASE
 WHEN control_state='grouped' THEN 'unchanged_already_established'
 WHEN held THEN 'held_profile'
 WHEN candidate_count=0 THEN 'no_candidate'
 WHEN best.verdict!='eligible' AND supported_count>12 THEN 'shortlist_bound'
 WHEN best.verdict!='eligible' THEN best.verdict
 WHEN supported_count>12 AND best.score-shown_floor<2 THEN 'shortlist_bound'
 WHEN runner.verdict='eligible' AND best.score-runner.score<2 THEN 'insufficient_lead'
 ELSE 'eligible' END AS initial_result
FROM ranked
