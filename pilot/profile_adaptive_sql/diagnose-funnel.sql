WITH eligible_ranked AS (
 SELECT e.*,ROW_NUMBER() OVER(PARTITION BY a ORDER BY best.strength+evidence_papers DESC,(target_state='grouped') DESC,target_n DESC,b) AS seq
 FROM ar_e__R__ e WHERE constraint_result='eligible'
), top AS (
 SELECT a,ANY_VALUE(source_state) AS state,COUNT(*) AS candidates,
  COUNTIF(target_state='grouped') AS established_candidates,
  COUNTIF(best.strength=100) AS account_candidates,COUNTIF(best.strength>=65) AS strong_candidates,
  ARRAY_AGG(STRUCT(b,best.strength AS strength,best.strength+evidence_papers AS score)
    ORDER BY seq LIMIT 2) AS choices
 FROM eligible_ranked GROUP BY a
), paper_guard AS (
 SELECT source,LOGICAL_OR(classification='paper_overlap') AS paper_overlap,
   LOGICAL_OR(classification='verified_separation') AS separation FROM ar_x__R__ GROUP BY source
), outcomes AS (
 SELECT t.*,CASE WHEN y.a IS NOT NULL THEN 'accepted'
  WHEN x.separation THEN 'verified_separation'
  WHEN x.paper_overlap THEN 'paper_overlap'
  WHEN r.a IS NOT NULL THEN 'joint_history_guard'
  WHEN t.candidates>1 AND t.choices[OFFSET(0)].score=t.choices[SAFE_OFFSET(1)].score THEN 'tied_candidate_scores'
  ELSE 'other_root_or_route_limit' END AS blocker
 FROM top t LEFT JOIN ar_r__R__ r ON r.a=t.a LEFT JOIN ar_y__R__ y ON y.a=t.a
 LEFT JOIN paper_guard x ON x.source=t.a
)
SELECT blocker,COUNT(*) AS distinct_sources,COUNTIF(state='provisional') AS provisional_sources,
 COUNTIF(established_candidates>0) AS has_established_candidate,
 COUNTIF(account_candidates>0) AS has_same_account_candidate,
 COUNTIF(strong_candidates>0) AS has_strong_candidate,
 COUNTIF(candidates=1) AS one_eligible_candidate
FROM outcomes GROUP BY blocker ORDER BY distinct_sources DESC
