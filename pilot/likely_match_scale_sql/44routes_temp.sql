CREATE TEMP TABLE lm_routes AS
WITH approved AS (
 SELECT r.* FROM lm_safe_names r LEFT JOIN lm_manual_losers m USING(source) WHERE m.source IS NULL
), cores AS (
 SELECT target,ARRAY_AGG(IF(best.target_state='provisional' AND best.source_state='grouped',
      STRUCT(source AS ref,best.source_n AS n),NULL) IGNORE NULLS
      ORDER BY best.score DESC,best.source_n DESC,source LIMIT 1)[SAFE_OFFSET(0)] AS established
 FROM approved GROUP BY target
), rerooted AS (
 SELECT r.*,c.established,c.established.ref=r.source AS reverse
 FROM approved r JOIN cores c USING(target)
)
SELECT IF(reverse,r.target,r.source) AS source,COALESCE(established.ref,r.target) AS target,
 r.best.result AS rule,r.best.score,r.runner.score AS runner_score,
 IF(reverse,r.best.target_n,r.best.source_n) AS source_n,
 COALESCE(established.n,r.best.target_n) AS target_n,
 IF(reverse,r.best.target_state,r.best.source_state) AS source_state,
 IF(established.ref IS NULL,r.best.target_state,'grouped') AS target_state,
 r.best.same_account,r.best.same_id,r.best.team,r.best.aff,r.best.common_topic,r.best.common_subfield,r.best.close_years,
 IF(reverse,r.source,r.target) AS witness_profile,
 IF(reverse,STRUCT(r.best.witness.kind AS kind,r.best.witness.signal AS signal,r.best.witness.r AS l,
                   r.best.witness.l AS r,r.best.witness.members AS members),r.best.witness) AS witness,
 CONCAT('The compatible names are supported by ',
 RTRIM(CONCAT(IF(r.best.same_account,'a shared effective ORCID, ',''),
  IF(r.best.same_id,'a shared OpenAlex author ID, ',''),
  IF(r.best.team,'shared distinctive collaborators, ',''),
  IF(r.best.aff,'affiliation history, ',''),
  IF(r.best.common_topic OR r.best.common_subfield,'related research topics, ',''),
  IF(r.best.close_years,'compatible publication dates, ','')), ', '),'.',
  IF(established.ref IS NOT NULL AND NOT reverse,
     ' The established reference survives this compatible profile group.','')) AS explanation
FROM rerooted r
