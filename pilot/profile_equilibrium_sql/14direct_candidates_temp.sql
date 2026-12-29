CREATE TEMP TABLE eq_candidates AS
WITH pairs AS (
 SELECT a.ref AS previous_ref,b.ref AS target,p.family,p.kind,p.seed,p.signal,
  a.witnesses AS source_witnesses,b.witnesses AS target_witnesses,
  b.state='grouped_on_hold' AS held_candidate,
  CASE p.family WHEN 'orcid' THEN 3 WHEN 'seed' THEN 2 ELSE 1 END AS priority
 FROM eq_posts p CROSS JOIN UNNEST(postings) a CROSS JOIN UNNEST(postings) b
 JOIN sub_profiles sp ON sp.ref=a.ref JOIN sub_profiles tp ON tp.ref=b.ref
 WHERE p.refs<=128 AND a.state='provisional' AND b.state IN ('grouped','grouped_on_hold')
 AND (p.family!='history' OR (b.papers>=2 AND (sp.n=1 OR a.papers>=2) AND sp.account IS NULL))
 AND (sp.account IS NULL OR tp.account IS NULL OR sp.account=tp.account)
), best_pair AS (
 SELECT * FROM pairs QUALIFY ROW_NUMBER() OVER(PARTITION BY previous_ref,target
  ORDER BY priority DESC,kind,seed,signal)=1
)
SELECT * FROM best_pair
QUALIFY priority=MAX(priority) OVER(PARTITION BY previous_ref)
